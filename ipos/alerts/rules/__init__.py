"""RULES: thirty-seven playbook rules (4 built + waves 1 to 3 of rule-catalogue-full.md) per confirmed universe symbol, `rule_state`, one SYMBOL_RULE event per state change.

Requirements: R-RULES-01..13 (rule-evaluator.md). Owns the table `rule_state`. Information only: no order, size or
cash field exists here and holdings are never read (R-RULES-12). Numbers come from code (the existing TA-Lib engine,
R-RULES-03, RL-07); the event text is a fixed template (axiom: code computes, LLM narrates).

DEFAULT notes (owner review pending, ASSUMPTIONS): DF1 daily MA200, DF2 slow %K (14,3,3), DF3 completed weeks only,
DF4 single close (no confirmation days).

Design: each rule carries its own cursor `last_session_date`. Daily rules evaluate every exchange session after the
cursor; weekly rules evaluate the last session of each completed ISO week after the cursor. A rule without a state
is seeded silently at the newest evaluation point (R-RULES-05); older points are not replayed. Indicator rows are read
from `TechnicalEngine.compute_indicators` over the whole frame (all indicators are causal, so the row at `D` equals
a computation over the bars up to `D`).

Package layout (R1 F18): `catalogue` (ids, config table, tables, classify), `store` (rule_state rows), `text` (event
text), `derive` (indicator derivation, pivots, weekly frames, regime), `advance` (side-state machines), `run`
(evaluate_symbol, run_rules). Every earlier public and private name stays importable from `ipos.alerts.rules`.
"""

from __future__ import annotations

from datetime import date
from typing import Callable, Optional

# Optional override of the benchmark regime label (tests and callers set it here; `catalogue.regime_hook` reads it).
REGIME_LABEL: Optional[Callable[[date], Optional[str]]] = None
MIN_HISTORY_SESSIONS = 300  # R-RULES-04, [DB7]; read by `catalogue.min_history_sessions` at call time

from .advance import (  # noqa: F401
    TREND_OF,
    Adv,
    RunSide,
    _advance_correction,
    _advance_cx,
    _advance_market,
    _changed_in_week,
    _parent_at,
    _trend_dir,
    _trend_state,
    advance,
)
from ..lineeval import ENGINE, bars_frame, load_bars  # noqa: F401  (names the single module used to expose)
from ..price import DATA_DELAY_ALLOWANCE, calendar  # noqa: F401
from .catalogue import (  # noqa: F401
    ALIGN_COLUMNS,
    BUILT_RULE_IDS,
    CONTEXT_COLUMNS,
    CX_NEEDS_REGIME,
    CX_PARENTS,
    CX_RULE_IDS,
    EMIT_ONLY,
    EQUITY_ONLY,
    INPUTS,
    LEVEL_FIELD,
    MKT_RULE_IDS,
    NEEDS_REGIME,
    OPTIONAL_INPUTS,
    OSC_RULES,
    OSCILLATOR_BIAS,
    PULSE_RULES,
    RETRY_WINDOW,
    RULE_DEFAULTS,
    RULE_IDS,
    SIDE_RULES,
    SKIP_RULES,
    STATES,
    TIMEFRAME,
    TRACK_CHANGE,
    WAVE1_RULE_IDS,
    WAVE2_RULE_IDS,
    WAVE3_RULE_IDS,
    P,
    align_score,
    classify,
    min_history_sessions,
    dd_thresholds,
    emits,
    regime_hook,
    warmup,
)
from .derive import (  # noqa: F401
    Pivot,
    RegimeSeries,
    RegimeView,
    attach_weekly,
    build_regime,
    derive_daily,
    derive_pivot_columns,
    derive_weekly,
    impulse_ratio,
    last_pivot,
    latest_session,
    pctile,
    structure_column,
    structure_of,
    swing_pivots,
    swing_snapshots,
    week_sessions,
    weekly_frame,
)
from .run import (  # noqa: F401
    RulesResult,
    SymbolOutcome,
    Write,
    _benchmark_regime,
    _find,
    _finite,
    _values,
    evaluate_symbol,
    run_rules,
)
from .store import (  # noqa: F401
    _COLS,
    _SAVE,
    RuleState,
    load_rule_states,
    save_rule_state,
    validate_rule_id,
)
from .text import (  # noqa: F401
    _DIR_WORD,
    _RSI_WORD,
    _ZONE_WORD,
    _pv,
    _text_cx,
    _text_wave2,
    _text_wave3,
    extra_context,
    rule_text,
)
