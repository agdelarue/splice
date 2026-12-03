#!/usr/bin/env python3
"""Read-only lifecycle state: `status.py --issue N --role lead|assistant` prints state, phase, consistency,
discrepancies and that role's allowed commands. It never writes."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import splice_common  # noqa: E402,F401  (the kit's shared helpers, importable by the engine)
from delivery import lifecycle  # noqa: E402
from delivery.github import UnavailableError  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--issue", type=int, required=True)
    root.add_argument("--role", choices=("lead", "assistant"), required=True)
    args = root.parse_args(argv)
    try:
        ctx = lifecycle.cli_context(str(Path.cwd()), args.issue, args.role)
    except (lifecycle.RefusalError, UnavailableError) as error:
        return lifecycle.emit(lifecycle.cli_failure("status", args.issue, error))
    return lifecycle.emit(lifecycle.execute(ctx, "status", lambda: lifecycle.status(ctx)))


if __name__ == "__main__":
    raise SystemExit(main())
