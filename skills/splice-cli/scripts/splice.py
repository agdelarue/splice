#!/usr/bin/env python3
"""SPLICE: the one command line behind the SPLICE skills, workflows and hooks.

Usage: splice.py <command> [arguments]   (splice.py <command> --help for each)

  lead          Delivery Lead lifecycle, in the Lead's own worktree: status, start, proof, queue, pause, report,
                resume, complete, watch, close
  assistant     Factory Assistant lifecycle, in the primary checkout: status, validate, approve, dispatch, amend,
                shelve, ack
  status        Read-only lifecycle state and the commands a role may run now
  ci            Used by SPLICE's reusable workflows: PR scope and gate, full-run selection, preview tags, bless and
                failure reports
  clean         Preview (default) or remove done deliveries' worktrees and branches
  learnings     Aggregate closure learnings into the learnings digest issue
  specs         The spec check: schema, requirements and scenarios, links, index coverage and conformance
  doctor        Readiness checks for this repository and clone; keeps this clone's post-checkout hook current
  install       Set SPLICE up in a repository, or upgrade it to this plugin's version (previews unless --apply)
  github-setup  Labels, the delivery Project, the default-branch ruleset and Dependabot alerts

Every command working on a SPLICE repository refuses when this plugin's version differs from the version the
repository pins (spliceVersion in .github/splice/config.json), naming who must update. Python 3.11+, git and an
authenticated gh.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

COMMANDS = {
    "lead": ("delivery.lead_cli", "main"),
    "assistant": ("delivery.assistant_cli", "main"),
    "status": ("delivery.status_cli", "main"),
    "ci": ("delivery.ci", "main"),
    "clean": ("delivery.clean", "main"),
    "learnings": ("delivery.digest", "main"),
    "specs": ("delivery.specs", "main"),
    "doctor": ("delivery.install", "doctor_main"),
    "install": ("delivery.install", "install_main"),
    "github-setup": ("delivery.github_setup", "main"),
}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    if args[0] not in COMMANDS:
        print(f"splice.py: unknown command {args[0]!r}\n{__doc__}", file=sys.stderr)
        return 2
    module, function = COMMANDS[args[0]]
    return int(getattr(importlib.import_module(module), function)(args[1:]))


if __name__ == "__main__":
    sys.exit(main())
