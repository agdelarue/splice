"""Two real release transitions. Only GitHub, its Project and CI are synthetic."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = Path(".github/skills/splice-cli/scripts/splice.py")
CONFIG = ".splice/config.json"
REFUSED = "4c079750ffb89468d54811c9946b3a827b50cb95"


def tag_preview(source: Path, sha: str, tags: list[dict]) -> str:
    from test_ci import REPO, config, full_run, preview, preview_gh
    from test_spec_selfhost import contents

    from delivery.ci import preview_tag

    files = json.loads((ROOT / CONFIG).read_text())["ci"]["versionFiles"]
    gh = preview_gh(tags.copy(), full_run(7, sha, status="in_progress", conclusion=None))
    gh.routes[f"repos/{REPO}/compare/{sha}...main"] = {"status": "identical"}
    for item in files:
        path = item["path"]
        gh.routes[f"repos/{REPO}/contents/{path}?ref={sha}"] = contents(json.loads((source / path).read_text()))
    result = preview_tag(gh, config(versionFiles=files), sha, sha, 7, 1)
    assert result["state"] == "created", result
    tags.append(preview(result["tag"], sha))
    return result["tag"].removeprefix("v")


def self_hosted_project(repo: Path) -> None:
    from conftest import run_git
    from delivery import specs

    # After self-adoption replay the last real overview tree, not a reversal of the new design pages.
    overview = specs.Layout(page_type=specs.OVERVIEW).overview
    paths = ("docs", "tests", "kit", "research", "README.md", "Makefile")
    if (ROOT / overview).is_dir():
        for name in paths:
            if (ROOT / name).is_dir():
                shutil.copytree(ROOT / name, repo / name, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            else:
                shutil.copyfile(ROOT / name, repo / name)
        return
    commit = run_git(ROOT, "log", "-1", "--format=%H", "--diff-filter=D", "--no-renames", "--", overview + "README.md")
    assert commit
    archive = subprocess.check_output(["git", "archive", f"{commit}^", *paths], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        bundle.extractall(repo, filter="data")


def check_conversion(work: Path, before: dict[str, str], after: dict[str, str]) -> None:
    from delivery import common, specs

    source = specs.Layout(domain="splice", page_type=specs.OVERVIEW)
    target = specs.Layout(domain="splice")
    old = specs.catalog(before, source)
    pages = [p for p in before if p.startswith(source.overview) and p.endswith(".md") and not p.endswith("/README.md")]
    assert len(pages) == 11 and not old.errors
    assert not (work / source.overview).exists()
    assert not specs.report(after, before, target)["errors"]
    incomplete = dict(after)
    del incomplete[pages[0].replace(source.overview, target.overview, 1)]
    assert any("Incomplete conversion" in error for error in specs.report(incomplete, before, target)["errors"])
    assert specs.test_markers(before) == specs.test_markers(after)
    assert old.requirements.keys() == specs.catalog(after, target).requirements.keys()
    assert specs.overview_entry(after, target) == specs.overview_entry(before, source)
    for path, text in before.items():
        if common.owned(path) or path == CONFIG:
            continue
        if path.startswith(source.overview):
            destination = path.replace(source.overview, target.overview, 1)
            assert after[destination] == text.replace(source.overview, target.overview).replace(
                "type: overview-spec", "type: design-spec", 1
            )
            assert specs.heading_anchors(after[destination]) == specs.heading_anchors(text)
        elif path in {"README.md", "docs/README.md", "Makefile", "tests/test_plugin.py"}:
            assert after[path] == text.replace(source.overview.split("/", 1)[1], target.overview.split("/", 1)[1])
        else:
            assert after[path] == text, path


def exercise(work: Path, previous: str, target: str) -> None:
    sys.path.insert(0, str(work / ENTRY.parent))
    sys.path.insert(0, str(ROOT / "tests/delivery"))
    from delivery import common, release

    entry = release.dispatch("lead", ["--issue", "1", "status"])
    assert entry is not None
    os.execve(
        sys.executable,
        [sys.executable, __file__, "prove", str(entry), previous, target],
        {**os.environ, common.DISPATCHED: "1"},
    )


def prove(entry: Path, previous: str, target: str) -> None:
    sys.path.insert(0, str(entry.parent))
    sys.path.insert(0, str(ROOT / "tests/delivery"))
    from delivery import common, contract, kit, lifecycle, specs
    from delivery_fakes import DEFAULT_BRANCH, Worktree, sample_settings
    from delivery_world import ASSISTANT_LINK, make_world

    work = Path.cwd()
    assert common.splice_version() == common.release_version(previous)
    assert "hitl-decide" in contract.KINDS and "hitl-explore" not in contract.KINDS
    before = specs.git_files(work, f"origin/{DEFAULT_BRANCH}")
    after = specs.git_files(work, "HEAD")
    settings = sample_settings(common.merged_config(json.loads(before[CONFIG])))
    lock = work.parent / f"lock-{previous}"
    lock.mkdir()
    world = make_world(lock, settings)
    main = world.objects.commit((), before)
    world.gh.branches[DEFAULT_BRANCH] = main
    template = before[".github/skills/splice-setup/references/upgrade.md"].split("```markdown\n")[1].split("```")[0]
    notes = "https://example.test/notes"
    values = {
        "target": target,
        "pinned": previous,
        "link": notes,
        "credits": "400",
        "Why now: the release notes' relevant changes.": "Adopt the reviewed preview.",
    }
    body = re.sub(r"\[([^\]]+)\]", lambda m: values[m[1]], template)
    report = specs.report(after, before, settings.specs, body, DEFAULT_BRANCH)
    assert not report["errors"], report["errors"][:3]
    if target.startswith("0.40.") and "Makefile" in before:
        check_conversion(work, before, after)
    checkout = world.assistant_repo
    checkout.head = main
    issue = world.issue(body, labels={settings.upgrade_label})
    world.approve(issue)
    lead = world.dispatch(issue)
    lead.repo.top = str(work)
    lead.repo.trees[-1] = Worktree(str(work), lead.repo.current_branch)
    assert lead.run("start")["ok"]
    lead.repo.head = world.objects.commit((main,), after)
    ctx = lead.ctx
    ctx.splice_core = None
    assert not kit.local_problems(work)
    results = lead.run("status")["proof_template"]
    for criterion in results["criteria"]:
        criterion.update(verdict="pass", evidence=["Synthetic project verification"])
    assert not results["commands"]
    results["spec_reviews"] = [
        {"feature": p, "verdict": "interface-only", "evidence": ["Synthetic review"]}
        for p in report["interface adaptation candidates"]
    ]
    results["upgrade_review"] = {
        "notes": [notes],
        "verdict": "interface-only",
        "evidence": ["Synthetic independent review"],
        "behavior": "Preserved project behavior",
        "mappings": [
            {
                "old": "type: overview-spec",
                "new": "type: design-spec",
                "retained": [
                    {"path": p, "reason": "Historical documentation or fixture"}
                    for p, t in after.items()
                    if "type: overview-spec" in t and not common.owned(p)
                ],
            }
        ]
        if target.startswith("0.40.")
        else [],
    }
    if target.startswith("0.40."):
        from delivery import install

        receipt = install.cutover_receipt(work)
        approved = receipt.read_text()
        receipt.unlink()
        with pytest.raises(lifecycle.RefusalError, match="fresh upgrade preview"):
            lifecycle.proof(ctx, results)
        receipt.write_text(approved)
    lifecycle.proof(ctx, results)
    queued = lifecycle.queue(ctx, f"Closes #{lead.issue}")
    assert queued["state"] == "Merging", queued
    world.step()
    world.gh.finish_active()
    world.step()
    assert world.gh.issue(lead.issue).lane == "Done", world.steps
    assert world.objects.files(world.gh.main_sha()) == after
    assert lead.close()["ok"]
    done = lifecycle.complete_upgrade(world.context(checkout, lead.issue, "assistant"), ASSISTANT_LINK)
    assert done["handoff"]["previous"] == previous and done["handoff"]["new"] == target


@pytest.mark.spec("INSTALL-UPGRADE-14", "INSTALL-UPGRADE-15", "EXI-DOC-3", "EXI-DOC-4", "EXI-PIN-2")
@pytest.mark.parametrize("self_hosted", [False, True])
def test_configured_exploration_upgrade(repo: Path, tmp_path: Path, self_hosted: bool, monkeypatch: pytest.MonkeyPatch):
    from compatibility_preview import PREDECESSOR, prepare
    from test_ci import preview
    from test_ci import release as stable
    from test_upgrade_release import UsageProject

    from conftest import preview_of, run_git
    from delivery import common, kit, release

    monkeypatch.syspath_prepend(str(ROOT / "tests/delivery"))
    from delivery_fakes import DEFAULT_BRANCH, REPOSITORY, sample_config

    source = tmp_path / "source"
    run_git(tmp_path, "init", "-q", str(source))
    run_git(source, "fetch", "--no-tags", "--depth=1", str(ROOT), PREDECESSOR)
    run_git(source, "checkout", "--detach", PREDECESSOR)
    assert run_git(source, "rev-parse", "HEAD") == PREDECESSOR
    shutil.copytree(source / "kit/.github", repo / ".github")
    assert kit.owned_files(repo) == kit.kit_files(source / "kit")
    config = sample_config(spliceVersion="0.39.0", spliceCommit=PREDECESSOR)
    config["specs"]["domain"] = "splice" if self_hosted else "project"
    (repo / ".splice").mkdir()
    (repo / CONFIG).write_text(json.dumps(config, indent=2) + "\n")
    if self_hosted:
        self_hosted_project(repo)
    run_git(repo, "branch", "-m", DEFAULT_BRANCH)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Configured predecessor")
    run_git(repo, "push", "-qu", "origin", DEFAULT_BRANCH)
    binary = tmp_path / "bin"
    binary.mkdir()
    gh = binary / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "if sys.argv[1:3] == ['api','graphql']:\n"
        "    q = json.load(sys.stdin)['query']\n"
        "    if 'fields(first:100)' in q:\n"
        f"        fields = {UsageProject().fields!r}\n"
        "        node = {'id':'PVT_project','fields':{'nodes':fields,'pageInfo':{'hasNextPage':False}}}\n"
        "    else:\n"
        "        assert 'field(name:\"Tier\")' in q, q\n"
        "        node = {'field':None}\n"
        "    print(json.dumps({'data':{'node':node}}))\n"
        "else:\n"
        "    assert any('issues?state=open' in a for a in sys.argv), sys.argv\n"
        "    print('[]')\n"
    )
    gh.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICE_", "GITHUB_", "GH_"))}
    env.update(
        PATH=str(binary) + os.pathsep + env["PATH"],
        GITHUB_REPOSITORY=REPOSITORY,
        PYTHONDONTWRITEBYTECODE="1",
        SPLICE_SOURCE=str(source),
    )
    run_git(source, "fetch", "--no-tags", "--depth=1", str(ROOT), REFUSED)
    run_git(source, "tag", "v0.40.0-preview.2", REFUSED)
    direct = subprocess.run(
        [sys.executable, str(ENTRY), "upgrade", "0.40.0-preview.2"], cwd=repo, env=env, capture_output=True, text=True
    )
    assert direct.returncode != 0 and "compatible outgoing queue" in direct.stdout + direct.stderr, direct
    assert not run_git(repo, "status", "--porcelain")
    run_git(source, "checkout", "--detach", REFUSED)
    tags = [stable("v0.39.0", PREDECESSOR), preview("v0.40.0-preview.2", REFUSED)]
    bridge = tmp_path / "bridge"
    prepare(ROOT, bridge)
    previous = "0.39.0"
    for tree, target in [(bridge, "0.39.1-preview.1"), (ROOT, "0.40.0-preview.3")]:
        run_git(source, "rm", "-qr", "kit")
        shutil.copytree(tree / "kit", source / "kit", ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("installer/plugin.json", ".github/plugin/marketplace.json"):
            shutil.copyfile(tree / name, source / name)
        run_git(source, "add", "-A")
        run_git(source, "-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-qm", target)
        sha = run_git(source, "rev-parse", "HEAD")
        assert tag_preview(source, sha, tags) == target
        run_git(source, "tag", f"v{target}", sha)
        work = tmp_path / target
        run_git(repo, "worktree", "add", "-qb", target, str(work))

        def run(*args: str, cwd: Path = work) -> str:
            result = subprocess.run([sys.executable, *args], cwd=cwd, env=env, capture_output=True, text=True)
            assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-1800:]
            return result.stdout

        command = [str(work / ENTRY), "upgrade", target]
        key = common.merged_config(config)["issueBindingKey"]
        run_git(work, "config", f"branch.{target}.{key}", "401")
        digest = preview_of(run(*command))
        assert digest and not run_git(work, "status", "--porcelain")
        run(*command, "--apply", "--preview", digest)
        assert kit.owned_files(work) == kit.kit_files(source / "kit")
        assert json.loads((work / CONFIG).read_text()) == {**config, "spliceVersion": target, "spliceCommit": sha}
        repeated = [json.loads(line) for line in run(*command).splitlines()]
        assert not any(item.get("action") in {"create", "update", "remove"} for item in repeated)
        run_git(work, "add", "-A")
        run_git(work, "commit", "-qm", target)
        run(str(Path(__file__).resolve()), "exercise", str(work), previous, target)
        run_git(repo, "merge", "--ff-only", target)
        run_git(repo, "push", "-q", "origin", DEFAULT_BRANCH)
        assert release.ENTRY_PATH == ENTRY
        assert json.loads(run(str(work / ENTRY), "specs"))["errors"] == []
        assert (
            common.release_version(target)
            == json.loads((work / ENTRY.parents[1] / "version.json").read_text())["version"]
        )
        previous = target


if __name__ == "__main__":
    phase, folder, old, new = sys.argv[1:]
    (exercise if phase == "exercise" else prove)(Path(folder), old, new)
