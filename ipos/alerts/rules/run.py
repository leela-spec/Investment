"""RULES evaluation of one symbol and one run (R-RULES-01), step result for OPS."""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable, Mapping, Optional, Sequence
from uuid import UUID, uuid4

import pandas as pd

from .. import events as ev
from ..lineeval import ENGINE, bars_frame, load_bars
from ..models import COMPUTE_ERRORS, Finding, StepResult, UniverseEntry
from ..price import DATA_DELAY_ALLOWANCE, calendar
from .advance import RunSide, advance
from .catalogue import (
    CONTEXT_COLUMNS,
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
    RULE_IDS,
    SIDE_RULES,
    SKIP_RULES,
    TIMEFRAME,
    TRACK_CHANGE,
    P,
    classify,
    min_history_sessions,
    emits,
    regime_hook,
    warmup,
)
from .derive import (
    RegimeSeries,
    attach_weekly,
    build_regime,
    derive_daily,
    derive_weekly,
    latest_session,
    weekly_frame,
)
from .store import RuleState, load_rule_states, save_rule_state
from .text import extra_context, rule_text


# --- evaluation of one symbol (pure: bars and states in, writes and findings out) ----------------------------------
@dataclass(frozen=True)
class Write:
    state: RuleState
    event: Optional[ev.Event]
    seeded: bool


@dataclass
class SymbolOutcome:
    writes: list[Write] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    not_evaluable: list[str] = field(default_factory=list)  # rule ids that can never apply to this symbol (R-CAT-02)
    waiting: bool = False  # the newest session closed but its bar cannot be complete yet (data delay)


def _finite(v: Any) -> bool:
    return v is not None and math.isfinite(float(v))


def _values(row: pd.Series, names: Iterable[str]) -> dict[str, float]:
    return {n: float(row[n]) for n in names if n in row.index and _finite(row[n])}


def _find(fid: str, symbol: str, state_to: str, text: str, **ctx: Any) -> Finding:
    return Finding(fid, symbol, state_to, text, "RULES", ctx)


