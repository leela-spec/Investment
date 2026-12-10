"""RULES wave 2 tests (rule-catalogue-full.md section 5, RUN-10b): RULE-TREND-STRUCT, RULE-TREND-BREAK, RULE-SYM-RETRACE,
RULE-VOL-BREAKOUT, RULE-VOL-IMPULSE, RULE-TRL-RELHILO, RULE-TRL-DON14, RULE-TRL-DON10, RULE-TRL-POLICY. Bars are the REAL
yfinance fixtures (NVDA, SAP.DE, ^GDAXI). Every expected state comes from an independent calculation written in this
file (pandas/numpy; no TA-Lib, no helper of `ipos.alerts.rules`): the pivots are recomputed from the truncated series
`bars[:t+1]` for every week t, so the test also proves causality (R-CAT-05). Thresholds are the catalogue values written
out here, not read from `rules.RULE_DEFAULTS` (except in the config tests).
Per rule: state on the last bar, one event per transition, no state or event during warm-up, a re-run writes nothing."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import date
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest

from ipos.alerts import events as ev
from ipos.alerts import rules as rl
from tests.alerts.test_rules import (
    ENTRIES, NOW, RUN, SEED_BARS, SYMS, WAVE2, after_close, apply, evaluate_all, frame_of, load, rule_events)

RULES8 = ("RULE-TREND-STRUCT", "RULE-TREND-BREAK", "RULE-SYM-RETRACE", "RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE",
          "RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10")  # POLICY needs the regime hook: tested separately
CASES = [(r, s) for r in RULES8 for s in SYMS]
CASE_IDS = [f"{r}|{s}" for r, s in CASES]
FORBIDDEN_TEXT = re.compile(r"\b(buy|sell|reduce|add|stop|enter|exit|size)\b", re.I)


# --- independent calculation ------------------------------------------------------------------------------------------
def vweekly(f: pd.DataFrame) -> pd.DataFrame:
    """Completed ISO weeks indexed by the week's last session; the fixtures end on a Tuesday/Wednesday (partial week)."""
    key = pd.DatetimeIndex(f.index).to_period("W-SUN")
    g = f.groupby(key)
    w = pd.DataFrame({"high": g.high.max(), "low": g.low.min(), "close": g.close.last(), "volume": g.volume.sum()})
    last = pd.Series(list(f.index), index=f.index).groupby(key).max()
    w.index = pd.Index(list(last))
    if list(f.index)[-1].weekday() < 4:
        w = w.iloc[:-1]
    return w


def pivots(h, l, L=1, R=1):
    """Alternated pivots (type, index, price) of the arrays as given: only bars with R later bars qualify."""
    raw = []
    for i in range(L, len(h) - R):
        ph = h[i] > max(h[i - L:i]) and h[i] >= max(h[i + 1:i + 1 + R])
        pl = l[i] < min(l[i - L:i]) and l[i] <= min(l[i + 1:i + 1 + R])
        if ph != pl:
            raw.append(("H", i, float(h[i])) if ph else ("L", i, float(l[i])))
    out = []
    for p in raw:
        if out and out[-1][0] == p[0]:
            if (p[2] > out[-1][2]) if p[0] == "H" else (p[2] < out[-1][2]):
                out[-1] = p
        else:
            out.append(p)
    return out


def last_of(pk, kind):
    xs = [p[2] for p in pk if p[0] == kind]
    return xs[-1] if xs else None


def structure(pk) -> int:
    hs = [p[2] for p in pk if p[0] == "H"][-3:]
    ls = [p[2] for p in pk if p[0] == "L"][-3:]
    if len(hs) < 3 or len(ls) < 2:
        return 0
    hh = sum(1 for a, b in zip(hs, hs[1:]) if b > a)
    lh = sum(1 for a, b in zip(hs, hs[1:]) if b < a)
    hl = sum(1 for a, b in zip(ls, ls[1:]) if b > a)
    ll = sum(1 for a, b in zip(ls, ls[1:]) if b < a)
    return 1 if hh >= 2 and hl >= 1 else -1 if ll >= 2 and lh >= 1 else 0


