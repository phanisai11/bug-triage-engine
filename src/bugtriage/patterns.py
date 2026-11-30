"""Error signature rules: message/trace → category, severity hint, owner.

Signatures are evaluated in list order — first match wins — so entries are
ordered roughly most-severe/most-specific first. Each Signature carries a
human-readable remediation hint that flows into the triage report.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .parser import LogEntry


@dataclass(frozen=True)
class Signature:
    category: str
    severity: str          # P1..P4
    owner: str             # suggested team
    pattern: re.Pattern
    remediation: str


SIGNATURES: list[Signature] = [
    Signature("database_connectivity", "P1", "platform-db",
        re.compile(r"connection refused|could not connect|connection timed out|"
                   r"too many connections|pool exhausted|database is unavailable|"
                   r"server closed the connection", re.I),
        "Check DB reachability, connection pool size, and failover state."),
    Signature("oom_memory", "P1", "platform-sre",
        re.compile(r"out of memory|oomkilled|heap space|memoryerror|"
                   r"cannot allocate memory|killed process", re.I),
        "Check heap/limits; profile allocation; scale or restart."),
    Signature("disk_full", "P1", "platform-sre",
        re.compile(r"no space left on device|disk full|disk quota exceeded", re.I),
        "Free disk or expand volume; check log rotation."),
    Signature("panic_crash", "P1", "platform-sre",
        re.compile(r"panic:|fatal error:|segfault|sigsegv|core dumped|"
                   r"runtime error: index out of range", re.I),
        "Capture core dump / crash log; check recent deploy and input edge cases."),
    Signature("database_deadlock", "P2", "platform-db",
        re.compile(r"deadlock|lock wait timeout|serialization failure", re.I),
        "Review transaction ordering; shorten transactions."),
    Signature("http_5xx", "P2", "app-team",
        re.compile(r"\b5\d\d\b.*(internal server error|bad gateway|"
                   r"service unavailable|gateway timeout)|"
                   r"(internal server error|bad gateway|service unavailable|"
                   r"gateway timeout).*\b5\d\d\b", re.I),
        "Check error rate by endpoint; correlate with deploys and deps."),
    Signature("timeout", "P2", "app-team",
        re.compile(r"timed? ?out(?!\s*=)|timeout expired|deadline exceeded|"
                   r"read timed out|context deadline", re.I),
        "Identify the slow dependency; check downstream latency."),
    Signature("auth_failure", "P2", "security",
        re.compile(r"authentication failed|invalid credentials|unauthorized|"
                   r"access denied|forbidden|token expired|jwt expired|"
                   r"signature verification", re.I),
        "Verify credential rotation, token expiry, and IAM/secret state."),
    Signature("resource_exhaustion", "P2", "platform-sre",
        re.compile(r"too many open files|file descriptor|cannot fork|"
                   r"resource temporarily unavailable|emfile|enfile", re.I),
        "Check ulimit, FD leaks, and process/thread counts."),
    Signature("liveness_probe", "P2", "platform-sre",
        re.compile(r"liveness probe|readiness probe|health.?check (failed|timeout)|"
                   r"probe failed", re.I),
        "Check pod/container health endpoints and dependency readiness."),
    Signature("dependency_failure", "P2", "app-team",
        re.compile(r"connection reset|broken pipe|upstream.*(error|fail)|"
                   r"circuit breaker|dependency.*unavailable|"
                   r"econnrefused|econnreset", re.I),
        "Identify failing upstream; check its health and network path."),
    Signature("null_pointer", "P2", "app-team",
        re.compile(r"nullpointerexception|nil pointer|cannot read propert|"
                   r"attributeerror|nonetype", re.I),
        "Find the unguarded dereference in the stack trace top frame."),
    Signature("config_error", "P2", "platform-sre",
        re.compile(r"failed to (load|parse) config|invalid (config|setting)|"
                   r"missing required (env|property|config)|"
                   r"configuration.*(invalid|missing)", re.I),
        "Validate config against schema; check recent deploys/env changes."),
    Signature("tls_ssl", "P2", "platform-sre",
        re.compile(r"ssl|tls|certificate|handshake|x509", re.I),
        "Check cert expiry, trust chain, and SNI/cipher config."),
    Signature("dns_failure", "P2", "platform-sre",
        re.compile(r"unknown host|name or service not known|dns|"
                   r"nodename nor servname|getaddrinfo", re.I),
        "Verify DNS resolution and VPC resolver config."),
    Signature("rate_limit", "P3", "app-team",
        re.compile(r"rate limit|too many requests|throttl|429", re.I),
        "Check upstream quota; add backoff/jitter."),
    Signature("serialization_error", "P3", "app-team",
        re.compile(r"json.*(decode|parse)|unmarshal|serialization|"
                   r"deserializ|malformed.*(json|payload|message)|"
                   r"unexpected token", re.I),
        "Validate payload schema at the boundary; check producer contract."),
    Signature("messaging_error", "P3", "platform-sre",
        re.compile(r"kafka|rabbitmq|amqp|consumer.*(error|fail)|"
                   r"poison (message|pill)|offset.*(error|invalid)|"
                   r"rebalance.*(failed|error)", re.I),
        "Check broker health, consumer group state, and DLQ depth."),
    Signature("encoding_error", "P3", "app-team",
        re.compile(r"unicode|codec|decode error|invalid utf-?8|"
                   r"character encoding", re.I),
        "Check charset handling at I/O boundaries; sanitize input."),
    Signature("concurrent_modification", "P3", "app-team",
        re.compile(r"optimistic lock|version conflict|concurrent modification|"
                   r"409 conflict|etag mismatch", re.I),
        "Add retry with backoff; review write contention on hot rows."),
    Signature("assertion_failed", "P3", "app-team",
        re.compile(r"assertion failed|assertionerror|precondition|"
                   r"invariant violated", re.I),
        "Review the assertion site; check for unexpected input/state."),
    Signature("queue_backlog", "P3", "platform-sre",
        re.compile(r"queue.*(backlog|depth|full)|consumer lag|dlq", re.I),
        "Scale consumers or investigate slow processing."),
    Signature("scheduled_job", "P4", "app-team",
        re.compile(r"cron|scheduled (job|task).*fail|job .*timed? ?out", re.I),
        "Check job scheduler logs and downstream dependencies."),
]

SEVERITY_RANK = {"P1": 4, "P2": 3, "P3": 2, "P4": 1}


def classify_entry(entry: LogEntry) -> Optional[Signature]:
    text = entry.message + "\n" + "\n".join(entry.trace)
    for sig in SIGNATURES:
        if sig.pattern.search(text):
            return sig
    return None


def match_excerpt(entry: LogEntry, sig: Signature, width: int = 120) -> str:
    """Return a short excerpt around the first regex match — evidence for
    why this entry was classified under this signature."""
    text = entry.message + "\n" + "\n".join(entry.trace)
    m = sig.pattern.search(text)
    if not m:
        return entry.message[:width]
    start = max(0, m.start() - 40)
    return text[start:m.end() + 40].replace("\n", " ")[:width]


def top_frame(entry: LogEntry) -> Optional[str]:
    """Best-effort app frame from a stack trace (skip library frames)."""
    skip = ("java.", "org.", "com.sun", "jdk.", "sun.", "kotlin.")
    for line in entry.trace:
        if "at " in line:
            frame = line.split("at ", 1)[1].strip()
            if not frame.startswith(skip):
                return frame
    for line in entry.trace:
        if ".java:" in line or ".kt:" in line:
            return line.strip()
    return None
