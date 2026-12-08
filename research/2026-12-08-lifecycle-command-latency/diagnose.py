"""Offline experiments against the unmodified engine; all GitHub state is synthetic."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--engine", choices=("installed", "kit"), required=True)
parser.add_argument("--output", type=Path)
args = parser.parse_args()
SCRIPTS = ROOT / (".github" if args.engine == "installed" else "kit/.github") / "skills/splice-cli/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "tests/delivery")]

from delivery import github, lifecycle, queue_step  # noqa: E402
from delivery_world import APPROVAL, ASSISTANT_LINK, contract_body, make_world  # noqa: E402


class Clock:
    def __init__(self) -> None:
        self.seconds = 1000.0
        self.events: list[dict[str, Any]] = []

    def now(self) -> float:
        return self.seconds

    def event(self, name: str, **fields: Any) -> None:
        self.events.append({"s": self.seconds - 1000, "event": name, **fields})

    def advance(self, seconds: float) -> None:
        self.seconds += seconds


class LeaseAPI:
    """Only the exact REST/GraphQL shapes used by GhClient's lease methods are accepted."""

    def __init__(self, clock: Clock, mode: str, initial: str, read_seconds: float = 0) -> None:
        self.clock, self.mode, self.read_seconds = clock, mode, read_seconds
        self.current: str | None = None
        self.previous: str | None = None
        self.messages: dict[str, str] = {}
        self.next_commit = 1
        self.after_update = False
        self.lag_used = False
        self.calls = 0
        self.release_attempts = 0
        if initial != "absent":
            self.current = "a" * 40
            self.messages[self.current] = json.dumps(
                {"holder": "other@synthetic:1:foreign", "expires": clock.now() + (900 if initial == "held" else -1)}
            )

    def api(self, path: str, data: Any = None, **_kwargs: Any) -> Any:
        self.calls += 1
        base = "repos/example-owner/example-repo"
        if path == f"{base}/git/ref/splice/queue-lease":
            self.clock.advance(self.read_seconds)
            sha = self.current
            if self.after_update:
                self.after_update = False
                if self.mode == "read-error":
                    raise github.UnavailableError("synthetic readback unavailable")
                if self.mode == "stale" and not self.lag_used:
                    self.lag_used = True
                    sha = self.previous
                    self.clock.event("stale-readback")
            return {"object": {"sha": sha}} if sha else None
        if path == f"{base}/git/ref/heads/trunk":
            return {"object": {"sha": "b" * 40}}
        if path == f"{base}/git/commits" and data is not None:
            sha = f"{self.next_commit:040x}"
            self.next_commit += 1
            self.messages[sha] = data["message"]
            return {"sha": sha}
        if path.startswith(f"{base}/git/commits/"):
            self.clock.advance(self.read_seconds)
            sha = path.rsplit("/", 1)[1]
            return {"message": self.messages.get(sha, "{}"), "tree": {"sha": "c" * 40}}
        if path == base:
            return {"node_id": "R_synthetic"}
        if path == "graphql":
            assert data["query"] == github.UPDATE_REFS
            (update,) = data["variables"]["updates"]
            before, after = update["beforeOid"], update["afterOid"]
            assert update["name"] == github.LEASE_REF
            if after == github.ZERO_SHA:
                self.release_attempts += 1
            if self.mode == "lost" and after != github.ZERO_SHA:
                self.current = "d" * 40
                self.messages[self.current] = json.dumps(
                    {"holder": "other@synthetic:1:foreign", "expires": self.clock.now() + 900}
                )
            if before != (self.current or github.ZERO_SHA):
                raise github.UnavailableError("synthetic compare-and-swap lost")
            self.previous = self.current
            self.current = None if after == github.ZERO_SHA else after
            self.after_update = after != github.ZERO_SHA
            self.clock.event("CAS-delete" if self.current is None else "CAS-install")
            if self.mode == "response-error" and self.current is not None:
                raise github.UnavailableError("synthetic mutation response unavailable after commit")
            return {"data": {"updateRefs": {"clientMutationId": None}}}
        raise AssertionError(f"Unscripted API request (network forbidden): {path}")


def git_at(path: Path, *argv: str) -> str:
    return subprocess.run(
        ["git", "-C", str(path), *argv], check=True, capture_output=True, text=True, timeout=30
    ).stdout.strip()


