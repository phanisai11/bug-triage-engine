"""Aggregate classified errors into a triage verdict."""
from __future__ import annotations

from dataclasses import dataclass, field

from .parser import LogEntry
from .patterns import (SEVERITY_RANK, Signature, classify_entry,
                       match_excerpt, top_frame)


@dataclass
class Finding:
    category: str
    severity: str
    owner: str
    count: int
    sample_message: str
    top_frame: str | None
    remediation: str
    evidence: str | None = None
    signature: Signature | None = field(default=None, repr=False)


@dataclass
class TriageReport:
    total_lines: int
    error_count: int
    warn_count: int
    window_start: str | None
    window_end: str | None
    findings: list[Finding]
    verdict: str
    confidence: float
    recommended_action: str

    def to_dict(self) -> dict:
        return {
            "total_lines": self.total_lines,
            "error_count": self.error_count,
            "warn_count": self.warn_count,
            "window": {"start": self.window_start, "end": self.window_end},
            "verdict": self.verdict,
            "confidence": round(self.confidence, 2),
            "recommended_action": self.recommended_action,
            "findings": [
                {"category": f.category, "severity": f.severity,
                 "owner": f.owner, "count": f.count,
                 "sample": f.sample_message[:200],
                 "top_frame": f.top_frame,
                 "evidence": f.evidence,
                 "remediation": f.remediation}
                for f in self.findings],
        }


def triage(entries: list[LogEntry]) -> TriageReport:
    errors = [e for e in entries if e.is_error]
    warns = [e for e in entries if e.level == "WARN"]

    # classify each error entry
    groups: dict[str, list[tuple[LogEntry, Signature]]] = {}
    unmatched: list[LogEntry] = []
    for e in errors:
        sig = classify_entry(e)
        if sig:
            groups.setdefault(sig.category, []).append((e, sig))
        else:
            unmatched.append(e)

    findings: list[Finding] = []
    for cat, items in groups.items():
        first_e, sig = items[0]
        findings.append(Finding(
            category=cat, severity=sig.severity, owner=sig.owner,
            count=len(items),
            sample_message=first_e.message,
            top_frame=top_frame(first_e),
            remediation=sig.remediation,
            evidence=match_excerpt(first_e, sig), signature=sig))

    if unmatched:
        findings.append(Finding(
            category="unclassified_error", severity="P3",
            owner="app-team", count=len(unmatched),
            sample_message=unmatched[0].message,
            top_frame=top_frame(unmatched[0]),
            remediation="No signature matched — inspect the sample and add a rule."))

    findings.sort(key=lambda f: (-SEVERITY_RANK.get(f.severity, 0), -f.count))

    # verdict
    if not errors:
        verdict, action, conf = "HEALTHY", "No action needed.", 0.95
    elif findings and findings[0].severity == "P1":
        verdict = "CRITICAL"
        action = (f"Page {findings[0].owner}: {findings[0].category} "
                  f"({findings[0].count} occurrences). {findings[0].remediation}")
        conf = min(0.95, 0.6 + 0.1 * findings[0].count)
    elif findings:
        verdict = "DEGRADED"
        action = (f"Assign {findings[0].owner} to investigate "
                  f"{findings[0].category}. Monitor for escalation.")
        conf = 0.7
    else:
        verdict, action, conf = "UNKNOWN", "Manual review required.", 0.4

    ts = [e.timestamp for e in entries if e.timestamp]
    return TriageReport(
        total_lines=len(entries), error_count=len(errors),
        warn_count=len(warns),
        window_start=min(ts) if ts else None,
        window_end=max(ts) if ts else None,
        findings=findings, verdict=verdict,
        confidence=conf, recommended_action=action)
