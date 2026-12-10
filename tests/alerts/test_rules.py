"""RULES tests (T-RULES-01..08 style). Daily bars are the REAL yfinance fixtures (conftest) through the real PRICE
conversion; the expected states come from an independent pandas/numpy calculation written inside this file (no TA-Lib,
no code of `ipos.alerts.rules`). Nothing is invented: scenario tests pick real fixture sessions and real transitions.
Real-fixture facts the tests rely on (checked while writing): the last complete NVDA bar is 2026-12-08, the last SAP.DE
and ^GDAXI bar is 2026-12-09 (a Wednesday), so the newest week is partial; ^GDAXI crosses MA200 several times and
changes weekly zones in the 200 sessions after the 300th bar."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest

from ipos.alerts import events as ev
from ipos.alerts import ops, price
from ipos.alerts import rules as rl
from ipos.alerts.lineeval import bars_frame
from ipos.alerts.models import StepResult, UniverseEntry
from tests.alerts.conftest import NOW, SYMS, batch

UTC = timezone.utc
ENTRIES = [UniverseEntry(s, c, s, False) for s, c in SYMS.items()]
ENTRY = {e.symbol: e for e in ENTRIES}
BUILT = rl.BUILT_RULE_IDS  # the four rules of the first build; wave-1 rules are tested in test_rules_wave1.py
SEED_BARS = 300  # min_history_sessions: the first session that may hold a state is the 300th bar
RUN = uuid4()


WAVE2 = frozenset(rl.WAVE2_RULE_IDS)  # RUN-10b: tested in test_rules_wave2.py; their evaluability depends on the real structure
WAVE3 = frozenset(rl.WAVE3_RULE_IDS)  # RUN-10c: tested in test_rules_wave3.py; they depend on the benchmark regime and parents
LATER = WAVE2 | WAVE3  # the rules the earlier tests do not cover
EARLIER = tuple(r for r in rl.RULE_IDS if r not in LATER)  # the 13 rules of the first build and wave 1


def applicable(sym: str) -> set:
    """Every built or wave-1 rule that can hold a state for `sym`: indices are not evaluable for the equity-only LIQ
    rules. Wave-2 rules are excluded here: whether they hold a state depends on the real swing structure."""
    return {r for r in EARLIER if not (r in rl.EQUITY_ONLY and sym.startswith("^"))}


N_STATES = sum(len(applicable(s)) for s in SYMS)  # 13 rules per equity, 11 for the index: 37 stored states


def after_close(sym: str, d: date) -> datetime:
    """30 minutes after the exchange close of session `d` (past the 20-minute data delay)."""
    return price.calendar(ENTRY[sym].calendar).session_close(pd.Timestamp(d)).to_pydatetime() + timedelta(minutes=30)


def evaluate_all(sym, bs, states, now, **kw):
    """The complete outcome of `rl.evaluate_symbol`, wave-2 rules included."""
    return rl.evaluate_symbol(ENTRY[sym], bs, states, price.calendar(ENTRY[sym].calendar), now, RUN, **kw)


def evaluate(sym, bs, states, now, **kw):
    """The outcome as seen by the tests of the built and wave-1 rules: wave-2 writes, findings that concern only wave-2
    rules and wave-2 not-evaluable entries are removed (they have their own tests in test_rules_wave2.py)."""
    out = evaluate_all(sym, bs, states, now, **kw)
    out.writes = [w for w in out.writes if w.state.rule_id not in LATER]
    out.findings = [f for f in out.findings if not (f.failure_id == "F-RULES-03" and set(f.context["rules"]) <= LATER)]
    out.not_evaluable = [r for r in out.not_evaluable if r not in LATER]
    return out


def apply(states, out):
    for w in out.writes:
        states[w.state.rule_id] = w.state
    return states


# --- independent calculation (pandas/numpy only) -------------------------------------------------------------------------
def wilder_rsi(close: pd.Series, n: int = 14) -> pd.Series:
    c = close.to_numpy(float)
    d = np.diff(c)
    gain, loss = np.maximum(d, 0.0), np.maximum(-d, 0.0)
    out = np.full(len(c), np.nan)
    ag, al = gain[:n].mean(), loss[:n].mean()
    out[n] = 100 - 100 / (1 + ag / al)
    for i in range(n, len(d)):
        ag, al = (ag * (n - 1) + gain[i]) / n, (al * (n - 1) + loss[i]) / n
        out[i + 1] = 100 - 100 / (1 + ag / al)
    return pd.Series(out, index=close.index)


def slow_k(f: pd.DataFrame) -> pd.Series:
    raw = (f.close - f.low.rolling(14).min()) / (f.high.rolling(14).max() - f.low.rolling(14).min()) * 100
    return raw.rolling(3).mean()


def weekly(f: pd.DataFrame, include_partial: bool = False) -> pd.DataFrame:
    """ISO-week bars indexed by the week's last date in the data; the final week is partial unless it ends Friday."""
    key = pd.DatetimeIndex(f.index).to_period("W-SUN")
    g = f.groupby(key)
    w = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(), "close": g.close.last()})
    last = pd.Series(list(f.index), index=f.index).groupby(key).max()
    w.index = pd.Index(list(last))
    if not include_partial and list(f.index)[-1].weekday() < 4:
        w = w.iloc[:-1]  # newest week: Wednesday or earlier, no holiday in the fixture's last week
    return w


