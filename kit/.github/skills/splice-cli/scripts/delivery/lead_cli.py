"""Delivery Lead CLI: `splice.py lead --issue N <command>`; prints one JSON result (exit 0 success, 2 refusal,
3 partial).

Every mutating command first runs one local queue step with your `gh`; `watch` runs steps until the PR merges or is
released; `status` is read-only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from delivery import lifecycle, queue_step
from delivery import usage as session_usage
from delivery.github import UnavailableError

REVISION_HELP = "Exact revision identifier sha256:<digest>, not a file path"


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="splice.py lead", description=__doc__)
    root.add_argument("--issue", type=int, required=True, help="Literal positive assigned issue number")
    root.add_argument(
        "--session-log",
        type=Path,
        help="File path to this Lead's native events.jsonl; defaults to the running session's log",
    )
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "status", help="Read-only state, local-proof commands, results template, budget and PR head branch"
    )
    start = commands.add_parser(
        "start",
        help="Approved to Working: bind this fresh worktree, check the model and acknowledge the revision",
        description="Start requires HEAD at the current remote default-branch commit.",
    )
    start.add_argument(
        "--token", required=True, help="Literal dispatch token from your prompt, attached as --token=TOKEN"
    )
    proof = commands.add_parser("proof", help="Record the criterion and local-proof command results for the own diff")
    proof.add_argument(
        "--results",
        type=Path,
        required=True,
        help=(
            "File path to JSON results; copy status's proof_template. Each subject must equal the Gates "
            "Subject/inputs text verbatim; evidence is a list of readable strings. "
            "Record each local-proof command you ran with passed, failed and duration_seconds."
        ),
    )
    queue = commands.add_parser("queue", help="Working to Merging: submit the proven, pushed head")
    queue.add_argument(
        "--body-file",
        type=Path,
        help="File path to the UTF-8 Lead-authored PR body, following the repository template; "
        "required when creating a PR with a template. Include Closes #N as the sole closing reference.",
    )
    pause = commands.add_parser(
        "pause", help="Record a delivery hold or direct-human wait, requesting release in Merging"
    )
    pause.add_argument("--hold", action="store_true", help="Stop delivery without a human intervention")
    pause.add_argument(
        "--resume-by",
        action="append",
        choices=lifecycle.RESUME_BY,
        help="Repeat for each permitted hold authority, including human",
    )
    pause.add_argument(
        "--reason",
        required=True,
        help="Literal short public reason stating the decision needed; it must pass the publication check (no paths or "
        "chat links). The question and its options stay only in your own chat",
    )
    pause.add_argument(
        "--next-actor",
        help="Optional literal originating Assistant link or its private reference, notified before the native form; "
        "the record names the Assistant's private reference",
    )
    pause.add_argument(
        "--case",
        help=f"Literal direct-human case, one of {', '.join(lifecycle.INTERVENTION_CASES)}; a question another agent "
        "can answer is a clarification while Working, not a pause",
    )
    pause.add_argument("--budget", action="store_true", help="Flag, no value: spend reached the contract Budget")
    pause.add_argument(
        "--review", help="Literal criterion id of the human: @login criterion this pause waits for, e.g. AC-3"
    )
    pause.add_argument("--completion", type=float, help="Literal estimated percent complete, with --budget")
    pause.add_argument(
        "--remaining-credits", type=float, help="Literal estimated AI credits still needed, with --budget"
    )
    answer = commands.add_parser(
        "answer", help="Record the human's answer in Input needed, or a delegated Budget extension in Working"
    )
    answer.add_argument(
        "--answer",
        type=Path,
        required=True,
        help='File path to JSON: {"summary": "<decision summary of the human answer, in your words>", "amendment": '
        '"required" | "none"}; in Working {"summary", "event": "<the Budget request>", '
        '"budget": {"limit", "authority", "delegation": "<the delegation\'s scope>"}}. '
        "No copy of the human's words is kept",
    )
    resume = commands.add_parser("resume", help="Input needed to Working on the recorded answer and exact revision")
    resume.add_argument("--contract", required=True, help=REVISION_HELP)
    resume.add_argument("--hold", help="Outstanding hold checkpoint URL")
    resume.add_argument("--source", help="Trusted issue decision authorizing release of this hold")
    resume.add_argument("--summary", help="Public decision summary for hold release")
    resume.add_argument(
        "--answer", type=Path, help="File path to JSON: the recorded answer {summary, amendment}, to confirm it"
    )
    report = commands.add_parser("report", help="Record the pause report sent to the dispatch Assistant")
    report.add_argument("--body", type=Path, required=True, help="File path to UTF-8 text with the report content")
    report.add_argument(
        "--notification",
        help="Literal host reference of the notification already sent to the originating Assistant; it attests the "
        "send and nothing of it is stored",
    )
    close = commands.add_parser("close", help="Done: record learnings, usage and the completion report")
    close.add_argument(
        "--confirm",
        help="Exact shared lane-migration preview digest, only after the human's go; "
        "without it an upgrade close previews before validation",
    )
    close.add_argument(
        "--learnings",
        type=Path,
        required=True,
        help='File path to JSON: {"entries":[{category,what,evidence,cost,fix,fix_owner}]}; empty means no learnings',
    )
    close.add_argument(
        "--report", type=Path, required=True, help='File path to JSON: {"summary": "<completion report>"}'
    )
    complete = commands.add_parser("complete", help="Confirmed keep-nothing exploration (no PR): Working to Done")
    complete.add_argument("--contract", required=True, help=REVISION_HELP)
    commands.add_parser("watch", help="In Merging: run queue steps until the PR is merged or released")
    return root


def read_json(path: Path, code: str) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise lifecycle.RefusalError(
            code, f"{path.name} is not readable JSON: {lifecycle.error_text(error)}"
        ) from error


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        ctx = lifecycle.cli_context(str(Path.cwd()), args.issue, "lead")
    except (lifecycle.RefusalError, UnavailableError) as error:
        return lifecycle.emit(lifecycle.cli_failure(args.command, args.issue, error))
    except (KeyError, TypeError, ValueError) as error:
        return lifecycle.emit(
            lifecycle.cli_failure(
                args.command, args.issue, UnavailableError(f"lane migration state unreadable: {error}")
            )
        )
    if args.session_log is not None:
        log = args.session_log
        ctx.usage = lambda: session_usage.read_session(log)

    def run() -> dict[str, object]:
        if args.command == "status":
            return lifecycle.status(ctx)
        if args.command == "start":
            return lifecycle.start(ctx, args.token)
        if args.command == "proof":
            return lifecycle.proof(ctx, read_json(args.results, "invalid-plan"))
        if args.command == "queue":
            body = None
            if args.body_file is not None:
                try:
                    body = args.body_file.read_text(encoding="utf-8")
                except (OSError, UnicodeError) as error:
                    raise lifecycle.RefusalError(
                        "invalid-pr", f"{args.body_file.name} is unreadable: {lifecycle.error_text(error)}"
                    ) from error
            return lifecycle.queue(ctx, body)
        if args.command == "pause":
            estimate = {"completion_pct": args.completion, "remaining_credits": args.remaining_credits}
            if args.hold and any(value is not None for value in estimate.values()):
                raise lifecycle.RefusalError("reason-missing", "Hold mode cannot include Budget estimates")
            return lifecycle.pause(
                ctx,
                args.reason,
                args.next_actor,
                estimate if args.budget else None,
                args.review,
                args.case,
                hold=args.hold,
                resume_by=args.resume_by,
            )
        if args.command == "answer":
            return lifecycle.answer(ctx, lifecycle.answer_body(read_json(args.answer, "answer-missing")))
        if args.command == "resume":
            answer = None
            if args.answer is not None:
                answer = lifecycle.answer_body(read_json(args.answer, "answer-missing"))
            return lifecycle.resume(
                ctx, args.contract, answer, hold=args.hold, source=args.source, summary=args.summary
            )
        if args.command == "report":
            try:
                text = args.body.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as error:
                raise lifecycle.RefusalError(
                    "invalid-report", f"{args.body.name} is unreadable: {lifecycle.error_text(error)}"
                ) from error
            return lifecycle.report(ctx, text, args.notification)
        if args.command == "close":
            return lifecycle.close(
                ctx, read_json(args.learnings, "invalid-learnings"), read_json(args.report, "invalid-report")
            )
        if args.command == "watch":
            return queue_step.watch(ctx)
        return lifecycle.complete(ctx, args.contract)

    if args.command == "close":
        from delivery import github_setup, lane_migration

        try:
            lifecycle.role_context(ctx, args.command)
            preview = lane_migration.close_upgrade(ctx, args.confirm)
            if preview is not None:
                return lifecycle.emit(preview)
        except github_setup.SetupError as error:
            code = "upgrade-not-idle" if str(error).startswith("upgrade-not-idle:") else "state-unavailable"
            return lifecycle.emit(
                lifecycle.cli_failure(args.command, args.issue, lifecycle.RefusalError(code, str(error)))
            )
        except (lifecycle.RefusalError, UnavailableError) as error:
            return lifecycle.emit(lifecycle.cli_failure(args.command, args.issue, error))
    holding = args.command == "pause" and (args.hold or args.resume_by is not None)
    return lifecycle.emit(queue_step.run_command(ctx, args.command, run, holding=holding))
