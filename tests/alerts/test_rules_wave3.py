"""RULES wave 3 tests (rule-catalogue-full.md section 5, RUN-10c): RULE-TREND-ALIGN, RULE-TREND-CORRECTION, RULE-MKT-REGIME,
RULE-MKT-CX-TRENDY-RETRACE, RULE-MKT-CX-MOM-OVERLAP and the ten RULE-CX-* composites. Bars are the REAL yfinance fixtures
(NVDA, SAP.DE, ^GDAXI). Every expected state comes from an independent calculation written in this file (pandas/numpy):
SW3 and SD3 pivots are recomputed from the truncated series for every week or session (causality, R-CAT-05), the parents of
the composites come from the independent calculations of the wave-1 and wave-2 tests, and the benchmark regime is the
`classify_history` of ipos/aggregate/regime.py called on weekly OHLC built in this file (the catalogue forbids a second
regime). Thresholds are the catalogue values written out here, not read from `rules.RULE_DEFAULTS` (except in the config
tests). Per rule: state on the last bar, one event per transition, no state or event during warm-up, a re-run writes nothing.
Real-fixture facts the tests rely on: the benchmark is ^GDAXI (the only index of the alert universe); MKT-* rules are stored
under the benchmark only; RULE-CX-LIQ-SIGNAL is equity-only."""

from __future__ import annotations

import bisect
import itertools
import json
import re
from dataclasses import replace
from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest

from ipos.aggregate.regime import classify_history
from ipos.alerts import events as ev
from ipos.alerts import price
from ipos.alerts import rules as rl
from tests.alerts.test_rules import (
    ENTRIES, NOW, RUN, SEED_BARS, SYMS, WAVE3, after_close, apply, evaluate_all, load, rule_events, state_series,
    weekly)
from tests.alerts.test_rules_wave1 import indep
from tests.alerts.test_rules_wave2 import FORBIDDEN_TEXT, Tab, at_seed, done_frame, pivots, plan, seed_index, sim_break, structure

BENCH = "^GDAXI"
CAL = {s: price.calendar(c) for s, c in SYMS.items()}
MKT = ("RULE-MKT-REGIME", "RULE-MKT-CX-TRENDY-RETRACE", "RULE-MKT-CX-MOM-OVERLAP")
CX = tuple(r for r in rl.WAVE3_RULE_IDS if r.startswith("RULE-CX-"))
CASES = [(r, s) for r in rl.WAVE3_RULE_IDS for s in SYMS]
CASE_IDS = [f"{r}|{s}" for r, s in CASES]
LABELS = ("TRENDY", "CHOPPY", "MOMENTUM", "UNCERTAIN")


# --- independent calculation ------------------------------------------------------------------------------------------
class Reg:
    """C8 benchmark regime: `classify_history` on the weekly OHLC of the benchmark up to each completed week."""

    def __init__(self, f: pd.DataFrame):
        w = weekly(f)
        self.dates = list(w.index)
        self.c, self.h, self.l = (w[k].to_numpy(float) for k in ("close", "high", "low"))
        self.cache: dict[int, object] = {}

    def view(self, i):
        if i + 1 < 24:  # 16 weeks lookback + 8 weeks hysteresis (regime.py)
            return None
        if i not in self.cache:
            self.cache[i] = classify_history(self.c[:i + 1].tolist(), self.h[:i + 1].tolist(), self.l[:i + 1].tolist())
        return self.cache[i]

    def at(self, d):
        """The regime of the latest benchmark week on or before `d`, at most 7 days old."""
        i = bisect.bisect_right(self.dates, d) - 1
        if i < 0 or (d - self.dates[i]).days > 7:
            return None
        return self.view(i)

    def label(self, d):
        r = self.at(d)
        return r.label if r else None


def seq(vals: dict, keys: list, start, last):
    """Writes of a rule that seeds at `start` when evaluable there, else at the newest point `last` (no replay); points
    where the rule is not evaluable (None) are skipped and keep the stored state."""
    first = start if vals.get(start) is not None else last
    return [(k, vals[k]) for k in keys if k >= first and vals.get(k) is not None]


def trans(writes, rule):
    """(point, from, to) of every emitted transition after the seed."""
    out, prev = [], None
    for k, s in writes:
        if prev is not None and s != prev:
            if rule in CX and (prev, s) != ("CLEAR", "FLAGGED"):
                pass
            elif rule in MKT:
                pass
            else:
                out.append((k, prev, s))
        prev = s
    return out


