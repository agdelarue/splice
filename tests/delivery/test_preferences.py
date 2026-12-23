"""Disposable runtime homes, synthetic release pins and host access only."""

import importlib.util
import json
import os
import stat
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from types import ModuleType
from typing import Any

import pytest

from conftest import KIT
from delivery import assistant_cli, lifecycle, queue_step
from delivery import preferences as prefs
from delivery_world import ASSISTANT_LINK, MODEL, PROFILES, RESULTS, World, contract_body

pytest_plugins = ["delivery_fixtures"]
pytestmark = pytest.mark.usefixtures("personal_home")
CONFIG = {"spliceVersion": "1.0.0", "spliceCommit": "a" * 40, "executionProfiles": PROFILES}
X = {"minimum": 100, "maximum": 1200}
Y = {"minimum": 200, "maximum": 400}
Z = {"minimum": 500, "maximum": 500}


def path(group: str = "models", version: int = 1) -> Path:
    return prefs.location() / group / str(version) / "settings.json"


def seed(raw: str, group: str = "models") -> Path:
    file = path(group)
    with prefs.directory(file.parent, create=True):
        file.write_text(raw)
        file.chmod(0o600)
    return file


def edit(group: str, values: dict[str, Any], engine: ModuleType = prefs, config: dict[str, Any] = CONFIG) -> None:
    def refresh() -> dict[str, Any]:
        return engine.comparison(config, group, edits=values)

    assert engine.save(refresh, refresh()["preview"], list(values.values()) if group == "models" else []) == {
        "saved": group
    }


@pytest.mark.spec("PREF-1")
def test_runtime_not_client(monkeypatch: pytest.MonkeyPatch, personal_home: Path) -> None:
    monkeypatch.setattr(prefs.platform, "system", lambda: "Linux")
    monkeypatch.setattr(prefs.platform, "release", lambda: "6.6-microsoft-standard-WSL2")
    monkeypatch.setenv("USERPROFILE", "C:\\client")
    for xdg in (None, "", "relative", str(personal_home / "xdg")):
        if xdg is None:
            monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        else:
            monkeypatch.setenv("XDG_CONFIG_HOME", xdg)
        base = personal_home / ("xdg" if xdg and xdg.startswith("/") else ".config")
        for group in ("models", "budgets"):
            assert prefs.folder(group, prefs.FORMATS[group]) == base / "splice/preferences" / group / "1"
    monkeypatch.setattr(prefs.platform, "system", lambda: "Darwin")
    assert prefs.location() == personal_home / "Library/Application Support/splice/preferences"
    monkeypatch.setattr(prefs.platform, "system", lambda: "Windows")
    with pytest.raises(ValueError, match="WSL2"):
        prefs.comparison(CONFIG)
    assert not list(personal_home.iterdir())


@pytest.mark.spec("PREF-2", "PREF-7")
@pytest.mark.parametrize(
    ("group", "raw"),
    [
        ("models", value)
        for value in ("{", "[]", '{"routine":"A","routine":"B"}', '{"extra":1}', '{"routine":null}', '{"standard":" "}')
    ]
    + [
        ("budgets", '{"critical":' + value + "}")
        for value in (
            '{"minimum":1,"maximum":1,"extra":1}',
            '{"minimum":true,"maximum":3}',
            '{"minimum":1.0,"maximum":3}',
            '{"minimum":1,"minimum":2,"maximum":3}',
            '{"minimum":0,"maximum":1}',
            '{"minimum":3,"maximum":2}',
            "null",
        )
    ],
)
def test_invalid_group_not_unset(group: str, raw: str) -> None:
    file = seed(raw, group)
    assert "unavailable" in prefs.comparison(CONFIG)[group]["error"]
    with pytest.raises(ValueError, match="restore"):
        prefs.comparison(CONFIG, group, clear=("critical",))
    if group == "budgets":
        edit("models", {"standard": "new"})
        assert prefs.effective_model("standard", "old") == "new"
    assert file.read_text() == raw


@pytest.fixture
def newer(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("synthetic_pin_q", prefs.__file__)
    assert spec and spec.loader
    q = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, q)
    spec.loader.exec_module(q)
    q.FORMATS["budgets"] = q.Format(
        2, decode=lambda data: data["ranges"], encode=lambda values: {"ranges": values}, source=q.Format(1)
    )
    return q


