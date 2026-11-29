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