class Sym:
    """Independent tables of one symbol for a seed day `d0`; `reg` is the benchmark Reg."""

    def __init__(self, sym, bs, d0, reg):
        self.sym, self.d0, self.reg = sym, d0, reg
        self.f = done_frame(bs)
        self.tab = Tab(self.f)
        tab = self.tab
        self.T, self.s0 = tab.n - 1, seed_index(tab, d0)
        self.wk = tab.dates
        self.days = [d for d in self.f.index if d >= d0]
        self.sw3 = [structure(pivots(tab.h[:t + 1], tab.l[:t + 1], 3, 3)) for t in range(tab.n)]
        hh, ll = self.f.high.to_numpy(float), self.f.low.to_numpy(float)
        pos = {d: i for i, d in enumerate(self.f.index)}
        self.sd3 = {d: structure(pivots(hh[:pos[d] + 1], ll[:pos[d] + 1], 3, 3)) for d in self.days}
        self.score: dict = {}
        self.corr = self._correction()
        self._parents()

    def wstar(self, d):
        i = bisect.bisect_right(self.wk, d) - 1
        return self.wk[i] if i >= 0 else None

    # TREND-ALIGN ------------------------------------------------------------------------------------------------------
    def align(self):
        vals = {}
        for d in self.days:
            t = self.wk.index(self.wstar(d))
            dirs = (self.sw3[t], self.tab.struct[t], self.sd3[d])
            score = max(sum(x > 0 for x in dirs), sum(x < 0 for x in dirs))
            self.score[d] = score
            vals[d] = "ALIGNED" if score == 3 else "PARTIAL" if score == 2 else "MISALIGNED"
        return seq(vals, self.days, self.d0, self.days[-1])

    # TREND-CORRECTION -------------------------------------------------------------------------------------------------
    def _correction(self):
        tab, s0, T = self.tab, self.s0, self.T
        tb = sim_break(tab, s0)
        raw = {}
        for t in range(s0, T + 1):
            p = self.sw3[t]
            if p == 0:
                raw[t] = None
                continue
            prim = "UP" if p > 0 else "DOWN"
            state, _, _, side = tb[t]
            pbd = side.get("pre_break_dir")
            if state in ("UPTREND", "DOWNTREND"):
                s2 = "WITH" if ("UP" if state == "UPTREND" else "DOWN") == prim else "AGAINST"
            elif state == "TRENDLESS" and pbd is not None:
                s2 = "AGAINST" if pbd == prim else "WITH"
            else:
                s2 = "OTHER"
            raw[t] = {"WITH": "STABLE", "AGAINST": "CORRECTION", "OTHER": "OTHER"}[s2]
        first = s0 if raw[s0] in ("STABLE", "CORRECTION") else T
        out, state = {}, None
        for t in range(first, T + 1):
            if raw[t] in ("STABLE", "CORRECTION"):
                new = raw[t]
            elif raw[t] == "OTHER" and state is not None:
                new = state  # keeps the stored state
            else:
                continue
            out[self.wk[t]] = (new, state is not None and new != state)  # (state, changed in this week)
            state = new
        return out

    def correction(self):
        return [(d, s) for d, (s, _) in self.corr.items()]

    # parents of the composites ----------------------------------------------------------------------------------------
    def _parents(self):
        f, tab, s0 = self.f, self.tab, self.s0
        w0 = self.wk[s0]
        st = state_series(f)
        ok = lambda ser, lo: {d: s for d, s in ser.items() if d >= lo and isinstance(s, str)}  # noqa: E731
        self.dp = {"MA200": ok(st["RULE-MA200"], self.d0), "MA50-200": ok(st["RULE-MA50-200"], self.d0),
                   "MA-CONTRACTION": ok(indep("RULE-MA-CONTRACTION", f)[0], self.d0)}
        if not self.sym.startswith("^"):
            self.dp["LIQ"] = ok(indep("RULE-LIQ-ADTV", f)[0], self.d0)
        cross, cv, _ = indep("RULE-STOCH-CROSS", f)
        self.cross_all, self.cv = cross, cv
        sim = sim_break(tab, s0)
        self.wp = {"RSI": ok(st["RULE-RSI-WEEKLY"], w0), "ZONE": ok(st["RULE-STOCH-ZONE"], w0), "CROSS": ok(cross, w0),
                   "ATR": ok(indep("RULE-SYM-ATR-ACCEL", f)[0], w0),
                   "TB": {self.wk[t]: v[0] for t, v in sim.items()},
                   "VB": {self.wk[t]: s for t, s, _, _ in plan("RULE-VOL-BREAKOUT", tab, s0)[0]},
                   "COR": {d: s for d, (s, _) in self.corr.items()}}
        self.w0 = w0

    def cross_changed(self, W):
        i = self.wk.index(W)
        return W > self.w0 and self.cross_all[W] != self.cross_all[self.wk[i - 1]]

    def cx(self, rule, D):
        W = self.wstar(D)
        d = lambda k: self.dp[k].get(D)  # noqa: E731
        w = lambda k: self.wp[k].get(W)  # noqa: E731
        label = self.reg.label(D)
        if rule == "RULE-CX-RALLY-BELOW-MA200":
            ps = (d("MA200"), w("RSI"))
            fn = lambda m, r: m == "NEGATIVE" and r == "ABOVE_70"  # noqa: E731
        elif rule == "RULE-CX-MA-VS-STRUCTURE":
            ps = (d("MA50-200"), w("TB"))
            fn = lambda m, t: m == "SUPPORTIVE" and t == "TRENDLESS"  # noqa: E731
        elif rule == "RULE-CX-CONTRACTION-CHOP":
            ps = (d("MA-CONTRACTION"), w("VB"), label)
            fn = lambda c, v, lb: c == "CONTRACTION" and lb in ("CHOPPY", "UNCERTAIN") and v != "CONFIRMED"  # noqa: E731
        elif rule == "RULE-CX-OSC-TRENDLESS":
            ps = (w("TB"), w("RSI"), w("ZONE"))
            fn = lambda t, r, z: t == "TRENDLESS" and (r != "BETWEEN" or z != "NEUTRAL")  # noqa: E731
        elif rule == "RULE-CX-STOCH-VS-POWER":
            ps = (w("CROSS"), w("RSI"))
            fn = lambda c, r: c == "K_BELOW_D" and r == "ABOVE_70"  # noqa: E731
        elif rule == "RULE-CX-VOL-TRENDLESS":
            ps = (w("VB"), w("TB"))
            fn = lambda v, t: v == "CONFIRMED" and t == "TRENDLESS"  # noqa: E731
        elif rule == "RULE-CX-VOL-CHOPPY":
            ps = (w("VB"), label)
            fn = lambda v, lb: v == "CONFIRMED" and lb == "CHOPPY"  # noqa: E731
        elif rule == "RULE-CX-VOL-MOMENTUM-WEAK":
            ps = (w("VB"), w("ATR"))
            fn = lambda v, a: v == "WEAK" and a == "EXPANDING"  # noqa: E731
        elif rule == "RULE-CX-RESUME-CHOPPY":
            ps = (self.corr.get(W), label)
            fn = lambda c, lb: c[0] == "STABLE" and c[1] and lb == "CHOPPY"  # noqa: E731
        else:  # RULE-CX-LIQ-SIGNAL
            if self.sym.startswith("^"):
                return None
            cr = w("CROSS")
            ps = (d("LIQ"), w("VB"), w("RSI"), cr)
            if None in ps:
                return None
            q = (self.cv["kmin"][W] <= 25) if cr == "K_ABOVE_D" else (self.cv["kmax"][W] >= 75)
            sig = ps[1] == "CONFIRMED" or ps[2] != "BETWEEN" or (self.cross_changed(W) and bool(q))
            return "FLAGGED" if ps[0] == "FAIL" and sig else "CLEAR"
        if None in ps:
            return None  # a parent or the regime is not evaluable: the composite is not evaluable (R-CAT-06)
        return "FLAGGED" if fn(*ps) else "CLEAR"

    def composite(self, rule):
        vals = {D: self.cx(rule, D) for D in self.days}
        return seq(vals, self.days, self.d0, self.days[-1])

    # MKT-* ------------------------------------------------------------------------------------------------------------
    def market(self, rule):
        if self.sym != BENCH:
            return []
        keys = [self.wk[t] for t in range(self.s0, self.T + 1)]
        vals = {}
        for t in range(self.s0, self.T + 1):
            r = self.reg.view(t)
            if r is None:
                continue
            ratio, overlap = r.features.get("retracement_ratio"), r.features["overlap_index"]
            if rule == "RULE-MKT-REGIME":
                vals[self.wk[t]] = r.label
            elif rule == "RULE-MKT-CX-TRENDY-RETRACE":
                if r.label != "TRENDY":
                    vals[self.wk[t]] = "CLEAR"
                elif ratio is not None:
                    vals[self.wk[t]] = "FLAGGED" if 0.85 <= ratio <= 0.95 else "CLEAR"
            else:
                vals[self.wk[t]] = "FLAGGED" if r.label == "MOMENTUM" and overlap >= 0.6 else "CLEAR"
        return seq(vals, keys, keys[0], keys[-1])

    def expect(self, rule):
        """(writes [(point, state)], events [(point, from, to)]) the engine must produce for this rule."""
        if rule == "RULE-TREND-ALIGN":
            w = self.align()
        elif rule == "RULE-TREND-CORRECTION":
            w = self.correction()
        elif rule in MKT:
            w = self.market(rule)
        else:
            w = self.composite(rule)
        return w, trans(w, rule)