def state_series(f: pd.DataFrame) -> dict[str, pd.Series]:
    """Independent state per rule: daily rules by session date, weekly rules by the week's last session."""
    ma50, ma200 = f.close.rolling(50).mean(), f.close.rolling(200).mean()
    w = weekly(f)
    k, r = slow_k(w), wilder_rsi(w.close)
    st = {
        "RULE-MA200": pd.Series(np.where(f.close < ma200, "NEGATIVE", "POSITIVE"), index=f.index).where(ma200.notna()),
        "RULE-MA50-200": pd.Series(np.where(ma50 > ma200, "SUPPORTIVE", "WEAKER"), index=f.index).where(ma200.notna()),
        "RULE-STOCH-ZONE": pd.Series(np.where(k > 80, "OVERBOUGHT", np.where(k < 20, "OVERSOLD", "NEUTRAL")),
                                     index=w.index).where(k.notna()),
        "RULE-RSI-WEEKLY": pd.Series(np.where(r > 70, "ABOVE_70", np.where(r < 30, "BELOW_30", "BETWEEN")),
                                     index=w.index).where(r.notna()),
    }
    st["_ma50"], st["_ma200"], st["_k"], st["_r"] = ma50, ma200, k, r
    return st


def old(tags):
    """The "SYMBOL:RULE-ID" tags of the built and wave-1 rules."""
    return [t for t in tags if t.split(":", 1)[1] not in LATER]


def only_wave2_findings(res) -> bool:
    """True when every finding of a run concerns wave-2 rules only (their F-RULES-03 depends on the real structure)."""
    return all(f.failure_id == "F-RULES-03" and set(f.context["rules"]) <= LATER for f in res.findings)


def count_earlier_states(pg) -> int:
    return pg.execute("SELECT count(*) FROM rule_state WHERE rule_id <> ALL(%s)", (sorted(LATER),)).fetchone()[0]


def frame_of(bs) -> pd.DataFrame:
    return bars_frame(bs)


def expected_state(st, rule, dstar):
    ser = st[rule]
    return ser[[d for d in ser.index if d <= dstar][-1]], [d for d in ser.index if d <= dstar][-1]


def expected_transitions(st, seed_d, dstar):
    """(rule, session, from, to) for every change after the seed point, up to `dstar`."""
    out = []
    for rule in BUILT:
        ser = st[rule]
        pts = [d for d in ser.index if d <= dstar]
        seed_pt = seed_d if rl.TIMEFRAME[rule] == "daily" else [d for d in pts if d <= seed_d][-1]
        prev = ser[seed_pt]
        for p in (d for d in pts if d > seed_pt):
            if ser[p] != prev:
                out.append((rule, p, prev, ser[p]))
                prev = ser[p]
    return out


