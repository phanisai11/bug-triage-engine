"""Error signature rules: message/trace → category, severity hint, owner."""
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
                   r"too many connections|pool exhausted|database is unavailable", re.I),
        "Check DB reachability, connection pool size, and failover state."),
    Signature("database_deadlock", "P2", "platform-db",
        re.compile(r"deadlock|lock wait timeout|serialization failure", re.I),
        "Review transaction ordering; shorten transactions."),
    Signature("oom_memory", "P1", "platform-sre",
        re.compile(r"out of memory|oomkilled|heap space|memoryerror|"
                   r"cannot allocate memory", re.I),
        "Check heap/limits; profile allocation; scale or restart."),
    Signature("disk_full", "P1", "platform-sre",
        re.compile(r"no space left on device|disk full|disk quota exceeded", re.I),
        "Free disk or expand volume; check log rotation."),
    Signature("timeout", "P2", "app-team",
        re.compile(r"timed? ?out|timeout expired|deadline exceeded|"
                   r"read timed out", re.I),
        "Identify the slow dependency; check downstream latency."),
    Signature("auth_failure", "P2", "security",
        re.compile(r"authentication failed|invalid credentials|unauthorized|"
                   r"access denied|forbidden|token expired", re.I),
        "Verify credential rotation, token expiry, and IAM/secret state."),
    Signature("rate_limit", "P3", "app-team",
        re.compile(r"rate limit|too many requests|throttl|429", re.I),
        "Check upstream quota; add backoff/jitter."),
    Signature("null_pointer", "P2", "app-team",
        re.compile(r"nullpointerexception|nil pointer|cannot read propert|"
                   r"attributeerror|nonetype", re.I),
        "Find the unguarded dereference in the stack trace top frame."),
    Signature("config_error", "P2", "platform-sre",
        re.compile(r"failed to (load|parse) config|invalid (config|setting)|"
                   r"missing required (env|property|config)", re.I),
        "Validate config against schema; check recent deploys/env changes."),
    Signature("tls_ssl", "P2", "platform-sre",
        re.compile(r"ssl|tls|certificate|handshake", re.I),
        "Check cert expiry, trust chain, and SNI/cipher config."),
    Signature("dns_failure", "P2", "platform-sre",
        re.compile(r"unknown host|name or service not known|dns|"
                   r"nodename nor servname", re.I),
        "Verify DNS resolution and VPC resolver config."),
    Signature("queue_backlog", "P3", "platform-sre",
        re.compile(r"queue.*(backlog|depth|full)|consumer lag|dlq", re.I),
        "Scale consumers or investigate slow processing."),
]

SEVERITY_RANK = {"P1": 4, "P2": 3, "P3": 2, "P4": 1}


def classify_entry(entry: LogEntry) -> Optional[Signature]:
    text = entry.message + "\n" + "\n".join(entry.trace)
    for sig in SIGNATURES:
        if sig.pattern.search(text):
            return sig
    return None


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
