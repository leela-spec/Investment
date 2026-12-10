"""EVENTS: the append-only event store (event-store.md). Information only; no order, size or cash data.

Requirements: R-EVENTS-01 (sha256 event_id over the dedupe key), 02/03 (insert-or-ignore, counts),
04/09 (reject invalid events and unknown context keys), 05 (caller's connection, so the caller commits
state and event in one transaction), 06/07 (digest_id NULL on insert, `mark_sent` only), 08 (trigger in
migrations/0001_init.sql), 10 (unsent query), 12/13 (`purge_sent`, `oldest_unsent_age`), 15 (one event per key).
This module never sends a message.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional, Sequence
from uuid import UUID

FAMILIES = ("CHART_LINE", "SYMBOL_RULE", "INDICATOR_RULE", "MACRO_RULE", "SYSTEM")
NULL_SYMBOL_FAMILIES = ("SYSTEM", "MACRO_RULE")  # indicator-and-macro-tracking.md section 3.4: symbol is null exactly for these
CONTEXT_KEYS = {  # event-store.md section 8
    "CHART_LINE": frozenset({"close", "MA200", "RSI14", "ATR14"}),
    # wave-1 rule context (rule-catalogue-full.md section 3: "in context" items); numbers and flags only
    "SYMBOL_RULE": frozenset({"close", "MA200", "RSI14", "ATR14", "zone_qualified", "STOCH_K", "STOCH_D",
                              "avg_dollar_volume20", "drawdown_pct", "recovery_needed_pct", "atr_change_rate",
                              "overlap_index",
                              # wave-2 rule context (levels are named level/breach, never stop: R-CAT-08)
                              "structure", "transition", "direction", "retracement_ratio", "rvol",
                              "impulse_volume_ratio", "level_distance_pct", "orientation",
                              # wave-3 rule context: alignment score and the C8 benchmark tags (tag only, R-CAT-09)
                              "alignment_score", "market_regime", "oscillator_bias"}),
}
# TRACK families (indicator-and-macro-tracking.md section 3.4): the SYMBOL_RULE set plus series_id and score; the macro
# context names the rulebook, the severity and the coverage numbers.
CONTEXT_KEYS["INDICATOR_RULE"] = CONTEXT_KEYS["SYMBOL_RULE"] | {"series_id", "score"}
CONTEXT_KEYS["MACRO_RULE"] = frozenset({"rulebook", "severity", "as_of", "rules_total", "evaluable", "fresh_evaluable",
                                        "stale_series_count"})
# SYSTEM context keys are "defined by OPS" (spec gap, reported): any key is accepted except names that
# would carry holdings, size, cash, broker or order data (R-EVENTS-09, owner rule 2026-12-09).
_FORBIDDEN = re.compile(r"position|holding|cash|broker|order|size|quantity|shares|amount|balance", re.I)
_LINE_BREAK = re.compile(r"[\r\n]")

UNSENT_COLUMNS = ("event_id", "family", "symbol", "subject_id", "state_from", "state_to", "observed_at",
                  "price", "level", "context", "text", "source_ref", "run_id", "created_at")


class EventError(ValueError):
    """F-EVENTS-02: invalid event. Nothing is written."""

    failure_id = "F-EVENTS-02"


@dataclass(frozen=True)
class Event:
    family: str
    symbol: Optional[str]
    subject_id: str
    state_from: Optional[str]
    state_to: str
    observed_at: datetime
    price: Optional[float]
    level: Optional[float]
    text: str
    source_ref: str
    run_id: UUID
    session_date: date  # exchange-local session date; used only for event_id
    context: dict[str, Any] = field(default_factory=dict)


def make_event_id(family: str, symbol: Optional[str], subject_id: str, state_to: str, session_date: date) -> str:
    """R-EVENTS-01: lower-case hex SHA-256 of the compact UTF-8 JSON array of the dedupe key."""
    key = [family, symbol, subject_id, state_to, session_date.isoformat()]
    return hashlib.sha256(json.dumps(key, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _finite_or_none(name: str, v: Any) -> None:
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
        raise EventError(f"{name} must be a finite number or null")


def validate(ev: Event) -> None:
    """R-EVENTS-04/09. Raises EventError (F-EVENTS-02) before anything is written."""
    if ev.family not in FAMILIES:
        raise EventError(f"family {ev.family!r} not in {FAMILIES}")
    if (ev.family in NULL_SYMBOL_FAMILIES) != (ev.symbol is None):
        raise EventError("symbol must be null exactly for " + " and ".join(NULL_SYMBOL_FAMILIES) + " events")
    if ev.symbol is not None and not ev.symbol.strip():
        raise EventError("symbol is empty")
    for name in ("subject_id", "state_to", "source_ref", "text"):
        v = getattr(ev, name)
        if not isinstance(v, str) or not v.strip():
            raise EventError(f"{name} must be a non-empty string")
    if _LINE_BREAK.search(ev.text):
        raise EventError("text contains a line break")
    if ev.state_from is not None and not ev.state_from.strip():
        raise EventError("state_from is empty")
    if not isinstance(ev.observed_at, datetime) or ev.observed_at.tzinfo is None:
        raise EventError("observed_at must be timezone-aware")
    if not isinstance(ev.session_date, date) or isinstance(ev.session_date, datetime):
        raise EventError("session_date must be a date")
    _finite_or_none("price", ev.price)
    _finite_or_none("level", ev.level)
    if not isinstance(ev.context, dict):
        raise EventError("context must be an object")
    allowed = CONTEXT_KEYS.get(ev.family)
    for k, v in ev.context.items():
        if allowed is not None and k not in allowed:
            raise EventError(f"context key {k!r} not allowed for {ev.family}")
        if allowed is None and (not isinstance(k, str) or _FORBIDDEN.search(k)):
            raise EventError(f"context key {k!r} not allowed")
        if isinstance(v, float) and not math.isfinite(v):
            raise EventError(f"context value for {k!r} is not finite")


_INSERT = """
INSERT INTO events (event_id, family, symbol, subject_id, state_from, state_to, observed_at, price, level,
                    context, text, source_ref, run_id, digest_id)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, NULL)