# --- T-RULES: each rule's state on the last fixture bar, cross-checked against pandas --------------------------------------
@pytest.mark.parametrize("sym", ["NVDA", "SAP.DE", "^GDAXI"])
def test_each_rule_state_on_the_last_fixture_bar_matches_the_independent_calculation(bars, sym):
    done = [b for b in bars[sym] if b.complete]
    dstar = done[-1].session_date  # 2026-12-08 for NVDA (the 12-09 bar is forming at fixture time), else 12-09
    assert dstar == (date(2026, 12, 8) if sym == "NVDA" else date(2026, 12, 9))
    out = evaluate(sym, bars[sym], {}, NOW)
    assert out.findings == [] and all(w.seeded and w.event is None for w in out.writes)  # R-RULES-05: silent seed
    got = {w.state.rule_id: w.state for w in out.writes}
    assert set(got) == applicable(sym)
    st = state_series(frame_of(done))
    for rule in BUILT:
        want, at = expected_state(st, rule, dstar)
        assert got[rule].state == want and got[rule].last_session_date == at and got[rule].state_since == at, rule
    f = frame_of(done)
    i = got["RULE-MA200"].inputs
    assert i["close"] == pytest.approx(f.close.iloc[-1], abs=1e-4) and i["MA200"] == pytest.approx(
        st["_ma200"].iloc[-1], abs=1e-4)  # inputs are stored with 4 decimals
    assert got["RULE-MA50-200"].inputs["MA50"] == pytest.approx(st["_ma50"].iloc[-1], abs=1e-4)
    wk_last = st["RULE-STOCH-ZONE"].index[-1]
    assert got["RULE-STOCH-ZONE"].inputs["STOCH_K"] == pytest.approx(st["_k"].loc[wk_last], abs=1e-4)
    assert got["RULE-RSI-WEEKLY"].inputs["RSI14"] == pytest.approx(st["_r"].loc[wk_last], abs=1e-4)
    assert got["RULE-RSI-WEEKLY"].last_session_date == date(2026, 12, 4)  # last completed week, Friday


def test_catalogue_boundaries_are_strict_and_equality_keeps_the_ma_cross_state():
    c = rl.classify
    assert c("RULE-MA200", {"close": 100.0, "MA200": 100.0}, None) == "POSITIVE"  # C >= MA200 (DF1, DF4)
    assert c("RULE-MA200", {"close": 99.99, "MA200": 100.0}, None) == "NEGATIVE"
    assert c("RULE-MA50-200", {"MA50": 1.0, "MA200": 1.0}, "WEAKER") == "WEAKER"
    assert c("RULE-MA50-200", {"MA50": 1.0, "MA200": 1.0}, None) is None
    assert [c("RULE-STOCH-ZONE", {"STOCH_K": k}, None) for k in (80.01, 80.0, 20.0, 19.99)] == [
        "OVERBOUGHT", "NEUTRAL", "NEUTRAL", "OVERSOLD"]
    assert [c("RULE-RSI-WEEKLY", {"RSI14": r}, None) for r in (70.01, 70.0, 30.0, 29.99)] == [
        "ABOVE_70", "BETWEEN", "BETWEEN", "BELOW_30"]


# --- T-RULES-01: one event per transition, in order ------------------------------------------------------------------------
def seed_at(sym, bs, n=SEED_BARS):
    """Seed all rules on the n-th bar (silently) and return (states, seed session)."""
    d = bs[n - 1].session_date
    out = evaluate(sym, bs[:n], {}, after_close(sym, d))
    assert all(w.event is None and w.seeded for w in out.writes) and {w.state.rule_id for w in out.writes} == applicable(sym)
    return apply({}, out), d