# --- the engine runs ---------------------------------------------------------------------------------------------------
def regime_for(bars_, d, now):
    """The benchmark regime series as run_rules builds it: from the benchmark's complete bars up to date `d`."""
    return rl.build_regime([b for b in bars_[BENCH] if b.session_date <= d], CAL[BENCH], now)


@pytest.fixture(scope="module")
def reg(bars):
    return Reg(done_frame(bars[BENCH]))


@pytest.fixture(scope="module")
def world(bars):
    """Seed at the 300th bar, then one catch-up run to NOW, per symbol; the writes of both runs per rule."""
    out = {}
    for sym in SYMS:
        bs = bars[sym]
        d0, t0 = at_seed(bs, sym)
        r0 = None if sym == BENCH else regime_for(bars, d0, t0)
        rN = None if sym == BENCH else rl.build_regime(bars[BENCH], CAL[BENCH], NOW)
        o0 = evaluate_all(sym, bs[:SEED_BARS], {}, t0, regime=r0)
        states = apply({}, o0)
        o1 = evaluate_all(sym, bs, dict(states), NOW, regime=rN)
        writes: dict[str, list] = {}
        for o in (o0, o1):
            for w in o.writes:
                writes.setdefault(w.state.rule_id, []).append(w)
        final = apply(dict(states), o1)
        out[sym] = SimpleNamespace(d0=d0, t0=t0, o0=o0, o1=o1, writes=writes, states=final, base=states, regN=rN)
    return out


@pytest.fixture(scope="module")
def oracle(bars, reg):
    return {sym: Sym(sym, bars[sym], bars[sym][SEED_BARS - 1].session_date, reg) for sym in SYMS}


# --- registration, config -----------------------------------------------------------------------------------------------
def test_wave3_rules_are_registered_everywhere_with_matching_tables():
    ids = rl.WAVE3_RULE_IDS
    assert len(ids) == 15 and len(set(ids)) == 15 and ids == ("RULE-TREND-ALIGN", "RULE-TREND-CORRECTION") + MKT + CX
    assert len(CX) == 10 and set(ids) <= set(rl.RULE_IDS) and len(set(rl.RULE_IDS)) == 37
    for r in ids:
        assert r in rl.TIMEFRAME and r in rl.STATES and r in rl.INPUTS
        assert (r in rl.EMIT_ONLY) == (r not in ("RULE-TREND-ALIGN", "RULE-TREND-CORRECTION"))  # those two emit any change
    assert {"RULE-TREND-CORRECTION"} | set(MKT) | set(CX) <= rl.SIDE_RULES
    for r in CX:  # R-CAT-06: parents are evaluated before the composite
        for p in rl.CX_PARENTS[r]:
            assert rl.RULE_IDS.index(p) < rl.RULE_IDS.index(r)
    assert rl.RULE_IDS.index("RULE-TREND-BREAK") < rl.RULE_IDS.index("RULE-TREND-CORRECTION")
    assert rl.RULE_IDS.index("RULE-MKT-REGIME") < rl.RULE_IDS.index("RULE-MKT-CX-TRENDY-RETRACE")
    assert rl.STATES["RULE-TREND-ALIGN"] == ("ALIGNED", "PARTIAL", "MISALIGNED")
    assert rl.STATES["RULE-TREND-CORRECTION"] == ("STABLE", "CORRECTION")
    assert rl.STATES["RULE-MKT-REGIME"] == LABELS
    assert all(rl.STATES[r] == ("CLEAR", "FLAGGED") for r in CX + MKT[1:])
    assert rl.EQUITY_ONLY >= {"RULE-CX-LIQ-SIGNAL"}
    assert all(rl.EMIT_ONLY[r] == {("CLEAR", "FLAGGED")} for r in CX) and all(rl.EMIT_ONLY[r] == set() for r in MKT)


def test_default_config_table_holds_the_catalogue_values_by_name():
    want = {"SW3_L": 3, "SW3_R": 3, "SD3_L": 3, "SD3_R": 3, "TREND_ALIGN_ALIGNED": 3, "TREND_ALIGN_PARTIAL": 2,
            "TREND_ALIGN_WARMUP_WEEKS": 45, "SW3_WARMUP_WEEKS": 45, "REGIME_WARMUP_WEEKS": 24, "REGIME_MAX_AGE_DAYS": 7,
            "TRENDY_RETRACE_MIN": 0.85, "TRENDY_RETRACE_MAX": 0.95, "MOM_OVERLAP_MIN": 0.60,
            "CX_CHOP_LABELS": ("CHOPPY", "UNCERTAIN"), "MKT_BENCHMARK": "^GDAXI", "WEEK_SESSIONS": 5}
    for k, v in want.items():
        assert rl.RULE_DEFAULTS[k] == v, k
    assert rl.OSCILLATOR_BIAS == {"CHOPPY": "MEAN_REVERT", "TRENDY": "TREND_CONFIRM", "MOMENTUM": "TREND_CONFIRM",
                                  "UNCERTAIN": "NEUTRAL"}
    assert rl.warmup("RULE-TREND-ALIGN") == 225 and rl.warmup("RULE-TREND-CORRECTION") == 45
    assert all(rl.warmup(r) == 24 for r in MKT)
    assert rl.warmup("RULE-CX-CONTRACTION-CHOP") == 270 and rl.warmup("RULE-CX-RALLY-BELOW-MA200") == 200
    assert all(rl.warmup(r) <= SEED_BARS for r in rl.WAVE3_RULE_IDS)


def test_config_table_drives_the_flag_bands_and_the_chop_labels(monkeypatch):
    run = market_run("TRENDY", 0.9, 0.5)
    assert rl._advance_market("RULE-MKT-CX-TRENDY-RETRACE", D, run).state == "FLAGGED"
    monkeypatch.setitem(rl.RULE_DEFAULTS, "TRENDY_RETRACE_MIN", 0.91)
    assert rl._advance_market("RULE-MKT-CX-TRENDY-RETRACE", D, run).state == "CLEAR"
    monkeypatch.setitem(rl.RULE_DEFAULTS, "TRENDY_RETRACE_MIN", 0.85)
    monkeypatch.setitem(rl.RULE_DEFAULTS, "TRENDY_RETRACE_MAX", 0.89)
    assert rl._advance_market("RULE-MKT-CX-TRENDY-RETRACE", D, run).state == "CLEAR"
    mom = market_run("MOMENTUM", None, 0.65)
    assert rl._advance_market("RULE-MKT-CX-MOM-OVERLAP", D, mom).state == "FLAGGED"
    monkeypatch.setitem(rl.RULE_DEFAULTS, "MOM_OVERLAP_MIN", 0.7)
    assert rl._advance_market("RULE-MKT-CX-MOM-OVERLAP", D, mom).state == "CLEAR"
    parents = {"RULE-MA-CONTRACTION": rs("CONTRACTION", "RULE-MA-CONTRACTION"), "RULE-VOL-BREAKOUT": rs("NONE", "RULE-VOL-BREAKOUT")}
    assert rl._advance_cx("RULE-CX-CONTRACTION-CHOP", D, cx_run(parents, "UNCERTAIN")).state == "FLAGGED"
    monkeypatch.setitem(rl.RULE_DEFAULTS, "CX_CHOP_LABELS", ("CHOPPY",))
    assert rl._advance_cx("RULE-CX-CONTRACTION-CHOP", D, cx_run(parents, "UNCERTAIN")).state == "CLEAR"


