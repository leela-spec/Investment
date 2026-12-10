"""RULES wave 1 tests (rule-catalogue-full.md section 5, RUN-10a): RULE-MA200-SLOPE, RULE-MA200-WHIPSAW,
RULE-MA-CONTRACTION, RULE-STOCH-CROSS, RULE-LIQ-ADTV, RULE-LIQ-PRICE, RULE-DD-SYMBOL, RULE-SYM-ATR-ACCEL,
RULE-SYM-OVERLAP. Bars are the REAL yfinance fixtures (NVDA, SAP.DE, ^GDAXI). Every expected state comes from an
independent pandas/numpy calculation written in this file (no TA-Lib, no helper of `ipos.alerts.rules`); the thresholds
are the catalogue values written out here, not read from `rules.RULE_DEFAULTS` (except in the config test).
Per rule: state on the last bar, one event per transition, no state or event during warm-up, a re-run writes nothing."""

from __future__ import annotations

import re
from datetime import date
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest

from ipos.alerts import events as ev
from ipos.alerts import rules as rl
from tests.alerts.test_rules import (
    EARLIER, ENTRIES, NOW, RUN, SEED_BARS, SYMS, WAVE2, after_close, applicable, apply, count_earlier_states,
    evaluate, frame_of, load, old, only_wave2_findings, rule_events, seed_at, slow_k, weekly)

WAVE1 = rl.WAVE1_RULE_IDS
# the catalogue's "Emits on" column, written out independently of rules.EMIT_ONLY
EMITS = {"RULE-MA-CONTRACTION": {("NONE", "CONTRACTION")}, "RULE-MA200-WHIPSAW": {("CLEAR", "WHIPSAW")},
         "RULE-SYM-ATR-ACCEL": {("NORMAL", "EXPANDING")}}
CASES = [(r, s) for r in WAVE1 for s in SYMS if r in applicable(s)]
CASE_IDS = [f"{r}|{s}" for r, s in CASES]


# --- independent calculation (pandas/numpy only) ---------------------------------------------------------------------------
def pct_prev(x: pd.Series, window: int) -> pd.Series:
    """C7 by explicit loop: share of the previous `window` values (x_t excluded) that are <= x_t."""
    out = [np.nan] * len(x)
    v = x.to_numpy(float)
    for t in range(window, len(v)):
        prev = v[t - window:t]
        if not np.isnan(prev).any() and not np.isnan(v[t]):
            out[t] = sum(1 for p in prev if p <= v[t]) / window
    return pd.Series(out, index=x.index)