class Tab:
    """Per completed week t: everything the wave-2 rules read, recomputed from the series truncated at t (or t-1)."""

    def __init__(self, f: pd.DataFrame, n_don=(14, 10)):
        w = vweekly(f)
        self.dates = list(w.index)
        self.n = len(w)
        self.h, self.l, self.c, self.v = (w[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
        self.pk = [pivots(self.h[:t + 1], self.l[:t + 1]) for t in range(self.n)]  # confirmed at or before t
        self.pb = [pivots(self.h[:t], self.l[:t]) for t in range(self.n)]  # confirmed at or before t-1
        self.struct = [structure(p) for p in self.pk]
        self.lsh = [last_of(p, "H") for p in self.pb]
        self.lsl = [last_of(p, "L") for p in self.pb]
        self.n_don = n_don

    def usable(self, t):
        return t >= 20 and bool((self.v[t - 20:t + 1] > 0).all())

    def rvol(self, t):
        return self.v[t] / self.v[t - 20:t].mean() if self.usable(t) else None

    def don(self, t, n):  # (low_t, high_t, low_{t-1}, high_{t-1}) or None
        if t < n:
            return None
        return (self.l[t - n + 1:t + 1].min(), self.h[t - n + 1:t + 1].max(), self.l[t - n:t].min(), self.h[t - n:t].max())

    def orient(self, t):
        return "LONG" if self.struct[t] > 0 else "SHORT" if self.struct[t] < 0 else None


def retrace(tab, t):
    pk = tab.pk[t]
    if len(pk) < 2 or pk[-1][2] == pk[-2][2]:
        return None
    return abs(tab.c[t] - pk[-1][2]) / abs(pk[-1][2] - pk[-2][2])


def impulse(tab, t):
    pk = tab.pk[t]
    if tab.struct[t] == 0 or len(pk) < 3 or not tab.usable(t):
        return None
    legs = []
    for a, b in ((pk[-3], pk[-2]), (pk[-2], pk[-1])):
        legs.append((a[0] == "L", tab.v[a[1] + 1:b[1] + 1].mean()))
    up = tab.struct[t] > 0
    imp = [m for is_up, m in legs if is_up == up][0]
    cor = [m for is_up, m in legs if is_up != up][0]
    return imp / cor


def sim_break(tab, start):
    """TREND-BREAK machine: {t: (state, transition, direction, side)} from the seed week `start`."""
    s = tab.struct[start]
    state = "UPTREND" if s > 0 else "DOWNTREND" if s < 0 else "NO_STRUCTURE"
    out = {start: (state, None, None, {})}
    pbd = hs = ls = bw = None
    for t in range(start + 1, tab.n):
        c, s, lsh, lsl = tab.c[t], tab.struct[t], tab.lsh[t], tab.lsl[t]
        new, tr, d = state, None, None
        if state == "UPTREND" and lsl is not None and c < lsl:
            new, tr, d, pbd, bw, ls, hs = "TRENDLESS", "BREAK", "UP", "UP", t, lsl, lsh
        elif state == "DOWNTREND" and lsh is not None and c > lsh:
            new, tr, d, pbd, bw, ls, hs = "TRENDLESS", "BREAK", "DOWN", "DOWN", t, lsl, lsh
        elif state in ("TRENDLESS", "RANGE"):
            if pbd == "UP" and hs is not None and c > hs:
                new, tr, d = "UPTREND", "RESUME_OLD", "UP"
            elif pbd == "DOWN" and ls is not None and c < ls:
                new, tr, d = "DOWNTREND", "RESUME_OLD", "DOWN"
            elif (pbd == "UP" and s < 0) or (pbd == "DOWN" and s > 0):
                new, tr, d = ("UPTREND", "COUNTERTREND", "UP") if s > 0 else ("DOWNTREND", "COUNTERTREND", "DOWN")
            elif state == "TRENDLESS" and t - bw >= 12:
                new, tr = "RANGE", "RANGE"
        elif state == "NO_STRUCTURE" and s != 0:
            new, tr, d = ("UPTREND", "TREND_FORMED", "UP") if s > 0 else ("DOWNTREND", "TREND_FORMED", "DOWN")
        side = {} if pbd is None else {"pre_break_dir": pbd, "break_week": tab.dates[bw].isoformat(),
                                       "H_star": hs, "L_star": ls}
        out[t] = (new, tr, d, side)
        state = new
    return out


def sim_relhilo(tab, start, breaks):
    """{t: dict(state, level, prev, silent, orientation)} for the weeks the rule is evaluable, from `start`."""
    out, last_t, o_prev, ratchet = {}, None, None, None
    for t in range(start, tab.n):
        o = tab.orient(t)
        cand = None if o is None else (tab.lsl[t] if o == "LONG" else tab.lsh[t])
        if cand is None:
            continue
        c = tab.c[t]
        first = last_t is None
        reseed = first or o != o_prev or last_t != t - 1
        prev = cand if reseed else ratchet
        level = cand if (reseed or t in breaks) else (max(prev, cand) if o == "LONG" else min(prev, cand))
        breached = c < prev if o == "LONG" else c > prev
        out[t] = dict(state="BREACHED" if breached else "HOLDING", level=level, prev=prev,
                      silent=reseed and not first, orientation=o)
        ratchet, o_prev, last_t = level, o, t
    return out


def sim_don(tab, start, n):
    out, o_prev = {}, None
    for t in range(start, tab.n):
        o, d = tab.orient(t), tab.don(t, n)
        if o is None or d is None:
            continue
        lo, hi, lo_p, hi_p = d
        level, prev = (lo, lo_p) if o == "LONG" else (hi, hi_p)
        breached = tab.c[t] < prev if o == "LONG" else tab.c[t] > prev
        out[t] = dict(state="BREACHED" if breached else "HOLDING", level=level, prev=prev,
                      silent=o_prev is not None and o != o_prev, orientation=o)
        o_prev = o
    return out


def done_frame(bs):
    return frame_of([b for b in bs if b.complete])


def seed_index(tab, d):
    """Index of the last completed week whose last session is on or before `d` (the evaluation point of a seed)."""
    return max(i for i, x in enumerate(tab.dates) if x <= d)


def expected(rule, tab, start):
    """(per-week dict of states for the evaluable weeks from `start`, extras per week) for one rule."""
    st, extra = {}, {}
    for t in range(start, tab.n):
        if rule == "RULE-TREND-STRUCT":
            st[t] = {1: "UP", -1: "DOWN", 0: "NONE"}[tab.struct[t]]
        elif rule == "RULE-SYM-RETRACE":
            r = retrace(tab, t)
            if r is not None:
                st[t], extra[t] = ("IN_BAND" if 0.8 <= r <= 1.0 else "OUT_BAND"), {"retracement_ratio": r}
        elif rule == "RULE-VOL-BREAKOUT":
            rv = tab.rvol(t)
            if rv is None or t < 1:
                continue
            c, p = tab.c[t], tab.c[t - 1]
            up = tab.lsh[t] is not None and c > tab.lsh[t] and p <= tab.lsh[t]
            dn = tab.lsl[t] is not None and c < tab.lsl[t] and p >= tab.lsl[t]
            if not (up or dn):
                st[t] = "NONE"
            else:
                st[t] = "CONFIRMED" if rv >= 1.5 else "WEAK" if rv < 1.0 else "UNRATED"
                extra[t] = {"direction": "UP" if up else "DOWN", "rvol": rv, "level": tab.lsh[t] if up else tab.lsl[t]}
        elif rule == "RULE-VOL-IMPULSE":
            r = impulse(tab, t)
            if r is not None:
                st[t] = "FAVORS_IMPULSE" if r >= 1.5 else "FAVORS_CORRECTION" if r <= 1 / 1.5 else "BALANCED"
                extra[t] = {"impulse_volume_ratio": r}
    return st, extra


def plan(rule, tab, seed_t):
    """The writes a seed at week `seed_t` followed by a catch-up to the last week must produce, and the events.
    Returns (list of (t, state, silent, side-or-extras), list of events (t, from, to, extras))."""
    T = tab.n - 1
    silent: dict[int, bool] = {}
    extras: dict[int, dict] = {}
    if rule == "RULE-TREND-BREAK":
        sim = sim_break(tab, seed_t)
        st = {t: v[0] for t, v in sim.items()}
        extras = {t: {"transition": v[1], "direction": v[2], **v[3]} for t, v in sim.items()}
        start = seed_t
    elif rule in ("RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10"):
        evaluable_seed = tab.orient(seed_t) is not None and (
            (tab.lsl if tab.orient(seed_t) == "LONG" else tab.lsh)[seed_t] is not None if rule == "RULE-TRL-RELHILO"
            else tab.don(seed_t, 14 if rule == "RULE-TRL-DON14" else 10) is not None)
        start = seed_t if evaluable_seed else T
        if rule == "RULE-TRL-RELHILO":
            tb = sim_break(tab, seed_t)
            sim = sim_relhilo(tab, start, {t for t, v in tb.items() if v[1] == "BREAK"})
        else:
            sim = sim_don(tab, start, 14 if rule == "RULE-TRL-DON14" else 10)
        st = {t: v["state"] for t, v in sim.items()}
        silent = {t: v["silent"] for t, v in sim.items()}
        extras = sim
    else:
        st, extras = expected(rule, tab, seed_t)
        if seed_t not in st:  # not evaluable at the seed: no state, the newest week seeds later (no replay)
            st, extras = expected(rule, tab, T)
            st = {t: s for t, s in st.items() if t == T}
        start = min(st) if st else T
    writes = [(t, st[t], silent.get(t, False), extras.get(t, {})) for t in sorted(st) if t >= start]
    events, prev = [], None
    for t, s, sil, ex in writes:
        if prev is not None and not sil:
            if rule == "RULE-VOL-BREAKOUT":
                fire = s != "NONE"
            elif rule.startswith("RULE-TRL"):
                fire = (prev, s) == ("HOLDING", "BREACHED")
            else:
                fire = s != prev
            if fire:
                events.append((t, prev, s, ex))
        prev = s
    return writes, events


def at_seed(bs, sym):
    d = bs[SEED_BARS - 1].session_date
    return d, after_close(sym, d)


def run_case(bars, sym, rule):
    bs = bars[sym]
    d, t0 = at_seed(bs, sym)
    out0 = evaluate_all(sym, bs[:SEED_BARS], {}, t0)
    states = apply({}, out0)
    out1 = evaluate_all(sym, bs, states, NOW)
    tab = Tab(done_frame(bs))
    return out0, out1, tab, seed_index(tab, d)


def rule_writes(out, rule):
    return [w for w in out.writes if w.state.rule_id == rule]


# --- structure ---------------------------------------------------------------------------------------------------------
def test_wave2_rules_are_registered_everywhere_with_matching_tables():
    assert len(rl.WAVE2_RULE_IDS) == 9 and len(set(rl.RULE_IDS)) == 37  # 22 of waves 0 to 2 + 15 of wave 3
    for r in rl.WAVE2_RULE_IDS:
        assert r in rl.TIMEFRAME and r in rl.INPUTS and r in rl.STATES and rl.TIMEFRAME[r] == "weekly"
        assert rl.warmup(r) >= 1
    assert all(rl.validate_rule_id(r) == r for r in rl.RULE_IDS)  # R-CAT-10: the catalogue is the one id list
    assert rl.RULE_IDS.index("RULE-TREND-BREAK") < rl.RULE_IDS.index("RULE-TRL-RELHILO")  # parents first
    assert rl.RULE_IDS.index("RULE-TREND-BREAK") < rl.RULE_IDS.index("RULE-TRL-POLICY")
    assert {r: rl.STATES[r] for r in rl.WAVE2_RULE_IDS}["RULE-TRL-POLICY"] == ("REL_HILO", "DONCHIAN_14", "DONCHIAN_10",
                                                                                 "NONE")


def test_default_config_table_holds_the_catalogue_values_by_name():
    p = rl.RULE_DEFAULTS
    want = {"SW1_L": 1, "SW1_R": 1, "STRUCT_WINDOW": 3, "STRUCT_MIN_HIGHS": 3, "STRUCT_MIN_LOWS": 2,
            "STRUCT_MIN_TREND_PAIRS": 2, "STRUCT_MIN_COUNTER_PAIRS": 1, "RVOL_HIGH": 1.5, "RVOL_LOW": 1.0,
            "VOL_IMPULSE_RATIO": 1.5, "M_RANGE": 12, "RETRACE_MIN": 0.8, "RETRACE_MAX": 1.0, "DON14_N": 14,
            "DON10_N": 10, "PIVOT_WARMUP_WEEKS": 25, "VOL_USABLE_WEEKS": 20}
    for k, v in want.items():
        assert p[k] == v, k
    assert rl.warmup("RULE-TRL-DON14") == 15 and rl.warmup("RULE-TRL-DON10") == 11  # catalogue "15 w", "11 w"
    assert all(rl.warmup(r) == 25 for r in ("RULE-TREND-STRUCT", "RULE-TREND-BREAK", "RULE-SYM-RETRACE",
                                            "RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE", "RULE-TRL-RELHILO"))


# --- pivots, alternation, structure (synthetic, hand-checked) -------------------------------------------------------------------
def test_pivot_rules_strict_left_inclusive_right_and_a_bar_that_is_both_is_neither():
    h = [1, 3, 3, 2, 5, 1, 1, 6, 2, 2]
    l = [0, 2, 2, 1, 4, 0, 0, 5, 1, 1]
    # high[1]=3 > high[0]=1 and 3 >= high[2]=3: pivot high; high[2]=3 is not > high[1]=3: not a pivot
    got = rl.swing_pivots(h, l, 1, 1)
    assert (1, "H", 3.0) in got and all(p[0] != 2 for p in got)
    both = rl.swing_pivots([1, 5, 1], [4, 0, 4], 1, 1)  # bar 1 is a pivot high and a pivot low: neither
    assert both == []
    assert rl.swing_pivots(h, l, 1, 1) == [(i, k, p) for k, i, p in pivots(np.array(h, float), np.array(l, float))]


def test_alternation_keeps_the_more_extreme_of_two_consecutive_same_type_pivots():
    h = np.array([1, 5, 4.3, 6, 3, 4, 3, 2, 3], float)  # pivot highs at 1 (5) and 3 (6), then 5 (4): no low between 1 and 3
    l = np.array([0, 4, 4.2, 4.5, 2, 3, 2, 1, 2], float)
    snaps = rl.swing_snapshots(h, l, 1, 1, 6)
    final = [(p[1], p[2]) for p in snaps[-1]]
    assert final == [(k, p) for k, _, p in pivots(h, l)]
    assert ("H", 5.0) not in final and ("H", 6.0) in final  # the 6 replaced the 5 (higher high wins)
    # causality: the snapshot at bar t equals the pivots of the series cut at t
    for t in range(len(h)):
        assert [(p[1], p[2]) for p in snaps[t]] == [(k, p) for k, _, p in pivots(h[:t + 1], l[:t + 1])][-6:]


def test_structure_counts_pairs_in_the_last_three_highs_and_lows_with_the_catalogue_none_rule():
    def snap(seq):
        return tuple((i * 2, k, p) for i, (k, p) in enumerate(seq))

    up = snap([("L", 1), ("H", 5), ("L", 2), ("H", 6), ("L", 3), ("H", 7)])
    assert rl.structure_of(up)[0] == 1
    dn = snap([("H", 9), ("L", 5), ("H", 8), ("L", 4), ("H", 7), ("L", 3)])
    assert rl.structure_of(dn)[0] == -1
    # hh = 2 but hl = 0: not UP
    assert rl.structure_of(snap([("L", 3), ("H", 5), ("L", 2), ("H", 6), ("L", 1), ("H", 7)]))[0] == 0
    # fewer than 3 highs or fewer than 2 lows gives NONE (catalogue C3, read literally: 3 lows and 2 highs is NONE)
    assert rl.structure_of(snap([("L", 9), ("H", 8), ("L", 7), ("H", 6), ("L", 5)]))[0] == 0
    assert rl.structure_of(snap([("H", 1), ("L", 0), ("H", 2)]))[0] == 0
    assert rl.structure_of(snap([("L", 1), ("H", 5), ("L", 2), ("H", 6), ("H", 7)]))[1][0] >= 1  # counts are returned
    # only the last three highs and lows count: an old fall followed by a rise is UP
    mixed = snap([("H", 9), ("L", 1), ("H", 8), ("L", 2), ("H", 7), ("L", 3), ("H", 8), ("L", 4), ("H", 9), ("L", 5),
                  ("H", 10)])
    assert rl.structure_of(mixed[-6:])[0] == 1


# --- state on the last bar, cross-checked ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("rule,sym", CASES, ids=CASE_IDS)
def test_state_on_the_last_bar_matches_the_independent_calculation(bars, rule, sym):
    bs = bars[sym]
    f = done_frame(bs)
    tab = Tab(f)
    T = tab.n - 1
    out = evaluate_all(sym, bs, {}, NOW)  # fresh seed at the newest completed week
    assert all(w.event is None and w.seeded for w in out.writes)
    ws = rule_writes(out, rule)
    writes, _ = plan(rule, tab, T)
    if not writes:  # not evaluable: no state and F-RULES-03 names the rule (R-CAT-02, never a calm state)
        assert ws == [] and any(f_.failure_id == "F-RULES-03" and rule in f_.context["rules"] for f_ in out.findings)
        return
    assert len(ws) == 1 and rl.TIMEFRAME[rule] == "weekly"
    t, state, _, ex = writes[0]
    got = ws[0].state
    assert (got.state, got.last_session_date, got.state_since) == (state, tab.dates[t], tab.dates[t])
    assert tab.dates[T] == got.last_session_date
    if rule == "RULE-TRL-RELHILO":
        assert got.inputs["ratchet_level"] == pytest.approx(ex["level"], abs=1e-4)
        assert got.inputs["orientation"] == ex["orientation"]
    if rule in ("RULE-TRL-DON14", "RULE-TRL-DON10"):
        assert got.inputs["orientation"] == ex["orientation"]
        n = 14 if rule.endswith("14") else 10
        d = tab.don(t, n)
        assert got.inputs[f"DON{n}_LOW"] == pytest.approx(d[0], abs=1e-4)
        assert got.inputs[f"DON{n}_HIGH"] == pytest.approx(d[1], abs=1e-4)
        assert got.inputs[f"DON{n}_LOW_PREV"] == pytest.approx(d[2], abs=1e-4)
    if rule == "RULE-TREND-STRUCT":
        assert got.inputs["STRUCT"] == tab.struct[t]
    if rule == "RULE-SYM-RETRACE":
        assert got.inputs["RETRACE"] == pytest.approx(ex["retracement_ratio"], abs=1e-4)
    if rule == "RULE-VOL-BREAKOUT":
        assert got.inputs["RVOL"] == pytest.approx(tab.rvol(t), abs=1e-4)
    if rule == "RULE-VOL-IMPULSE":
        assert got.inputs["IMPULSE_RATIO"] == pytest.approx(ex["impulse_volume_ratio"], abs=1e-4)


def test_every_weekly_wave2_state_uses_the_last_completed_week_only(bars):
    """A partial week (the fixtures end on a Tuesday or Wednesday) never enters a weekly rule (R-CAT-04, DF3)."""
    for sym in SYMS:
        out = evaluate_all(sym, bars[sym], {}, NOW)
        tab = Tab(done_frame(bars[sym]))
        for w in out.writes:
            if w.state.rule_id in WAVE2:
                assert w.state.last_session_date == tab.dates[-1] and w.state.last_session_date < done_frame(bars[sym]).index[-1]


# --- one event per transition ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("rule,sym", CASES, ids=CASE_IDS)
def test_one_event_per_transition_in_ascending_order(bars, rule, sym):
    out0, out1, tab, s0 = run_case(bars, sym, rule)
    writes, want = plan(rule, tab, s0)
    got_w = [(w.state.last_session_date, w.state.state) for w in rule_writes(out0, rule) + rule_writes(out1, rule)]
    assert got_w == [(tab.dates[t], s) for t, s, _, _ in writes]
    assert [w.seeded for w in rule_writes(out0, rule) + rule_writes(out1, rule)] == [True] + [False] * (len(got_w) - 1) \
        if got_w else True
    events = [w.event for w in rule_writes(out1, rule) if w.event]
    assert [(e.session_date, e.state_from, e.state_to) for e in events] == [(tab.dates[t], a, b) for t, a, b, _ in want]
    assert len(events) == len({(e.subject_id, e.state_to, e.session_date) for e in events})  # one per event key
    for e, (t, a, b, ex) in zip(events, want):
        assert e.family == "SYMBOL_RULE" and e.symbol == sym and e.source_ref == f"rules:{rule}" and e.observed_at == NOW
        assert e.price == pytest.approx(float(tab.c[t]))
        assert re.fullmatch(r"[^\r\n]+", e.text) and rule in e.text and sym in e.text and ". " not in e.text
        assert not FORBIDDEN_TEXT.search(e.text) and not re.search(r"[_*`\[<>]", e.text), e.text
        ev.validate(e)
        if rule == "RULE-TREND-BREAK":
            assert e.context["transition"] == ex["transition"]
            if ex["direction"]:
                assert e.context["direction"] == ex["direction"]
        if rule == "RULE-SYM-RETRACE":
            assert e.context["retracement_ratio"] == pytest.approx(ex["retracement_ratio"], abs=1e-4)
            assert f"{ex['retracement_ratio']:.2f}" in e.text and "0.80" in e.text and "1.00" in e.text
        if rule == "RULE-VOL-BREAKOUT":
            assert e.context["direction"] == ex["direction"] and e.context["rvol"] == pytest.approx(ex["rvol"], abs=1e-4)
            assert e.level == pytest.approx(ex["level"]) and f"{ex['rvol']:.2f}" in e.text and f"{ex['level']:.2f}" in e.text
            assert ("1.50" in e.text) if b == "CONFIRMED" else ("1.00" in e.text)
        if rule == "RULE-VOL-IMPULSE":
            assert e.context["impulse_volume_ratio"] == pytest.approx(ex["impulse_volume_ratio"], abs=1e-4)
            assert f"{ex['impulse_volume_ratio']:.2f}" in e.text
        if rule.startswith("RULE-TRL"):
            assert (a, b) == ("HOLDING", "BREACHED")
            assert e.level == pytest.approx(ex["level"], abs=1e-4)
            assert e.context["orientation"] == ex["orientation"]
            assert e.context["level_distance_pct"] == pytest.approx(abs(tab.c[t] - ex["level"]) / tab.c[t], abs=1e-4)
            assert f"{ex['prev']:.2f}" in e.text and f"{ex['level']:.2f}" in e.text and "breached" in e.text
    last_week = rule_writes(out1, rule)[-1].state if rule_writes(out1, rule) else None
    if last_week is not None and rule == "RULE-TREND-BREAK":
        side = writes[-1][3]
        for k in ("pre_break_dir", "break_week"):
            assert last_week.inputs.get(k) == side.get(k)
        for k in ("H_star", "L_star"):
            assert last_week.inputs.get(k) == (None if side.get(k) is None else pytest.approx(side[k], abs=1e-4))


def test_wave2_rules_have_real_transitions_on_the_fixtures(bars):
    """Every wave-2 rule except POLICY emits at least one event on some real fixture; the pulse rule fires on non-NONE only."""
    seen = {}
    for rule, sym in CASES:
        out0, out1, tab, s0 = run_case(bars, sym, rule)
        seen[rule] = seen.get(rule, 0) + len([w for w in rule_writes(out1, rule) if w.event])
    assert all(n >= 1 for r, n in seen.items() if r != "RULE-TRL-RELHILO" or n), seen
    assert {r for r, n in seen.items() if n == 0} <= {"RULE-TRL-DON10", "RULE-TRL-DON14", "RULE-VOL-IMPULSE"}, seen
    assert seen["RULE-TREND-STRUCT"] >= 3 and seen["RULE-TREND-BREAK"] >= 3 and seen["RULE-VOL-BREAKOUT"] >= 5


def test_the_fixtures_exercise_every_transition_kind_of_the_trend_break_machine(bars):
    kinds = set()
    for sym in SYMS:
        out0, out1, tab, s0 = run_case(bars, sym, "RULE-TREND-BREAK")
        kinds |= {e.event.context["transition"] for e in rule_writes(out1, "RULE-TREND-BREAK") if e.event}
    assert {"BREAK", "TREND_FORMED", "RESUME_OLD", "RANGE"} <= kinds, kinds


# --- the trend-break machine, step by step (synthetic inputs, every branch) -------------------------------------------------------------------------------
def make_run(n=40):
    dates = [date(2026, 1, 2) + pd.Timedelta(weeks=i) for i in range(n)]
    dates = [d if isinstance(d, date) else d.date() for d in dates]
    return rl.RunSide({d: i for i, d in enumerate(dates)}, dates), dates


def tb_state(state, dates, k, **side):
    return rl.RuleState("X", "RULE-TREND-BREAK", state, dates[k], dates[k], dict(side), NOW, RUN)


def step(state, k, close, struct=0, lsh=None, lsl=None, **side):
    run, dates = make_run()
    v = {"close": close, "STRUCT": float(struct)}
    if lsh is not None:
        v["LSH"] = lsh
    if lsl is not None:
        v["LSL"] = lsl
    st = tb_state(state, dates, k - 1, **side)
    return rl.advance("RULE-TREND-BREAK", v, st, dates[k], run, {}), dates


def test_break_machine_uptrend_breaks_on_a_close_below_the_last_swing_low_and_stores_the_side_state():
    a, dates = step("UPTREND", 5, 99.0, struct=1, lsh=120.0, lsl=100.0)
    assert a.state == "TRENDLESS" and a.x["transition"] == "BREAK" and a.ctx == {"transition": "BREAK", "direction": "UP"}
    assert a.side == {"pre_break_dir": "UP", "break_week": dates[5].isoformat(), "L_star": 100.0, "H_star": 120.0}
    assert step("UPTREND", 5, 100.0, struct=1, lsh=120.0, lsl=100.0)[0].state == "UPTREND"  # equal: no break
    assert step("UPTREND", 5, 99.0, struct=1, lsh=120.0)[0].state == "UPTREND"  # no swing low known


def test_break_machine_downtrend_breaks_on_a_close_above_the_last_swing_high():
    a, dates = step("DOWNTREND", 7, 121.0, struct=-1, lsh=120.0, lsl=100.0)
    assert a.state == "TRENDLESS" and a.ctx["direction"] == "DOWN" and a.side["pre_break_dir"] == "DOWN"
    assert a.side["H_star"] == 120.0 and a.side["L_star"] == 100.0


def test_break_machine_resumes_the_old_trend_beyond_the_stored_level_or_turns_countertrend():
    side = {"pre_break_dir": "UP", "break_week": date(2026, 1, 2).isoformat(), "H_star": 120.0, "L_star": 100.0}
    for old in ("TRENDLESS", "RANGE"):
        a, _ = step(old, 8, 121.0, struct=0, lsh=118.0, lsl=95.0, **side)
        assert a.state == "UPTREND" and a.ctx == {"transition": "RESUME_OLD", "direction": "UP"} and a.x["level"] == 120.0
        a, _ = step(old, 8, 120.0, struct=0, lsh=118.0, lsl=95.0, **side)  # equal to H*: no resume
        assert a.state == old
        a, _ = step(old, 8, 110.0, struct=-1, lsh=118.0, lsl=95.0, **side)  # structure opposite to the old trend
        assert a.state == "DOWNTREND" and a.ctx == {"transition": "COUNTERTREND", "direction": "DOWN"}
    down = {"pre_break_dir": "DOWN", "break_week": date(2026, 1, 2).isoformat(), "H_star": 120.0, "L_star": 100.0}
    a, _ = step("TRENDLESS", 8, 99.0, struct=0, lsh=118.0, lsl=95.0, **down)
    assert a.state == "DOWNTREND" and a.ctx["transition"] == "RESUME_OLD" and a.x["level"] == 100.0
    a, _ = step("TRENDLESS", 8, 110.0, struct=1, lsh=118.0, lsl=95.0, **down)
    assert a.state == "UPTREND" and a.ctx == {"transition": "COUNTERTREND", "direction": "UP"}
    a, _ = step("TRENDLESS", 8, 110.0, struct=1, lsh=118.0, lsl=95.0, **side)  # same direction as the old trend: stays
    assert a.state == "TRENDLESS"


def test_break_machine_becomes_a_range_after_m_range_weeks_and_a_range_never_returns_to_trendless(monkeypatch):
    side = {"pre_break_dir": "UP", "break_week": date(2026, 1, 2).isoformat(), "H_star": 120.0, "L_star": 100.0}
    run, dates = make_run()
    for k, want in ((11, "TRENDLESS"), (12, "RANGE"), (20, "RANGE")):
        st = tb_state("TRENDLESS", dates, k - 1, **side)
        a = rl.advance("RULE-TREND-BREAK", {"close": 110.0, "STRUCT": 0.0, "LSH": 118.0, "LSL": 95.0}, st, dates[k], run, {})
        assert a.state == want, k
        if want == "RANGE":
            assert a.ctx == {"transition": "RANGE"} and a.x["break_week"] == dates[0].isoformat()
    st = tb_state("RANGE", dates, 19, **side)
    assert rl.advance("RULE-TREND-BREAK", {"close": 110.0, "STRUCT": 0.0}, st, dates[20], run, {}).state == "RANGE"
    monkeypatch.setitem(rl.RULE_DEFAULTS, "M_RANGE", 3)  # the config table drives M_RANGE
    st = tb_state("TRENDLESS", dates, 2, **side)
    assert rl.advance("RULE-TREND-BREAK", {"close": 110.0, "STRUCT": 0.0}, st, dates[3], run, {}).state == "RANGE"


def test_break_machine_seed_and_trend_formed():
    run, dates = make_run()
    for struct, want in ((1, "UPTREND"), (-1, "DOWNTREND"), (0, "NO_STRUCTURE")):
        a = rl.advance("RULE-TREND-BREAK", {"close": 1.0, "STRUCT": float(struct)}, None, dates[3], run, {})
        assert a.state == want and a.silent and a.side == {}
    a, _ = step("NO_STRUCTURE", 4, 100.0, struct=1)
    assert a.state == "UPTREND" and a.ctx == {"transition": "TREND_FORMED", "direction": "UP"}
    a, _ = step("NO_STRUCTURE", 4, 100.0, struct=-1)
    assert a.state == "DOWNTREND" and a.ctx["direction"] == "DOWN"
    assert step("NO_STRUCTURE", 4, 100.0, struct=0)[0].state == "NO_STRUCTURE"


def test_break_machine_keeps_a_trend_when_the_structure_turns_without_a_close_beyond_the_swing():
    assert step("UPTREND", 4, 110.0, struct=-1, lsh=120.0, lsl=100.0)[0].state == "UPTREND"
    assert step("DOWNTREND", 4, 110.0, struct=1, lsh=120.0, lsl=100.0)[0].state == "DOWNTREND"


# --- RELHILO ratchet and reseed (synthetic) ---------------------------------------------------------------------------------------------------------------
def rh(k, close, orient, lsh, lsl, st, breaks=(), cursor=None):
    run, dates = make_run()
    run.breaks = {dates[b] for b in breaks}
    v = {"close": close, "ORIENT": 1.0 if orient == "LONG" else -1.0, "LSH": lsh, "LSL": lsl}
    prior = None if st is None else rl.RuleState("X", "RULE-TRL-RELHILO", st["state"], dates[0],
                                                 dates[cursor if cursor is not None else k - 1], st["inputs"], NOW, RUN)
    return rl.advance("RULE-TRL-RELHILO", v, prior, dates[k], run, {})


def test_relhilo_long_level_only_ratchets_up_and_breaches_on_a_close_below_the_previous_level():
    s = {"state": "HOLDING", "inputs": {"orientation": "LONG", "ratchet_level": 100.0}}
    a = rh(5, 110.0, "LONG", 130.0, 104.0, s)
    assert (a.state, a.level, a.side["ratchet_level"], a.silent) == ("HOLDING", 104.0, 104.0, False)
    a = rh(5, 110.0, "LONG", 130.0, 98.0, s)  # a lower swing low never lowers the level
    assert a.level == 100.0 and a.side["ratchet_level"] == 100.0
    a = rh(5, 99.9, "LONG", 130.0, 104.0, s)  # close below level_{t-1} = 100 (not below the new 104 only)
    assert a.state == "BREACHED" and a.level == 104.0 and a.x["prev"] == 100.0
    assert rh(5, 100.0, "LONG", 130.0, 104.0, s).state == "HOLDING"  # equal is not a breach
    assert a.ctx == {"level_distance_pct": round(abs(99.9 - 104.0) / 99.9, 4), "orientation": "LONG"}


def test_relhilo_short_level_only_ratchets_down_and_a_break_week_resets_it():
    s = {"state": "HOLDING", "inputs": {"orientation": "SHORT", "ratchet_level": 100.0}}
    a = rh(5, 90.0, "SHORT", 96.0, 80.0, s)
    assert (a.state, a.level) == ("HOLDING", 96.0)
    a = rh(5, 90.0, "SHORT", 104.0, 80.0, s)
    assert a.level == 100.0
    a = rh(5, 100.1, "SHORT", 104.0, 80.0, s)
    assert a.state == "BREACHED"
    a = rh(5, 100.1, "SHORT", 104.0, 80.0, s, breaks=(5,))  # TREND-BREAK emitted BREAK this week: reset to the candidate
    assert a.state == "BREACHED" and a.level == 104.0 and not a.silent
    s2 = {"state": "HOLDING", "inputs": {"orientation": "LONG", "ratchet_level": 100.0}}
    a = rh(5, 120.0, "LONG", 130.0, 90.0, s2, breaks=(5,))
    assert a.level == 90.0  # the ratchet falls to the candidate on a reset


def test_relhilo_reseeds_silently_on_an_orientation_change_and_after_unevaluable_weeks():
    s = {"state": "HOLDING", "inputs": {"orientation": "LONG", "ratchet_level": 100.0}}
    a = rh(5, 150.0, "SHORT", 140.0, 80.0, s)  # orientation changed: level = candidate, breach against the candidate
    assert a.silent and a.level == 140.0 and a.state == "BREACHED" and a.side["orientation"] == "SHORT"
    a = rh(9, 110.0, "LONG", 130.0, 104.0, s, cursor=5)  # weeks 6..8 were not evaluable: gap, reseed
    assert a.silent and a.level == 104.0 and a.state == "HOLDING"
    first = rh(5, 110.0, "LONG", 130.0, 104.0, None)  # the seed itself
    assert first.level == 104.0 and first.state == "HOLDING" and not first.silent


def test_relhilo_without_a_swing_level_is_not_evaluable():
    s = {"state": "HOLDING", "inputs": {"orientation": "LONG", "ratchet_level": 100.0}}
    assert rh(5, 110.0, "LONG", 130.0, None, s) is None


# --- Donchian (synthetic and config) -------------------------------------------------------------------------------------------------------------------------
def test_donchian_breach_compares_the_close_with_the_previous_weeks_channel_not_the_current_one():
    run, dates = make_run()
    v = {"close": 99.0, "ORIENT": 1.0, "DON14_LOW": 95.0, "DON14_HIGH": 130.0, "DON14_LOW_PREV": 100.0,
         "DON14_HIGH_PREV": 130.0}
    a = rl.advance("RULE-TRL-DON14", v, None, dates[5], run, {})
    assert a.state == "BREACHED" and a.level == 95.0 and a.x["prev"] == 100.0  # 99 is above DON_LOW(t) but below DON_LOW(t-1)
    v2 = {**v, "ORIENT": -1.0, "close": 131.0, "DON14_HIGH": 140.0, "DON14_HIGH_PREV": 130.0}
    b = rl.advance("RULE-TRL-DON14", v2, None, dates[5], run, {})
    assert b.state == "BREACHED" and b.level == 140.0 and b.x["orientation"] == "SHORT"
    assert rl.advance("RULE-TRL-DON14", {**v2, "close": 130.0}, None, dates[5], run, {}).state == "HOLDING"
    st = rl.RuleState("X", "RULE-TRL-DON14", "HOLDING", dates[1], dates[4], {"orientation": "LONG"}, NOW, RUN)
    assert rl.advance("RULE-TRL-DON14", v2, st, dates[5], run, {}).silent  # orientation change reseeds silently


def test_donchian_window_follows_the_config_table(bars, monkeypatch):
    monkeypatch.setitem(rl.RULE_DEFAULTS, "DON14_N", 6)
    f = done_frame(bars["SAP.DE"])
    tab = Tab(f)
    w = vweekly(f)
    ind = rl.derive_weekly(w.assign(open=w.close), rl.ENGINE.compute_indicators(w.assign(open=w.close), "weekly")[0])
    for t in (20, 60, tab.n - 1):
        d = tab.don(t, 6)
        assert ind["DON14_LOW"].iloc[t] == pytest.approx(d[0]) and ind["DON14_HIGH_PREV"].iloc[t] == pytest.approx(d[3])
    assert rl.warmup("RULE-TRL-DON14") == 7


# --- volume rules ----------------------------------------------------------------------------------------------------------------------------------------------
def test_volume_rules_are_not_evaluable_when_a_weekly_volume_is_zero_and_never_look_calm(bars):
    bs = [replace(b, volume=0) for b in bars["SAP.DE"]]
    out = evaluate_all("SAP.DE", bs, {}, NOW)
    assert {w.state.rule_id for w in out.writes}.isdisjoint({"RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE"})
    f3 = [f for f in out.findings if f.failure_id == "F-RULES-03"]
    assert f3 and {"RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE"} <= set(f3[0].context["rules"])
    assert {"RULE-TREND-STRUCT", "RULE-TREND-BREAK", "RULE-SYM-RETRACE"} <= {w.state.rule_id for w in out.writes}  # price rules run
    # one zero week inside the last 20 weeks (and the evaluated week) is enough
    zero = bars["SAP.DE"]
    wk = Tab(done_frame(zero)).dates[-5]
    patched = [replace(b, volume=0) if (b.session_date <= wk and (wk - b.session_date).days < 7) else b for b in zero]
    out2 = evaluate_all("SAP.DE", patched, {}, NOW)
    assert "RULE-VOL-BREAKOUT" not in {w.state.rule_id for w in out2.writes}


def test_volume_classification_follows_the_config_table_and_the_candle_colour_is_ignored(monkeypatch):
    c = rl.classify
    v = {"BRK_DIR": 1.0, "RVOL": 1.5}
    assert [c("RULE-VOL-BREAKOUT", {**v, "RVOL": x}, None) for x in (1.5, 1.4999, 1.0, 0.9999)] == [
        "CONFIRMED", "UNRATED", "UNRATED", "WEAK"]
    assert c("RULE-VOL-BREAKOUT", {**v, "BRK_DIR": 0.0}, None) == "NONE"
    assert c("RULE-VOL-BREAKOUT", {"BRK_DIR": -1.0, "RVOL": 2.0}, None) == "CONFIRMED"  # direction does not change quality
    monkeypatch.setitem(rl.RULE_DEFAULTS, "RVOL_HIGH", 2.0)
    monkeypatch.setitem(rl.RULE_DEFAULTS, "RVOL_LOW", 1.2)
    assert [c("RULE-VOL-BREAKOUT", {**v, "RVOL": x}, None) for x in (2.0, 1.5, 1.19)] == ["CONFIRMED", "UNRATED", "WEAK"]
    monkeypatch.setitem(rl.RULE_DEFAULTS, "VOL_IMPULSE_RATIO", 2.0)
    assert [c("RULE-VOL-IMPULSE", {"IMPULSE_RATIO": x}, None) for x in (2.0, 1.99, 0.5, 0.51)] == [
        "FAVORS_IMPULSE", "BALANCED", "FAVORS_CORRECTION", "BALANCED"]


def test_volume_breakout_is_a_pulse_every_non_none_week_is_an_event_none_replaces_silently():
    assert rl.emits("RULE-VOL-BREAKOUT", "NONE", "WEAK") and rl.emits("RULE-VOL-BREAKOUT", "WEAK", "CONFIRMED")
    assert rl.emits("RULE-VOL-BREAKOUT", "WEAK", "WEAK")  # a second breakout straight after the first is an occurrence
    assert not rl.emits("RULE-VOL-BREAKOUT", "CONFIRMED", "NONE")


def test_impulse_leg_volume_ratio_on_a_hand_built_series():
    # pivots at bars 1 (L), 3 (H), 5 (L), 7 (H): legs 2..3 (up), 4..5 (down), 6..7 (up). Structure UP.
    snap = ((1, "L", 1.0), (3, "H", 5.0), (5, "L", 2.0), (7, "H", 6.0))
    vol = np.array([9, 9, 10, 20, 1, 3, 30, 40], float)
    # latest up leg = bars 6..7 (mean 35), latest down leg = bars 4..5 (mean 2): ratio 17.5
    assert rl.impulse_ratio(snap, 1, vol) == pytest.approx(17.5)
    assert rl.impulse_ratio(snap, -1, vol) == pytest.approx(2 / 35)  # structure DOWN: the down leg is the impulse
    assert np.isnan(rl.impulse_ratio(snap, 0, vol)) and np.isnan(rl.impulse_ratio(snap[:2], 1, vol))
    assert np.isnan(rl.impulse_ratio(snap, 1, np.array([9, 9, 10, 20, 0, 0, 30, 40], float)))  # correction mean 0


# --- policy tag (regime hook) --------------------------------------------------------------------------------------------------------------------------------------
def test_policy_is_not_evaluable_without_the_regime_hook_and_holds_no_state(bars):
    assert rl.REGIME_LABEL is None
    out = evaluate_all("SAP.DE", bars["SAP.DE"], {}, NOW)
    assert "RULE-TRL-POLICY" in out.not_evaluable and "RULE-TRL-POLICY" not in {w.state.rule_id for w in out.writes}
    assert not any("RULE-TRL-POLICY" in f.context.get("rules", []) for f in out.findings)


@pytest.mark.parametrize("sym", list(SYMS))
def test_policy_maps_regime_and_trend_break_to_a_tag_and_stores_changes_without_an_event(bars, monkeypatch, sym):
    f = done_frame(bars[sym])
    tab = Tab(f)
    cycle = ["TRENDY", "MOMENTUM", "CHOPPY", "UNCERTAIN", "TRENDY"]
    labels = {d: cycle[i % len(cycle)] for i, d in enumerate(tab.dates)}
    monkeypatch.setattr(rl, "REGIME_LABEL", lambda d: labels[d])
    bs = bars[sym]
    d0, t0 = at_seed(bs, sym)
    out0 = evaluate_all(sym, bs[:SEED_BARS], {}, t0)
    out1 = evaluate_all(sym, bs, apply({}, out0), NOW)
    s0 = seed_index(tab, d0)
    tb = sim_break(tab, s0)
    want = {}
    for t in range(s0, tab.n):
        lab = labels[tab.dates[t]]
        if tb[t][0] == "TRENDLESS" or lab in ("CHOPPY", "UNCERTAIN"):
            want[t] = "NONE"
        elif lab == "MOMENTUM":
            want[t] = "DONCHIAN_10"
        else:
            want[t] = "REL_HILO" if tab.struct[t] != 0 and tb[t][0] != "TRENDLESS" else "DONCHIAN_14"
    got = [(w.state.last_session_date, w.state.state) for w in rule_writes(out0, "RULE-TRL-POLICY") + rule_writes(out1, "RULE-TRL-POLICY")]
    assert got == [(tab.dates[t], want[t]) for t in range(s0, tab.n)]
    assert len(set(want.values())) >= 3 and all(w.event is None for w in rule_writes(out1, "RULE-TRL-POLICY"))
    assert "RULE-TRL-POLICY" not in out1.not_evaluable
    # an unusable regime label is not evaluable (keep the stored state); TRENDLESS needs no regime
    monkeypatch.setattr(rl, "REGIME_LABEL", lambda d: None)
    st = apply({}, out1)
    more = evaluate_all(sym, bs, st, NOW)
    assert more.writes == []
    fresh = evaluate_all(sym, bs, {}, NOW)
    pol = rule_writes(fresh, "RULE-TRL-POLICY")
    if tb[tab.n - 1][0] == "TRENDLESS":
        assert [w.state.state for w in pol] == ["NONE"]
    else:
        assert pol == [] and any("RULE-TRL-POLICY" in f_.context.get("rules", []) for f_ in fresh.findings)


# --- warm-up -----------------------------------------------------------------------------------------------------------------------------------------------------------
def test_no_state_and_no_event_before_enough_history_for_any_wave2_rule(bars):
    bs = bars["SAP.DE"]
    for n in (60, 150, 250, SEED_BARS - 1):
        out = evaluate_all("SAP.DE", bs[:n], {}, after_close("SAP.DE", bs[n - 1].session_date))
        assert out.writes == [] and [f.failure_id for f in out.findings] == ["F-RULES-01"], n
        assert set(rl.WAVE2_RULE_IDS) - {"RULE-TRL-POLICY"} <= set(out.findings[0].context["rules"])


def test_stepping_through_the_warm_up_never_seeds_or_emits_a_wave2_rule_early(bars):
    for sym in SYMS:
        bs = bars[sym]
        states, evs, seeded_at = {}, [], {}
        for i in range(150, len(bs), 9):
            out = evaluate_all(sym, bs[: i + 1], states, after_close(sym, bs[i].session_date))
            evs += [w.event for w in out.writes if w.event and w.event.subject_id in WAVE2]
            apply(states, out)
            for r in WAVE2 & set(states):
                seeded_at.setdefault(r, states[r].state_since)  # the silent seed's own session date
            if i + 1 < SEED_BARS:
                assert not (set(states) & WAVE2) and out.writes == []
        first = min(s.state_since for s in states.values())
        assert first >= bs[SEED_BARS - 1].session_date - pd.Timedelta(days=7)
        assert all(e.session_date > seeded_at[e.subject_id] for e in evs)


def test_weekly_warm_up_lengths_gate_every_wave2_rule(bars, monkeypatch):
    monkeypatch.setattr(rl, "MIN_HISTORY_SESSIONS", 40)  # let the weekly warm-up be the limit
    bs = bars["SAP.DE"]
    full = done_frame(bs)
    for n in range(45, 150, 8):
        cut = bs[:n]
        weeks = Tab(full.iloc[:n]).n
        out = evaluate_all("SAP.DE", cut, {}, after_close("SAP.DE", cut[-1].session_date))
        have = {w.state.rule_id for w in out.writes if w.state.rule_id in WAVE2}
        for r in RULES8:
            if weeks < rl.warmup(r):
                assert r not in have, (n, weeks, r)
        assert all(weeks >= rl.warmup(r) for r in have), (n, weeks, have)


# --- re-run -------------------------------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sym", list(SYMS))
def test_a_rerun_on_identical_bars_writes_nothing_and_side_state_survives_json(bars, sym):
    bs = bars[sym]
    d0, t0 = at_seed(bs, sym)
    states = apply({}, evaluate_all(sym, bs[:SEED_BARS], {}, t0))
    first = evaluate_all(sym, bs, states, NOW)
    assert any(w.event for w in first.writes if w.state.rule_id in WAVE2)
    apply(states, first)
    # what Postgres jsonb does to the inputs: a dump/load round trip must change nothing
    states = {r: replace(s, inputs=json.loads(json.dumps(s.inputs))) for r, s in states.items()}
    again = evaluate_all(sym, bs, states, NOW)
    assert again.writes == [] and again.findings == first.findings and again.not_evaluable == first.not_evaluable


@pytest.mark.parametrize("sym", list(SYMS))
def test_stepwise_weekly_runs_equal_one_catch_up_run(bars, sym):
    """R-CAT-07: the side state in `inputs` carries the machines from run to run (no replay, no loss)."""
    bs = bars[sym]
    d0, t0 = at_seed(bs, sym)
    base = apply({}, evaluate_all(sym, bs[:SEED_BARS], {}, t0))
    one = evaluate_all(sym, bs, dict(base), NOW)
    want = [(w.state.rule_id, w.event.session_date, w.event.state_from, w.event.state_to) for w in one.writes
            if w.event and w.state.rule_id in WAVE2]
    states, got = dict(base), []
    for i in range(SEED_BARS, len(bs) + 1, 5):
        out = evaluate_all(sym, bs[:i], states, after_close(sym, bs[i - 1].session_date))
        got += [(w.state.rule_id, w.event.session_date, w.event.state_from, w.event.state_to) for w in out.writes
                if w.event and w.state.rule_id in WAVE2]
        states = {r: replace(s, inputs=json.loads(json.dumps(s.inputs))) for r, s in apply(states, out).items()}
    out = evaluate_all(sym, bs, states, NOW)
    got += [(w.state.rule_id, w.event.session_date, w.event.state_from, w.event.state_to) for w in out.writes
            if w.event and w.state.rule_id in WAVE2]
    stepped_rules = {r for r in WAVE2 if r in base}  # rules that already had a state at the seed
    assert sorted(g for g in got if g[0] in stepped_rules) == sorted(w for w in want if w[0] in stepped_rules)
    for r in stepped_rules:
        assert states[r].state == apply(dict(base), one)[r].state and states[r].last_session_date == apply(dict(base), one)[r].last_session_date


# --- Postgres ------------------------------------------------------------------------------------------------------------------------------------------------------------------
def test_postgres_run_inserts_one_event_per_wave2_transition_and_a_rerun_inserts_nothing(pg, bars):
    load(pg)
    seed_day = date(2026, 11, 19)
    t0 = max(after_close(s, seed_day) for s in SYMS)
    first = rl.run_rules(pg, ENTRIES, t0, RUN)
    assert first.inserted == 0
    counts = dict(pg.execute("SELECT rule_id, count(*) FROM rule_state GROUP BY rule_id").fetchall())
    assert counts["RULE-TREND-STRUCT"] == counts["RULE-TREND-BREAK"] == counts["RULE-SYM-RETRACE"] == 3
    # wave 3 wires C8: the universe holds the benchmark, so the regime is usable and POLICY holds a state for every symbol
    assert counts["RULE-TRL-POLICY"] == 3
    assert [t for t in first.not_evaluable if t.endswith("RULE-TRL-POLICY")] == []
    mid = rl.run_rules(pg, ENTRIES, after_close("NVDA", date(2026, 12, 4)), RUN)  # a second stage before the end
    res = rl.run_rules(pg, ENTRIES, NOW, RUN)
    got = [(s, r, a, b) for s, r, a, b, _, _ in rule_events(pg) if r in WAVE2]
    want = []
    for sym in SYMS:
        tab = Tab(done_frame(bars[sym]))
        s0 = seed_index(tab, seed_day)
        for rule in ("RULE-TREND-STRUCT", "RULE-TREND-BREAK"):  # evaluable at every week: the stage split changes nothing
            want += [(sym, rule, a, b) for _, a, b, _ in plan(rule, tab, s0)[1]]
    assert sorted(g for g in got if g[1] in ("RULE-TREND-STRUCT", "RULE-TREND-BREAK")) == sorted(want) and len(want) >= 3
    assert res.ignored == 0 and mid.ignored == 0
    # the side state is stored in rule_state.inputs and reloaded unchanged
    states = rl.load_rule_states(pg)
    for sym in SYMS:
        tab = Tab(done_frame(bars[sym]))
        sim = sim_break(tab, seed_index(tab, seed_day))
        t = states[(sym, "RULE-TREND-BREAK")]
        assert t.state == sim[tab.n - 1][0] and t.last_session_date == tab.dates[-1]
        side = sim[tab.n - 1][3]
        assert t.inputs.get("pre_break_dir") == side.get("pre_break_dir") and t.inputs.get("break_week") == side.get("break_week")
    snap = pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, inputs FROM rule_state ORDER BY 1, 2").fetchall()
    n_events = pg.execute("SELECT count(*) FROM events").fetchone()[0]
    rerun = rl.run_rules(pg, ENTRIES, NOW, uuid4())
    assert rerun.rows == 0 and rerun.inserted == 0 and rerun.ignored == 0 and rerun.transitions == []
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == n_events
    assert pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, inputs FROM rule_state ORDER BY 1, 2").fetchall() == snap


def test_wave2_rule_ids_are_stored_and_unknown_ids_are_rejected_in_code(pg):
    import uuid

    from ipos.alerts import rules as rl2

    def st(r):
        return rl2.RuleState("X", r, "S", date(2026, 12, 9), date(2026, 12, 9),
                             {"orientation": "LONG", "ratchet_level": 1.5, "pre_break_dir": "UP"}, NOW, uuid.uuid4())

    rl2.save_rule_state(pg, st("RULE-MA200"))
    for r in rl.WAVE2_RULE_IDS:
        rl2.save_rule_state(pg, st(r))
    assert pg.execute("SELECT count(*) FROM rule_state").fetchone()[0] == 10
    with pytest.raises(ValueError, match="unknown rule id"):
        rl2.save_rule_state(pg, st("RULE-NOPE"))


# --- no order, size or trade fields; texts -----------------------------------------------------------------------------------------------------------------------------
def test_no_wave2_state_or_event_carries_an_order_size_or_trade_field(bars):
    forbidden = re.compile(r"position|holding|cash|broker|order|size|quantity|shares|amount|balance|stop|entry|target", re.I)
    for sym in SYMS:
        d0, t0 = at_seed(bars[sym], sym)
        states = apply({}, evaluate_all(sym, bars[sym][:SEED_BARS], {}, t0))
        out = evaluate_all(sym, bars[sym], states, NOW)
        n = 0
        for w in out.writes:
            if w.state.rule_id not in WAVE2:
                continue
            assert not any(forbidden.search(k) for k in w.state.inputs)
            if w.event:
                n += 1
                assert not any(forbidden.search(k) for k in w.event.context)
                assert not FORBIDDEN_TEXT.search(w.event.text)
        assert n >= 3
    assert not any(forbidden.search(c) for c in ("level", "level_distance_pct", "orientation", "ratchet_level"))
    cols = {k for k in ev.CONTEXT_KEYS["SYMBOL_RULE"]}
    assert not any(re.search(r"stop|size|order|position|cash", k) for k in cols)


def test_every_wave2_template_names_rule_symbol_value_and_threshold_in_one_plain_sentence():
    v = {"close": 123.456, "STRUCT": 1.0, "ST_HH": 2, "ST_HL": 1, "ST_LH": 0, "ST_LL": 0, "RETRACE": 0.91, "BRK_DIR": 1.0,
         "BRK_LEVEL": 120.5, "RVOL": 1.62, "IMPULSE_RATIO": 1.8}
    texts = {}
    for rule in ("RULE-TREND-STRUCT", "RULE-SYM-RETRACE", "RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE", "RULE-TRL-POLICY"):
        for state in rl.STATES[rule]:
            texts[(rule, state)] = rl.rule_text(rule, state, v, "SAP.DE")
    for tr, d in (("BREAK", "UP"), ("BREAK", "DOWN"), ("RESUME_OLD", "UP"), ("RESUME_OLD", "DOWN"), ("COUNTERTREND", "UP"),
                  ("COUNTERTREND", "DOWN"), ("RANGE", ""), ("TREND_FORMED", "UP"), ("TREND_FORMED", "DOWN")):
        texts[("RULE-TREND-BREAK", tr + d)] = rl.rule_text("RULE-TREND-BREAK", "TRENDLESS", v, "SAP.DE",
                                                           {"transition": tr, "direction": d, "level": 119.5,
                                                            "break_week": "2026-06-26"})
    for rule in ("RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10"):
        for state in ("HOLDING", "BREACHED"):
            for o in ("LONG", "SHORT"):
                texts[(rule, state + o)] = rl.rule_text(rule, state, v, "SAP.DE", {"level": 119.5, "prev": 118.25, "orientation": o})
    for key, t in texts.items():
        assert t.startswith(f"{key[0]} SAP.DE:") and re.fullmatch(r"[^\r\n]+", t) and t.count(". ") == 0, (key, t)
        assert not FORBIDDEN_TEXT.search(t) and not re.search(r"[_*`\[<>]", t), (key, t)
    assert "0.91" in texts[("RULE-SYM-RETRACE", "IN_BAND")] and "0.80" in texts[("RULE-SYM-RETRACE", "IN_BAND")]
    assert all(x in texts[("RULE-VOL-BREAKOUT", "CONFIRMED")] for x in ("1.62", "1.50", "120.50", "above"))
    assert all(x in texts[("RULE-VOL-IMPULSE", "FAVORS_IMPULSE")] for x in ("1.80", "1.50"))
    assert all(x in texts[("RULE-TRL-DON14", "BREACHEDLONG")] for x in ("123.46", "118.25", "119.50", "14 week"))
    assert "10 week" in texts[("RULE-TRL-DON10", "BREACHEDSHORT")]
    assert "2026-06-26" in texts[("RULE-TREND-BREAK", "RANGE")] and "12 weeks" in texts[("RULE-TREND-BREAK", "RANGE")]
