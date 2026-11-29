"""Log parsing: structured lines + multi-line stack-trace capture."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterator, Optional

# Common log line shapes:
#   2026-11-29 14:23:01,123 ERROR [thread-1] com.app.DbService - Connection refused
#   2026-11-29T14:23:01Z ERROR service=db msg="pool exhausted"
#   [ERROR] 2026-11-29 14:23:01 payment-api: timeout after 3000ms
LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"
    r"\s+(?P<level>TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)"
    r"(?:\s+\[(?P<thread>[^\]]+)\])?"
    r"(?:\s+(?P<component>[\w.\-]+?))?"
    r"(?:\s+-\s+|\s+:\s+|\s+)"
    r"(?P<message>.*)$"
)

STACK_HINTS = ("Exception", "Error:", "at ", "Caused by:", "Traceback",
               "File \"", "  ... ")


@dataclass
class LogEntry:
    timestamp: Optional[str]
    level: str
    component: Optional[str]
    message: str
    raw: str
    trace: list[str] = field(default_factory=list)

    @property
    def is_error(self) -> bool:
        return self.level.upper() in {"ERROR", "FATAL", "CRITICAL"}


def _looks_like_stack_line(line: str) -> bool:
    s = line.strip()
    return (s.startswith(("at ", "Caused by:", "Traceback", "File \"", "..."))
            or "Exception" in s or "Error:" in s)


def parse_log(text: str) -> list[LogEntry]:
    """Parse a whole log file into entries; stack frames attach to the
    preceding error entry."""
    entries: list[LogEntry] = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        m = LINE_RE.match(raw)
        if m:
            entries.append(LogEntry(
                timestamp=m.group("ts"), level=m.group("level").upper(),
                component=m.group("component"), message=m.group("message"),
                raw=raw))
        elif entries and _looks_like_stack_line(raw):
            entries[-1].trace.append(raw.strip())
        elif entries:
            # continuation of a multi-line message
            entries[-1].message += " " + raw.strip()
    return entries


def iter_errors(entries: list[LogEntry]) -> Iterator[LogEntry]:
    for e in entries:
        if e.is_error or e.level == "WARN":
            yield e