ON CONFLICT (event_id) DO NOTHING
"""


def insert_events(conn: Any, events: Sequence[Event]) -> tuple[int, int]:
    """Insert-or-ignore on the caller's connection; returns (inserted, ignored). Never commits.

    All events are validated first: one invalid event raises and writes nothing (R-EVENTS-04).
    """
    for ev in events:
        validate(ev)
    inserted = ignored = 0
    for ev in events:
        eid = make_event_id(ev.family, ev.symbol, ev.subject_id, ev.state_to, ev.session_date)
        cur = conn.execute(_INSERT, (eid, ev.family, ev.symbol, ev.subject_id, ev.state_from, ev.state_to,
                                     ev.observed_at, ev.price, ev.level, json.dumps(ev.context, sort_keys=True),
                                     ev.text, ev.source_ref, str(ev.run_id)))
        if cur.rowcount == 1:
            inserted += 1
        else:
            ignored += 1  # F-EVENTS-03
    return inserted, ignored


def list_unsent(conn: Any) -> list[dict[str, Any]]:
    """Query contract for DIGEST (E10): every row with digest_id IS NULL and purged_at IS NULL (RUN-09 F3), ordered by
    observed_at, event_id."""
    cols = ", ".join(UNSENT_COLUMNS)
    cur = conn.execute(f"SELECT {cols} FROM events WHERE digest_id IS NULL AND purged_at IS NULL "
                       "ORDER BY observed_at, event_id")
    return [dict(zip(UNSENT_COLUMNS, r, strict=False)) for r in cur.fetchall()]


def mark_sent(conn: Any, event_ids: Sequence[str], digest_id: str) -> int:
    """R-EVENTS-07: set digest_id on rows where it is NULL; returns the updated row count."""
    if not digest_id or not digest_id.strip():
        raise EventError("digest_id must be non-empty")
    if not event_ids:
        return 0
    cur = conn.execute("UPDATE events SET digest_id = %s WHERE event_id = ANY(%s) AND digest_id IS NULL",
                       (digest_id, list(event_ids)))
    return cur.rowcount


def purge_unsent(conn: Any, before: datetime) -> int:
    """RUN-09 F3: mark unsent events observed before `before` as PURGED (purged_at = now), so they are never sent.
    Deletes nothing; returns the number of rows marked."""
    cur = conn.execute("UPDATE events SET purged_at = now() WHERE digest_id IS NULL AND purged_at IS NULL "
                       "AND observed_at < %s", (before,))
    return cur.rowcount


def purge_sent(conn: Any, retention_days: Optional[int]) -> int:
    """R-EVENTS-12: delete only sent rows older than the limit; unset limit deletes nothing.

    The limit is raised to at least 2 days so the current and previous session_date stay covered.
    The trigger guards UPDATE only, so DELETE is allowed.
    """
    if retention_days is None:
        return 0
    days = max(int(retention_days), 2)
    cur = conn.execute("DELETE FROM events WHERE digest_id IS NOT NULL AND created_at < now() - %s * interval '1 day'",
                       (days,))
    return cur.rowcount


def oldest_unsent_age(conn: Any) -> Optional[timedelta]:
    """R-EVENTS-13: age of the oldest unsent event (by created_at), or None when nothing is unsent."""
    row = conn.execute("SELECT now() - min(created_at) FROM events WHERE digest_id IS NULL "
                       "AND purged_at IS NULL").fetchone()
    return row[0] if row and row[0] is not None else None