def evaluate_symbol(entry: UniverseEntry, bars: Sequence[Any], states: dict[str, RuleState], cal: Any,
                    now: datetime, run_id: UUID, seed_only: bool = False,
                    allowance: timedelta = DATA_DELAY_ALLOWANCE,
                    regime: Optional[RegimeSeries] = None, family: str = "SYMBOL_RULE",
                    rule_ids: Optional[Sequence[str]] = None, series_id: Optional[str] = None) -> SymbolOutcome:
    """All rules for one symbol, ascending by session (R-RULES-09). Reads only complete 1d bars (R-RULES-02).
    `regime` is the benchmark's C8 series (`build_regime`); the benchmark symbol itself builds it from its own bars.
    TRACK (R-TRACK-10) reuses this function for an indicator series: `family="INDICATOR_RULE"`, `rule_ids` the subset
    that applies to the series (catalogue order), `series_id` written to the event context. Defaults keep the
    SYMBOL_RULE behaviour unchanged."""
    out = SymbolOutcome()
    sym = entry.symbol
    dstar = latest_session(cal, now, allowance)
    out.waiting = latest_session(cal, now) != dstar
    daily = bars_frame(bars)
    dates = list(daily.index)
    close_of = {d: float(c) for d, c in zip(dates, daily["close"], strict=False)}
    ind_d = derive_daily(daily, ENGINE.compute_indicators(daily, "daily")[0]) if len(daily) else pd.DataFrame()
    wk = weekly_frame(daily, cal, dstar)
    ind_w = derive_weekly(wk, ENGINE.compute_indicators(wk, "weekly")[0]) if len(wk) else pd.DataFrame()
    wk_dates = list(wk.index)
    if len(daily) and len(wk):
        ind_d = attach_weekly(ind_d, ind_w)  # TREND-ALIGN: weekly structures as of the last completed week
    if regime is None and sym == P["MKT_BENCHMARK"] and len(wk):
        regime = RegimeSeries(wk)
    run_side = RunSide({d: i for i, d in enumerate(wk_dates)}, wk_dates, regime=regime)
    for rid, stored in states.items():  # parents' states: stored ones first, this run's writes are added below
        run_side.hist.setdefault(rid, {})[stored.last_session_date] = stored
    short: list[str] = []
    nan: list[str] = []
    missing: dict[date, list[str]] = {}
    cur = dict(states)
    row_cache: dict[tuple[bool, date], pd.Series] = {}  # read-only after creation

    for rule_id in (RULE_IDS if rule_ids is None else rule_ids):
        weekly = TIMEFRAME[rule_id] == "weekly"
        if rule_id in EQUITY_ONLY and sym.startswith("^"):  # LIQ:46: reported as not evaluable, no state, no finding
            out.not_evaluable.append(rule_id)
            continue
        if rule_id in MKT_RULE_IDS and sym != P["MKT_BENCHMARK"]:  # M scope: stored once, under the benchmark
            continue
        st = cur.get(rule_id)
        if rule_id in NEEDS_REGIME and regime_hook() is None and regime is None:  # C8 unusable: not evaluable, no state
            out.not_evaluable.append(rule_id)
            continue
        if st is not None and seed_only:
            continue
        if weekly:
            ends = [w for w in wk_dates if w <= dstar]
            if not ends and st is None:
                short.append(rule_id)
                continue
            points = [ends[-1]] if st is None else [w for w in ends if w > st.last_session_date]
        elif st is None:
            points = [dstar]
        else:
            lo = st.last_session_date + timedelta(days=1)
            points = [] if lo > dstar else [t.date() for t in cal.sessions_in_range(pd.Timestamp(lo),
                                                                                    pd.Timestamp(dstar))]
        for D in points:
            if D not in close_of:  # R-RULES-08: missing, incomplete or stale bar; the cursor stays
                missing.setdefault(D, []).append(rule_id)
                break
            n_daily = bisect.bisect_right(dates, dstar)  # symbol-level history at evaluation time (R-RULES-04)
            frame, ind, fdates = (wk, ind_w, wk_dates) if weekly else (daily, ind_d, dates)
            n_rule = bisect.bisect_right(fdates, D)
            if n_daily < min_history_sessions() or n_rule < warmup(rule_id):  # R-RULES-04: warm-up, no state, no event
                short.append(rule_id)
                break
            row = row_cache.get((weekly, D))  # one indicator row per (timeframe, session), shared by all 37 rules
            if row is None:
                row = ind.loc[D].copy()
                row["close"] = float(frame.loc[D, "close"])
                row_cache[(weekly, D)] = row
            vals = _values(row, INPUTS[rule_id] + OPTIONAL_INPUTS.get(rule_id, ()))
            # Wave-2 and wave-3 rules that are not evaluable at a week or session keep the stored state and skip it
            # (R-CAT-02); the older rules keep their cursor at the gap.
            if any(n not in vals for n in INPUTS[rule_id]):  # R-RULES-13
                nan.append(rule_id)
                if rule_id in SKIP_RULES:
                    continue
                break
            adv = advance(rule_id, vals, st, D, run_side, cur) if rule_id in SIDE_RULES else None
            new = adv.state if adv else (None if rule_id in SIDE_RULES else classify(rule_id, vals,
                                                                                     st.state if st else None))
            if new is None:  # equality of MA50 and MA200 without a stored state, or a wave-2/3 input that is absent
                nan.append(rule_id)
                if rule_id in SKIP_RULES:
                    continue
                break
            if rule_id == "RULE-TREND-BREAK":
                run_side.tb_state[D] = new
                if adv is not None and adv.x.get("transition") == "BREAK":
                    run_side.breaks.add(D)
            again = st is not None and new == st.state and rule_id in PULSE_RULES and new != "NONE"
            if st is None:
                state_since, event, seeded = D, None, True
            elif new == st.state and not again:
                state_since, event, seeded = st.state_since, None, False
            else:
                state_since, seeded, event = D, False, None
                if emits(rule_id, st.state, new) and not (adv and adv.silent):  # "Emits on"; other changes silent
                    ctx: dict[str, Any] = {k: round(float(row[k]), 2 if k == "RSI14" else 4) for k in CONTEXT_COLUMNS
                           if k in row.index and _finite(row[k])}
                    ctx.update(adv.ctx if adv else extra_context(rule_id, new, vals))
                    if series_id is not None:  # INDICATOR_RULE: the digest heads the block by series_id
                        ctx["series_id"] = series_id
                    tag = run_side.regime_label(D)  # C8: a context tag only, never a per-symbol regime (R-CAT-09)
                    if tag is not None:
                        ctx["market_regime"] = tag
                        if rule_id in OSC_RULES:
                            ctx["oscillator_bias"] = OSCILLATOR_BIAS[tag]
                    lf = LEVEL_FIELD.get(rule_id)
                    level = adv.level if adv else (float(row[lf]) if lf and _finite(row[lf]) else None)
                    event = ev.Event(family, sym, rule_id, st.state, new, now, close_of[D], level,
                                     rule_text(rule_id, new, vals, sym, adv.x if adv else None),
                                     f"rules:{rule_id}", run_id, D, ctx)
            inputs: dict[str, Any] = {k: round(v, 4) for k, v in vals.items()}
            if adv:
                inputs.update(adv.side)
            if rule_id in TRACK_CHANGE:  # R-CAT-07: the composites read "changed from X within the last week"
                if st is not None and new != st.state:
                    inputs["changed_from"] = st.state
                elif st is not None and "changed_from" in st.inputs:  # unchanged: still the same change (state_since)
                    inputs["changed_from"] = st.inputs["changed_from"]
            st = RuleState(sym, rule_id, new, state_since, D, inputs, now, run_id)
            cur[rule_id] = st
            run_side.hist.setdefault(rule_id, {})[D] = st
            out.writes.append(Write(st, event, seeded))
    for D, rule_ids in sorted(missing.items()):  # one finding per symbol and session
        out.findings.append(_find("F-RULES-02", sym, "SKIPPED",
                                  f"RULES {sym}: no complete 1d bar for session {D}; {', '.join(rule_ids)} not evaluated",
                                  rules=rule_ids, session=str(D)))
    if short:
        out.findings.append(_find("F-RULES-01", sym, "SKIPPED",
                                  f"RULES {sym}: history too short for {', '.join(sorted(set(short)))} "
                                  f"({len(dates)} daily sessions, need {min_history_sessions()})",
                                  rules=sorted(set(short))))
    if nan:
        out.findings.append(_find("F-RULES-03", sym, "SKIPPED",
                                  f"RULES {sym}: indicator value missing for {', '.join(sorted(set(nan)))}",
                                  rules=sorted(set(nan))))
    return out