Q = dict(CONFIG, spliceVersion="2.0.0", spliceCommit="b" * 40)


@pytest.mark.spec("PREF-3", "PREF-4", "PREF-6")
def test_alternating_writers_and_rollback(newer: ModuleType) -> None:
    old, new = path("budgets"), path("budgets", 2)
    edit("models", {"standard": "A"})
    edit("budgets", {"routine": X})
    original = old.read_bytes()

    def importing() -> dict[str, Any]:
        return newer.comparison(Q, "budgets", importing=True)

    preview = importing()
    assert preview["budgets"]["proposed"] == {"routine": X}
    assert not new.exists() and old.read_bytes() == original
    newer.save(importing, preview["preview"], [])
    assert json.loads(new.read_bytes()) == {"ranges": {"routine": X}}
    edit("models", {"standard": "B"}, newer, Q)
    edit("budgets", {"routine": Y}, newer, Q)
    second = new.read_bytes()
    assert old.read_bytes() == original and prefs.effective_model("standard", "") == "B"
    edit("models", {"standard": "C"})
    edit("budgets", {"routine": Z}, config=dict(CONFIG, spliceVersion="3.0.0"))
    assert new.read_bytes() == second
    final = old.read_bytes()
    for engine, config, expected in ((newer, Q, Y), (prefs, CONFIG, Z), (newer, Q, Y)):
        view = engine.comparison(config)
        assert view["models"]["current"] == {"standard": "C"}
        assert view["budgets"]["current"] == {"routine": expected}
    assert old.read_bytes() == final and new.read_bytes() == second

    def clear() -> dict[str, Any]:
        return newer.comparison(Q, "budgets", clear=("routine",))

    newer.save(clear, clear()["preview"], [])
    assert json.loads(new.read_bytes()) == {"ranges": {}} and old.read_bytes() == final
    assert "import_format" not in newer.comparison(Q)["budgets"]


@pytest.mark.spec("PREF-4", "PREF-6")
def test_changed_source(newer: ModuleType) -> None:
    def refresh() -> dict[str, Any]:
        return newer.comparison(Q, "budgets", importing=True)

    edit("budgets", {"routine": X})
    digest = refresh()["preview"]
    edit("budgets", {"routine": Z})
    with pytest.raises(ValueError, match="Conflict"):
        newer.save(refresh, digest, [])
    assert not path("budgets", 2).exists()


@pytest.mark.spec("PREF-5")
@pytest.mark.parametrize("unsafe", ["worktree", "git", "symlink", "readable", "owner", "hardlink"])
def test_unsafe_destination(unsafe: str, personal_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file = seed("{}")
    if unsafe == "worktree":
        (personal_home / ".git").mkdir()
    elif unsafe == "git":
        (personal_home / "HEAD").touch()
        (personal_home / "objects").mkdir()
    elif unsafe == "symlink":
        original = file.parent.rename(personal_home / "original")
        file.parent.symlink_to(original)
    elif unsafe == "readable":
        file.chmod(0o644)
    elif unsafe == "owner":
        foreign = os.geteuid() + 1
        monkeypatch.setattr(os, "geteuid", lambda: foreign)
    else:
        (personal_home / "link").hardlink_to(file)
    assert "restore private ownership" in prefs.comparison(CONFIG)["models"]["error"]
    with pytest.raises(ValueError, match="unavailable"):
        edit("models", {"routine": "other"})
    assert file.read_text() == "{}"


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.spec("PREF-5", "PREF-6")
def test_simultaneous_writers(existing: bool) -> None:
    if existing:
        edit("models", {"standard": "original"})
    barrier = Barrier(2)

    def writer(model: str) -> str:
        def refresh() -> dict[str, Any]:
            return prefs.comparison(CONFIG, "models", edits={"standard": model})

        digest = refresh()["preview"]
        barrier.wait()
        try:
            prefs.save(refresh, digest, [model])
        except ValueError as error:
            assert "Conflict" in str(error)
            return "conflict"
        return model

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(writer, ("A", "B")))
    assert results.count("conflict") == 1
    results.remove("conflict")
    assert json.loads(path().read_bytes()) == {"standard": results[0]}
    assert stat.S_IMODE(path().stat().st_mode) == 0o600
    for parent in path().parents[:4]:
        assert stat.S_IMODE(parent.stat().st_mode) == 0o700


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.spec("PREF-5", "PREF-6")
def test_interrupted_replace(monkeypatch: pytest.MonkeyPatch, after: bool) -> None:
    edit("models", {"standard": "A"})
    edit("budgets", {"routine": Y})
    original = path("budgets").read_bytes()
    rename = os.replace

    def interrupt(src: str, dst: str, **kwargs: int) -> None:
        assert stat.S_IMODE(os.stat(src, dir_fd=kwargs["src_dir_fd"]).st_mode) == 0o600
        if after:
            rename(src, dst, **kwargs)
        raise OSError("interrupted")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", interrupt)
        with pytest.raises(OSError, match="interrupted"):
            edit("models", {"standard": "B"})
    assert prefs.effective_model("standard", "") == ("B" if after else "A")
    edit("models", {"standard": "C"})
    assert path("budgets").read_bytes() == original and list(path().parent.iterdir()) == [path()]