# --- one test per rule and symbol: last bar, transitions, events ---------------------------------------------------------------
@pytest.mark.parametrize("rule,sym", CASES, ids=CASE_IDS)
def test_state_on_the_last_bar_and_one_event_per_transition_match_the_independent_calculation(world, oracle, reg, rule, sym):
    w, events = oracle[sym].expect(rule)
    wd = world[sym]
    got = wd.writes.get(rule, [])
    assert [(x.state.last_session_date, x.state.state) for x in got] == w
    if w:  # (a) the state stored after the last bar
        last = wd.states[rule]
        assert (last.last_session_date, last.state) == w[-1] and last.symbol == sym and last.rule_id == rule
        assert sum(x.seeded for x in got) == 1 and got[0].seeded and got[0].event is None  # silent seed, once
    else:
        assert rule not in wd.states
    # (b) one event per transition, ascending, nothing else
    evs = [x.event for x in got if x.event]
    assert [(e.session_date, e.state_from, e.state_to) for e in evs] == events
    assert [e.session_date for e in evs] == sorted({e.session_date for e in evs})
    for e in evs:
        assert e.family == "SYMBOL_RULE" and e.symbol == sym and e.subject_id == rule and e.source_ref == f"rules:{rule}"
        assert e.text.startswith(f"{rule} {sym}:") and re.fullmatch(r"[^\r\n]+", e.text)
        assert e.context.get("market_regime") in LABELS
    if rule in MKT:
        assert evs == []  # no event in v0.1: stored and shown as context.market_regime
    if sym != BENCH and rule in MKT:
        assert got == [] and rule not in wd.states  # M scope: stored under the benchmark only
    if sym == BENCH and rule == "RULE-CX-LIQ-SIGNAL":
        assert rule in wd.o1.not_evaluable and got == []


def test_every_wave3_rule_holds_a_state_on_some_fixture_and_the_fixtures_have_real_transitions(world, oracle):
    held = {r: sum(len(world[s].writes.get(r, [])) for s in SYMS) for r in rl.WAVE3_RULE_IDS}
    assert all(n >= 1 for n in held.values()), held
    n_ev = {r: sum(1 for s in SYMS for x in world[s].writes.get(r, []) if x.event) for r in rl.WAVE3_RULE_IDS}
    # facts of the real fixtures (checked while writing); the other rules are covered by the truth tables below
    for r in ("RULE-TREND-ALIGN", "RULE-CX-MA-VS-STRUCTURE", "RULE-CX-OSC-TRENDLESS", "RULE-CX-VOL-TRENDLESS"):
        assert n_ev[r] >= 1, (r, n_ev)
    assert sum(n_ev.values()) >= 8, n_ev
    # the benchmark regime changes label during the fixture (so MKT-REGIME is more than one constant)
    labels = {s for _, s in oracle[BENCH].expect("RULE-MKT-REGIME")[0]}
    assert labels <= set(LABELS) and labels


def test_events_carry_the_benchmark_regime_tag_and_the_oscillator_bias_of_that_week(world, bars, reg):
    n = 0
    for sym in SYMS:
        for rule, ws in world[sym].writes.items():
            for x in ws:
                if not x.event:
                    continue
                label = reg.label(x.event.session_date)
                assert x.event.context.get("market_regime") == label, (sym, rule, x.event.session_date)
                if rule in rl.OSC_RULES and label:
                    assert x.event.context["oscillator_bias"] == rl.OSCILLATOR_BIAS[label]
                elif rule not in rl.OSC_RULES:
                    assert "oscillator_bias" not in x.event.context
                n += 1
    assert n >= 20


def test_align_events_carry_the_alignment_score_and_the_text_names_score_and_thresholds(world, oracle):
    n = 0
    for sym in SYMS:
        for x in world[sym].writes["RULE-TREND-ALIGN"]:
            if x.event:
                score = oracle[sym].score[x.event.session_date]
                assert x.event.context["alignment_score"] == score
                assert f"score {score} of 3" in x.event.text and "aligned needs 3" in x.event.text
                assert "partial needs 2" in x.event.text and x.state.inputs["W_STRUCT_SW3"] in (-1, 0, 1)
                n += 1
    assert n >= 1


def test_correction_changes_are_remembered_in_side_state_for_the_resume_composite(world, oracle):
    for sym in SYMS:
        for x in world[sym].writes.get("RULE-TREND-CORRECTION", []):
            _, changed = oracle[sym].corr[x.state.last_session_date]
            assert ("changed_from" in x.state.inputs and x.state.state_since == x.state.last_session_date) == changed
            if "changed_from" in x.state.inputs:  # carried while the state is unchanged: always the other state
                assert x.state.inputs["changed_from"] != x.state.state
            assert x.state.inputs["primary"] in ("UP", "DOWN")
    for sym in SYMS:  # STOCH-CROSS keeps the same marker (LIQ-SIGNAL reads "cross changed within the week")
        o = oracle[sym]
        for x in world[sym].writes["RULE-STOCH-CROSS"]:
            assert ("changed_from" in x.state.inputs and x.state.state_since == x.state.last_session_date) == \
                o.cross_changed(x.state.last_session_date)


def test_regime_series_follows_classify_history_and_refuses_old_or_short_history(bars, reg):
    f = done_frame(bars[BENCH])
    w = weekly(f)
    rs_ = rl.RegimeSeries(w)
    assert rs_.at(w.index[22]) is None and rs_.at(w.index[23]).label == reg.view(23).label
    for i in (23, 40, len(w) - 1):
        v = rs_.at(w.index[i])
        r = reg.view(i)
        assert (v.label, v.week) == (r.label, w.index[i]) and v.features == dict(r.features)
        assert rs_.at(w.index[i] + timedelta(days=1)).week == w.index[i]  # still the newest week until the next completes
    assert rs_.at(w.index[-1] + timedelta(days=7)).week == w.index[-1]  # 7 days old: still usable
    assert rs_.at(w.index[-1] + timedelta(days=8)) is None  # older than REGIME_MAX_AGE_DAYS: not evaluable
    assert rs_.at(w.index[0] - timedelta(days=1)) is None


# --- truth tables (the real fixtures hold few transitions of some composites) ------------------------------------------------------------
D = date(2026, 6, 5)  # a Friday: weekly parents are read at this week


class Stub:
    def __init__(self, label=None, view=None):
        self.l, self.v = label, view

    def label(self, d):
        return self.l

    def at(self, d):
        return self.v


def rs(state, rid, inputs=None, since=D, last=D):
    return rl.RuleState("X", rid, state, since, last, dict(inputs or {}), NOW, RUN)


def cx_run(parents, label):
    hist = {rid: {D: s} for rid, s in parents.items() if s is not None}
    return rl.RunSide({D: 0}, [D], regime=Stub(label) if label else None, hist=hist)


