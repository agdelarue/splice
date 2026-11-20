#!/usr/bin/env python3
"""Delivery Lead CLI: `lead.py --issue N <command>`; prints one JSON result (exit 0 success, 2 refusal, 3 partial).

Every mutating command first runs one local queue step with your `gh`; `watch` runs steps until the PR merges or is
released; `status` is read-only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sdlc_common  # noqa: E402,F401  (the kit's shared helpers, importable by the engine)
from delivery import lifecycle, queue_step  # noqa: E402
from delivery.github import UnavailableError  # noqa: E402


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--issue", type=int, required=True, help="The assigned issue bound to this worktree")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Read-only state and the commands allowed now")
    commands.add_parser("start", help="Ready to Running: acknowledge the dispatched revision")
    plan = commands.add_parser("proof-plan", help="Record the criterion proof plan, or its results")
    source = plan.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--plan",
        type=Path,
        help="JSON: {criteria:[{id,evaluator,subject,pass_rule,"
        "evidence_required}], commands:[{command,deadline,deadline_source}]}",
    )
    source.add_argument("--results", type=Path, help="JSON: {criteria:[{id,verdict,subject,evidence}], commands:[...]}")
    commands.add_parser("queue", help="Running to Merging: submit the proven, pushed head")
    pause = commands.add_parser("pause", help="Running to Needs input, or a durable pause request in Merging")
    pause.add_argument("--reason", required=True)
    pause.add_argument("--next-actor", required=True, help="Who must act next, e.g. the originating Assistant link")
    resume = commands.add_parser("resume", help="Needs input to Running with the exact current revision")
    resume.add_argument("--contract", required=True)
    resume.add_argument("--answer", help="Exact native message link of the answer")
    report = commands.add_parser("report", help="Record a native report to the dispatch-bound Assistant")
    report.add_argument("--message", required=True, help="Assistant chat link with message=<send_message messageId>")
    complete = commands.add_parser("complete", help="Evidence-only Running to Completed")
    complete.add_argument("--contract", required=True)
    commands.add_parser("watch", help="In Merging: run queue steps until the PR is merged or released")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        ctx = lifecycle.cli_context(str(Path.cwd()), args.issue, "lead")
    except (lifecycle.RefusalError, UnavailableError) as error:
        return lifecycle.emit(lifecycle.cli_failure(args.command, args.issue, error))

    def run() -> dict[str, object]:
        if args.command == "status":
            return lifecycle.status(ctx)
        if args.command == "start":
            return lifecycle.start(ctx)
        if args.command == "proof-plan":
            path = args.plan or args.results
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as error:
                raise lifecycle.RefusalError("invalid-plan", f"{path} is not readable JSON: {error}") from error
            return lifecycle.proof_plan(ctx, value if args.plan else None, value if args.results else None)
        if args.command == "queue":
            return lifecycle.queue(ctx)
        if args.command == "pause":
            return lifecycle.pause(ctx, args.reason, args.next_actor)
        if args.command == "resume":
            return lifecycle.resume(ctx, args.contract, args.answer)
        if args.command == "report":
            return lifecycle.report(ctx, args.message)
        if args.command == "watch":
            return queue_step.watch(ctx)
        return lifecycle.complete(ctx, args.contract)

    return lifecycle.emit(queue_step.run_command(ctx, args.command, run))


if __name__ == "__main__":
    raise SystemExit(main())