@pytest.mark.spec("PERSONAL-1", "PERSONAL-2")
def test_private_skill_and_clear_commands(
    monkeypatch: pytest.MonkeyPatch, personal_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    skill = (KIT / ".github/skills/splice-preferences/SKILL.md").read_text()
    assert "user-invocable: true" in skill and "Refresh signed-in availability" in skill
    assert "retired choice" in skill and "replacement" in skill
    repo = personal_home / "checkout"
    repo.mkdir()
    (repo / ".git").mkdir()
    monkeypatch.chdir(repo)
    monkeypatch.setattr(prefs.common, "load_config", lambda required: CONFIG)

    def run(*args: str, code: int = 0) -> dict[str, Any]:
        assert prefs.main(list(args)) == code
        return json.loads(capsys.readouterr().out)["private"]

    assert run()["models"]["current"] == {} and not prefs.location().exists()
    args = ("models", "--set", '{"standard":"fresh","routine":"fresh","critical":"retired"}')
    digest = run(*args)["preview"]
    assert "Verify" in run(*args, "--confirm", digest, code=2)["error"]
    assert not prefs.location().exists()
    run(*args, "--confirm", digest, "--verified-model=fresh", "--verified-model=retired")
    edit("budgets", {"standard": Y, "routine": X})
    original = path("budgets").read_bytes()
    assert run()["models"]["effective"]["critical"] == {"value": "retired", "source": "personal"}
    assert run("budgets", "--clear", "standard")["preview"]
    clear = ("models", "--clear", "standard")
    run(*clear, "--confirm", run(*clear)["preview"])
    assert run()["models"]["effective"]["standard"] == {"value": MODEL, "source": "shared"}
    assert path("budgets").read_bytes() == original
    models = path().read_bytes()
    clear = ("budgets", "--clear", "routine")
    run(*clear, "--confirm", run(*clear)["preview"])
    assert run()["budgets"]["effective"]["routine"]["source"] == "shared"
    assert path().read_bytes() == models
    inactive = prefs.comparison(dict(CONFIG, executionProfiles=None))
    assert inactive["models"]["effective"]["routine"] == {"value": None, "source": "inactive"}
    assert inactive["budgets"]["effective"]["standard"] == {"value": Y, "source": "personal"}
    assert list(repo.rglob("*")) == [repo / ".git"]
    assert set(p for p in personal_home.rglob("*") if p.is_file()) == {path(), path("budgets")}


@pytest.mark.spec("PERSONAL-3", "PREF-8")
def test_advice_never_authorizes_or_changes_spend(profiled: World, monkeypatch: pytest.MonkeyPatch) -> None:
    edit("budgets", {"standard": X})
    issue = profiled.issue(contract_body(profile="standard, 1000"))
    revision = lifecycle.revision(profiled.gh.issues[issue].body)
    assert (
        profiled.assistant("approve", issue, revision, "session", "human", None)["refusal"]["code"] == "invalid-budget"
    )
    issue = profiled.issue(contract_body(profile="standard, 600"))
    profiled.approve(issue)
    lead = profiled.dispatch(issue)
    assert lead.run("start")["ok"]
    edit("budgets", {"standard": Y})
    profiled.session = replace(profiled.session, credits_used=501)
    assert lead.run("status")["budget"]["budget"] == 600
    assert lead.run("proof", RESULTS)["ok"]
    seed("{", "budgets")
    seed("{")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(prefs, "location", lambda: pytest.fail("runner consulted personal settings"))
    assert profiled.step()["ok"]
    profiled.session = replace(profiled.session, credits_used=600)
    assert lead.run("proof", RESULTS)["refusal"]["code"] == "budget-reached"


@pytest.mark.spec("CLI-REFUSE-2", "BUDGET-PROFILE-2", "PREF-7")
def test_dispatch_uses_only_verified_effective_id(
    profiled: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    issue = profiled.issue()
    profiled.approve(issue)
    ctx = profiled.context(profiled.assistant_repo, issue, "assistant")
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda *_args: {"ok": True})
    args = ["--issue", str(issue), "dispatch", "--assistant", ASSISTANT_LINK]
    mark = len(profiled.gh.log)
    file = seed('{"standard":"private-choice"}')
    for verification in ([], [f"--verified-model={MODEL}"], ["--verified-model=private-choice"]):
        if verification == ["--verified-model=private-choice"]:
            file.chmod(0o644)
        assert assistant_cli.main(args + verification) == 2
        output = capsys.readouterr().out
        assert "private-choice" not in output and str(file) not in output
        refusal = json.loads(output)["refusal"]
        assert refusal["code"] == "model-mismatch" and "/splice-preferences" in refusal["reason"]
    assert not profiled.gh.log[mark:]
    file.chmod(0o600)
    assert assistant_cli.main([*args, "--verified-model=private-choice"]) == 0
    assert json.loads(capsys.readouterr().out)["model"] == "private-choice"
    for records in (profiled.gh.records(issue), profiled.private_files()):
        assert "private-choice" not in json.dumps(records) and str(file) not in json.dumps(records)


@pytest.mark.spec("PREF-BIND-1", "BUDGET-PROFILE-2", "BUDGET-PROFILE-3")
def test_reservation_replacement_race_retry_and_accounting(profiled: World) -> None:
    issue = profiled.issue()
    profiled.approve(issue)
    profiled.available = {"A", "B", "C"}
    edit("models", {"standard": "A"})
    old = profiled.dispatch(issue, "agents/old")
    edit("models", {"standard": "B"})
    lead = profiled.dispatch(issue, "agents/new")
    assert old.run("start")["refusal"]["code"] == "wrong-context"
    edit("models", {"standard": "C"})
    profiled.session = replace(profiled.session, model="C")
    assert lead.run("start")["refusal"]["code"] == "model-mismatch"
    profiled.session = replace(profiled.session, model="B", models_used={"B": 120.5})
    profiled.gh.crash_after = 0
    assert lifecycle.exit_code(lead.run("start")) == 3
    profiled.gh.crash_after = None
    profiled.session = replace(profiled.session, model="C")
    assert lead.run("start")["refusal"]["code"] == "model-mismatch"
    profiled.session = replace(profiled.session, model="B")
    assert lead.run("start")["ok"]
    assert not profiled.assistant("dispatch", issue)["ok"]
    seed("{")
    assert lead.deliver()["ok"] and lead.cli("watch")["state"] == "Done"
    assert lead.close()["ok"] and profiled.gh.fields[issue]["Model"] == "B"


@pytest.mark.spec("PREF-BIND-1")
@pytest.mark.parametrize("partial", [False, True])
def test_profile_activation_cannot_retarget_unprofiled_reservation(
    world: World, profiled: World, partial: bool
) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    if partial:
        world.gh.crash_after = 0
        assert lifecycle.exit_code(lead.run("start")) == 3
        world.gh.crash_after = None
    world.gh.settings = profiled.gh.settings
    world.session = replace(world.session, model=None)
    assert lead.run("start")["ok"]


@pytest.mark.spec("PREF-BIND-1")
@pytest.mark.parametrize("token", ["unbound", "nonce.???"])
def test_missing_binding_never_reconstructed(profiled: World, token: str) -> None:
    issue = profiled.issue()
    profiled.approve(issue)
    lead = profiled.dispatch(issue)
    original = lifecycle.token_digest(lead.token)
    comments = profiled.gh.comments_by_issue[issue]
    for index, comment in enumerate(comments):
        if original in comment.body:
            comments[index] = replace(comment, body=comment.body.replace(original, lifecycle.token_digest(token)))
    edit("models", {"standard": MODEL})
    assert lead.run("start", token)["refusal"]["code"] == "model-mismatch"
    assert lifecycle.observe(profiled.gh, issue).owner is None
