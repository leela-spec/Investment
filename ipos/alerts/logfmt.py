"""One logfmt writer for every alerts module (R1 F17): `<UTC time> EVENT run_id=<id> key=value ...` on stdout.

Values with whitespace, quotes, `=` or a backslash (free text such as `error=` and `detail=`) are JSON-quoted, so one
log line stays one logfmt record and parses back with a standard logfmt reader. Empty values become `""`.
Values are counts, ids and names; callers redact secrets before logging (R-OPS-12, R-DIGEST-10).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

_NEEDS_QUOTES = frozenset(' \t\r\n"=\\')


def value(v: Any) -> str:
    """logfmt text of one value: bare when plain, JSON-quoted when it holds whitespace, `"`, `=` or `\\`."""
    s = str(v)
    if s == "" or any(c in _NEEDS_QUOTES for c in s):
        return json.dumps(s, ensure_ascii=False)
    return s


def line(event: str, run_id: Any = None, **kv: Any) -> str:
    extra = " ".join(f"{k}={value(v)}" for k, v in kv.items())
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {event} run_id={run_id or '-'} {extra}".rstrip()


def log(event: str, run_id: Any = None, **kv: Any) -> None:
    print(line(event, run_id, **kv), flush=True)
