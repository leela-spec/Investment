"""Data objects owned by PRICE and LINES, plus the shared step result handed to OPS (E17).

Owners: UniverseEntry and Bar = PRICE (price-feed.md sections 2-3); Line = LINES (line-source.md
section 3). Field names equal the Postgres column names in schema.sql. No holdings amounts, no
order, size or cash field exists anywhere in this module (R-PRICE-13, R-LINES-13).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional, Union

ALLOWED_CALENDARS = ("XNYS", "XNAS", "XETR")
INTERVALS = ("1d", "1h")
LINE_KINDS = ("hline", "hray", "trend", "ray", "extended", "fib", "fibext")
SLOPED_KINDS = ("trend", "ray", "extended")  # RL-19: read only when drawn on 1D
FIB_KINDS = ("fib", "fibext")  # RL-18: one horizontal sub-line per visible level
EXTENSIONS = ("FLAT_ALL", "FLAT_FROM_P1", "SLOPED_ALL")


@dataclass(frozen=True)
class UniverseEntry:
    symbol: str  # Yahoo ticker
    calendar: str  # exchange_calendars code
    name: str
    in_holdings: bool  # flag only, no amounts


@dataclass(frozen=True)
class Bar:
    symbol: str
    interval: str  # '1d' or '1h'
    ts_utc: datetime  # UTC bar start; 1d: 00:00 UTC of session_date
    session_date: date  # exchange-local session date, from the calendar
    open: float
    high: float
    low: float
    close: float
    volume: int
    complete: bool
    fetched_at: datetime
    source: str = "yfinance"


@dataclass(frozen=True)
class Line:
    line_id: int
    symbol: str
    kind: str
    p1_time_utc: datetime
    p1_price: float
    p2_time_utc: Optional[datetime]
    p2_price: Optional[float]
    extension: str
    timeframe: str
    layout: str
    label: Optional[str]
    color: Optional[str]
    geometry_hash: str
    source_sha: str
    read_at: datetime
    first_seen_at: datetime
    removed_at: Optional[datetime] = None
    level: Optional[float] = None  # RL-18: Fibonacci ratio of a sub-line; None for every other kind

    @property
    def key(self) -> "LineKey":
        """Identity (line_id, level): the plain line_id (int) without a level, `"7@0.618"` for a fib sub-line."""
        return line_key(self.line_id, self.level)

    @property
    def kind_text(self) -> str:
        """`hline`, or `fib 0.618` for a sub-line (event text, check-lines)."""
        return self.kind if self.level is None else f"{self.kind} {self.level:.10g}"


LineKey = Union[int, str]


def line_key(line_id: int, level: Optional[float] = None) -> LineKey:
    return line_id if level is None else f"{line_id}@{level:.10g}"


def split_key(key: LineKey) -> tuple[int, Optional[float]]:
    """Inverse of `line_key`."""
    if isinstance(key, int):
        return key, None
    lid, _, lv = key.partition("@")
    return int(lid), float(lv)


def key_order(key: LineKey) -> tuple[int, float]:
    lid, lv = split_key(key)
    return lid, float("-inf") if lv is None else lv


@dataclass(frozen=True)
class Finding:
    """One operator-visible report line. OPS turns it into a SYSTEM Event (event-store.md sec. 3).

    Maps onto Event fields: subject_id, state_to, text (one line, no CR/LF), context, source_ref.
    `failure_id` is the F-... id from the owning spec.
    """

    failure_id: str
    subject_id: str
    state_to: str
    text: str
    source_ref: str
    context: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if "\r" in self.text or "\n" in self.text:
            raise ValueError("Finding.text must be one line")


@dataclass
class StepResult:
    """In-process result of one step (R-PRICE-12, E17). The step never writes `runs`."""

    step: str  # 'PRICE', 'LINES' or 'LINEEVAL'
    status: str = "OK"  # OK, DEGRADED or FAILED (runs.step_results)
    failure_ids: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    short: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    removed: list[Any] = field(default_factory=list)  # LINES: line keys (line_id or "id@level")
    out_of_universe: int = 0  # LINES: drawings of non-universe symbols or sources, skipped silently (RL-20)
    rows: int = 0
    inserted: int = 0  # LINEEVAL: events inserted (EVENTS counts, R-EVENTS-03)
    ignored: int = 0  # LINEEVAL: duplicate events ignored
    error: Optional[str] = None

    def add(self, finding: Finding) -> None:
        self.findings.append(finding)
        if finding.failure_id not in self.failure_ids:
            self.failure_ids.append(finding.failure_id)


# R1 F19: the failures a computation step can raise (bad data, arithmetic, missing keys, wrong shapes). Boundaries that
# isolate one symbol or one step catch exactly these (plus their driver errors); anything else is a defect and propagates
# to the OPS loop guard, which logs it and writes a SYSTEM event.
COMPUTE_ERRORS: tuple[type[Exception], ...] = (ArithmeticError, LookupError, ValueError, TypeError, AttributeError,
                                               RuntimeError)
