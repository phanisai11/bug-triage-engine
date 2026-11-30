"""Report rendering: JSON + Markdown."""
from __future__ import annotations

import json

from .triage import TriageReport


def to_json(report: TriageReport) -> str:
    return json.dumps(report.to_dict(), indent=2)


def to_markdown(report: TriageReport) -> str:
    r = report.to_dict()
    lines = [
        "# Bug Triage Report",
        "",
        f"**Verdict:** `{r['verdict']}`  |  **Confidence:** {r['confidence']}",
        f"**Window:** {r['window']['start'] or 'n/a'} → {r['window']['end'] or 'n/a'}",
        f"**Volume:** {r['error_count']} errors, {r['warn_count']} warnings "
        f"across {r['total_lines']} lines",
        "",
        f"> **Recommended action:** {r['recommended_action']}",
        "",
        "## Findings",
        "",
        "| # | Severity | Category | Count | Owner | Top frame |",
        "|---|----------|----------|-------|-------|-----------|",
    ]
    for i, f in enumerate(r["findings"], 1):
        frame = (f["top_frame"] or "—")[:60]
        lines.append(f"| {i} | {f['severity']} | `{f['category']}` | "
                     f"{f['count']} | {f['owner']} | `{frame}` |")
    lines += ["", "## Details", ""]
    for f in r["findings"]:
        lines += [
            f"### {f['category']} — {f['severity']} ({f['count']}×)",
            f"- **Owner:** {f['owner']}",
            f"- **Sample:** `{f['sample'][:120]}`",
            f"- **Evidence:** `{f['evidence']}`" if f.get("evidence") else None,
            f"- **Remediation:** {f['remediation']}",
            ""]
    lines = [l for l in lines if l is not None]
    return "\n".join(lines)
