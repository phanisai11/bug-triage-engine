# BRD — Bug Triage Engine

## 1. Business Problem

Production incidents start as raw log files. On-call engineers spend the first 15–45 minutes of every incident manually scanning thousands of log lines to answer three questions: **what broke, how bad is it, and who owns it?** During a P1 outage this delay directly extends customer impact and burns engineer hours on toil.

Alerting tools tell you *that* something failed; they don't tell you *what kind* of failure, *where* it concentrates, or *who* should look first.

## 2. Business Objectives

| ID | Objective | Measure |
|---|---|---|
| BO-1 | Cut time-to-triage from ~30 min to <2 min | Median triage report generation time on a 10k-line log |
| BO-2 | Correctly categorize ≥90% of errors in known signatures | Precision/recall on labeled log corpus |
| BO-3 | Route every finding to an owning team | 100% of findings have owner + remediation |
| BO-4 | Zero-cost operation for demo/dev scale | Runs on a laptop, stdlib only, no external services |

## 3. Stakeholders

| Stakeholder | Interest |
|---|---|
| On-call SRE | Faster incident start; clear severity + owner |
| Engineering managers | Ownership routing; toil reduction metrics |
| Security team | Auth/TLS/config anomaly visibility |
| Platform/DB teams | Early signal on infra-level failures (P1 categories) |

## 4. Scope

**In scope:**
- Parsing common log formats (timestamped, leveled, component-tagged)
- Stack-trace capture (Java `.java:`, Python `Traceback`, generic `at`/`Caused by`)
- Rule-based error classification into ~10 production categories
- Severity scoring (P1–P4), owner routing, remediation hints
- JSON + Markdown report output

**Out of scope (v1):**
- Real-time streaming tail (batch file input only)
- ML-based classification (rules are deterministic and auditable)
- Log shipping integrations (Splunk/Datadog agents)
- Auto-remediation

## 5. Success Criteria

1. `python -m bugtriage triage app.log` produces a verdict (HEALTHY/DEGRADED/CRITICAL) + ranked findings in one command.
2. A log dominated by DB connection failures yields verdict CRITICAL, category `database_connectivity`, owner `platform-db`.
3. Unmatched errors are reported as `unclassified_error` — never silently dropped.
4. All 9 unit tests pass; sample input produces documented output.

## 6. Risks

| Risk | Mitigation |
|---|---|
| Rule coverage gaps → many `unclassified_error` | Report honestly; signature list is data-driven and extensible |
| Vendor-specific log formats | Parser is regex-based and tolerant; new formats = new regex, not rewrites |
| False-positive severity | Confidence score reported; P1 requires count threshold implicitly via ranking |