def experiment(
    mode: str,
    initial: str,
    command: str = "approve",
    *,
    read_seconds: float = 0,
    work_seconds: float = 0,
    work_error: bool = False,
) -> dict[str, Any]:
    clock = Clock()
    with tempfile.TemporaryDirectory(prefix="splice-latency-") as directory:
        root = Path(directory)
        world = make_world(root)
        issue = world.issue()
        ctx = world.context(world.assistant_repo, issue, "assistant")
        # Real primary-checkout context proof, but never a fetch/push or remote Git operation.
        git_at(root, "init", "-b", "trunk")
        git_at(root, "remote", "add", "origin", "https://github.com/example-owner/example-repo.git")
        ctx.repo = github.GitRepo(str(root))
        if command in {"reserve", "register"}:
            world.approve(issue)
        if command == "register":
            assert world.assistant("dispatch", issue)["ok"]
        if command == "lead-pause":
            lead = world.lead()
            ctx = lead.ctx  # Existing in-memory linked-worktree fixture; no real user checkout.
            issue = lead.issue
        api = LeaseAPI(clock, mode, initial, read_seconds)
        client = github.GhClient(world.gh.settings)
        client.api = api.api
        entered = False
        action_started = 0.0
        action_ended = 0.0

        @contextmanager
        def lock():
            nonlocal entered
            clock.event("acquisition-start")
            with queue_step.github_lease(client, "self@synthetic:2:unique", now=clock.now, sleep=clock.advance):
                entered = True
                clock.event("acquired")
                with world.gh.stepping():
                    yield
                clock.event("queue-work-end")
            clock.event("released")

        ctx.queue_lock = lock

        def work(_step):
            clock.event("queue-work-start")
            clock.advance(work_seconds)
            if work_error:
                raise github.UnavailableError("synthetic queue API unavailable")
            return {"schema": 1, "ok": True, "command": "queue-step", "state": "idle", "actions": []}

        def action():
            nonlocal action_started, action_ended
            action_started = clock.now()
            clock.event("action-start")
            digest = lifecycle.revision(world.gh.issues[issue].body)
            if command == "approve":
                value = lifecycle.approve(ctx, digest, APPROVAL, "human", None)
            elif command == "amend":
                value = lifecycle.amend(ctx, contract_body(goal="Amended synthetic goal."), digest, APPROVAL)
            elif command == "reserve":
                value = lifecycle.dispatch(ctx, ASSISTANT_LINK)
            elif command == "register":
                value = lifecycle.dispatch(ctx, lead="agent-host-session://synthetic-lead")
            else:
                assert command == "lead-pause"
                value = lifecycle.pause(ctx, "synthetic decision", ASSISTANT_LINK)
            action_ended = clock.now()
            clock.event("action-end")
            return value

        # Inject delay at the real action's record write/readback boundary, not in run_command.
        original_post, original_comments = world.gh.comment, world.gh.comments
        pending_readback = False

        def post(*positional, **named):
            nonlocal pending_readback
            clock.advance(11)
            value = original_post(*positional, **named)
            pending_readback = True
            clock.event("record-written")
            return value

        def comments(*positional, **named):
            nonlocal pending_readback
            if pending_readback:
                clock.advance(13)
                pending_readback = False
                clock.event("record-readback")
            return original_comments(*positional, **named)

        world.gh.comment, world.gh.comments = post, comments
        cli_command = "dispatch" if command in {"reserve", "register"} else command.removeprefix("lead-")
        with patch.object(queue_step.QueueStep, "step", work):
            result = queue_step.run_command(ctx, cli_command, action)
        assert result["ok"], result
        outcome = result["queue_step"]
        live = client.lease()
        holder = live.holder if live else None
        acquired = next((e["s"] for e in clock.events if e["event"] == "acquired"), None)
        record = {
            "mode": mode,
            "initial": initial,
            "command": command,
            "read_seconds_per_REST_read": read_seconds,
            "injected_queue_work_s": work_seconds,
            "injected_queue_error": work_error,
            "acquired_at_s": acquired,
            "before_action_s": action_started - 1000,
            "action_including_readback_s": action_ended - action_started,
            "queue_ok": outcome["ok"],
            "queue_refusal": outcome.get("refusal"),
            "action_ok": result["ok"],
            "action_changed": result["changed"],
            "lease_holder_after": holder,
            "release_attempts": api.release_attempts,
            "synthetic_API_calls_including_final_snapshot": api.calls,
            "events": clock.events,
        }
        assert result["changed"] and action_ended - action_started == 24
        if mode in {"stale", "read-error"}:
            assert not entered and holder == "self@synthetic:2:unique" and api.release_attempts == 0
            assert not outcome["ok"] and outcome["refusal"]["code"] == "state-unavailable"
            if mode == "stale":
                assert "self@synthetic:2:unique" in outcome["refusal"]["reason"]
                assert action_started - 1000 == 120
                assert live is not None
                try:
                    with queue_step.github_lease(client, "next@synthetic:3:unique", now=clock.now, sleep=clock.advance):
                        raise AssertionError("A later invocation entered before expiry")
                except github.UnavailableError as error:
                    assert "self@synthetic:2:unique" in str(error)
                clock.advance(max(0, live.expires - clock.now()))
                with queue_step.github_lease(client, "next@synthetic:3:unique", now=clock.now, sleep=clock.advance):
                    recovered = client.lease()
                    assert recovered is not None and recovered.holder == "next@synthetic:3:unique"
                    record["takeover_at_s"] = clock.now() - 1000
                assert client.lease() is None
                record["subsequent_command_blocked_before_expiry"] = True
        elif initial == "held" or mode == "lost":
            assert not entered and holder == "other@synthetic:1:foreign"
            assert not outcome["ok"] and api.release_attempts == 0
            assert action_started - 1000 >= 120
        else:
            assert entered and live is None and api.release_attempts == 1
            assert outcome["ok"] != work_error
            assert action_started - 1000 == work_seconds
        return record