def market_run(label, ratio, overlap, week=D):
    feats = {"overlap_index": overlap, "atr_change_rate": 1.1, "retracement_ratio": ratio, "swing_structure": "UP"}
    view = rl.RegimeView(label, 61.5, feats, week)
    return rl.RunSide({D: 0}, [D], regime=Stub(label, view), hist={"RULE-MKT-REGIME": {D: rs(label, "RULE-MKT-REGIME")}})


TRUTH = {
    "RULE-CX-RALLY-BELOW-MA200": lambda s, lb: s["RULE-MA200"] == "NEGATIVE" and s["RULE-RSI-WEEKLY"] == "ABOVE_70",
    "RULE-CX-MA-VS-STRUCTURE": lambda s, lb: s["RULE-MA50-200"] == "SUPPORTIVE" and s["RULE-TREND-BREAK"] == "TRENDLESS",
    "RULE-CX-CONTRACTION-CHOP": lambda s, lb: (s["RULE-MA-CONTRACTION"] == "CONTRACTION" and lb in ("CHOPPY", "UNCERTAIN")
                                               and s["RULE-VOL-BREAKOUT"] != "CONFIRMED"),
    "RULE-CX-OSC-TRENDLESS": lambda s, lb: s["RULE-TREND-BREAK"] == "TRENDLESS" and (
        s["RULE-RSI-WEEKLY"] != "BETWEEN" or s["RULE-STOCH-ZONE"] != "NEUTRAL"),
    "RULE-CX-STOCH-VS-POWER": lambda s, lb: s["RULE-STOCH-CROSS"] == "K_BELOW_D" and s["RULE-RSI-WEEKLY"] == "ABOVE_70",
    "RULE-CX-VOL-TRENDLESS": lambda s, lb: s["RULE-VOL-BREAKOUT"] == "CONFIRMED" and s["RULE-TREND-BREAK"] == "TRENDLESS",
    "RULE-CX-VOL-CHOPPY": lambda s, lb: s["RULE-VOL-BREAKOUT"] == "CONFIRMED" and lb == "CHOPPY",
    "RULE-CX-VOL-MOMENTUM-WEAK": lambda s, lb: s["RULE-VOL-BREAKOUT"] == "WEAK" and s["RULE-SYM-ATR-ACCEL"] == "EXPANDING",
}


@pytest.mark.parametrize("rule", sorted(TRUTH))
def test_composite_truth_table_every_parent_combination_and_regime_label(rule):
    parents = rl.CX_PARENTS[rule]
    labels = LABELS if rule in rl.CX_NEEDS_REGIME else (None,)
    n = 0
    for combo in itertools.product(*(rl.STATES[p] for p in parents)):
        for lb in labels:
            ps = {p: rs(s, p) for p, s in zip(parents, combo)}
            got = rl._advance_cx(rule, D, cx_run(ps, lb))
            assert got.state == ("FLAGGED" if TRUTH[rule](dict(zip(parents, combo)), lb) else "CLEAR"), (combo, lb)
            n += 1
        for missing in parents:  # R-CAT-06: a parent without a state makes the composite not evaluable
            ps = {p: rs(s, p) for p, s in zip(parents, combo) if p != missing}
            assert rl._advance_cx(rule, D, cx_run(ps, labels[0] if labels[0] else None)) is None
    assert n == int(np.prod([len(rl.STATES[p]) for p in parents])) * len(labels)
    if rule in rl.CX_NEEDS_REGIME:  # C8 unusable: not evaluable
        ps = {p: rs(rl.STATES[p][0], p) for p in parents}
        assert rl._advance_cx(rule, D, cx_run(ps, None)) is None


def test_composite_reads_the_weekly_parent_of_the_last_completed_week_and_the_daily_parent_of_the_session():
    wed = D - timedelta(days=2)  # a Wednesday of the next, incomplete week: the weekly parent is still last Friday's
    rule = "RULE-CX-VOL-MOMENTUM-WEAK"
    ps = {"RULE-VOL-BREAKOUT": rs("WEAK", "RULE-VOL-BREAKOUT"), "RULE-SYM-ATR-ACCEL": rs("EXPANDING", "RULE-SYM-ATR-ACCEL", last=wed)}
    hist = {"RULE-VOL-BREAKOUT": {D: ps["RULE-VOL-BREAKOUT"]}, "RULE-SYM-ATR-ACCEL": {D: ps["RULE-SYM-ATR-ACCEL"]}}
    nxt = D + timedelta(days=5)  # Wednesday of the next week
    run = rl.RunSide({D: 0}, [D], hist=hist)
    assert rl._advance_cx(rule, nxt, run).state == "FLAGGED"
    assert rl._advance_cx(rule, D - timedelta(days=7), run) is None  # no completed week yet on or before the session
    daily = {"RULE-MA200": {nxt: rs("NEGATIVE", "RULE-MA200", last=nxt)}, "RULE-RSI-WEEKLY": {D: rs("ABOVE_70", "RULE-RSI-WEEKLY")}}
    run = rl.RunSide({D: 0}, [D], hist=daily)
    assert rl._advance_cx("RULE-CX-RALLY-BELOW-MA200", nxt, run).state == "FLAGGED"
    assert rl._advance_cx("RULE-CX-RALLY-BELOW-MA200", nxt + timedelta(days=1), run) is None  # daily parent must be that session's


@pytest.mark.parametrize("changed", [True, False])
@pytest.mark.parametrize("state", ["STABLE", "CORRECTION"])
@pytest.mark.parametrize("label", LABELS)
def test_resume_choppy_needs_a_correction_to_stable_change_within_the_week_and_a_choppy_benchmark(label, state, changed):
    inputs = {"primary": "UP", **({"changed_from": "CORRECTION" if state == "STABLE" else "STABLE"} if changed else {})}
    p = rs(state, "RULE-TREND-CORRECTION", inputs, since=D if changed else D - timedelta(days=14))
    got = rl._advance_cx("RULE-CX-RESUME-CHOPPY", D, cx_run({"RULE-TREND-CORRECTION": p}, label))
    assert got.state == ("FLAGGED" if state == "STABLE" and changed and label == "CHOPPY" else "CLEAR")
    # a stored change of an earlier week is not "within the last completed week"
    old = rs(state, "RULE-TREND-CORRECTION", inputs, since=D - timedelta(days=7))
    assert rl._advance_cx("RULE-CX-RESUME-CHOPPY", D, cx_run({"RULE-TREND-CORRECTION": old}, label)).state == "CLEAR"