@pytest.mark.parametrize("sym", ["NVDA", "SAP.DE", "^GDAXI"])
def test_catch_up_emits_exactly_one_event_per_transition_in_ascending_order(bars, sym):
    bs = bars[sym]
    states, seed_d = seed_at(sym, bs)
    out = evaluate(sym, bs, states, NOW)
    done = [b for b in bs if b.complete]
    st = state_series(frame_of(done))
    want = expected_transitions(st, seed_d, done[-1].session_date)
    assert want, "the fixture must hold at least one transition for this symbol"
    events = [w.event for w in out.writes if w.event and w.event.subject_id in BUILT]
    assert sorted((e.subject_id, e.session_date, e.state_from, e.state_to) for e in events) == sorted(want)
    assert len(events) == len({(e.subject_id, e.state_to, e.session_date) for e in events})  # one per event key
    for rule in applicable(sym):  # R-RULES-09: ascending session order per rule
        seq = [w.state.last_session_date for w in out.writes if w.state.rule_id == rule]
        assert seq == sorted(seq) and len(set(seq)) == len(seq)
    close_of = {b.session_date: b.close for b in done}
    for e in events:
        assert e.family == "SYMBOL_RULE" and e.symbol == sym and e.source_ref == f"rules:{e.subject_id}"
        assert e.price == close_of[e.session_date] and e.observed_at == NOW
        assert set(e.context) - {"market_regime", "oscillator_bias"} <= {"close", "MA200", "RSI14", "ATR14"}  # C8 tags (wave 3)
        assert (e.level is not None) == (e.subject_id == "RULE-MA200")
        ev.validate(e)  # EVENTS accepts it
    last = {w.state.rule_id: w.state for w in out.writes}  # the final stored state is the state at the last bar
    for rule in BUILT:
        assert last[rule].state == expected_state(st, rule, done[-1].session_date)[0]


def test_state_since_is_the_session_of_the_last_change_and_unchanged_rules_keep_it(bars):
    bs = bars["^GDAXI"]
    states, seed_d = seed_at("^GDAXI", bs)
    seeded_since = {r: s.state_since for r, s in states.items()}  # daily: the seed session, weekly: its week's end
    out = evaluate("^GDAXI", bs, states, NOW)
    last = {w.state.rule_id: w.state for w in out.writes}
    changes = {}
    for w in out.writes:
        if w.event and w.state.rule_id in BUILT:
            changes[w.state.rule_id] = w.state.last_session_date
    for rule, s in ((r, s) for r, s in last.items() if r in BUILT):
        assert s.state_since == changes.get(rule, seeded_since[rule])  # the seed point when the rule never changed


def test_stepwise_daily_runs_equal_one_catch_up_run(bars):
    bs = bars["^GDAXI"]
    states, seed_d = seed_at("^GDAXI", bs)
    catch = [(w.event.subject_id, w.event.session_date, w.event.state_to)
             for w in evaluate("^GDAXI", bs, dict(states), NOW).writes if w.event and w.event.subject_id in BUILT]
    step = []
    for i in range(SEED_BARS, len(bs)):  # one run per session, as the service would see it
        d = bs[i].session_date
        out = evaluate("^GDAXI", bs[: i + 1], states, after_close("^GDAXI", d))
        step += [(w.event.subject_id, w.event.session_date, w.event.state_to) for w in out.writes
                 if w.event and w.event.subject_id in BUILT]
        apply(states, out)
        if i + 1 < len(bs):
            assert {w.state.rule_id for w in out.writes if w.state.rule_id in BUILT
                    and rl.TIMEFRAME[w.state.rule_id] == "daily"} == {"RULE-MA200", "RULE-MA50-200"}  # every session advances both daily cursors
    assert sorted(step) == sorted(catch) and len(step) > 4


# --- T-RULES-02: warm-up ------------------------------------------------------------------------------------------------------
def test_no_state_and_no_event_before_enough_history(bars):
    bs = bars["NVDA"]
    for n in (60, 199, 250, SEED_BARS - 1):
        out = evaluate("NVDA", bs[:n], {}, after_close("NVDA", bs[n - 1].session_date))
        assert out.writes == [], n
        assert [f.failure_id for f in out.findings] == ["F-RULES-01"] and "NVDA" in out.findings[0].text
    ok = evaluate("NVDA", bs[:SEED_BARS], {}, after_close("NVDA", bs[SEED_BARS - 1].session_date))
    assert {w.state.rule_id for w in ok.writes} == applicable("NVDA") and ok.findings == [] and all(w.event is None for w in ok.writes)  # control: 300 bars


