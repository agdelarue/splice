"""Opt-in live research: exercise only unique disposable refs in agdelarue/splice."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "kit/.github/skills/splice-cli/scripts"))

from delivery import github, queue_step  # noqa: E402

REPOSITORY = "agdelarue/splice"
PREFIX = "refs/splice/research-249-"
READ_REF = (
    "query($repository:ID!,$name:String!){node(id:$repository){"
    "... on Repository{ref(qualifiedName:$name){name target{oid}}}}}"
)
HEADERS = {
    "date",
    "etag",
    "age",
    "cache-control",
    "retry-after",
    "x-github-request-id",
    "x-ratelimit-limit",
    "x-ratelimit-remaining",
    "x-ratelimit-reset",
    "x-ratelimit-resource",
}


def utc() -> str:
    return datetime.now(UTC).isoformat()


def sanitized(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: sanitized(item)
            for key, item in value.items()
            if key not in {"author", "committer", "verification", "owner", "organization", "permissions"}
        }
    if isinstance(value, list):
        return [sanitized(item) for item in value]
    return value


class Capture(github.GhClient):
    def __init__(self, events: list[dict[str, Any]]) -> None:
        config = json.loads((ROOT / ".splice/config.json").read_text())
        super().__init__(github.Settings.from_config(config, REPOSITORY))
        self.events = events
        self.stage = "setup"
        self.ref = ""

    def api(self, path: str, data: dict[str, Any] | None = None, **kwargs: Any) -> Any:
        verb = kwargs.get("method") or ("POST" if data is not None else "GET")
        if path.startswith(f"repos/{REPOSITORY}/git/ref/splice/") and path.split("?")[0] != (
            f"repos/{REPOSITORY}/git/ref/{self.ref.removeprefix('refs/')}"
        ):
            raise RuntimeError("Refusing a read of another splice ref")
        if verb != "GET":
            if path == "graphql":
                updates = (data or {}).get("variables", {}).get("updates", [])
                if "mutation" in (data or {}).get("query", "") and (
                    not updates or any(update["name"] != self.ref for update in updates)
                ):
                    raise RuntimeError("Refusing a mutation outside the active disposable ref")
            elif path != f"repos/{REPOSITORY}/git/commits" and not (
                path == f"repos/{REPOSITORY}/git/refs" and (data or {}).get("ref") == self.ref
            ):
                raise RuntimeError(f"Refusing unexpected write: {verb} {path}")
        if not self.ref.startswith(PREFIX):
            raise RuntimeError("Disposable ref not selected")
        run = subprocess.run

        def capture(*args: Any, **options: Any) -> subprocess.CompletedProcess[str]:
            started, clock = utc(), time.monotonic()
            event: dict[str, Any] = {
                "sequence": len(self.events) + 1,
                "stage": self.stage,
                "started_utc": started,
                "method": verb,
                "path": path,
                "request": data,
            }
            try:
                result = run(*args, **options)
            except (OSError, subprocess.TimeoutExpired) as error:
                event.update(error=str(error), elapsed_seconds=time.monotonic() - clock)
                self.events.append(event)
                raise
            status, headers, body = github.split_response(result.stdout)
            try:
                response = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                response = body
            event.update(
                elapsed_seconds=time.monotonic() - clock,
                returncode=result.returncode,
                status=status,
                headers={key: value for key, value in headers.items() if key.lower() in HEADERS},
                response=sanitized(response),
                stderr=result.stderr,
            )
            self.events.append(event)
            return result

        with patch.object(github.subprocess, "run", capture):
            return super().api(path, data, **kwargs)

    def snapshot(self, label: str) -> dict[str, Any]:
        self.stage = label
        ordinary = self.lease()
        graph = self.graphql(READ_REF, repository=self._node_id, name=self.ref)
        uncached = self.api(
            f"repos/{REPOSITORY}/git/ref/{self.ref.removeprefix('refs/')}?probe={uuid.uuid4().hex}",
            missing_ok=True,
        )
        return {
            "rest": ordinary.sha if ordinary else None,
            "graphql": graph,
            "rest_unique_query": uncached["object"]["sha"] if isinstance(uncached, dict) else None,
        }

    def cleanup(self) -> dict[str, Any]:
        current = self.snapshot(f"{self.ref}:cleanup-read")
        if current["rest_unique_query"] is not None:
            self.stage = f"{self.ref}:cleanup-cas"
            self.graphql(
                github.UPDATE_REFS,
                repository=self._node_id,
                updates=[
                    {
                        "name": self.ref,
                        "beforeOid": current["rest_unique_query"],
                        "afterOid": github.ZERO_SHA,
                    }
                ],
            )
        result = self.snapshot(f"{self.ref}:cleanup-confirm")
        if result["rest"] is not None or result["rest_unique_query"] is not None:
            raise RuntimeError(f"Cleanup not confirmed: {self.ref}")
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-disposable-refs", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cleanup-ref")
    parser.add_argument("--mode", choices=("swaps", "contexts"), default="swaps")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; preserve the previous observations")
    events: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    client = Capture(events)
    run_id = uuid.uuid4().hex
    observation: dict[str, Any] = {
        "started_utc": utc(),
        "repository": REPOSITORY,
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "source_sha256": {
            name: hashlib.sha256(
                (ROOT / f"kit/.github/skills/splice-cli/scripts/delivery/{name}").read_bytes()
            ).hexdigest()
            for name in ("github.py", "queue_step.py")
        },
        "python": platform.python_version(),
        "os": platform.system(),
        "gh_version": subprocess.check_output(["gh", "--version"], text=True).splitlines()[0],
        "run_id": run_id,
        "mode": args.mode,
        "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "redactions": "Response author, committer, verification, owner, organization and permissions fields omitted.",
        "events": events,
        "results": results,
    }
    try:
        if args.cleanup_ref:
            if not args.cleanup_ref.startswith(PREFIX):
                parser.error("cleanup is restricted to this research's disposable namespace")
            client.ref = args.cleanup_ref
            github.LEASE_REF = client.ref
            client._node_id = str(client.api(f"repos/{REPOSITORY}")["node_id"])
            observation["prior_run_cleanup"] = client.cleanup()
        for sample in range(3):
            client.ref = f"{PREFIX}{run_id}-{sample}"
            github.LEASE_REF = client.ref
            client.stage = f"sample-{sample}:setup"
            client._node_id = str(client.api(f"repos/{REPOSITORY}")["node_id"])
            before = client.snapshot(f"sample-{sample}:initial")
            if before["rest"] or before["graphql"]["node"]["ref"] or before["rest_unique_query"]:
                raise RuntimeError("Unique disposable ref unexpectedly exists")
            row: dict[str, Any] = {"sample": sample, "ref": client.ref, "initial": before, "cycles": []}
            results.append(row)
            try:
                for cycle in range(3 if sample == 0 else 1):
                    label = f"sample-{sample}:cycle-{cycle}"
                    if args.mode == "contexts":
                        client.stage = f"{label}:context-take"
                        start = time.monotonic()
                        with queue_step.github_lease(client, f"research-249-context-{sample}-{cycle}"):
                            entered = time.monotonic() - start
                            inside = client.snapshot(f"{label}:context-inside")
                            client.stage = f"{label}:context-release"
                        row["cycles"].append(
                            {
                                "cycle": cycle,
                                "entered_seconds": entered,
                                "total_seconds": time.monotonic() - start,
                                "inside": inside,
                                "after_release": client.snapshot(f"{label}:context-after-release"),
                            }
                        )
                        continue
                    client.stage = f"{label}:take"
                    start = time.monotonic()
                    taken = client.swap_lease(None, f"research-249-{sample}-{cycle}", time.time() + 900)
                    result: dict[str, Any] = {
                        "cycle": cycle,
                        "taken": taken,
                        "take_seconds": time.monotonic() - start,
                        "after_take": client.snapshot(f"{label}:after-take"),
                    }
                    row["cycles"].append(result)
                    if taken is not None:
                        client.stage = f"{label}:renew"
                        renewed = client.swap_lease(taken, f"research-249-{sample}-{cycle}", time.time() + 900)
                        result["renewed"] = renewed
                        client.stage = f"{label}:stale-swap"
                        result["stale_swap"] = client.swap_lease(taken, "research-249-stale", time.time() + 900)
                        result["after_stale_swap"] = client.snapshot(f"{label}:after-stale-swap")
                        current = client.snapshot(f"{label}:before-release")["rest_unique_query"]
                        if current is None:
                            raise RuntimeError("Acquired disposable ref disappeared before release")
                        client.stage = f"{label}:release"
                        result["release"] = client.swap_lease(current, None)
                    result["after_release"] = client.snapshot(f"{label}:after-release")
                    time.sleep(1)
                    result["after_one_second"] = client.snapshot(f"{label}:after-one-second")
            finally:
                row["cleanup"] = client.cleanup()
    except Exception as error:
        observation["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        observation["finished_utc"] = utc()
        args.output.write_text(json.dumps(observation, indent=2) + "\n")
        print(json.dumps({"output": str(args.output), "requests": len(events), "results": results}))


if __name__ == "__main__":
    main()
