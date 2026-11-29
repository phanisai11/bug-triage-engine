# PRD — Bug Triage Engine

## 1. Overview

A deterministic log-triage CLI: parse → classify → score → report. No ML, no external services — rules are explicit, testable, and auditable (a requirement for incident tooling where a wrong answer costs trust).

## 2. Architecture

```
log file ──► parser ──► entries[] ──► classifier ──► findings[] ──► report
              │                          │
              └─ stack-trace attach      └─ Signature rules (10 categories)
```

### Components

| Module | Responsibility |
|---|---|
| `parser.py` | Line regex → `LogEntry`; attaches stack frames to preceding error; merges continuation lines |
| `patterns.py` | `Signature` rules (category, severity, owner, remediation); `classify_entry()` first-match; `top_frame()` extracts app frame skipping library frames |
| `triage.py` | Groups errors by category, counts, ranks findings (severity desc, count desc), computes verdict + confidence + recommended action |
| `report.py` | `to_json()` / `to_markdown()` renderers |
| `cli.py` | `python -m bugtriage triage <file> [--format json|md] [--output path]` |

## 3. Functional Requirements

| ID | Requirement |
|---|---|
| FR-1 | Parse lines matching `<ts> <LEVEL> [thread] [component] - message`; tolerate missing optional fields |
| FR-2 | Attach stack-trace lines (`at`, `Caused by:`, `Traceback`, `File "`, `...`) to the preceding error entry |
| FR-3 | Classify each error entry against signature rules; first match wins |
| FR-4 | Produce findings with: category, severity, owner, count, sample message (≤200 chars), top application frame, remediation |
| FR-5 | Verdict logic: no errors → HEALTHY; top finding P1 → CRITICAL; else DEGRADED; unclassifiable-only → UNKNOWN |
| FR-6 | Unmatched errors → `unclassified_error` finding (P3, app-team) — never dropped |
| FR-7 | Output JSON and Markdown; `--output` writes to file |
| FR-8 | Exit code 0 on success regardless of verdict (verdict is data, not process status) |

## 4. Error Signature Catalog

| Category | Severity | Owner | Triggers on |
|---|---|---|---|
| database_connectivity | P1 | platform-db | connection refused/timeout, pool exhausted |
| database_deadlock | P2 | platform-db | deadlock, lock wait, serialization failure |
| oom_memory | P1 | platform-sre | OutOfMemoryError, heap space, cannot allocate |
| disk_full | P1 | platform-sre | no space left on device |
| timeout | P2 | app-team | timed out, deadline exceeded |
| auth_failure | P2 | security | auth failed, token expired, unauthorized |
| rate_limit | P3 | app-team | 429, throttled, rate limit |
| null_pointer | P2 | app-team | NullPointerException, attributeError |
| config_error | P2 | platform-sre | failed to load config, missing required env |
| tls_ssl | P2 | platform-sre | ssl/tls/certificate/handshake |
| dns_failure | P2 | platform-sre | unknown host, name or service not known |
| queue_backlog | P3 | platform-sre | queue backlog/consumer lag/dlq |

## 5. Non-Functional Requirements

- **NFR-1**: Stdlib only — `python -m bugtriage` works with zero `pip install`.
- **NFR-2**: 10k-line log parses in <2s on commodity hardware.
- **NFR-3**: Deterministic — same input, same output (no randomness, no time-dependence).
- **NFR-4**: Graceful on malformed lines — never crashes on garbage input.

## 6. API / CLI

```
python -m bugtriage triage <logfile> [--format json|md] [--output <path>]
```

Programmatic:
```python
from bugtriage.parser import parse_log
from bugtriage.triage import triage
report = triage(parse_log(open("app.log").read()))
report.to_dict()   # structured
```

## 7. Dependencies

None (Python 3.9+ stdlib). Optional: `pytest` for tests.