def test_a_run_through_the_whole_warm_up_never_emits_an_event_before_the_seed(bars):
    bs = bars["^GDAXI"]
    states, events = {}, []
    for i in range(150, len(bs), 7):  # coarse stepping from deep inside the warm-up to the end
        out = evaluate("^GDAXI", bs[: i + 1], states, after_close("^GDAXI", bs[i].session_date))
        events += [w.event for w in out.writes if w.event]
        apply(states, out)
        if i + 1 < SEED_BARS:
            assert states == {} and out.writes == []
    seed_session = min(s.state_since for s in states.values())
    assert seed_session >= bs[SEED_BARS - 1].session_date
    assert all(e.session_date > seed_session for e in events)


# --- T-RULES-04: weekly rules and completed weeks only (R-RULES-07, DF3) ---------------------------------------------------------
def test_weekly_frame_excludes_the_partial_week_and_uses_group_max_as_the_last_session(bars):
    bs = [b for b in bars["SAP.DE"] if b.complete]
    f = frame_of(bs)
    cal = price.calendar("XETR")
    wk = rl.weekly_frame(f, cal, date(2026, 12, 9))  # Wednesday: Dec 7-9 is a partial week
    assert wk.index[-1] == date(2026, 12, 4)
    wk_fri = rl.weekly_frame(f[f.index <= date(2026, 12, 4)], cal, date(2026, 12, 4))
    pd.testing.assert_frame_equal(wk, wk_fri)  # the partial week changes nothing
    ref = weekly(f)
    assert list(wk.index) == list(ref.index) and np.allclose(wk.close.to_numpy(), ref.close.to_numpy())
    assert np.allclose(wk.open.to_numpy(), ref.open.to_numpy()) and np.allclose(wk.high.to_numpy(),
                                                                                  ref.high.to_numpy())
    with_partial = weekly(f, include_partial=True)
    assert with_partial.index[-1] == date(2026, 12, 9) and len(with_partial) == len(wk) + 1
    # Good Friday 2026-04-03: the week's last session is Thursday 04-02 (group maximum, not weekday 4)
    assert date(2026, 4, 2) in set(wk.index) and date(2026, 4, 3) not in set(wk.index)
    ends = rl.week_sessions(cal, date(2026, 3, 30), date(2026, 4, 1))  # range ends Wednesday; week must end Thursday
    assert ends["last"].iloc[-1] == pd.Timestamp("2026-04-02")


def test_a_partial_week_is_not_evaluated_and_its_value_is_not_used(bars):
    bs = bars["SAP.DE"]
    done = [b for b in bs if b.complete]
    st = state_series(frame_of(done))
    out = evaluate("SAP.DE", bs, {}, NOW)  # Wednesday 2026-12-09
    rsi = {w.state.rule_id: w for w in out.writes}["RULE-RSI-WEEKLY"]
    assert rsi.state.last_session_date == date(2026, 12, 4)
    partial = wilder_rsi(weekly(frame_of(done), include_partial=True).close).iloc[-1]
    assert rsi.state.inputs["RSI14"] == pytest.approx(st["_r"].iloc[-1], abs=1e-4)
    assert abs(partial - st["_r"].iloc[-1]) > 1e-3  # the test is sensitive: the partial week would change the value


