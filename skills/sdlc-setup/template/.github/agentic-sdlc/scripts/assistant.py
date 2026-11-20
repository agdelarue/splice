#!/usr/bin/env python3
"""Project Assistant CLI: `assistant.py --issue N <command>`; prints one JSON result (exit 0, 2 refusal, 3 partial).

Every mutating command first runs one local queue step with your `gh`; `status` is read-only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sdlc_common  # noqa: E402,F401  (the kit's shared helpers, importable by the engine)
from delivery import lifecycle, queue_step  # noqa: E402
from delivery.github import UnavailableError  # noqa: E402


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--issue", type=int, required=True)
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Read-only state and the commands allowed now")
    validate = commands.add_parser("validate", help="Validate the current or a candidate body; never approves")
    validate.add_argument("--body", type=Path, help="Candidate UTF-8 body file; defaults to the native body")
    approve = commands.add_parser(
        "approve", help="Approve the exact revision; repair Ready only with no prior approval"
    )
    approve.add_argument("--contract", required=True)
    approve.add_argument("--source", required=True, help="Exact native approval message link")
    approve.add_argument("--authority", choices=("human", "delegated-assistant"), default="human")
    approve.add_argument("--delegation", help="Scoped human delegation link, for delegated approval")
    dispatch = commands.add_parser("dispatch", help="Reserve before Lead creation; with --owner, bind and receipt")
    dispatch.add_argument("--assistant", help="Originating Assistant chat link (required for a new reservation)")
    dispatch_mode = dispatch.add_mutually_exclusive_group()
    dispatch_mode.add_argument("--owner", help="Exact native link of the created Lead chat")
    dispatch_mode.add_argument(
        "--refresh", action="store_true", help="Auditably refresh an unowned reservation before Lead creation"
    )
    amend = commands.add_parser("amend", help="Replace the body with an approved digest (Not ready, Needs input)")
    amend.add_argument("--body", type=Path, required=True)
    amend.add_argument("--contract", required=True, help="The current (old) revision")
    amend.add_argument("--approval", required=True, help="Exact native approval link of the new digest")
    shelve = commands.add_parser("shelve", help="Needs input to Not ready on a recorded human decision")
    shelve.add_argument("--source", required=True)
    withdraw = commands.add_parser("withdraw", help="Ready to Not ready before dispatch on a recorded human decision")
    withdraw.add_argument("--source", required=True)
    ack = commands.add_parser(
        "ack", help="Settle the oldest unreported completion, or pause of a Lead that no longer owns the issue"
    )
    ack.add_argument("--source", required=True, help="Recorded explanation, e.g. crashed or deleted Lead chat")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        ctx = lifecycle.cli_context(str(Path.cwd()), args.issue, "assistant")
    except (lifecycle.RefusalError, UnavailableError) as error:
        return lifecycle.emit(lifecycle.cli_failure(args.command, args.issue, error))

    def body(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise lifecycle.RefusalError("invalid-contract", f"{path} is unreadable: {error}") from error

    def run() -> dict[str, object]:
        if args.command == "status":
            return lifecycle.status(ctx)
        if args.command == "validate":
            return lifecycle.validate(ctx, body(args.body) if args.body else None)
        if args.command == "approve":
            return lifecycle.approve(ctx, args.contract, args.source, args.authority, args.delegation)
        if args.command == "dispatch":
            return lifecycle.dispatch(ctx, args.owner, args.refresh, args.assistant)
        if args.command == "amend":
            return lifecycle.amend(ctx, body(args.body), args.contract, args.approval)
        if args.command == "withdraw":
            return lifecycle.withdraw(ctx, args.source)
        if args.command == "ack":
            return lifecycle.ack(ctx, args.source)
        return lifecycle.shelve(ctx, args.source)

    return lifecycle.emit(queue_step.run_command(ctx, args.command, run))


if __name__ == "__main__":
    raise SystemExit(main())
