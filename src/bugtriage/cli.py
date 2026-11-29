"""CLI: python -m bugtriage triage <logfile> [--format json|md]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .parser import parse_log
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
    args = p.parse_args(argv)

    text = args.logfile.read_text(errors="replace")
    report = triage(parse_log(text))
    out = to_json(report) if args.format == "json" else to_markdown(report)
    if args.output:
        args.output.write_text(out)
        print(f"wrote {args.output}")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