def test_weekly_rules_wait_for_the_last_session_of_the_week_while_daily_rules_advance(bars):
    sym = "^GDAXI"
    bs = bars[sym]
    f = frame_of(bs)
    wk_last = list(weekly(f).index)
    friday = next(d for d in reversed(wk_last) if d.weekday() == 4 and d < date(2026, 12, 1))
    prev_friday = [d for d in wk_last if d < friday][-1]
    wed = friday - timedelta(days=2)
    idx = {b.session_date: i for i, b in enumerate(bs)}
    states = apply({}, evaluate(sym, bs[: idx[prev_friday] + 1], {}, after_close(sym, prev_friday)))
    assert {s.last_session_date for r, s in states.items() if rl.TIMEFRAME[r] == "weekly"} == {prev_friday}
    mid = evaluate(sym, bs[: idx[wed] + 1], dict(states), after_close(sym, wed))
    assert {w.state.rule_id for w in mid.writes if w.state.rule_id in BUILT} == {"RULE-MA200", "RULE-MA50-200"}
    assert all(rl.TIMEFRAME[w.state.rule_id] == "daily" for w in mid.writes)  # no weekly write on Wednesday
    assert all(w.event is None or rl.TIMEFRAME[w.event.subject_id] == "daily" for w in mid.writes)
    end = evaluate(sym, bs[: idx[friday] + 1], dict(states), after_close(sym, friday))
    weekly_writes = [w for w in end.writes if rl.TIMEFRAME[w.state.rule_id] == "weekly"]
    assert {w.state.rule_id for w in weekly_writes if w.state.rule_id in BUILT} == {"RULE-STOCH-ZONE",
                                                                                     "RULE-RSI-WEEKLY"}
    assert {w.state.last_session_date for w in weekly_writes} == {friday}  # evaluated on the week's last session


# --- T-RULES-06 / R-RULES-08: missing or incomplete bar -------------------------------------------------------------------------------
def test_incomplete_or_missing_bar_skips_the_session_and_keeps_the_cursor(bars):
    from dataclasses import replace

    bs = bars["SAP.DE"]
    states, seed_d = seed_at("SAP.DE", bs, 480)
    last = bs[-1]
    now = after_close("SAP.DE", last.session_date)
    cut = bs[:-1] + [replace(last, complete=False)]  # the newest bar is not complete
    out = evaluate("SAP.DE", cut, dict(states), now)
    assert [f.failure_id for f in out.findings] == ["F-RULES-02"]
    assert all(w.state.last_session_date < last.session_date for w in out.writes)  # the cursor does not pass the gap
    assert evaluate("SAP.DE", bs, dict(states), now).findings == []  # control: complete evaluates


def test_waiting_for_the_data_delay_is_reported_without_a_finding(bars):
    bs = bars["SAP.DE"]
    d = bs[-1].session_date
    close = price.calendar("XETR").session_close(pd.Timestamp(d)).to_pydatetime()
    out = evaluate("SAP.DE", bs[:-1], {}, close + timedelta(minutes=5))  # inside the 20-minute allowance
    assert out.waiting and out.findings == []
    assert not evaluate("SAP.DE", bs, {}, close + timedelta(minutes=30)).waiting


# --- T-RULES-07: texts -------------------------------------------------------------------------------------------------------------------
def test_every_template_is_one_line_without_action_words_or_markdown():
    v = {"close": 123.456, "MA200": 130.0, "MA50": 140.0, "STOCH_K": 85.5, "RSI14": 71.25}
    want = {
        ("RULE-MA200", "NEGATIVE"): "MA200 filter negative: close 123.46 below MA200 130.00",
        ("RULE-MA200", "POSITIVE"): "MA200 filter positive: close 123.46 at or above MA200 130.00",
        ("RULE-MA50-200", "SUPPORTIVE"): "MA50 140.00 above MA200 130.00",
        ("RULE-MA50-200", "WEAKER"): "MA50 140.00 below MA200 130.00",
        ("RULE-STOCH-ZONE", "OVERBOUGHT"): "Weekly stochastic K 85.50 above 80 (overbought zone)",
        ("RULE-STOCH-ZONE", "OVERSOLD"): "Weekly stochastic K 85.50 below 20 (oversold zone)",
        ("RULE-STOCH-ZONE", "NEUTRAL"): "Weekly stochastic K 85.50 back between 20 and 80",
        ("RULE-RSI-WEEKLY", "ABOVE_70"): "Weekly RSI14 71.25 above 70 (Power Zone: momentum confirmation)",
        ("RULE-RSI-WEEKLY", "BELOW_30"): "Weekly RSI14 71.25 below 30 (oversold zone)",
        ("RULE-RSI-WEEKLY", "BETWEEN"): "Weekly RSI14 71.25 back between 30 and 70",
    }
    assert {(r, s) for r in BUILT for s in rl.STATES[r]} == set(want)
    for (rule, state), text in want.items():
        got = rl.rule_text(rule, state, v)
        assert got == text
        assert not re.search(r"\b(buy|sell|reduce|add|stop)\b", got, re.I) and not re.search(r"[_*`\[\r\n]", got)


