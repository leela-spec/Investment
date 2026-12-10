"""RULES persistence: `rule_state` rows. Rule ids are validated here against the catalogue (the database has no CHECK)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable, Optional
from uuid import UUID

from .catalogue import RULE_IDS

INDICATOR_RULE_IDS = ("IND-SCORE-BAND",)  # TRACK (indicator-and-macro-tracking.md section 3.3): states of `ind:<series_id>`


# --- persistence ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class RuleState:
    symbol: str
    rule_id: str
    state: str
    state_since: date
    last_session_date: date
    inputs: dict[str, Any]  # numeric inputs (4 decimals) plus the side state of wave-2 rules (R-CAT-07)
    updated_at: datetime
    run_id: UUID


_COLS = "symbol, rule_id, state, state_since, last_session_date, inputs, updated_at, run_id"
_SAVE = f"""
INSERT INTO rule_state ({_COLS}) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s)
ON CONFLICT (symbol, rule_id) DO UPDATE SET state = EXCLUDED.state, state_since = EXCLUDED.state_since,
  last_session_date = EXCLUDED.last_session_date, inputs = EXCLUDED.inputs, updated_at = EXCLUDED.updated_at,
  run_id = EXCLUDED.run_id
"""


def load_rule_states(conn: Any, symbols: Optional[Iterable[str]] = None) -> dict[tuple[str, str], RuleState]:
    q = f"SELECT {_COLS} FROM rule_state" + (" WHERE symbol = ANY(%s)" if symbols is not None else "")
    rows = conn.execute(q, (list(symbols),) if symbols is not None else ()).fetchall()
    return {(r[0], r[1]): RuleState(r[0], r[1], r[2], r[3], r[4], r[5] or {}, r[6], UUID(str(r[7]))) for r in rows}


def validate_rule_id(rule_id: str) -> str:
    """The catalogue (`RULE_IDS`) is the one list of rule ids; the database carries no CHECK for it (R1 F06)."""
    if rule_id not in RULE_IDS and rule_id not in INDICATOR_RULE_IDS:
        raise ValueError(f"unknown rule id {rule_id!r}: not in the catalogue")
    return rule_id


def save_rule_state(conn: Any, r: RuleState) -> None:
    import json

    validate_rule_id(r.rule_id)
    conn.execute(_SAVE, (r.symbol, r.rule_id, r.state, r.state_since, r.last_session_date,
                         json.dumps(r.inputs, sort_keys=True), r.updated_at, str(r.run_id)))

