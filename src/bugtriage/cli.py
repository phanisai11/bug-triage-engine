"""CLI: python -m bugtriage triage <logfile> [--format json|md]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .parser import parse_log
from .patterns import SEVERITY_RANK
from .report import to_json, to_markdown
from .triage import triage


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="bugtriage",
                                description="Log triage: classify errors, "
                                            "severity, owner, remediation.")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("triage", help="triage a log file")
    t.add_argument("logfile", type=Path)
    t.add_argument("--format", choices=["json", "md"], default="md")
    t.add_argument("--output", type=Path, default=None)
    t.add_argument("--fail-on", choices=["P1", "P2", "P3", "P4"],
                   default=None,
                   help="exit code 2 if any finding is at or above this "
                        "severity (for CI gates)")
    args = p.parse_args(argv)

    text = args.logfile.read_text(errors="replace")
    report = triage(parse_log(text))
    out = to_json(report) if args.format == "json" else to_markdown(report)
    if args.output:
        args.output.write_text(out)
        print(f"wrote {args.output}")
    else:
        print(out)

    if args.fail_on:
        threshold = SEVERITY_RANK[args.fail_on]
        worst = max((SEVERITY_RANK.get(f.severity, 0) for f in report.findings),
                    default=0)
        if worst >= threshold:
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