# --- Postgres: write, idempotency, seed-only, the OPS hook ---------------------------------------------------------------------------
def load(pg_conn):
    pg_conn.execute("SELECT 1")
    out, _ = price.collect_bars(ENTRIES, "1d", batch("1d"), "", NOW)
    price.upsert_bars(pg_conn, out)


def rule_events(pg):
    return pg.execute("SELECT symbol, subject_id, state_from, state_to, text, context FROM events "
                      "WHERE family = 'SYMBOL_RULE' ORDER BY symbol, subject_id, observed_at, event_id").fetchall()


def test_run_seeds_silently_then_emits_one_event_per_transition_and_a_rerun_inserts_nothing(pg, bars):
    load(pg)
    seed_day = date(2026, 11, 19)
    t0 = max(after_close(s, seed_day) for s in SYMS)
    first = rl.run_rules(pg, ENTRIES, t0, RUN)
    assert first.inserted == 0 and first.transitions == [] and len(old(first.seeded)) == N_STATES
    assert only_wave2_findings(first) and count_earlier_states(pg) == N_STATES and rule_events(pg) == []
    again0 = rl.run_rules(pg, ENTRIES, t0, RUN)  # R-RULES-10: same D again
    assert again0.rows == 0 and again0.inserted == 0 and again0.seeded == []  # nothing new, wave 2 included

    res = rl.run_rules(pg, ENTRIES, NOW, RUN)
    want = []
    for sym in SYMS:
        done = [b for b in bars[sym] if b.complete]
        want += [(sym,) + t for t in expected_transitions(state_series(frame_of(done)), seed_day,
                                                          done[-1].session_date)]
    assert len(want) >= 8
    got_all = rule_events(pg)
    assert res.inserted == len(got_all) >= len(want) and res.ignored == 0 and old(res.seeded) == []
    got = [g for g in got_all if g[1] in BUILT]  # the wave-1 events are checked in test_rules_wave1.py
    assert sorted((s, r, a, b) for s, r, a, b, _, _ in got) == sorted((s, r, a, b) for s, r, _, a, b in want)
    assert all(re.fullmatch(r"[^\r\n]+", text) for *_, text, _ in got_all)
    snap = pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, updated_at FROM rule_state "
                      "ORDER BY 1, 2").fetchall()
    rerun = rl.run_rules(pg, ENTRIES, NOW, uuid4())
    assert rerun.rows == 0 and rerun.inserted == 0 and rerun.ignored == 0 and rerun.transitions == []
    assert len(rule_events(pg)) == len(got_all)
    assert pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, updated_at FROM rule_state "
                      "ORDER BY 1, 2").fetchall() == snap  # no row written
    states = rl.load_rule_states(pg)
    for sym in SYMS:
        done = [b for b in bars[sym] if b.complete]
        st = state_series(frame_of(done))
        assert {r for (s_, r) in states if s_ == sym and r not in LATER} == applicable(sym)
        for rule in BUILT:
            assert states[(sym, rule)].state == expected_state(st, rule, done[-1].session_date)[0]


def test_seed_only_seeds_rules_without_a_state_and_never_emits(pg, bars):
    load(pg)
    t0 = after_close("NVDA", date(2026, 11, 19))
    rl.run_rules(pg, ENTRIES[:1], t0, RUN)  # NVDA is seeded at an older session
    res = rl.run_rules(pg, ENTRIES, NOW, RUN, seed_only=True)
    assert res.inserted == 0 and rule_events(pg) == []
    assert sorted(old(res.seeded)) == sorted(f"{s}:{r}" for s in ("SAP.DE", "^GDAXI") for r in applicable(s))
    nvda = rl.load_rule_states(pg, ["NVDA"])
    assert {s.last_session_date for s in nvda.values() if rl.TIMEFRAME[s.rule_id] == "daily"} == {date(2026, 11, 19)}
    assert rl.run_rules(pg, ENTRIES, NOW, RUN, seed_only=True).rows == 0
    normal = rl.run_rules(pg, ENTRIES, NOW, RUN)  # a normal run now evaluates NVDA's pending sessions
    assert any(t[0] == "NVDA" for t in normal.transitions) or normal.rows > 0


