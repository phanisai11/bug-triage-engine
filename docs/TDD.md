# TDD — Bug Triage Engine

## 1. Test Strategy

- **Unit tests** (`tests/test_triage.py`): parser correctness, classification rules, verdict logic, end-to-end sample.
- **Fixture test**: `examples/sample-app.log` → documented CRITICAL verdict.
- **No mocks needed** — the system is deterministic and stdlib-only; tests exercise real code paths.

## 2. Test Cases

### Parser

| ID | Input | Expected |
|---|---|---|
| TC-P1 | `2026-11-29 10:00:00,000 ERROR [t1] com.app.Svc - something broke` | 1 entry, level=ERROR, component=com.app.Svc, message contains "something broke" |
| TC-P2 | error line + 2 stack lines (`\tat ...`, `Caused by: ...`) | 1 entry, `trace` has 2 frames |
| TC-P3 | empty/whitespace lines | skipped, no entries |
| TC-P4 | line without timestamp/level | treated as continuation of previous entry |

### Classifier

| ID | Input message | Expected category | Severity |
|---|---|---|---|
| TC-C1 | `Connection refused: jdbc:postgresql://...` | database_connectivity | P1 |
| TC-C2 | `pool exhausted: HikariPool` | database_connectivity | P1 |
| TC-C3 | `Java heap space OutOfMemoryError` | oom_memory | P1 |
| TC-C4 | `no space left on device` | disk_full | P1 |
| TC-C5 | `authentication failed ... token expired` | auth_failure | P2 |
| TC-C6 | `read timed out after 3000ms` | timeout | P2 |
| TC-C7 | `NullPointerException` | null_pointer | P2 |
| TC-C8 | `429 too many requests` | rate_limit | P3 |
| TC-C9 | `weird custom failure xyz` | None (→ unclassified_error) | — |
| TC-C10 | trace contains `deadlock` | database_deadlock | P2 |
| TC-C11 | `panic: runtime error` / `segfault` / `fatal error:` | panic_crash | P1 |
| TC-C12 | `readiness probe failed: handler returned unhealthy` | liveness_probe | P2 |
| TC-C13 | `503 Service Unavailable` / `502 Bad Gateway` | http_5xx | P2 |
| TC-C14 | `too many open files` / `cannot fork` | resource_exhaustion | P2 |
| TC-C15 | `json decode error: unexpected token` | serialization_error | P3 |
| TC-C16 | `optimistic lock version conflict` | concurrent_modification | P3 |
| TC-C17 | `kafka consumer error: offset out of range` | messaging_error | P3 |
| TC-C18 | `invalid utf-8 byte sequence` | encoding_error | P3 |
| TC-C19 | `AssertionError: precondition violated` | assertion_failed | P3 |
| TC-C20 | `504 Gateway Timeout` | http_5xx (not timeout — ordering) | P2 |
| TC-C21 | `resp = post(url, timeout=30)` inside a trace | NOT timeout (kwarg lookahead) | — |

### Triage / Verdict

| ID | Scenario | Expected |
|---|---|---|
| TC-T1 | Only INFO lines | verdict=HEALTHY, error_count=0 |
| TC-T2 | 5× `Connection refused` errors | verdict=CRITICAL, top finding database_connectivity count=5 |
| TC-T3 | 1× DB error + 1× auth error + 2× DB errors | findings include both categories; db ranked first (P1) |
| TC-T4 | Only unclassifiable errors | verdict=DEGRADED or UNKNOWN, unclassified_error finding present |
| TC-T5 | sample-app.log fixture | verdict=CRITICAL; findings ⊇ {database_connectivity, oom_memory, disk_full} |
| TC-T6 | sample-worker.log fixture | verdict=DEGRADED; 4 errors / 2 warnings; findings ⊇ {http_5xx, dependency_failure, auth_failure} |
| TC-T7 | finding carries `evidence` excerpt around the regex match | evidence non-empty, contains matched text |
| TC-T8 | `--fail-on P2` on P1 log → exit 2; on clean log → exit 0 | exit codes 2 / 0 |

### Report

| ID | Check |
|---|---|
| TC-R1 | `to_json` output parses as JSON, has verdict/findings keys |
| TC-R2 | `to_markdown` contains verdict, findings table, remediation text |
| TC-R3 | sample_message truncated at 200 chars |

## 3. Input → Output Examples

### Example 1 — healthy service

**Input** (`examples/healthy.log`):
```
2026-11-29 08:00:01 INFO [main] com.app.Boot - Service started
2026-11-29 08:00:02 INFO [http-1] com.app.Health - Health check ok
```

**Output:**
```json
{"verdict": "HEALTHY", "error_count": 0, "findings": [],
 "recommended_action": "No action needed."}
```

### Example 2 — DB outage (from sample-app.log)

**Input:** 14-line mixed log with 4 DB connection errors, 1 OOM, 1 disk-full, 1 auth failure.

**Output:**
```
Verdict: CRITICAL (confidence 0.95)
Recommended: Page platform-db: database_connectivity (4 occurrences).
Findings ranked: database_connectivity(P1,4) > oom_memory(P1,1) = disk_full(P1,1) > auth_failure(P2,1)
```

See `examples/expected-output.md` for the full rendered report.

### Example 3 — degraded worker (from sample-worker.log)

**Input:** 13-line Python-worker log — upstream `ECONNRESET`, 503/502 gateway errors, consumer lag warning, expired service-account token.

**Output:**
```
Verdict: DEGRADED (confidence 0.7)
Volume: 4 errors, 2 warnings
Findings ranked: http_5xx(P2,2) > dependency_failure(P2,1) = auth_failure(P2,1)
Recommended: Assign app-team to investigate http_5xx.
```

See `examples/expected-worker.md` for notes on trace-attach and the `timeout=` false-positive guard.

## 4. Coverage Targets

| Area | Target |
|---|---|
| parser.py | ≥90% — all line shapes, stack attach, continuations |
| patterns.py | 100% of SIGNATURES triggered by ≥1 test |
| triage.py | verdict branches: HEALTHY/CRITICAL/DEGRADED/UNKNOWN |
| report.py | smoke via fixture test |

## 5. Test Execution

```bash
pip install pytest          # only test dependency
PYTHONPATH=src pytest tests/ -v
python -m bugtriage triage examples/sample-app.log   # manual E2E
```
