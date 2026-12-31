"""Offline controls at the engine/adapter boundary. Run at repository root with -B."""

import ast
import re
import sys
import tempfile
import time
from pathlib import Path

from history import table

scripts = Path("kit/.github/skills/splice-cli/scripts")
sys.path[:0] = [str(scripts), "tests/delivery", "tests"]
from delivery.github import GitHub, Repo  # noqa: E402
from delivery_world import RESULTS, make_world  # noqa: E402

interfaces = {k for cls in (GitHub, Repo) for k in vars(cls) if not k.startswith("_")}
emit = table("fixture", "repeat backlog action ms github git sequence")


def measure(n, size, label, f):
    trace = []

    def count(frame, event, arg):
        if (
            event == "call"
            and frame.f_code.co_name in interfaces
            and frame.f_code.co_filename.endswith("delivery_fakes.py")
        ):
            trace.append(frame.f_code.co_name)

    sys.setprofile(count)
    begin = time.perf_counter()
    try:
        result = f()
    finally:
        elapsed = time.perf_counter() - begin
        sys.setprofile(None)
    assert result["ok"], result
    git = sum(k in vars(Repo) for k in trace)
    emit([n, size, label, round(elapsed * 1000, 3), len(trace) - git, git, " ".join(trace)])


def trial(n, size, direct=False):
    with tempfile.TemporaryDirectory() as root:
        world = make_world(Path(root))
        issue = world.issue()
        world.approve(issue)
        lead = world.dispatch(issue)
        for _ in range(size):
            world.issue("Not a contract" if direct else None)
        if direct:
            measure(n, size, "action-only", lambda: lead.run("start"))
            measure(n, size, "noncontract-status", lambda: lead.cli("status"))
            return
        measure(n, size, "start", lambda: lead.cli("start"))
        measure(n, size, "status", lambda: lead.cli("status"))
        measure(n, size, "idle", world.step)
        if size:
            return
        lead.commit(sample="change")
        measure(n, size, "proof", lambda: lead.cli("proof", RESULTS))
        measure(n, size, "queue", lambda: lead.cli("queue"))
        measure(n, size, "promote", world.step)
        world.gh.finish_active()
        measure(n, size, "finalize", world.step)
        measure(n, size, "close", lead.close)


def inventory():
    site = table("sites", "module line caller operation operand")
    for path in sorted(scripts.rglob("*.py")):
        tree = ast.parse(path.read_text())
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for call in ast.walk(fn):
                if not isinstance(call, ast.Call):
                    continue
                method = ast.unparse(call.func).split(".")[-1]
                if method in interfaces | set(
                    (
                        "api graphql _pages _run_git _git _out run check_output git git_output gh request "
                        "read write sleep Popen check_call download _gh _graphql"
                    ).split()
                ):
                    operand = ast.unparse(call.args[0])[:90].rstrip() if call.args else ""
                    site([path.stem, call.lineno, fn.name, method, operand])
    line = table("guidance", "source line job operation")
    for root in ("kit/.github", "installer", ".github/workflows", "tools"):
        for path in sorted(Path(root).rglob("*")):
            if path.suffix not in (".md", ".yml", ".py") or scripts in path.parents:
                continue
            job = ""
            for i, s in enumerate(path.read_text().splitlines(), 1):
                if path.suffix == ".yml" and (m := re.match(r"^  ([\w-]+):$", s)):
                    job = m[1]
                    line([path, i, job, "section"])
                for m in re.finditer(
                    r"\b(?:splice\.py|gh\b|git\b|uv\b|curl|python3|make\b|uses:|run:|subprocess\.\w+|create_session|send_message|archive_chat|ask_user)\s*[\w./@-]*",
                    s,
                ):
                    line([path, i, job, m[0].rstrip()])


def classify(rows, complete, expected, bound=None):
    if not complete:
        return "unknown"
    if not rows:
        return "missing" if bound is None else "stale"
    if len(rows) != 1:
        return "ambiguous"
    r = rows[0]
    if r.keys() != expected.keys():
        return "unknown"
    if bound is not None and r["number"] != bound:
        return "wrong-pr"
    for key in expected.keys() - {"number"}:
        if r[key] != expected[key]:
            return key
    return "confirmed"


def selectors():
    expected = dict(number=27, repo="demo", base="main", branch="12", head="A", state="OPEN", issue=12, draft=True)
    assert classify([], False, expected) == "unknown"
    assert classify([], True, expected) == "missing"
    assert classify([], True, expected, 27) == "stale"
    assert classify([expected] * 2, True, expected) == "ambiguous"
    assert classify([{}], True, expected) == "unknown"
    assert classify([expected], True, expected, 12) == "wrong-pr"
    assert classify([expected], True, expected, 27) == "confirmed"
    for field in expected.keys() - {"number"}:
        assert classify([expected | {field: None}], True, expected, 27) == field


if __name__ == "__main__":
    inventory()
    selectors()
    for n in range(5):
        for size in (0, 10, 100):
            trial(n, size)
            trial(n, size, True)
