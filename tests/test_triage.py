import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from bugtriage.parser import parse_log
from bugtriage.patterns import classify_entry
from bugtriage.triage import triage


def test_parse_basic_line():
    entries = parse_log(
        "2026-11-29 10:00:00,000 ERROR [t1] com.app.Svc - something broke")
    assert len(entries) == 1
    e = entries[0]
    assert e.level == "ERROR" and e.is_error
    assert e.component == "com.app.Svc"
    assert "something broke" in e.message


def test_stack_trace_attaches_to_error():
    text = (
        "2026-11-29 10:00:00 ERROR com.app.Svc - NullPointerException\n"
        "\tat com.app.Svc.foo(Svc.java:10)\n"
        "Caused by: java.lang.IllegalStateException: bad state\n")
    entries = parse_log(text)
    assert len(entries) == 1
    assert len(entries[0].trace) == 2


def test_classify_db_connection():
    e = parse_log("2026-11-29 10:00:00 ERROR com.app.Db - Connection refused: jdbc:x")[0]
    sig = classify_entry(e)
    assert sig and sig.category == "database_connectivity"
    assert sig.severity == "P1"


def test_classify_oom_and_disk():
    e1 = parse_log("2026-11-29 10:00:00 ERROR j - Java heap space OutOfMemoryError")[0]
    e2 = parse_log("2026-11-29 10:00:00 ERROR j - no space left on device")[0]
    assert classify_entry(e1).category == "oom_memory"
    assert classify_entry(e2).category == "disk_full"


def test_classify_unmatched_returns_none():
    e = parse_log("2026-11-29 10:00:00 ERROR j - weird custom failure xyz")[0]
    assert classify_entry(e) is None


def test_triage_healthy_log():
    entries = parse_log(
        "2026-11-29 10:00:00 INFO a - started\n"
        "2026-11-29 10:00:01 INFO a - ok\n")
    r = triage(entries)
    assert r.verdict == "HEALTHY"
    assert r.error_count == 0


def test_triage_critical_on_p1():
    text = "\n".join(
        f"2026-11-29 10:00:{i:02d} ERROR db - Connection refused" for i in range(5))
    r = triage(parse_log(text))
    assert r.verdict == "CRITICAL"
    assert r.findings[0].category == "database_connectivity"
    assert r.findings[0].count == 5


def test_triage_groups_multiple_categories():
    text = (
        "2026-11-29 10:00:00 ERROR db - Connection refused\n"
        "2026-11-29 10:00:01 ERROR auth - authentication failed for user x\n"
        "2026-11-29 10:00:02 ERROR db - Connection refused\n")
    r = triage(parse_log(text))
    cats = {f.category for f in r.findings}
    assert {"database_connectivity", "auth_failure"} <= cats


def test_sample_log_produces_expected_verdict():
    log = Path(__file__).parent.parent / "examples" / "sample-app.log"
    r = triage(parse_log(log.read_text()))
    assert r.verdict == "CRITICAL"
    cats = {f.category for f in r.findings}
    assert {"database_connectivity", "oom_memory", "disk_full"} <= cats
    # db connectivity should rank first (P1, highest count)
    assert r.findings[0].category == "database_connectivity"


# --- expanded signature catalog -------------------------------------------

def test_new_signatures_classify():
    cases = [
        ("panic: runtime error: invalid memory address", "panic_crash"),
        ("readiness probe failed: handler returned unhealthy", "liveness_probe"),
        ("GET /v1/x -> 503 Service Unavailable", "http_5xx"),
        ("too many open files", "resource_exhaustion"),
        ("json decode error: unexpected token", "serialization_error"),
        ("optimistic lock version conflict on row 42", "concurrent_modification"),
        ("AssertionError: precondition violated", "assertion_failed"),
        ("kafka consumer error: offset out of range", "messaging_error"),
        ("invalid utf-8 byte sequence", "encoding_error"),
    ]
    for msg, expected in cases:
        e = parse_log(f"2026-11-29 10:00:00 ERROR svc - {msg}")[0]
        sig = classify_entry(e)
        assert sig is not None, msg
        assert sig.category == expected, f"{msg!r} -> {sig.category}"


def test_timeout_kwarg_not_a_timeout():
    """`timeout=30` in a stack frame must not classify as `timeout`."""
    text = (
        "2026-11-29 10:00:00 ERROR worker - job failed: connection reset by peer\n"
        "\tresp = http_client.post(url, json=payload, timeout=30)\n")
    e = parse_log(text)[0]
    sig = classify_entry(e)
    assert sig.category == "dependency_failure"


def test_finding_has_evidence_excerpt():
    text = ("2026-11-29 10:00:00 ERROR db - Connection refused: "
            "jdbc:postgresql://db-primary:5432/pay\n")
    r = triage(parse_log(text))
    f = r.findings[0]
    assert f.evidence and "Connection refused" in f.evidence
    assert "evidence" in f.to_dict() if hasattr(f, "to_dict") else True
    d = r.to_dict()["findings"][0]
    assert d["evidence"]


def test_http_5xx_beats_timeout_ordering():
    """'504 Gateway Timeout' must classify as http_5xx, not timeout."""
    e = parse_log("2026-11-29 10:00:00 ERROR gw - upstream -> 504 Gateway Timeout")[0]
    assert classify_entry(e).category == "http_5xx"


def test_worker_sample_log_verdict():
    log = Path(__file__).parent.parent / "examples" / "sample-worker.log"
    r = triage(parse_log(log.read_text()))
    assert r.verdict == "DEGRADED"
    assert r.error_count == 4 and r.warn_count == 2
    cats = {f.category for f in r.findings}
    assert {"http_5xx", "dependency_failure", "auth_failure"} <= cats
    assert r.findings[0].category == "http_5xx"


def test_fail_on_exit_code(tmp_path, capsys):
    from bugtriage.cli import main
    log = tmp_path / "bad.log"
    log.write_text("2026-11-29 10:00:00 ERROR db - Connection refused\n")
    assert main(["triage", str(log), "--fail-on", "P2"]) == 2
    assert main(["triage", str(log), "--fail-on", "P1"]) == 2
    healthy = tmp_path / "ok.log"
    healthy.write_text("2026-11-29 10:00:00 INFO a - fine\n")
    assert main(["triage", str(healthy), "--fail-on", "P1"]) == 0