@pytest.mark.parametrize("kmin,kmax,qualified", [(25.0, 75.0, True), (25.01, 74.99, False), (0.0, 100.0, True), (50.0, 50.0, False)])
def test_liq_signal_truth_table_over_every_parent_combination(kmin, kmax, qualified):
    rule = "RULE-CX-LIQ-SIGNAL"
    for adtv, vb, rsi, cross, changed in itertools.product(rl.STATES["RULE-LIQ-ADTV"], rl.STATES["RULE-VOL-BREAKOUT"],
                                                           rl.STATES["RULE-RSI-WEEKLY"], rl.STATES["RULE-STOCH-CROSS"],
                                                           (True, False)):
        sc_in = {"K_MIN": kmin, "K_MAX": kmax, "STOCH_K": 40.0, "STOCH_D": 41.0, **({"changed_from": "x"} if changed else {})}
        ps = {"RULE-LIQ-ADTV": rs(adtv, "RULE-LIQ-ADTV", {"ADTV": 300000.0}), "RULE-VOL-BREAKOUT": rs(vb, "RULE-VOL-BREAKOUT"),
              "RULE-RSI-WEEKLY": rs(rsi, "RULE-RSI-WEEKLY", {"RSI14": 72.0}),
              "RULE-STOCH-CROSS": rs(cross, "RULE-STOCH-CROSS", sc_in, since=D if changed else D - timedelta(days=21))}
        zone = (kmin <= 25) if cross == "K_ABOVE_D" else (kmax >= 75)
        assert zone == qualified or cross is None
        signal = vb == "CONFIRMED" or rsi != "BETWEEN" or (changed and zone)
        got = rl._advance_cx(rule, D, cx_run(ps, None))
        assert got.state == ("FLAGGED" if adtv == "FAIL" and signal else "CLEAR"), (adtv, vb, rsi, cross, changed)
        if got.state == "FLAGGED":
            assert got.x["signals"]
    ps.pop("RULE-STOCH-CROSS")
    assert rl._advance_cx(rule, D, cx_run(ps, None)) is None


def test_correction_truth_table_primary_direction_against_the_trend_break_state():
    for p, tb, pbd, stored in itertools.product((1.0, -1.0, 0.0), rl.STATES["RULE-TREND-BREAK"], (None, "UP", "DOWN"),
                                                (None, "STABLE", "CORRECTION")):
        run = rl.RunSide({D: 0}, [D], hist={"RULE-TREND-BREAK": {D: rs(tb, "RULE-TREND-BREAK", {"pre_break_dir": pbd} if pbd else {})}})
        st = rs(stored, "RULE-TREND-CORRECTION") if stored else None
        got = rl._advance_correction({"STRUCT_SW3": p}, st, D, run)
        prim = "UP" if p > 0 else "DOWN"
        if p == 0:
            want = None
        elif tb in ("UPTREND", "DOWNTREND"):
            want = "STABLE" if ("UP" if tb == "UPTREND" else "DOWN") == prim else "CORRECTION"
        elif tb == "TRENDLESS" and pbd:
            want = "CORRECTION" if pbd == prim else "STABLE"
        else:
            want = stored  # OTHER keeps the stored state (None without one: not evaluable)
        assert (got.state if got else None) == want, (p, tb, pbd, stored)
        if got:
            assert got.ctx == {"direction": prim} and got.side == {"primary": prim}
    empty = rl.RunSide({D: 0}, [D])
    assert rl._advance_correction({"STRUCT_SW3": 1.0}, None, D, empty) is None  # the parent has no state: not evaluable


@pytest.mark.parametrize("label", LABELS)
@pytest.mark.parametrize("ratio", [None, 0.0, 0.849, 0.85, 0.9, 0.95, 0.951, 1.2])
@pytest.mark.parametrize("overlap", [0.0, 0.59, 0.6, 0.61, 1.0])
def test_market_rules_truth_table_band_and_overlap_boundaries(label, ratio, overlap):
    run = market_run(label, ratio, overlap)
    assert rl._advance_market("RULE-MKT-REGIME", D, run).state == label
    got = rl._advance_market("RULE-MKT-CX-TRENDY-RETRACE", D, run)
    if label == "TRENDY" and ratio is None:
        assert got is None  # too few pivots: not evaluable, never a calm state
    else:
        assert got.state == ("FLAGGED" if label == "TRENDY" and 0.85 <= ratio <= 0.95 else "CLEAR")
    assert rl._advance_market("RULE-MKT-CX-MOM-OVERLAP", D, run).state == (
        "FLAGGED" if label == "MOMENTUM" and overlap >= 0.6 else "CLEAR")


def test_market_rules_are_not_evaluable_without_a_current_regime_week_or_without_the_parent():
    stale = market_run("TRENDY", 0.9, 0.5, week=D - timedelta(days=7))
    assert all(rl._advance_market(r, D, stale) is None for r in MKT)
    assert all(rl._advance_market(r, D, rl.RunSide({D: 0}, [D])) is None for r in MKT)
    noparent = market_run("TRENDY", 0.9, 0.5)
    noparent.hist.clear()
    assert rl._advance_market("RULE-MKT-CX-TRENDY-RETRACE", D, noparent) is None
    assert rl._advance_market("RULE-MKT-CX-MOM-OVERLAP", D, noparent) is None
    assert rl._advance_market("RULE-MKT-REGIME", D, noparent).state == "TRENDY"


def test_trend_align_score_counts_the_majority_direction_over_the_three_scales():
    for a, b, c in itertools.product((-1.0, 0.0, 1.0), repeat=3):
        v = {"W_STRUCT_SW3": a, "W_STRUCT_SW1": b, "STRUCT_SD3": c}
        score = max([a, b, c].count(1.0), [a, b, c].count(-1.0))
        assert rl.align_score(v) == score
        assert rl.classify("RULE-TREND-ALIGN", v, None) == ("ALIGNED" if score == 3 else "PARTIAL" if score == 2 else "MISALIGNED")


# --- warm-up -----------------------------------------------------------------------------------------------------------------------
def applicable(sym, regime):
    out = set(rl.WAVE3_RULE_IDS)
    if sym != BENCH:
        out -= set(MKT)
    if sym.startswith("^"):
        out -= {"RULE-CX-LIQ-SIGNAL"}
    if regime is None and sym != BENCH:
        out -= rl.CX_NEEDS_REGIME
    return out


@pytest.mark.parametrize("sym", list(SYMS))
def test_no_state_and_no_event_before_enough_history_for_any_wave3_rule(bars, sym):
    bs = bars[sym]
    for n in (60, 150, 250, SEED_BARS - 1):
        d = bs[n - 1].session_date
        regime = None if sym == BENCH else regime_for(bars, d, after_close(sym, d))
        out = evaluate_all(sym, bs[:n], {}, after_close(sym, d), regime=regime)
        assert out.writes == [] and [f.failure_id for f in out.findings] == ["F-RULES-01"], (sym, n)
        assert applicable(sym, regime) <= set(out.findings[0].context["rules"]), (sym, n)