def test_stale_symbols_are_skipped_untouched(pg):
    load(pg)
    res = rl.run_rules(pg, ENTRIES, NOW, RUN, stale=["NVDA"])
    assert "NVDA" in res.skipped and not any(t.startswith("NVDA:") for t in res.seeded)
    assert len(old(res.seeded)) == len(applicable("SAP.DE")) + len(applicable("^GDAXI"))


def test_rule_state_has_no_holdings_order_or_cash_column(pg):
    cols = [r[0] for r in pg.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'rule_state' "
                                     "AND table_schema = current_schema()").fetchall()]
    assert sorted(cols) == sorted(["symbol", "rule_id", "state", "state_since", "last_session_date", "inputs",
                                   "updated_at", "run_id"])


def test_ops_calls_rules_in_the_after_close_slot_and_a_waiting_result_keeps_the_slot_open(pg, tmp_path, monkeypatch):
    import psycopg

    from tests.alerts import conftest as c
    from tests.alerts.test_ops import at, make_ctx, runs

    monkeypatch.setattr(ops, "stale_items", lambda *a, **k: [])  # this test is about RULES, not 1h staleness
    env = c._pg_env()
    lock = psycopg.connect(host=c._pg_host(env), port=int(env["DB_PORT"]), dbname=env["DB_DATABASE"],
                           user=env["DB_USERNAME"], password=env["DB_PASSWORD"], autocommit=True, connect_timeout=5)
    try:
        load(pg)
        ctx, calls = make_ctx(tmp_path)
        seen: list = []

        def step(conn, entries, now, run_id, stale):
            seen.append(now)
            return rl.run_rules(conn, list(entries), now, run_id, stale)

        ctx.steps.rules = step
        slot = at(2026, 12, 4, 21, 5)  # Friday: Nasdaq closed 21:00Z, the XETR close was 16:30Z
        rec = ops.run_hourly(ctx, pg, lock, slot, slot, at(2026, 12, 4, 16, 0))
        assert seen == [slot] and rec.rules_ran is False  # NVDA's daily bar is inside the 20-minute delay: retry
        assert pg.execute("SELECT rules_ran FROM runs").fetchone()[0] is False
        later = at(2026, 12, 4, 22, 5)  # the catch-up slot (R-OPS-03 c)
        assert ops.decide_slot(later, ["XETR", "XNAS"], at(2026, 12, 4, 16, 0), True).rules_due
        rec2 = ops.run_hourly(ctx, pg, lock, later, later, at(2026, 12, 4, 16, 0))
        assert len(seen) == 2 and rec2.rules_ran is True and set(rec2.failure_ids) <= {"F-RULES-03"}  # only wave 2 can lack a structure
        done = count_earlier_states(pg)
        assert done == N_STATES
        assert pg.execute("SELECT count(*) FROM events WHERE family = 'SYMBOL_RULE' AND subject_id <> ALL(%s)",
                          (sorted(LATER),)).fetchone()[0] == 0  # seed (a real wave-2 structure change of NVDA's week is allowed)
        assert [s for _, s, *_ in runs(pg)][-1] in ("SUPPRESSED", "DEGRADED", "SKIPPED")
    finally:
        lock.close()


def test_default_steps_install_the_rules_step():
    assert ops.default_steps({"TELEGRAM_BOT_TOKEN": ""}).rules is not None
    from ipos.alerts import migrate

    assert "CREATE TABLE IF NOT EXISTS rule_state" in "".join(m.sql for m in migrate.load_migrations())


def test_rules_step_result_is_a_step_result():
    res = rl.RulesResult("RULES")
    assert isinstance(res, StepResult) and res.retry is False and res.status == "OK"