def wilder_atr(w: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = w.close.shift(1)
    tr = pd.concat([w.high - w.low, (w.high - prev).abs(), (w.low - prev).abs()], axis=1).max(axis=1)
    out = np.full(len(w), np.nan)
    a = tr.iloc[1:n + 1].mean()
    out[n] = a
    for i in range(n + 1, len(w)):
        a = (a * (n - 1) + tr.iloc[i]) / n
        out[i] = a
    return pd.Series(out, index=w.index)


def keep_previous(raw: pd.Series) -> pd.Series:
    """Equality keeps the stored state: an undecided value takes the previous state."""
    return raw.ffill()


def indep(rule: str, f: pd.DataFrame, **cfg) -> tuple[pd.Series, dict[str, pd.Series], str]:
    """(state per evaluation session, named values, 'daily'|'weekly') for one rule on the complete-bar frame `f`."""
    c = f.close
    ma50, ma200 = c.rolling(50).mean(), c.rolling(200).mean()
    if rule == "RULE-MA200-SLOPE":
        lag = ma200.shift(20)
        raw = pd.Series(np.where(ma200 > lag, "RISING", np.where(ma200 < lag, "FALLING", None)), index=f.index,
                        dtype=object).where(lag.notna())
        return keep_previous(raw), {"MA200": ma200, "MA200_LAG": lag}, "daily"
    if rule == "RULE-MA200-WHIPSAW":
        sg = np.sign(c - ma200)
        cross = pd.Series([np.nan] * len(f), index=f.index)
        for t in range(260 - 1, len(f)):  # sessions t-59..t each compared with the session before
            cross.iloc[t] = sum(1 for k in range(t - 59, t + 1) if sg.iloc[k] != sg.iloc[k - 1])
        dev = (c / ma200 - 1).abs()
        st = pd.Series(np.where((dev <= 0.02) & (cross >= 3), "WHIPSAW", "CLEAR"), index=f.index).where(cross.notna())
        return st, {"dev": dev, "crossings": cross, "MA200": ma200}, "daily"
    if rule == "RULE-MA-CONTRACTION":
        slope = (ma50 / ma50.shift(20) - 1).abs()
        rng = (f.high.rolling(20).max() - f.low.rolling(20).min()) / c
        ps, pr = pct_prev(slope, 200), pct_prev(rng, 200)
        st = pd.Series(np.where((ps <= 0.25) & (pr <= 0.25), "CONTRACTION", "NONE"), index=f.index).where(
            ps.notna() & pr.notna())
        return st, {"slope_pct": ps, "range_pct": pr}, "daily"
    if rule == "RULE-LIQ-ADTV":
        adtv = f.volume.rolling(20).mean().where(lambda s: s > 0)
        lim = cfg.get("adtv", 400000)
        return (pd.Series(np.where(adtv >= lim, "PASS", "FAIL"), index=f.index).where(adtv.notna()),
                {"ADTV": adtv, "ADV_USD": (c * f.volume).rolling(20).mean()}, "daily")
    if rule == "RULE-LIQ-PRICE":
        lim = cfg.get("price", 10.0)
        return pd.Series(np.where(c >= lim, "PASS", "FAIL"), index=f.index), {"close": c}, "daily"
    if rule == "RULE-DD-SYMBOL":
        peak = c.rolling(252).max()
        dd = 1 - c / peak
        st = pd.Series(np.where(dd >= 0.27, "DEFENSIVE", np.where(dd > 0.24, "RECOVERY",
                                                                  np.where(dd > 0.15, "CAUTION", "NORMAL"))),
                       index=f.index).where(dd.notna())
        return st, {"PEAK": peak, "DD": dd}, "daily"
    w = weekly(f)
    if rule == "RULE-STOCH-CROSS":
        k = slow_k(w)
        d = k.rolling(3).mean()
        raw = pd.Series(np.where(k > d, "K_ABOVE_D", np.where(k < d, "K_BELOW_D", None)), index=w.index,
                        dtype=object).where(d.notna())
        return keep_previous(raw), {"K": k, "D": d, "kmin": k.rolling(4).min(), "kmax": k.rolling(4).max()}, "weekly"
    if rule == "RULE-SYM-ATR-ACCEL":
        atr = wilder_atr(w)
        ratio = atr / atr.shift(4)
        st = pd.Series(np.where(ratio >= cfg.get("atr", 1.5), "EXPANDING", "NORMAL"), index=w.index).where(ratio.notna())
        return st, {"ATR14": atr, "ratio": ratio}, "weekly"
    if rule == "RULE-SYM-OVERLAP":
        wc = w.close
        ov = pd.Series([np.nan] * len(w), index=w.index)
        for t in range(15, len(w)):  # W = 16 weeks: C_t against C_{t-15}, path of the 15 steps in between
            path = sum(abs(wc.iloc[i] - wc.iloc[i - 1]) for i in range(t - 14, t + 1))
            ov.iloc[t] = 1 - abs(wc.iloc[t] - wc.iloc[t - 15]) / path
        st = pd.Series(np.where(ov >= 0.7, "HIGH", np.where(ov <= 0.35, "LOW", "MID")), index=w.index).where(
            ov.notna())
        return st, {"overlap": ov}, "weekly"
    raise KeyError(rule)


def at_or_before(ser: pd.Series, d: date):
    pts = [p for p in ser.index if p <= d]
    return pts[-1]


def transitions(ser: pd.Series, seed_d: date, dstar: date, rule: str) -> list[tuple[date, str, str]]:
    """(session, from, to) for every state change after the seed point, up to `dstar` (all changes, not only emitted)."""
    pts = [p for p in ser.index if p <= dstar]
    seed_pt = at_or_before(ser, seed_d)
    prev, out = ser[seed_pt], []
    for p in (q for q in pts if q > seed_pt):
        assert isinstance(ser[p], str), f"{rule} not evaluable after the seed at {p}"
        if ser[p] != prev:
            out.append((p, prev, ser[p]))
            prev = ser[p]
    return out


def emitted(rule: str, trs):
    return [t for t in trs if rule not in EMITS or (t[1], t[2]) in EMITS[rule]]


def done_frame(bs):
    return frame_of([b for b in bs if b.complete])


# --- structure ---------------------------------------------------------------------------------------------------------------------
def test_wave1_rules_are_registered_everywhere_with_matching_tables():
    assert len(WAVE1) == 9 and len(set(EARLIER)) == 13
    for r in rl.RULE_IDS:
        assert r in rl.TIMEFRAME and r in rl.INPUTS and r in rl.STATES
        assert rl.warmup(r) >= 1
    assert all(rl.validate_rule_id(r) == r for r in rl.RULE_IDS)  # R-CAT-10: the catalogue is the one id list


def test_warm_up_lengths_equal_the_first_valid_bar_of_the_independent_series(bars):
    f = done_frame(bars["NVDA"])
    for rule in WAVE1:
        ser, _, tf = indep(rule, f)
        first = ser.notna().to_numpy().argmax()
        assert first + 1 == rl.warmup(rule), (rule, first + 1, rl.warmup(rule))


# --- state on the last bar, cross-checked ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("rule,sym", CASES, ids=CASE_IDS)
def test_state_on_the_last_bar_matches_the_independent_calculation(bars, rule, sym):
    f = done_frame(bars[sym])
    dstar = f.index[-1]
    out = evaluate(sym, bars[sym], {}, NOW)
    assert out.findings == [] and all(w.event is None and w.seeded for w in out.writes)  # silent seed
    got = {w.state.rule_id: w.state for w in out.writes}[rule]
    ser, vals, tf = indep(rule, f)
    at = at_or_before(ser, dstar)
    assert got.state == ser[at] and got.last_session_date == at and got.state_since == at
    assert (tf == "daily") == (rl.TIMEFRAME[rule] == "daily")
    expect = {  # stored inputs (4 decimals) against the independent values
        "RULE-MA200-SLOPE": {"MA200": "MA200", "MA200_LAG": "MA200_LAG"},
        "RULE-MA200-WHIPSAW": {"MA200_DEV": "dev", "CROSSINGS": "crossings", "MA200": "MA200"},
        "RULE-MA-CONTRACTION": {"SLOPE_PCTILE": "slope_pct", "RANGE_PCTILE": "range_pct"},
        "RULE-STOCH-CROSS": {"STOCH_K": "K", "STOCH_D": "D", "K_MIN": "kmin", "K_MAX": "kmax"},
        "RULE-LIQ-ADTV": {"ADTV": "ADTV", "ADV_USD": "ADV_USD"},
        "RULE-LIQ-PRICE": {"close": "close"},
        "RULE-DD-SYMBOL": {"PEAK": "PEAK", "DD": "DD"},
        "RULE-SYM-ATR-ACCEL": {"ATR14": "ATR14", "ATR_RATIO": "ratio"},
        "RULE-SYM-OVERLAP": {"OVERLAP": "overlap"},
    }[rule]
    for name, key in expect.items():
        assert got.inputs[name] == pytest.approx(vals[key].loc[at], abs=1e-4, rel=1e-9), (rule, sym, name)


def test_liq_rules_are_not_evaluable_for_an_index_and_never_look_like_a_calm_state(bars):
    out = evaluate("^GDAXI", bars["^GDAXI"], {}, NOW)
    assert sorted(out.not_evaluable) == ["RULE-LIQ-ADTV", "RULE-LIQ-PRICE"]
    assert not {w.state.rule_id for w in out.writes} & rl.EQUITY_ONLY and out.findings == []
    assert applicable("^GDAXI") == set(EARLIER) - rl.EQUITY_ONLY


def test_zero_volume_is_no_data_not_a_fail(bars):
    from dataclasses import replace

    bs = [replace(b, volume=0) for b in bars["SAP.DE"]]
    out = evaluate("SAP.DE", bs, {}, NOW)
    assert "RULE-LIQ-ADTV" not in {w.state.rule_id for w in out.writes}
    assert [f.failure_id for f in out.findings] == ["F-RULES-03"] and "RULE-LIQ-ADTV" in out.findings[0].text


# --- one event per transition --------------------------------------------------------------------------------------------------------
def run_case(bars, rule, sym, **cfg):
    """Seed at the 300th bar, catch up to the newest bar; return (events of `rule`, expected emitted transitions, ser,
    vals, all transitions, writes of the rule)."""
    bs = bars[sym]
    states, seed_d = seed_at(sym, bs)
    out = evaluate(sym, bs, states, NOW)
    f = done_frame(bs)
    ser, vals, tf = indep(rule, f, **cfg)
    trs = transitions(ser, seed_d, f.index[-1], rule)
    events = [w.event for w in out.writes if w.event and w.event.subject_id == rule]
    writes = [w for w in out.writes if w.state.rule_id == rule]
    return events, emitted(rule, trs), ser, vals, trs, writes


@pytest.mark.parametrize("rule,sym", CASES, ids=CASE_IDS)
def test_one_event_per_transition_in_ascending_order(bars, rule, sym):
    events, want, ser, vals, trs, writes = run_case(bars, rule, sym)
    assert sorted((e.session_date, e.state_from, e.state_to) for e in events) == sorted(want)
    assert len(events) == len({(e.subject_id, e.state_to, e.session_date) for e in events})  # one per event key
    assert [w.state.last_session_date for w in writes] == sorted(w.state.last_session_date for w in writes)
    assert [(w.state.last_session_date, w.state.state) for w in writes if w.state.state_since == w.state.last_session_date
            ] == [(p, to) for p, _, to in trs]  # every state change is stored, emitted or silent
    f = done_frame(bars[sym])
    for e in events:
        assert e.family == "SYMBOL_RULE" and e.symbol == sym and e.source_ref == f"rules:{rule}" and e.observed_at == NOW
        assert e.price == pytest.approx(float(f.close.loc[e.session_date]))
        assert re.fullmatch(r"[^\r\n]+", e.text) and rule in e.text and sym in e.text
        assert not re.search(r"\b(buy|sell|reduce|add|stop|enter|exit|size)\b", e.text, re.I)
        assert not re.search(r"[_*`\[<>]", e.text)
        ev.validate(e)  # EVENTS accepts the context keys
    last = writes[-1].state if writes else None
    if last is not None:
        assert last.state == ser[at_or_before(ser, f.index[-1])]


def test_every_rule_has_a_real_transition_on_some_fixture_or_is_checked_with_a_changed_config(bars):
    """Rules that never change on the real fixtures are driven through the config table in the next tests."""
    seen = {}
    for rule, sym in CASES:
        seen[rule] = seen.get(rule, 0) + len(run_case(bars, rule, sym)[1])
    quiet = sorted(r for r, n in seen.items() if n == 0)
    assert set(quiet) <= {"RULE-LIQ-ADTV", "RULE-LIQ-PRICE", "RULE-MA-CONTRACTION", "RULE-MA200-WHIPSAW",
                          "RULE-DD-SYMBOL", "RULE-SYM-ATR-ACCEL"}, quiet
    assert sum(1 for n in seen.values() if n) >= 5


@pytest.mark.parametrize("rule,sym,key,cfgkey", [
    ("RULE-LIQ-ADTV", "SAP.DE", "adtv", "LIQ_ADTV_MIN"), ("RULE-LIQ-ADTV", "NVDA", "adtv", "LIQ_ADTV_MIN"),
    ("RULE-LIQ-PRICE", "NVDA", "price", "LIQ_PRICE_MIN"), ("RULE-LIQ-PRICE", "SAP.DE", "price", "LIQ_PRICE_MIN"),
])
def test_liq_rules_follow_the_config_table_and_emit_on_both_changes(bars, monkeypatch, rule, sym, key, cfgkey):
    f = done_frame(bars[sym])
    base = (f.volume.rolling(20).mean() if rule == "RULE-LIQ-ADTV" else f.close).iloc[SEED_BARS - 1:]
    limit = float(base.median())  # a threshold the real series crosses
    monkeypatch.setitem(rl.RULE_DEFAULTS, cfgkey, limit)
    events, want, ser, vals, trs, writes = run_case(bars, rule, sym, **{key: limit})
    assert len(want) >= 2, "the changed threshold must produce real transitions"
    assert {(a, b) for _, a, b in want} == {("PASS", "FAIL"), ("FAIL", "PASS")}  # either change emits
    assert sorted((e.session_date, e.state_from, e.state_to) for e in events) == sorted(want)
    assert all(f"{limit:.2f}" in e.text or f"{limit:.0f}" in e.text for e in events)  # the threshold is named


@pytest.mark.parametrize("rule,sym,cfgkey,value", [
    ("RULE-MA200-WHIPSAW", "^GDAXI", "WHIPSAW_MIN_CROSSINGS", 1), ("RULE-MA200-WHIPSAW", "NVDA", "WHIPSAW_NEAR_PCT", 0.10),
])
def test_whipsaw_follows_the_config_table(bars, monkeypatch, rule, sym, cfgkey, value):
    monkeypatch.setitem(rl.RULE_DEFAULTS, cfgkey, value)
    f = done_frame(bars[sym])
    c, ma = f.close, f.close.rolling(200).mean()
    ma200_cross = indep(rule, f)[1]["crossings"]
    near = (c / ma - 1).abs()
    min_x = 1 if cfgkey == "WHIPSAW_MIN_CROSSINGS" else 3
    lim = 0.02 if cfgkey == "WHIPSAW_MIN_CROSSINGS" else 0.10
    want_state = pd.Series(np.where((near <= lim) & (ma200_cross >= min_x), "WHIPSAW", "CLEAR"), index=f.index).where(
        ma200_cross.notna())
    states, seed_d = seed_at(sym, bars[sym])
    out = evaluate(sym, bars[sym], states, NOW)
    trs = transitions(want_state, seed_d, f.index[-1], rule)
    got = [(w.event.session_date, w.event.state_from, w.event.state_to) for w in out.writes
           if w.event and w.event.subject_id == rule]
    assert got == emitted(rule, trs) and len(trs) >= 2
    assert any(a == "WHIPSAW" for _, a, _ in trs) or got  # leaving WHIPSAW changes the state, silently


def test_atr_accel_follows_the_config_table_and_emits_only_on_entry_into_expanding(bars, monkeypatch):
    """No real fixture reaches 1.5 after the seed, so the threshold is lowered through the config table."""
    monkeypatch.setitem(rl.RULE_DEFAULTS, "ATR_ACCEL_THRESHOLD", 1.1)
    n_trs = n_emit = 0
    for sym in SYMS:
        events, want, ser, vals, trs, writes = run_case(bars, "RULE-SYM-ATR-ACCEL", sym, atr=1.1)
        n_trs, n_emit = n_trs + len(trs), n_emit + len(want)
        assert sorted((e.session_date, e.state_from, e.state_to) for e in events) == sorted(want)
        assert all(e.state_to == "EXPANDING" and "1.10" in e.text for e in events)
        assert all(e.context["atr_change_rate"] == pytest.approx(vals["ratio"].loc[e.session_date], abs=1e-4)
                   for e in events)
    assert n_emit >= 2 and n_trs > n_emit  # entries emit; the returns to NORMAL are stored silently


# --- pulse and one-way rules: silent changes are stored -----------------------------------------------------------------------------
def test_pulse_and_one_way_rules_store_silent_changes_without_an_event(bars):
    """Back-transitions of CONTRACTION, WHIPSAW and ATR-ACCEL update the state and emit nothing."""
    total_silent = 0
    for rule, sym in CASES:
        if rule not in EMITS:
            continue
        events, want, ser, vals, trs, writes = run_case(bars, rule, sym)
        silent = [t for t in trs if t not in want]
        total_silent += len(silent)
        stored = {(w.state.last_session_date, w.state.state) for w in writes if w.state.state_since == w.state.last_session_date}
        assert {(p, to) for p, _, to in silent} <= stored  # stored
        assert not {(e.session_date, e.state_to) for e in events} & {(p, to) for p, _, to in silent}  # not emitted
    assert total_silent >= 1


def test_ma_contraction_synthetic_percentile_boundary_is_inclusive():
    v = {"SLOPE_PCTILE": 0.25, "RANGE_PCTILE": 0.25}
    assert rl.classify("RULE-MA-CONTRACTION", v, None) == "CONTRACTION"
    assert rl.classify("RULE-MA-CONTRACTION", {**v, "RANGE_PCTILE": 0.26}, None) == "NONE"
    assert rl.classify("RULE-MA-CONTRACTION", {**v, "SLOPE_PCTILE": 0.26}, None) == "NONE"


def test_pctile_matches_the_loop_definition_on_a_real_series(bars):
    f = done_frame(bars["SAP.DE"])
    x = (f.close / f.close.shift(20) - 1).abs()
    pd.testing.assert_series_equal(rl.pctile(x, 200), pct_prev(x, 200))


def test_boundaries_follow_the_catalogue_wording():
    c = rl.classify
    assert c("RULE-MA200-SLOPE", {"MA200": 2.0, "MA200_LAG": 1.0}, None) == "RISING"
    assert c("RULE-MA200-SLOPE", {"MA200": 1.0, "MA200_LAG": 1.0}, "FALLING") == "FALLING"  # equality keeps the state
    assert c("RULE-MA200-SLOPE", {"MA200": 1.0, "MA200_LAG": 1.0}, None) is None
    w = {"MA200_DEV": 0.02, "CROSSINGS": 3}
    assert c("RULE-MA200-WHIPSAW", w, None) == "WHIPSAW"
    assert c("RULE-MA200-WHIPSAW", {**w, "CROSSINGS": 2}, None) == "CLEAR"
    assert c("RULE-MA200-WHIPSAW", {**w, "MA200_DEV": 0.0201}, None) == "CLEAR"
    assert c("RULE-STOCH-CROSS", {"STOCH_K": 50.0, "STOCH_D": 50.0}, "K_BELOW_D") == "K_BELOW_D"
    assert [c("RULE-LIQ-ADTV", {"ADTV": a}, None) for a in (400000.0, 399999.0)] == ["PASS", "FAIL"]
    assert [c("RULE-LIQ-PRICE", {"close": a}, None) for a in (10.0, 9.99)] == ["PASS", "FAIL"]
    dd = lambda x: c("RULE-DD-SYMBOL", {"DD": x}, None)  # noqa: E731
    assert [dd(x) for x in (0.0, 0.15, 0.1501, 0.24, 0.2401, 0.2699, 0.27, 0.45)] == [
        "NORMAL", "NORMAL", "CAUTION", "CAUTION", "RECOVERY", "RECOVERY", "DEFENSIVE", "DEFENSIVE"]
    assert [c("RULE-SYM-ATR-ACCEL", {"ATR_RATIO": x}, None) for x in (1.5, 1.4999)] == ["EXPANDING", "NORMAL"]
    assert [c("RULE-SYM-OVERLAP", {"OVERLAP": x}, None) for x in (0.7, 0.6999, 0.35, 0.3501)] == [
        "HIGH", "MID", "LOW", "MID"]


def test_stoch_cross_zone_qualifier_uses_a_four_week_window_and_a_five_point_margin():
    up = {"STOCH_K": 30.0, "STOCH_D": 28.0, "K_MIN": 25.0, "K_MAX": 90.0}
    assert rl.extra_context("RULE-STOCH-CROSS", "K_ABOVE_D", up)["zone_qualified"] is True
    assert rl.extra_context("RULE-STOCH-CROSS", "K_ABOVE_D", {**up, "K_MIN": 25.01})["zone_qualified"] is False
    dn = {"STOCH_K": 70.0, "STOCH_D": 72.0, "K_MIN": 10.0, "K_MAX": 75.0}
    assert rl.extra_context("RULE-STOCH-CROSS", "K_BELOW_D", dn)["zone_qualified"] is True
    assert rl.extra_context("RULE-STOCH-CROSS", "K_BELOW_D", {**dn, "K_MAX": 74.99})["zone_qualified"] is False


@pytest.mark.parametrize("sym", ["NVDA", "SAP.DE", "^GDAXI"])
def test_stoch_cross_events_carry_the_zone_qualifier_from_the_independent_window(bars, sym):
    events, want, ser, vals, trs, writes = run_case(bars, "RULE-STOCH-CROSS", sym)
    assert events
    for e in events:
        want_q = (vals["kmin"].loc[e.session_date] <= 25) if e.state_to == "K_ABOVE_D" else (
            vals["kmax"].loc[e.session_date] >= 75)
        assert e.context["zone_qualified"] is bool(want_q)
        assert e.context["STOCH_K"] == pytest.approx(vals["K"].loc[e.session_date], abs=0.006)
        if sym == rl.P["MKT_BENCHMARK"]:  # wave 3: the benchmark's own C8 regime tags its events (see test_rules_wave3.py)
            assert e.context["oscillator_bias"] == rl.OSCILLATOR_BIAS[e.context["market_regime"]]
        else:  # no regime series passed: no tag
            assert "oscillator_bias" not in e.context


@pytest.mark.parametrize("sym", ["NVDA", "SAP.DE", "^GDAXI"])
def test_dd_symbol_context_carries_drawdown_and_recovery_needed(bars, sym):
    events, want, ser, vals, trs, writes = run_case(bars, "RULE-DD-SYMBOL", sym)
    for e in events:
        dd = vals["DD"].loc[e.session_date]
        assert e.context["drawdown_pct"] == pytest.approx(dd * 100, abs=0.006)
        assert e.context["recovery_needed_pct"] == pytest.approx(dd / (1 - dd) * 100, abs=0.006)


def test_dd_symbol_has_real_transitions_and_names_the_thresholds(bars):
    n = 0
    for sym in SYMS:
        events, want, ser, vals, trs, writes = run_case(bars, "RULE-DD-SYMBOL", sym)
        n += len(events)
        for e in events:
            assert {"NORMAL": "15%", "CAUTION": "15%", "RECOVERY": "24%", "DEFENSIVE": "27%"}[e.state_to] in e.text
    assert n >= 20  # NVDA and SAP.DE each change drawdown state many times in the fixture


# --- texts -------------------------------------------------------------------------------------------------------------------------------
def test_every_wave1_template_names_rule_symbol_value_and_threshold_in_one_plain_sentence():
    v = {"close": 123.456, "MA200": 130.0, "MA200_LAG": 128.0, "MA200_DEV": 0.015, "CROSSINGS": 4,
         "SLOPE_PCTILE": 0.12, "RANGE_PCTILE": 0.2, "STOCH_K": 30.1, "STOCH_D": 28.0, "K_MIN": 20.0, "K_MAX": 60.0,
         "ADTV": 312000.0, "ADV_USD": 5e7, "PEAK": 150.0, "DD": 0.182, "ATR14": 1.8, "ATR_LAG": 1.11,
         "ATR_RATIO": 1.62, "OVERLAP": 0.81}
    must = {  # (value, threshold) substrings per rule
        "RULE-MA200-SLOPE": ["130.00", "128.00", "20 sessions"], "RULE-MA-CONTRACTION": ["0.12", "0.20", "0.25", "200"],
        "RULE-MA200-WHIPSAW": ["123.46", "130.00", "2.0%", "60 sessions", "4 crossings"],
        "RULE-STOCH-CROSS": ["30.10", "28.00"], "RULE-LIQ-ADTV": ["312000", "400000"],
        "RULE-LIQ-PRICE": ["123.46", "10.00"], "RULE-DD-SYMBOL": ["18.2%", "150.00"],
        "RULE-SYM-ATR-ACCEL": ["1.80", "1.62", "1.50", "4 weeks"], "RULE-SYM-OVERLAP": ["0.81", "0.70", "0.35"],
    }
    for rule in WAVE1:
        for state in rl.STATES[rule]:
            t = rl.rule_text(rule, state, v, "SAP.DE")
            assert t.startswith(f"{rule} SAP.DE:") and re.fullmatch(r"[^\r\n]+", t) and t.count(". ") == 0
            assert not re.search(r"\b(buy|sell|reduce|add|stop|enter|exit|size)\b", t, re.I)
            assert not re.search(r"[_*`\[<>]", t), t
    for rule, parts in must.items():
        text = " | ".join(rl.rule_text(rule, s, v, "SAP.DE") for s in rl.STATES[rule])
        for p in parts:
            assert p in text, (rule, p)


# --- warm-up ------------------------------------------------------------------------------------------------------------------------------
def test_no_state_and_no_event_before_enough_history_for_any_rule(bars):
    bs = bars["SAP.DE"]
    for n in (60, 219, 259, 269, SEED_BARS - 1):
        out = evaluate("SAP.DE", bs[:n], {}, after_close("SAP.DE", bs[n - 1].session_date))
        assert out.writes == [] and [f.failure_id for f in out.findings] == ["F-RULES-01"], n
        assert "RULE-MA-CONTRACTION" in out.findings[0].text


def test_stepping_through_the_warm_up_never_emits_before_the_seed_and_never_seeds_early(bars):
    for sym in SYMS:
        bs = bars[sym]
        states, evs = {}, []
        for i in range(150, len(bs), 9):
            out = evaluate(sym, bs[: i + 1], states, after_close(sym, bs[i].session_date))
            evs += [w.event for w in out.writes if w.event and w.event.subject_id in WAVE1]
            apply(states, out)
            if i + 1 < SEED_BARS:
                assert states == {} and out.writes == []
        seed_session = min(s.state_since for s in states.values())
        assert seed_session >= bs[SEED_BARS - 1].session_date
        assert all(e.session_date > seed_session for e in evs)
        assert {r for r in states} == applicable(sym)


# --- re-run ------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sym", ["NVDA", "SAP.DE", "^GDAXI"])
def test_a_rerun_on_identical_bars_writes_nothing(bars, sym):
    bs = bars[sym]
    states, _ = seed_at(sym, bs)
    first = evaluate(sym, bs, states, NOW)
    assert any(w.event for w in first.writes if w.state.rule_id in WAVE1) or sym == "NVDA"
    apply(states, first)
    again = evaluate(sym, bs, states, NOW)
    assert again.writes == [] and again.findings == first.findings


def test_postgres_run_inserts_one_event_per_wave1_transition_and_a_rerun_inserts_nothing(pg, bars):
    load(pg)
    seed_day = date(2026, 11, 19)
    t0 = max(after_close(s, seed_day) for s in SYMS)
    first = rl.run_rules(pg, ENTRIES, t0, RUN)
    assert first.inserted == 0 and only_wave2_findings(first)
    assert sorted(old(first.not_evaluable)) == ["^GDAXI:RULE-LIQ-ADTV", "^GDAXI:RULE-LIQ-PRICE"]
    counts = dict(pg.execute("SELECT rule_id, count(*) FROM rule_state GROUP BY rule_id").fetchall())
    assert set(EARLIER) <= set(counts)
    assert {r: counts[r] for r in WAVE1 if r in rl.EQUITY_ONLY} == {r: 2 for r in WAVE1 if r in rl.EQUITY_ONLY}
    assert all(counts[r] == 3 for r in EARLIER if r not in rl.EQUITY_ONLY)
    res = rl.run_rules(pg, ENTRIES, NOW, RUN)
    want = []
    for sym in SYMS:
        f = done_frame(bars[sym])
        for rule in WAVE1:
            if rule in applicable(sym):
                ser, _, _ = indep(rule, f)
                want += [(sym, rule, a, b) for _, a, b in emitted(rule, transitions(ser, seed_day, f.index[-1], rule))]
    got = [(s, r, a, b) for s, r, a, b, _, _ in rule_events(pg) if r in WAVE1]
    assert sorted(got) == sorted(want) and len(want) >= 5
    assert old(res.seeded) == [] and res.ignored == 0
    snap = pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, inputs FROM rule_state "
                      "ORDER BY 1, 2").fetchall()
    n_events = pg.execute("SELECT count(*) FROM events").fetchone()[0]
    rerun = rl.run_rules(pg, ENTRIES, NOW, uuid4())
    assert rerun.rows == 0 and rerun.inserted == 0 and rerun.ignored == 0 and rerun.transitions == []
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == n_events
    assert pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, inputs FROM rule_state "
                      "ORDER BY 1, 2").fetchall() == snap