@pytest.mark.parametrize("sym", list(SYMS))
def test_stepping_through_the_warm_up_never_seeds_or_emits_a_wave3_rule_early(bars, sym):
    bs = bars[sym]
    states, evs, seeded_at = {}, [], {}
    for i in range(150, len(bs), 9):
        d = bs[i].session_date
        now = after_close(sym, d)
        regime = None if sym == BENCH else regime_for(bars, d, now)
        out = evaluate_all(sym, bs[: i + 1], states, now, regime=regime)
        evs += [w.event for w in out.writes if w.event and w.event.subject_id in WAVE3]
        apply(states, out)
        for r in WAVE3 & set(states):
            seeded_at.setdefault(r, states[r].state_since)  # the silent seed's own session date
        if i + 1 < SEED_BARS:
            assert not (set(states) & WAVE3) and out.writes == []
    assert min(s.state_since for r, s in states.items() if r in WAVE3) >= bs[SEED_BARS - 1].session_date - pd.Timedelta(days=7)
    assert all(e.session_date > seeded_at[e.subject_id] for e in evs)


def test_weekly_warm_up_lengths_gate_the_trend_and_market_rules(bars, monkeypatch):
    monkeypatch.setattr(rl, "MIN_HISTORY_SESSIONS", 40)  # let the per-rule warm-up be the limit
    bs = bars[BENCH]
    full = done_frame(bs)
    for n in range(45, 330, 12):
        cut = bs[:n]
        weeks = Tab(full.iloc[:n]).n
        out = evaluate_all(BENCH, cut, {}, after_close(BENCH, cut[-1].session_date))
        have = {w.state.rule_id for w in out.writes if w.state.rule_id in WAVE3}
        daily = {"RULE-TREND-ALIGN": n} | {r: n for r in CX}
        for r in rl.WAVE3_RULE_IDS:
            need = rl.warmup(r)
            size = daily.get(r, weeks)
            if size < need:
                assert r not in have, (n, weeks, r)
        assert ("RULE-TREND-ALIGN" in have) == (n >= 225) and ("RULE-MKT-REGIME" in have) == (weeks >= 24), (n, weeks, have)
        assert ("RULE-TREND-CORRECTION" in have) <= (weeks >= 45)


# --- re-run, stepwise = catch-up, JSON round trip -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("sym", list(SYMS))
def test_a_rerun_on_identical_bars_writes_nothing_and_side_state_survives_json(bars, world, sym):
    wd = world[sym]
    states = {r: replace(s, inputs=json.loads(json.dumps(s.inputs))) for r, s in wd.states.items()}
    assert any(r in WAVE3 for r in states)
    again = evaluate_all(sym, bars[sym], states, NOW, regime=wd.regN)
    assert again.writes == [] and again.findings == wd.o1.findings and again.not_evaluable == wd.o1.not_evaluable


@pytest.mark.parametrize("sym", list(SYMS))
def test_stepwise_runs_equal_one_catch_up_run(bars, world, sym):
    """R-CAT-07: the side state in `inputs` carries the machines from run to run (no replay, no loss)."""
    bs, wd = bars[sym], world[sym]
    base = wd.base
    want = [(rid, x.event.session_date, x.event.state_from, x.event.state_to) for rid, ws in wd.writes.items() for x in ws
            if x.event and rid in WAVE3]
    states, got = dict(base), []
    for i in range(SEED_BARS, len(bs) + 1, 5):
        d = bs[i - 1].session_date
        now = after_close(sym, d)
        regime = None if sym == BENCH else regime_for(bars, d, now)
        out = evaluate_all(sym, bs[:i], states, now, regime=regime)
        got += [(w.state.rule_id, w.event.session_date, w.event.state_from, w.event.state_to) for w in out.writes
                if w.event and w.state.rule_id in WAVE3]
        states = {r: replace(s, inputs=json.loads(json.dumps(s.inputs))) for r, s in apply(states, out).items()}
    out = evaluate_all(sym, bs, states, NOW, regime=wd.regN)
    got += [(w.state.rule_id, w.event.session_date, w.event.state_from, w.event.state_to) for w in out.writes
            if w.event and w.state.rule_id in WAVE3]
    states = apply(states, out)
    stepped = {r for r in WAVE3 if r in base}  # the rules that already had a state at the seed (no replay otherwise)
    assert sorted(g for g in got if g[0] in stepped) == sorted(w for w in want if w[0] in stepped)
    for r in stepped:
        assert (states[r].state, states[r].last_session_date) == (wd.states[r].state, wd.states[r].last_session_date), r


# --- Postgres ----------------------------------------------------------------------------------------------------------------------------
def test_postgres_run_inserts_one_event_per_wave3_transition_and_a_rerun_inserts_nothing(pg, bars, reg):
    load(pg)
    seed_day = date(2026, 11, 19)
    t0 = max(after_close(s, seed_day) for s in SYMS)
    first = rl.run_rules(pg, ENTRIES, t0, RUN)
    assert first.inserted == 0 and first.transitions == []
    counts = dict(pg.execute("SELECT rule_id, count(*) FROM rule_state GROUP BY rule_id").fetchall())
    assert counts["RULE-TREND-ALIGN"] == 3 and counts["RULE-MKT-REGIME"] == 1  # M scope: one row, under the benchmark
    assert counts["RULE-MKT-CX-TRENDY-RETRACE"] == 1 and counts["RULE-MKT-CX-MOM-OVERLAP"] == 1
    assert counts["RULE-CX-LIQ-SIGNAL"] == 2  # equity-only
    assert pg.execute("SELECT count(*) FROM rule_state WHERE rule_id = ANY(%s) AND symbol <> %s",
                      (list(MKT), BENCH)).fetchone()[0] == 0
    res = rl.run_rules(pg, ENTRIES, NOW, RUN)
    want = []
    for sym in SYMS:
        o = Sym(sym, bars[sym], seed_day, reg)
        for rule in rl.WAVE3_RULE_IDS:
            want += [(sym, rule, a, b) for _, a, b in o.expect(rule)[1]]
    got_rows = [r for r in rule_events(pg) if r[1] in WAVE3]
    assert sorted((s, r, a, b) for s, r, a, b, _, _ in got_rows) == sorted(want) and len(want) >= 4
    assert res.ignored == 0 and all(c.get("market_regime") in LABELS for *_, c in got_rows)
    assert all(re.fullmatch(r"[^\r\n]+", t) for *_, t, _ in got_rows)
    final = rl.load_rule_states(pg)
    for sym in SYMS:
        o = Sym(sym, bars[sym], seed_day, reg)
        for rule in rl.WAVE3_RULE_IDS:
            w = o.expect(rule)[0]
            if w:
                s = final[(sym, rule)]
                assert (s.last_session_date, s.state) == w[-1], (sym, rule)
            else:
                assert (sym, rule) not in final, (sym, rule)
    snap = pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, inputs FROM rule_state ORDER BY 1, 2").fetchall()
    n_events = pg.execute("SELECT count(*) FROM events").fetchone()[0]
    rerun = rl.run_rules(pg, ENTRIES, NOW, uuid4())
    assert rerun.rows == 0 and rerun.inserted == 0 and rerun.ignored == 0 and rerun.transitions == []
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == n_events
    assert pg.execute("SELECT symbol, rule_id, state, state_since, last_session_date, inputs FROM rule_state ORDER BY 1, 2").fetchall() == snap