# --- one run (R-RULES-01, step result for OPS) --------------------------------------------------------------------
@dataclass
class RulesResult(StepResult):
    seeded: list[str] = field(default_factory=list)  # "SYMBOL:RULE-ID"
    evaluated: list[str] = field(default_factory=list)  # every rule state written, "SYMBOL:RULE-ID"
    transitions: list[tuple[str, str, str, str]] = field(default_factory=list)  # (symbol, rule_id, from, to)
    not_evaluable: list[str] = field(default_factory=list)  # "SYMBOL:RULE-ID" that never applies (index and LIQ)
    retry: bool = False  # a session closed within RETRY_WINDOW is not evaluable yet: OPS keeps the catch-up open
    fetched: int = 0  # TRACK: bars upserted by its PRICE call (the INDICATORS step carries both)


def _benchmark_regime(conn: Any, entries: Sequence[UniverseEntry], now: datetime) -> Optional[RegimeSeries]:
    """C8: the regime series of the benchmark (`MKT_BENCHMARK`), or None when it is not in the universe, has no bars or
    its calendar fails (regime-reading rules are then not evaluable, R-CAT-02)."""
    entry = next((e for e in entries if e.symbol == P["MKT_BENCHMARK"]), None)
    if entry is None:
        return None
    try:
        return build_regime(load_bars(conn, entry.symbol, "1d"), calendar(entry.calendar, now), now)
    except COMPUTE_ERRORS:  # the benchmark is optional input; its symbol reports its own failure
        return None


