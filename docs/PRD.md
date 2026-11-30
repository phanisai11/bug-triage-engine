# PRD — Bug Triage Engine

## 1. Overview

A deterministic log-triage CLI: parse → classify → score → report. No ML, no external services — rules are explicit, testable, and auditable (a requirement for incident tooling where a wrong answer costs trust).

## 2. Architecture

```
log file ──► parser ──► entries[] ──► classifier ──► findings[] ──► report
              │                          │
              └─ stack-trace attach      └─ Signature rules (23 categories)
```

### Components

| Module | Responsibility |
|---|---|
| `parser.py` | Line regex → `LogEntry`; attaches stack frames to preceding error; merges continuation lines |
| `patterns.py` | `Signature` rules (category, severity, owner, remediation); `classify_entry()` first-match; `match_excerpt()` returns evidence snippet around the match; `top_frame()` extracts app frame skipping library frames |
| `triage.py` | Groups errors by category, counts, ranks findings (severity desc, count desc), computes verdict + confidence + recommended action |
| `report.py` | `to_json()` / `to_markdown()` renderers |
| `cli.py` | `python -m bugtriage triage <file> [--format json|md] [--output path]` |

## 3. Functional Requirements

| ID | Requirement |
|---|---|
| FR-1 | Parse lines matching `<ts> <LEVEL> [thread] [component] - message`; tolerate missing optional fields |
| FR-2 | Attach stack-trace lines (`at`, `Caused by:`, `Traceback`, `File "`, `...`) to the preceding error entry |
| FR-3 | Classify each error entry against signature rules; first match wins |
| FR-4 | Produce findings with: category, severity, owner, count, sample message (≤200 chars), top application frame, evidence excerpt, remediation |
| FR-5 | Verdict logic: no errors → HEALTHY; top finding P1 → CRITICAL; else DEGRADED; unclassifiable-only → UNKNOWN |
| FR-6 | Unmatched errors → `unclassified_error` finding (P3, app-team) — never dropped |
| FR-7 | Output JSON and Markdown; `--output` writes to file |
| FR-8 | Exit 0 normally; `--fail-on <P1..P4>` exits 2 when any finding meets/exceeds that severity (CI gate) |

## 4. Error Signature Catalog

Ordered most-severe/most-specific first — first regex match wins, so ordering is part of the spec.

| Category | Severity | Owner | Triggers on |
|---|---|---|---|
| database_connectivity | P1 | platform-db | connection refused/timeout, pool exhausted, server closed connection |
| oom_memory | P1 | platform-sre | OutOfMemoryError, heap space, cannot allocate, killed process |
| disk_full | P1 | platform-sre | no space left on device, disk quota exceeded |
| panic_crash | P1 | platform-sre | panic:, fatal error:, segfault, core dumped |
| database_deadlock | P2 | platform-db | deadlock, lock wait, serialization failure |
| http_5xx | P2 | app-team | 5xx + internal server error/bad gateway/unavailable/gateway timeout |
| timeout | P2 | app-team | timed out, deadline exceeded — but NOT `timeout=` kwargs (lookahead) |
| auth_failure | P2 | security | auth failed, token expired, unauthorized, jwt expired |
| resource_exhaustion | P2 | platform-sre | too many open files, cannot fork, EMFILE |
| liveness_probe | P2 | platform-sre | liveness/readiness probe failed |
| dependency_failure | P2 | app-team | connection reset, broken pipe, circuit breaker, ECONNREFUSED |
| null_pointer | P2 | app-team | NullPointerException, attributeError, NoneType |
| config_error | P2 | platform-sre | failed to load config, missing required env |
| tls_ssl | P2 | platform-sre | ssl/tls/certificate/handshake/x509 |
| dns_failure | P2 | platform-sre | unknown host, getaddrinfo, name or service not known |
| rate_limit | P3 | app-team | 429, throttled, rate limit |
| serialization_error | P3 | app-team | json decode/unmarshal, malformed payload |
| messaging_error | P3 | platform-sre | kafka/rabbitmq/amqp consumer errors, poison message |
| encoding_error | P3 | app-team | unicode/codec/invalid utf-8 |
| concurrent_modification | P3 | app-team | optimistic lock, version conflict, 409 |
| assertion_failed | P3 | app-team | assertion failed, precondition violated |
| queue_backlog | P3 | platform-sre | queue backlog, consumer lag, DLQ |
| scheduled_job | P4 | app-team | cron/scheduled job failures |
| unclassified_error | P3 | app-team | fallback — any ERROR that matches nothing |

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
