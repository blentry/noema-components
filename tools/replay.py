#!/usr/bin/python3
"""Replay the declared cases in a current library using explicitly configured runtimes."""

import argparse
from pathlib import Path

from qualify_library import qualify, runtime_argument
from verify_publication import verify

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("--runtime-root", type=Path)
    parser.add_argument("--runtime", type=runtime_argument, action="append", default=[])
    parser.add_argument("--report", type=Path)
    parser.add_argument("--component", action="append", default=[])
    args = parser.parse_args()
    verify(args.library)
    result = qualify(
        args.project,
        args.library,
        selected=args.component,
        runtime_root=args.runtime_root,
        runtimes=dict(args.runtime),
        report=args.report,
    )
    raise SystemExit(0 if result["passed"] else 1)