def run_rules(conn: Any, entries: Sequence[UniverseEntry], now_utc: Optional[datetime] = None,
              run_id: Optional[UUID] = None, stale: Iterable[str] = (), seed_only: bool = False, *,
              family: str = "SYMBOL_RULE", rule_ids: Optional[Mapping[str, Sequence[str]]] = None,
              series_ids: Optional[Mapping[str, str]] = None, step: str = "RULES") -> RulesResult:
    """Evaluate every pending session of every symbol; write RuleState and Event per change in one transaction.

    `stale` comes from OPS: those symbols are skipped untouched (OPS already reports them). `seed_only` seeds the
    rules that have no state and evaluates nothing else (no event can result). The keyword arguments serve TRACK
    (R-TRACK-10): `family`, the rules per symbol (`rule_ids`), the series id per symbol and the step name."""
    now = now_utc or datetime.now(timezone.utc)
    run_id = run_id or uuid4()
    res = RulesResult(step)
    stale_set = set(stale)
    states = load_rule_states(conn, [e.symbol for e in entries])
    regime = _benchmark_regime(conn, entries, now)
    for entry in entries:
        sym = entry.symbol
        try:
            cal = calendar(entry.calendar, now)
            recent = now - cal.session_close(pd.Timestamp(latest_session(cal, now))).to_pydatetime() < RETRY_WINDOW
        except COMPUTE_ERRORS as exc:  # F-RULES-05
            res.skipped.append(sym)
            res.add(_find("F-RULES-05", sym, "SKIPPED", f"RULES {sym}: calendar lookup failed "
                          f"({type(exc).__name__})", calendar=entry.calendar))
            continue
        if sym in stale_set:
            res.skipped.append(sym)
            res.retry = res.retry or recent
            continue
        bars = [b for b in load_bars(conn, sym, "1d") if b.complete]
        mine = {rid: s for (s_sym, rid), s in states.items() if s_sym == sym}
        try:
            out = evaluate_symbol(entry, bars, mine, cal, now, run_id, seed_only, regime=regime, family=family,
                                  rule_ids=None if rule_ids is None else rule_ids.get(sym, ()),
                                  series_id=None if series_ids is None else series_ids.get(sym))
        except COMPUTE_ERRORS as exc:  # F-RULES-03: the engine raised
            res.skipped.append(sym)
            res.add(_find("F-RULES-03", sym, "SKIPPED", f"RULES {sym}: engine failed ({type(exc).__name__})",
                          error=type(exc).__name__))
            continue
        counts: list[tuple[int, int]] = []
        if out.writes:
            with conn.transaction():  # R-RULES-06 + R1 F11: every state and event of one symbol commit together, one transaction
                for w in out.writes:
                    save_rule_state(conn, w.state)
                    counts.append(ev.insert_events(conn, [w.event]) if w.event else (0, 0))
        for w, (ins, ign) in zip(out.writes, counts, strict=True):
            res.inserted += ins
            res.ignored += ign
            res.rows += 1
            tag = f"{sym}:{w.state.rule_id}"
            res.evaluated.append(tag)
            if w.seeded:
                res.seeded.append(tag)
            elif w.event:
                res.transitions.append((sym, w.state.rule_id, w.event.state_from or "", w.state.state))
            states[(sym, w.state.rule_id)] = w.state
        res.not_evaluable += [f"{sym}:{r}" for r in out.not_evaluable]
        for f in out.findings:
            res.add(f)
        if out.findings:
            res.skipped.append(sym)
        if out.waiting or any(f.failure_id == "F-RULES-02" for f in out.findings):
            res.retry = res.retry or recent
        if not out.findings:
            res.updated.append(sym)
    res.status = "OK" if not res.skipped else "DEGRADED"
    return res