def rate_limit_experiment() -> dict[str, Any]:
    """Use the real API response parser/retry loop with an entirely synthetic subprocess."""
    from delivery_fakes import SETTINGS

    clock = Clock()
    calls = 0

    def transport(argv, **kwargs):
        nonlocal calls
        assert argv[:3] == ["gh", "api", "user"] and kwargs["timeout"] == 30
        calls += 1
        if calls == 1:
            return subprocess.CompletedProcess(
                argv, 1, 'HTTP/2 429 Too Many Requests\r\nRetry-After: 17\r\n\r\n{"message":"rate limit"}', ""
            )
        return subprocess.CompletedProcess(argv, 0, 'HTTP/2 200 OK\r\n\r\n{"login":"synthetic"}', "")

    with (
        patch.object(github.subprocess, "run", transport),
        patch.object(github.time, "sleep", clock.advance),
    ):
        assert github.GhClient(SETTINGS).viewer() == "synthetic"
    assert calls == 2 and clock.now() - 1000 == 17
    return {"case": "rate-limit", "calls": calls, "synthetic_wait_s": 17, "diagnostic": "stderr, not silent"}


def main() -> None:
    # Any accidentally unmocked API invocation fails rather than reaching gh or the network.
    with patch.object(github.GhClient, "api", side_effect=AssertionError("Unmocked GitHub access forbidden")):
        records = [experiment("success", initial) for initial in ("absent", "expired")]
        records += [experiment("success", "held"), experiment("lost", "expired")]
        records += [experiment("stale", initial) for initial in ("absent", "expired")]
        records += [experiment("response-error", "expired"), experiment("read-error", "absent")]
        records += [experiment("success", "held", read_seconds=7)]
        records += [experiment("success", "absent", work_seconds=7)]
        records += [experiment("success", "absent", work_seconds=7, work_error=True)]
        records += [
            experiment("success", "held", command) for command in ("amend", "reserve", "register", "lead-pause")
        ]
    rate = rate_limit_experiment()
    report = {
        "schema": 1,
        "engine": args.engine,
        "revision": git_at(ROOT, "rev-parse", "HEAD"),
        "python": sys.version.split()[0],
        "time_basis": "deterministic virtual seconds; not production latency",
        "samples": "one execution per case; 15 lifecycle cases plus one transport case",
        "fingerprints": {
            name: hashlib.sha256((SCRIPTS / "delivery" / name).read_bytes()).hexdigest()
            for name in ("queue_step.py", "github.py")
        },
        "cases": records,
        "transport_case": rate,
        "passed": len(records) + 1,
        "failed": 0,
    }
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