def test_wave3_rule_ids_are_stored_and_unknown_ids_are_rejected_in_code(pg):
    import uuid
    from datetime import date

    def st(r):
        return rl.RuleState("X", r, "S", date(2026, 12, 9), date(2026, 12, 9),
                            {"primary": "UP", "changed_from": "CORRECTION", "parents": {"RULE-MA200": "NEGATIVE"}},
                            NOW, uuid.uuid4())

    rl.save_rule_state(pg, st("RULE-MA200"))
    for r in rl.WAVE3_RULE_IDS:
        rl.save_rule_state(pg, st(r))
    assert pg.execute("SELECT count(*) FROM rule_state").fetchone()[0] == 16
    with pytest.raises(ValueError, match="unknown rule id"):
        rl.save_rule_state(pg, st("RULE-CX-NOPE"))
    assert all(rl.validate_rule_id(r) == r for r in rl.RULE_IDS)


# --- no order, size or trade fields; texts ---------------------------------------------------------------------------------------------------
def test_no_wave3_state_or_event_carries_an_order_size_or_trade_field(world):
    forbidden = re.compile(r"position|holding|cash|broker|order|size|quantity|shares|amount|balance|stop|entry|target", re.I)
    n = 0
    for sym in SYMS:
        for rule, ws in world[sym].writes.items():
            if rule not in WAVE3:
                continue
            for w in ws:
                assert not any(forbidden.search(k) for k in w.state.inputs), (rule, w.state.inputs)
                if w.event:
                    n += 1
                    assert not any(forbidden.search(k) for k in w.event.context)
                    assert not FORBIDDEN_TEXT.search(w.event.text), w.event.text
                    assert not re.search(r"[_*`\[<>]", w.event.text) and w.event.text.count(". ") == 0, w.event.text
    assert n >= 8
    assert not any(re.search(r"stop|size|order|position|cash", k) for k in ev.CONTEXT_KEYS["SYMBOL_RULE"])
    assert {"alignment_score", "market_regime", "oscillator_bias"} <= set(ev.CONTEXT_KEYS["SYMBOL_RULE"])


def fake_parents(rule):
    inputs = {"close": 101.25, "MA200": 110.5, "MA50": 120.75, "RSI14": 72.5, "STOCH_K": 81.25, "STOCH_D": 84.5,
              "SLOPE_PCTILE": 0.1, "RANGE_PCTILE": 0.2, "RVOL": 1.75, "ATR_RATIO": 1.6, "ADTV": 123456.0,
              "K_MIN": 10.0, "K_MAX": 90.0, "break_week": "2026-06-26", "primary": "UP", "changed_from": "CORRECTION"}
    states = {"RULE-MA200": "NEGATIVE", "RULE-RSI-WEEKLY": "ABOVE_70", "RULE-MA50-200": "SUPPORTIVE", "RULE-TREND-BREAK": "TRENDLESS",
              "RULE-MA-CONTRACTION": "CONTRACTION", "RULE-VOL-BREAKOUT": "CONFIRMED", "RULE-STOCH-ZONE": "OVERBOUGHT",
              "RULE-STOCH-CROSS": "K_BELOW_D", "RULE-SYM-ATR-ACCEL": "EXPANDING", "RULE-TREND-CORRECTION": "STABLE",
              "RULE-LIQ-ADTV": "FAIL"}
    return {p: rs(states[p], p, inputs) for p in rl.CX_PARENTS[rule]}


def test_every_wave3_template_names_rule_symbol_value_and_threshold_in_one_plain_sentence():
    texts = {}
    v = {"close": 123.456, "W_STRUCT_SW3": 1.0, "W_STRUCT_SW1": -1.0, "STRUCT_SD3": 1.0}
    for state in rl.STATES["RULE-TREND-ALIGN"]:
        texts[("RULE-TREND-ALIGN", state)] = rl.rule_text("RULE-TREND-ALIGN", state, v, "SAP.DE")
    for state, tb, pbd in (("CORRECTION", "UPTREND", None), ("STABLE", "TRENDLESS", "DOWN"), ("CORRECTION", "TRENDLESS", "UP")):
        texts[("RULE-TREND-CORRECTION", state + tb)] = rl.rule_text(
            "RULE-TREND-CORRECTION", state, v, "SAP.DE", {"primary": "UP", "s2": "AGAINST", "tb": tb, "pbd": pbd})
    for state in rl.STATES["RULE-MKT-REGIME"]:
        texts[("RULE-MKT-REGIME", state)] = rl.rule_text("RULE-MKT-REGIME", state, {}, BENCH)
    for state in ("CLEAR", "FLAGGED"):
        texts[("TR", state)] = rl.rule_text("RULE-MKT-CX-TRENDY-RETRACE", state, {}, BENCH,
                                            {"regime": "TRENDY", "retracement_ratio": 0.9123})
        texts[("MO", state)] = rl.rule_text("RULE-MKT-CX-MOM-OVERLAP", state, {}, BENCH,
                                            {"regime": "MOMENTUM", "overlap_index": 0.7234})
        for rule in CX:
            x = {"parents": fake_parents(rule), "label": "CHOPPY",
                 "signals": ["a confirmed volume breakout", "weekly RSI14 72.50 outside 30 to 70"]}
            texts[(rule, state)] = rl.rule_text(rule, state, {}, "SAP.DE", x)
    for key, t in texts.items():
        head = key[0] if key[0].startswith("RULE") else {"TR": "RULE-MKT-CX-TRENDY-RETRACE", "MO": "RULE-MKT-CX-MOM-OVERLAP"}[key[0]]
        sym = BENCH if head.startswith("RULE-MKT") else "SAP.DE"
        assert t.startswith(f"{head} {sym}:") and re.fullmatch(r"[^\r\n]+", t) and t.count(". ") == 0, (key, t)
        assert not FORBIDDEN_TEXT.search(t) and not re.search(r"[_*`\[<>]", t), (key, t)
    assert all(x in texts[("RULE-TREND-ALIGN", "PARTIAL")] for x in ("score 2 of 3", "aligned needs 3", "partial needs 2"))
    assert "0.91" in texts[("TR", "FLAGGED")] and "0.85" in texts[("TR", "FLAGGED")] and "0.95" in texts[("TR", "FLAGGED")]
    assert "0.72" in texts[("MO", "FLAGGED")] and "0.60" in texts[("MO", "FLAGGED")]
    assert all(x in texts[("RULE-CX-RALLY-BELOW-MA200", "FLAGGED")] for x in ("101.25", "110.50", "72.50", "70"))
    assert all(x in texts[("RULE-CX-VOL-TRENDLESS", "FLAGGED")] for x in ("1.75", "1.50", "2026-06-26"))
    assert all(x in texts[("RULE-CX-VOL-MOMENTUM-WEAK", "FLAGGED")] for x in ("1.75", "1.00", "1.60", "1.50"))
    assert all(x in texts[("RULE-CX-LIQ-SIGNAL", "FLAGGED")] for x in ("123456", "400000", "confirmed volume breakout"))
    assert "correction starts" in texts[("RULE-TREND-CORRECTION", "CORRECTIONUPTREND")]
    assert "resumption" in texts[("RULE-TREND-CORRECTION", "STABLETRENDLESS")]
