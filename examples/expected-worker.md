# Expected output — `sample-worker.log`

Run: `python -m bugtriage triage examples/sample-worker.log`

## Verdict

`DEGRADED` — no P1 signatures present. Worst severity is P2
(`http_5xx`, `dependency_failure`, `auth_failure`). Confidence 0.7.

## Expected findings (severity desc, then count desc)

| # | Category | Severity | Owner | Count |
|---|----------|----------|-------|-------|
| 1 | `http_5xx` | P2 | app-team | 2 |
| 2 | `dependency_failure` | P2 | app-team | 1 |
| 3 | `auth_failure` | P2 | security | 1 |

## Notes for reviewers

- `WARN ... consumer lag` lines do **not** count toward `error_count`;
  they surface in `warn_count` only (2 warnings here).
- The traceback lines attach to their parent ERROR entry, so the
  `ConnectionResetError` text participates in classification via the
  trace — not as separate entries.
- The `timeout=30` kwarg inside the stack frame must NOT classify the
  entry as `timeout` — the signature uses a negative lookahead
  `(?!\s*=)` to ignore assignment-style usage. Regression test:
  `test_timeout_kwarg_not_a_timeout`.
- `token expired` classifies as `auth_failure` — no timeout token is
  present in that line.
