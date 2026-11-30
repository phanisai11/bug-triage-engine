# bug-triage-engine

Deterministic log-triage engine: parse application logs → classify errors → score severity → route to owner teams → emit a triage report. Stdlib-only Python, no external services.

Built as an FDE portfolio project — real incident-triage workflow, production-shaped rules, tested end-to-end.

## Quickstart

```bash
# no install needed — stdlib only
PYTHONPATH=src python3 -m bugtriage triage examples/sample-app.log
PYTHONPATH=src python3 -m bugtriage triage app.log --format json --output report.json
python -m bugtriage triage app.log --fail-on P2   # CI gate: exit 2 on P2+
```

## Example output

```
# Bug Triage Report
**Verdict:** CRITICAL | Confidence: 0.95
**Recommended action:** Page platform-db: database_connectivity (4 occurrences).

| # | Severity | Category           | Count | Owner       |
|---|----------|--------------------|-------|-------------|
| 1 | P1       | database_connectivity | 4   | platform-db |
| 2 | P1       | oom_memory          | 1     | platform-sre |
```

## Repo layout

```
├── docs/
│   ├── BRD.md          # business requirements
│   ├── PRD.md          # product requirements + architecture
│   └── TDD.md          # test design + input→output examples
├── src/bugtriage/
│   ├── parser.py       # log parsing + stack-trace capture
│   ├── patterns.py     # error signature rules → category/severity/owner
│   ├── triage.py       # aggregation, verdict, confidence
│   ├── report.py       # JSON + Markdown renderers
│   └── cli.py          # CLI entrypoint
├── tests/test_triage.py
└── examples/
    ├── sample-app.log        # JVM service: DB outage + OOM + disk full
    ├── sample-worker.log     # Python worker: upstream resets + 5xx + auth
    ├── expected-output.md
    └── expected-worker.md
```

## Tests

```bash
pip install pytest
PYTHONPATH=src pytest tests/ -v    # 15 tests
```

## Design decisions

- **Rules over ML**: incident tooling must be explainable — every finding cites the signature that fired plus an `evidence` excerpt of the actual matched text.
- **First-match classification**: predictable, fast, easy to audit; ordering encodes specificity (P1 infra before P2 app before P3 noise).
- **Unclassified ≠ dropped**: unmatched errors surface as `unclassified_error` so coverage gaps are visible.
- **CI-friendly**: `--fail-on P2` turns the report into a pipeline gate without parsing output.
- **23 signatures** across infra (DB/OOM/disk/panic/probes/DNS/TLS), app (null ptr, serialization, concurrency, encoding), and ops (queues, rate limits, cron) failure modes.