def _state(rule_id, run_id=None):
    import uuid
    from datetime import date

    return rl.RuleState("X", rule_id, "S", date(2026, 12, 9), date(2026, 12, 9), {}, NOW, run_id or uuid.uuid4())


def test_rule_ids_are_validated_in_code_not_by_a_database_check_wave1(pg):
    for r in EARLIER:  # the four built rules and the nine of wave 1
        rl.save_rule_state(pg, _state(r))
    assert pg.execute("SELECT count(*) FROM rule_state").fetchone()[0] == len(set(EARLIER)) == 13
    with pytest.raises(ValueError, match="unknown rule id"):
        rl.save_rule_state(pg, _state("RULE-NOPE"))
    assert pg.execute("SELECT count(*) FROM rule_state WHERE rule_id = 'RULE-NOPE'").fetchone()[0] == 0
    assert pg.execute("SELECT count(*) FROM pg_constraint WHERE conname = 'rule_state_rule_id_check' AND conrelid = 'rule_state'::regclass").fetchone()[0] == 0


def test_no_wave1_state_or_event_carries_an_order_size_or_cash_field(bars):
    out = evaluate("NVDA", bars["NVDA"], seed_at("NVDA", bars["NVDA"])[0], NOW)
    forbidden = re.compile(r"position|holding|cash|broker|order|size|quantity|shares|amount|balance|stop", re.I)
    for w in out.writes:
        assert not any(forbidden.search(k) for k in w.state.inputs)
        if w.event:
            assert not any(forbidden.search(k) for k in w.event.context)
