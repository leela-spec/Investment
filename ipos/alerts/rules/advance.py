"""RULES state machines of the rules with side state (R-CAT-07): TREND-BREAK, trailing rules, composites."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from .catalogue import (
    CX_NEEDS_REGIME,
    CX_PARENTS,
    CX_RULE_IDS,
    MKT_RULE_IDS,
    TIMEFRAME,
    P,
    regime_hook,
)
from .derive import RegimeSeries
from .store import RuleState
from .text import _pv, extra_context


@dataclass
class Adv:
    """Result of one `advance` step of a side-state rule."""
    state: str
    side: dict[str, Any] = field(default_factory=dict)  # persisted next to the numeric inputs (R-CAT-07)
    ctx: dict[str, Any] = field(default_factory=dict)  # event context
    x: dict[str, Any] = field(default_factory=dict)  # extra text values (not stored)
    level: Optional[float] = None  # Event.level
    silent: bool = False  # reseed: the state is written, no event


@dataclass
class RunSide:
    """Per-symbol facts of this run shared between the weekly rules (TREND-BREAK is evaluated before the TRL rules)."""
    pos: dict[date, int]  # weekly date -> index in the weekly frame
    wk_dates: list[date]
    tb_state: dict[date, str] = field(default_factory=dict)  # TREND-BREAK state per evaluated week
    breaks: set[date] = field(default_factory=set)  # weeks in which TREND-BREAK left a trend for TRENDLESS
    regime: Optional["RegimeSeries"] = None  # C8 benchmark regime (wave 3), or None
    hist: dict[str, dict[date, "RuleState"]] = field(default_factory=dict)  # rule -> session -> state (stored + this run)

    def regime_label(self, d: date) -> Optional[str]:
        return self.regime.label(d) if self.regime else None


TREND_OF = {1.0: "UPTREND", -1.0: "DOWNTREND"}


def _trend_state(direction: str) -> str:
    return "UPTREND" if direction == "UP" else "DOWNTREND"


def advance(rule_id: str, v: dict[str, float], st: Optional[RuleState], D: date, run: RunSide,
            cur: dict[str, RuleState]) -> Optional[Adv]:
    """One weekly step of a rule with side state. None means not evaluable (the caller keeps the stored state)."""
    side = dict(st.inputs) if st else {}
    c: float = v.get("close", float("nan"))  # only rules that read it need it (close is always present for them)
    if rule_id == "RULE-TREND-CORRECTION":
        return _advance_correction(v, st, D, run)
    if rule_id in MKT_RULE_IDS:
        return _advance_market(rule_id, D, run)
    if rule_id in CX_RULE_IDS:
        return _advance_cx(rule_id, D, run)
    if rule_id == "RULE-TREND-BREAK":  # catalogue machine, steps 1-5
        s = int(v["STRUCT"])
        if st is None:  # 1. seed
            return Adv(TREND_OF.get(float(s), "NO_STRUCTURE"), {}, silent=True)
        lsh, lsl = v.get("LSH"), v.get("LSL")
        state = st.state
        keep: dict[str, Any] = {k: side[k] for k in ("pre_break_dir", "break_week", "H_star", "L_star") if k in side}
        if state == "UPTREND" and lsl is not None and c < lsl:  # 2.
            new: dict[str, Any] = {"pre_break_dir": "UP", "break_week": D.isoformat(), "L_star": round(lsl, 4)}
            if lsh is not None:
                new["H_star"] = round(lsh, 4)
            return Adv("TRENDLESS", new, {"transition": "BREAK", "direction": "UP"},
                       {"transition": "BREAK", "direction": "UP", "level": lsl})
        if state == "DOWNTREND" and lsh is not None and c > lsh:  # 3.
            new = {"pre_break_dir": "DOWN", "break_week": D.isoformat(), "H_star": round(lsh, 4)}
            if lsl is not None:
                new["L_star"] = round(lsl, 4)
            return Adv("TRENDLESS", new, {"transition": "BREAK", "direction": "DOWN"},
                       {"transition": "BREAK", "direction": "DOWN", "level": lsh})
        if state in ("TRENDLESS", "RANGE"):  # 4.
            pbd = keep.get("pre_break_dir")
            if pbd == "UP" and "H_star" in keep and c > keep["H_star"]:
                return Adv("UPTREND", keep, {"transition": "RESUME_OLD", "direction": "UP"},
                           {"transition": "RESUME_OLD", "direction": "UP", "level": keep["H_star"]})
            if pbd == "DOWN" and "L_star" in keep and c < keep["L_star"]:
                return Adv("DOWNTREND", keep, {"transition": "RESUME_OLD", "direction": "DOWN"},
                           {"transition": "RESUME_OLD", "direction": "DOWN", "level": keep["L_star"]})
            opposite = {"UP": -1, "DOWN": 1}.get(pbd or "")
            if opposite is not None and s == opposite:
                d = "UP" if s > 0 else "DOWN"
                return Adv(_trend_state(d), keep, {"transition": "COUNTERTREND", "direction": d},
                           {"transition": "COUNTERTREND", "direction": d})
            if state == "TRENDLESS" and "break_week" in keep:
                bw = date.fromisoformat(keep["break_week"])
                if bw in run.pos and run.pos[D] - run.pos[bw] >= int(P["M_RANGE"]):
                    return Adv("RANGE", keep, {"transition": "RANGE"},
                               {"transition": "RANGE", "break_week": keep["break_week"]})
            return Adv(state, keep)
        if state == "NO_STRUCTURE" and s != 0:  # 5.
            d = "UP" if s > 0 else "DOWN"
            return Adv(_trend_state(d), {}, {"transition": "TREND_FORMED", "direction": d},
                       {"transition": "TREND_FORMED", "direction": d})
        return Adv(state, keep)
    if rule_id == "RULE-TRL-POLICY":
        tb = run.tb_state.get(D)
        if tb is None and cur.get("RULE-TREND-BREAK") is not None and cur["RULE-TREND-BREAK"].last_session_date == D:
            tb = cur["RULE-TREND-BREAK"].state
        if tb is None:
            return None  # the parent has no state for this week (R-CAT-06 spirit)
        if tb == "TRENDLESS":
            return Adv("NONE", {}, silent=True)
        hook = regime_hook()
        label = hook(D) if hook else run.regime_label(D)  # the hook overrides the C8 series
        if label is None:
            return None
        if label in ("CHOPPY", "UNCERTAIN"):
            return Adv("NONE", {}, silent=True)
        if label == "MOMENTUM":
            return Adv("DONCHIAN_10", {}, silent=True)
        if label == "TRENDY":
            return Adv("REL_HILO" if v["STRUCT"] != 0 else "DONCHIAN_14", {}, silent=True)
        return None
    # --- TRL level rules (report-only): orientation LONG = level below price, SHORT = level above price ---
    orient = "LONG" if v["ORIENT"] > 0 else "SHORT"
    reseed = st is None or side.get("orientation") != orient  # an orientation change reseeds silently
    if rule_id == "RULE-TRL-RELHILO":
        cand = v.get("LSL") if orient == "LONG" else v.get("LSH")
        if cand is None:
            return None
        pos = run.pos[D]
        gap = st is not None and pos >= 1 and run.wk_dates[pos - 1] > st.last_session_date  # weeks were not evaluable
        reseed = reseed or gap or "ratchet_level" not in side
        prev = cand if reseed else float(side["ratchet_level"])
        reset = reseed or D in run.breaks  # seed, orientation change and TREND-BREAK BREAK reset the ratchet
        level = cand if reset else (max(prev, cand) if orient == "LONG" else min(prev, cand))
        breached = c < prev if orient == "LONG" else c > prev
    else:
        tag = "DON14" if rule_id == "RULE-TRL-DON14" else "DON10"
        lo_, hi_, lo_p, hi_p = (v[f"{tag}_{k}"] for k in ("LOW", "HIGH", "LOW_PREV", "HIGH_PREV"))
        level, prev = (lo_, lo_p) if orient == "LONG" else (hi_, hi_p)
        breached = c < prev if orient == "LONG" else c > prev
    new_side = {"orientation": orient, "ratchet_level": round(level, 4)} if rule_id == "RULE-TRL-RELHILO" \
        else {"orientation": orient}
    ctx = {"level_distance_pct": round(abs(c - level) / c, 4), "orientation": orient}
    return Adv("BREACHED" if breached else "HOLDING", new_side, ctx, {"level": level, "prev": prev, "orientation": orient},
               level, silent=st is not None and reseed)


# --- wave 3: TREND-CORRECTION, the market-wide rules and the composites (R-CAT-06) ------------------------------------------
def _advance_correction(v: dict[str, float], st: Optional["RuleState"], D: date, run: RunSide) -> Optional[Adv]:
    """TRB:72-81: primary direction P = structure(SW3); secondary status from the RULE-TREND-BREAK state of the same week."""
    p = int(v["STRUCT_SW3"])
    if p == 0:
        return None  # no primary structure: not evaluable
    prim = "UP" if p > 0 else "DOWN"
    tb = run.hist.get("RULE-TREND-BREAK", {}).get(D)
    if tb is None:
        return None  # R-CAT-06: the parent has no state for this week
    pbd = tb.inputs.get("pre_break_dir")
    if tb.state in ("UPTREND", "DOWNTREND"):
        s2 = "WITH" if _trend_dir(tb.state) == prim else "AGAINST"
    elif tb.state == "TRENDLESS" and pbd is not None:
        s2 = "AGAINST" if pbd == prim else "WITH"
    else:
        s2 = "OTHER"
    x = {"primary": prim, "s2": s2, "tb": tb.state, "pbd": pbd}
    side, ctx = {"primary": prim}, {"direction": prim}
    if s2 == "OTHER":  # keeps the stored state; without one the rule is not evaluable
        return Adv(st.state, side, ctx, x) if st is not None else None
    return Adv("CORRECTION" if s2 == "AGAINST" else "STABLE", side, ctx, x)


def _trend_dir(state: str) -> str:
    return "UP" if state == "UPTREND" else "DOWN"


def _advance_market(rule_id: str, D: date, run: RunSide) -> Optional[Adv]:
    """MKT:50-72, 119-120 on the benchmark: label and features of `regime.py` for week D (C8); stored, no event."""
    view = run.regime.at(D) if run.regime else None
    if view is None or view.week != D:
        return None
    f = view.features
    keep = {k: round(float(f[k]), 4) for k in ("overlap_index", "atr_change_rate", "retracement_ratio")
            if f.get(k) is not None}
    if rule_id == "RULE-MKT-REGIME":
        side = {"confidence": round(view.confidence, 4), **keep, "swing_structure": f.get("swing_structure")}
        return Adv(view.label, side, {}, {"label": view.label})
    parent = run.hist.get("RULE-MKT-REGIME", {}).get(D)
    if parent is None:
        return None  # R-CAT-06
    x = {"regime": parent.state, **keep}
    if rule_id == "RULE-MKT-CX-TRENDY-RETRACE":
        if parent.state != "TRENDY":
            flagged = False
        elif f.get("retracement_ratio") is None:
            return None  # too few pivots: not evaluable, never a calm state (R-CAT-02)
        else:
            flagged = P["TRENDY_RETRACE_MIN"] <= float(f["retracement_ratio"]) <= P["TRENDY_RETRACE_MAX"]
    else:  # RULE-MKT-CX-MOM-OVERLAP
        flagged = parent.state == "MOMENTUM" and float(f["overlap_index"]) >= P["MOM_OVERLAP_MIN"]
    return Adv("FLAGGED" if flagged else "CLEAR", {"regime": parent.state, **keep}, {}, x)


def _parent_at(run: RunSide, rid: str, D: date) -> Optional["RuleState"]:
    """The parent's state of this run for session D (daily parent) or for the last completed week on or before D (weekly
    parent); None when the parent holds no state for exactly that point (R-CAT-06: not evaluable)."""
    if TIMEFRAME[rid] == "weekly":
        i = bisect.bisect_right(run.wk_dates, D) - 1
        if i < 0:
            return None
        D = run.wk_dates[i]
    return run.hist.get(rid, {}).get(D)


def _changed_in_week(ps: "RuleState") -> bool:
    """The parent changed state in its own evaluation week (not a silent seed): `changed_from` is set on a change."""
    return ps.state_since == ps.last_session_date and "changed_from" in ps.inputs


def _advance_cx(rule_id: str, D: date, run: RunSide) -> Optional[Adv]:
    """Section 3.9 conditions on the parents' latest states (R-CAT-06); every parent must be evaluable."""
    parents: dict[str, RuleState] = {}
    for rid in CX_PARENTS[rule_id]:
        ps = _parent_at(run, rid, D)
        if ps is None:
            return None
        parents[rid] = ps
    label = None
    if rule_id in CX_NEEDS_REGIME:
        label = run.regime_label(D)
        if label is None:
            return None  # C8 unusable: not evaluable
    s = {rid: ps.state for rid, ps in parents.items()}
    signals: list[str] = []
    if rule_id == "RULE-CX-RALLY-BELOW-MA200":
        flag = s["RULE-MA200"] == "NEGATIVE" and s["RULE-RSI-WEEKLY"] == "ABOVE_70"
    elif rule_id == "RULE-CX-MA-VS-STRUCTURE":
        flag = s["RULE-MA50-200"] == "SUPPORTIVE" and s["RULE-TREND-BREAK"] == "TRENDLESS"
    elif rule_id == "RULE-CX-CONTRACTION-CHOP":
        flag = (s["RULE-MA-CONTRACTION"] == "CONTRACTION" and label in P["CX_CHOP_LABELS"]
                and s["RULE-VOL-BREAKOUT"] != "CONFIRMED")
    elif rule_id == "RULE-CX-OSC-TRENDLESS":
        flag = s["RULE-TREND-BREAK"] == "TRENDLESS" and (s["RULE-RSI-WEEKLY"] != "BETWEEN"
                                                          or s["RULE-STOCH-ZONE"] != "NEUTRAL")
    elif rule_id == "RULE-CX-STOCH-VS-POWER":
        flag = s["RULE-STOCH-CROSS"] == "K_BELOW_D" and s["RULE-RSI-WEEKLY"] == "ABOVE_70"
    elif rule_id == "RULE-CX-VOL-TRENDLESS":
        flag = s["RULE-VOL-BREAKOUT"] == "CONFIRMED" and s["RULE-TREND-BREAK"] == "TRENDLESS"
    elif rule_id == "RULE-CX-VOL-CHOPPY":
        flag = s["RULE-VOL-BREAKOUT"] == "CONFIRMED" and label == "CHOPPY"
    elif rule_id == "RULE-CX-VOL-MOMENTUM-WEAK":
        flag = s["RULE-VOL-BREAKOUT"] == "WEAK" and s["RULE-SYM-ATR-ACCEL"] == "EXPANDING"
    elif rule_id == "RULE-CX-RESUME-CHOPPY":
        ps = parents["RULE-TREND-CORRECTION"]
        flag = (ps.state == "STABLE" and _changed_in_week(ps) and ps.inputs["changed_from"] == "CORRECTION"
                and label == "CHOPPY")
    else:  # RULE-CX-LIQ-SIGNAL
        if s["RULE-VOL-BREAKOUT"] == "CONFIRMED":
            signals.append("a confirmed volume breakout")
        if s["RULE-RSI-WEEKLY"] != "BETWEEN":
            signals.append(f"weekly RSI14 {_pv({'parents': parents}, 'RULE-RSI-WEEKLY', 'RSI14'):.2f} outside 30 to 70")
        sc = parents["RULE-STOCH-CROSS"]
        if _changed_in_week(sc) and extra_context("RULE-STOCH-CROSS", sc.state, sc.inputs)["zone_qualified"]:
            signals.append("a weekly stochastic cross in the " + ("oversold" if sc.state == "K_ABOVE_D" else "overbought")
                           + " zone")
        flag = s["RULE-LIQ-ADTV"] == "FAIL" and bool(signals)
    side: dict[str, Any] = {"parents": s}
    if label is not None:
        side["regime"] = label
    return Adv("FLAGGED" if flag else "CLEAR", side, {}, {"parents": parents, "label": label, "signals": signals})

