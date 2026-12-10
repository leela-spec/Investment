"""RULES event text: fixed one-line templates per rule (axiom: code computes, the LLM only narrates) and extra event context."""

from __future__ import annotations

from typing import Any, Optional

from .catalogue import ALIGN_COLUMNS, CX_RULE_IDS, P, align_score, dd_thresholds


def rule_text(rule_id: str, state: str, v: dict[str, float], symbol: str = "",
              x: Optional[dict[str, Any]] = None) -> str:
    """Event text templates of the catalogue (R-RULES-11, R-CAT-08): fixed, one line, no action words. The four built
    rules keep their original wording; wave-1 sentences name the rule, symbol, value and threshold."""
    if rule_id == "RULE-MA200":
        if state == "NEGATIVE":
            return f"MA200 filter negative: close {v['close']:.2f} below MA200 {v['MA200']:.2f}"
        return f"MA200 filter positive: close {v['close']:.2f} at or above MA200 {v['MA200']:.2f}"
    if rule_id == "RULE-MA50-200":
        word = "above" if state == "SUPPORTIVE" else "below"
        return f"MA50 {v['MA50']:.2f} {word} MA200 {v['MA200']:.2f}"
    if rule_id == "RULE-STOCH-ZONE":
        k = f"Weekly stochastic K {v['STOCH_K']:.2f}"
        return {"OVERBOUGHT": f"{k} above 80 (overbought zone)", "OVERSOLD": f"{k} below 20 (oversold zone)",
                "NEUTRAL": f"{k} back between 20 and 80"}[state]
    if rule_id == "RULE-RSI-WEEKLY":
        r = f"Weekly RSI14 {v['RSI14']:.2f}"
        return {"ABOVE_70": f"{r} above 70 (Power Zone: momentum confirmation)",
                "BELOW_30": f"{r} below 30 (oversold zone)", "BETWEEN": f"{r} back between 30 and 70"}[state]
    head = f"{rule_id} {symbol}:"
    if rule_id == "RULE-MA200-SLOPE":
        n = int(P["MA200_SLOPE_LOOKBACK"])
        word = "above" if state == "RISING" else "below"
        return (f"{head} MA200 {v['MA200']:.2f} is {word} its value {v['MA200_LAG']:.2f} of {n} sessions ago "
                f"({state.lower()})")
    if rule_id == "RULE-MA-CONTRACTION":
        top = P["CONTRACTION_PCTILE_MAX"]
        w = int(P["CONTRACTION_PCTILE_WINDOW"])
        if state == "CONTRACTION":
            return (f"{head} MA50 slope (percentile {v['SLOPE_PCTILE']:.2f}) and 20-session range (percentile "
                    f"{v['RANGE_PCTILE']:.2f}) are both at or below {top:.2f} of the last {w} sessions")
        return f"{head} contraction ended: percentiles {v['SLOPE_PCTILE']:.2f} and {v['RANGE_PCTILE']:.2f} against {top:.2f}"
    if rule_id == "RULE-MA200-WHIPSAW":
        near, n, lim = P["WHIPSAW_NEAR_PCT"] * 100, int(P["WHIPSAW_WINDOW"]), int(P["WHIPSAW_MIN_CROSSINGS"])
        if state == "WHIPSAW":
            return (f"{head} close {v['close']:.2f} is within {near:.1f}% of MA200 {v['MA200']:.2f} "
                    f"({v['MA200_DEV'] * 100:.1f}%) with {int(v['CROSSINGS'])} crossings in {n} sessions "
                    f"(threshold {lim})")
        return (f"{head} whipsaw cleared: {v['MA200_DEV'] * 100:.1f}% from MA200 {v['MA200']:.2f}, "
                f"{int(v['CROSSINGS'])} crossings in {n} sessions")
    if rule_id == "RULE-STOCH-CROSS":
        word = "above" if state == "K_ABOVE_D" else "below"
        return f"{head} weekly stochastic K {v['STOCH_K']:.2f} moved {word} D {v['STOCH_D']:.2f}"
    if rule_id == "RULE-LIQ-ADTV":
        lim = P["LIQ_ADTV_MIN"]
        word = "at or above" if state == "PASS" else "below"
        return f"{head} average volume {v['ADTV']:.0f} shares over {int(P['LIQ_ADTV_WINDOW'])} sessions is {word} {lim:.0f}"
    if rule_id == "RULE-LIQ-PRICE":
        word = "at or above" if state == "PASS" else "below"
        return f"{head} close {v['close']:.2f} is {word} the {P['LIQ_PRICE_MIN']:.2f} minimum"
    if rule_id == "RULE-DD-SYMBOL":
        caution, recovery, defensive = dd_thresholds()
        dd = v["DD"]
        limit = {"DEFENSIVE": f"at or above {defensive * 100:.0f}%", "RECOVERY": f"above {recovery * 100:.0f}%",
               "CAUTION": f"above {caution * 100:.0f}%", "NORMAL": f"at or below {caution * 100:.0f}%"}[state]
        return (f"{head} drawdown {dd * 100:.1f}% from the {int(P['DD_PEAK_WINDOW'])}-session peak {v['PEAK']:.2f} is "
                f"{limit} ({state.lower()}); a gain of {dd / (1 - dd) * 100:.1f}% regains the peak")
    if rule_id == "RULE-SYM-ATR-ACCEL":
        lim, n = P["ATR_ACCEL_THRESHOLD"], int(P["ATR_ACCEL_LAG"])
        word = "at or above" if state == "EXPANDING" else "below"
        return (f"{head} weekly ATR14 {v['ATR14']:.2f} is {v['ATR_RATIO']:.2f} times its value {v['ATR_LAG']:.2f} "
                f"of {n} weeks ago, {word} the {lim:.2f} threshold")
    if rule_id == "RULE-SYM-OVERLAP":
        o, hi, lo = v["OVERLAP"], P["OVERLAP_HIGH"], P["OVERLAP_LOW"]
        limit = {"HIGH": f"at or above {hi:.2f}", "LOW": f"at or below {lo:.2f}",
               "MID": f"between {lo:.2f} and {hi:.2f}"}[state]
        return f"{head} weekly overlap index {o:.2f} over {int(P['OVERLAP_WINDOW'])} weeks is {limit}"
    return _text_wave2(rule_id, state, v, head, x or {})


def _text_wave2(rule_id: str, state: str, v: dict[str, float], head: str, x: dict[str, Any]) -> str:
    """Wave-2 sentences: rule, symbol, value and threshold, no action word, no Markdown character."""
    if rule_id == "RULE-TREND-STRUCT":
        n, hh, hl, lh, ll = int(P["STRUCT_WINDOW"]), *(int(v.get(k, 0)) for k in ("ST_HH", "ST_HL", "ST_LH", "ST_LL"))
        need = f"{int(P['STRUCT_MIN_TREND_PAIRS'])} and {int(P['STRUCT_MIN_COUNTER_PAIRS'])}"
        if state == "UP":
            return (f"{head} weekly swing structure is up: {hh} higher highs and {hl} higher lows among the last {n} "
                    f"swing pivots (needs {need})")
        if state == "DOWN":
            return (f"{head} weekly swing structure is down: {ll} lower lows and {lh} lower highs among the last {n} "
                    f"swing pivots (needs {need})")
        return (f"{head} weekly swing structure is neither up nor down: {hh} higher highs, {hl} higher lows, {lh} lower "
                f"highs, {ll} lower lows among the last {n} swing pivots (a trend needs {need})")
    if rule_id == "RULE-TREND-BREAK":
        tr, d = x.get("transition", ""), x.get("direction", "")
        trend = "uptrend" if d == "UP" else "downtrend"
        c, lvl = v["close"], x.get("level")
        if tr == "BREAK":
            side = "below the last swing low" if d == "UP" else "above the last swing high"
            return f"{head} weekly close {c:.2f} is {side} {lvl:.2f}: the {trend} is trendless"
        if tr == "RESUME_OLD":
            side = "above" if d == "UP" else "below"
            return f"{head} weekly close {c:.2f} is {side} the swing level {lvl:.2f} of the earlier {trend}: old {trend} resumed"
        if tr == "COUNTERTREND":
            return (f"{head} weekly swing structure turned {d.lower()}, against the earlier trend: counter {trend} "
                    f"(close {c:.2f})")
        if tr == "RANGE":
            return (f"{head} trendless for {int(P['M_RANGE'])} weeks or more (broke on {x.get('break_week', '')}): "
                    f"range, close {c:.2f}")
        if tr == "TREND_FORMED":
            return f"{head} weekly swing structure formed an {trend}, close {c:.2f}" if d == "UP" else \
                f"{head} weekly swing structure formed a {trend}, close {c:.2f}"
        return f"{head} trend break state {state.replace('_', ' ').lower()}, close {c:.2f}"
    if rule_id == "RULE-SYM-RETRACE":
        r, lo, hi = v["RETRACE"], P["RETRACE_MIN"], P["RETRACE_MAX"]
        word = "inside" if state == "IN_BAND" else "outside"
        return f"{head} weekly retracement ratio {r:.2f} is {word} the band {lo:.2f} to {hi:.2f}"
    if rule_id == "RULE-VOL-BREAKOUT":
        hi, lo = P["RVOL_HIGH"], P["RVOL_LOW"]
        if state == "NONE":
            return f"{head} no swing level breakout this week"
        side = "above the last swing high" if v["BRK_DIR"] > 0 else "below the last swing low"
        lvl = f" {v['BRK_LEVEL']:.2f}" if "BRK_LEVEL" in v else ""
        band = {"CONFIRMED": f"at or above {hi:.2f} (confirmed)", "WEAK": f"below {lo:.2f} (weak)",
                "UNRATED": f"between {lo:.2f} and {hi:.2f} (unrated)"}[state]
        return f"{head} weekly close broke {side}{lvl} on relative volume {v['RVOL']:.2f}, {band}"
    if rule_id == "RULE-VOL-IMPULSE":
        r, k = v["IMPULSE_RATIO"], P["VOL_IMPULSE_RATIO"]
        lim = {"FAVORS_IMPULSE": f"at or above {k:.2f} (favors the impulse legs)",
               "FAVORS_CORRECTION": f"at or below {1 / k:.2f} (favors the correction legs)",
               "BALANCED": f"between {1 / k:.2f} and {k:.2f} (balanced)"}[state]
        return f"{head} weekly volume of the impulse leg is {r:.2f} times that of the correction leg, {lim}"
    if rule_id in ("RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10"):
        c, lvl, now_lvl, o = v["close"], x["prev"], x["level"], x["orientation"]  # breach is judged against level t-1
        kind = {"RULE-TRL-RELHILO": "relative high low", "RULE-TRL-DON14": f"{int(P['DON14_N'])} week Donchian",
                "RULE-TRL-DON10": f"{int(P['DON10_N'])} week Donchian"}[rule_id]
        if o == "LONG":
            word, shape = ("below" if state == "BREACHED" else "at or above"), "an up structure"
        else:
            word, shape = ("above" if state == "BREACHED" else "at or below"), "a down structure"
        return (f"{head} weekly close {c:.2f} is {word} the {kind} trailing level {lvl:.2f} of the previous week under "
                f"{shape} ({state.lower()}); the level is now {now_lvl:.2f}")
    if rule_id == "RULE-TRL-POLICY":
        return f"{head} trailing level policy tag is {state.replace('_', ' ').lower()}"
    return _text_wave3(rule_id, state, v, head, x)


_DIR_WORD = {1.0: "up", -1.0: "down", 0.0: "none"}
_RSI_WORD = {"ABOVE_70": "above 70", "BELOW_30": "below 30", "BETWEEN": "between 30 and 70"}
_ZONE_WORD = {"OVERBOUGHT": "above 80", "OVERSOLD": "below 20", "NEUTRAL": "between 20 and 80"}


def _pv(x: dict[str, Any], rid: str, key: str, default: float = float("nan")) -> float:
    """A stored input of a parent rule (4 decimals), for the composite sentences."""
    return float(x["parents"][rid].inputs.get(key, default))


def _text_wave3(rule_id: str, state: str, v: dict[str, float], head: str, x: dict[str, Any]) -> str:
    """Wave-3 sentences: rule, symbol, value and threshold, no action word, no Markdown character."""
    if rule_id == "RULE-TREND-ALIGN":
        a, b, c = (_DIR_WORD[v[k]] for k in ALIGN_COLUMNS)
        need = f"aligned needs {int(P['TREND_ALIGN_ALIGNED'])} and partial needs {int(P['TREND_ALIGN_PARTIAL'])}"
        return (f"{head} trend alignment is {state.lower()} with score {align_score(v)} of 3 (primary weekly {a}, "
                f"secondary weekly {b}, tertiary daily {c}); {need}")
    if rule_id == "RULE-TREND-CORRECTION":
        prim, tb, pbd = x.get("primary", ""), str(x.get("tb", "")).lower(), x.get("pbd")
        why = f"trend state {tb}" + (f" after an earlier {str(pbd).lower()} trend" if tb == "trendless" and pbd else "")
        side = "against" if state == "CORRECTION" else "with"
        tail = "correction starts" if state == "CORRECTION" else "resumption of the primary trend"
        return (f"{head} primary weekly swing structure is {prim.lower()} and the secondary {why} runs {side} it "
                f"(weekly close {v['close']:.2f}): {tail}")
    if rule_id == "RULE-MKT-REGIME":
        return f"{head} benchmark {P['MKT_BENCHMARK']} weekly regime is {state.lower()}"
    if rule_id == "RULE-MKT-CX-TRENDY-RETRACE":
        lo, hi = P["TRENDY_RETRACE_MIN"], P["TRENDY_RETRACE_MAX"]
        word = "inside" if state == "FLAGGED" else "outside"
        return (f"{head} benchmark regime {str(x.get('regime', '')).lower()} with retracement ratio "
                f"{x.get('retracement_ratio', float('nan')):.2f} is {word} the trendy band {lo:.2f} to {hi:.2f}")
    if rule_id == "RULE-MKT-CX-MOM-OVERLAP":
        lim = P["MOM_OVERLAP_MIN"]
        word = "at or above" if state == "FLAGGED" else "below"
        return (f"{head} benchmark regime {str(x.get('regime', '')).lower()} with overlap index "
                f"{x.get('overlap_index', float('nan')):.2f} is {word} {lim:.2f}")
    if rule_id in CX_RULE_IDS:
        return _text_cx(rule_id, state, head, x)
    raise KeyError(rule_id)


def _text_cx(rule_id: str, state: str, head: str, x: dict[str, Any]) -> str:
    """Contradiction flags (C2): the sentence names the condition and the parents' values; it recommends nothing."""
    if state != "FLAGGED":
        return f"{head} contradiction no longer flagged"
    pv = lambda rid, key: _pv(x, rid, key)  # noqa: E731
    s = {rid: ps.state for rid, ps in x["parents"].items()}
    label = str(x.get("label", "")).lower()
    hi, lo = P["RVOL_HIGH"], P["RVOL_LOW"]
    tb = x["parents"].get("RULE-TREND-BREAK")
    since = f" since the week of {tb.inputs.get('break_week', '')}" if tb is not None else ""
    if rule_id == "RULE-CX-RALLY-BELOW-MA200":
        body = (f"close {pv('RULE-MA200', 'close'):.2f} is below MA200 {pv('RULE-MA200', 'MA200'):.2f} while weekly "
                f"RSI14 {pv('RULE-RSI-WEEKLY', 'RSI14'):.2f} is above 70")
    elif rule_id == "RULE-CX-MA-VS-STRUCTURE":
        body = (f"MA50 {pv('RULE-MA50-200', 'MA50'):.2f} is above MA200 {pv('RULE-MA50-200', 'MA200'):.2f} while the "
                f"weekly trend state is trendless{since}")
    elif rule_id == "RULE-CX-CONTRACTION-CHOP":
        top = P["CONTRACTION_PCTILE_MAX"]
        body = (f"moving average contraction (slope percentile {pv('RULE-MA-CONTRACTION', 'SLOPE_PCTILE'):.2f} and "
                f"range percentile {pv('RULE-MA-CONTRACTION', 'RANGE_PCTILE'):.2f}, limit {top:.2f}) while the "
                f"benchmark regime is {label} and the weekly breakout state is {s['RULE-VOL-BREAKOUT'].lower()}")
    elif rule_id == "RULE-CX-OSC-TRENDLESS":
        body = (f"the weekly trend state is trendless{since} while weekly RSI14 {pv('RULE-RSI-WEEKLY', 'RSI14'):.2f} is "
                f"{_RSI_WORD[s['RULE-RSI-WEEKLY']]} and weekly stochastic K {pv('RULE-STOCH-ZONE', 'STOCH_K'):.2f} is "
                f"{_ZONE_WORD[s['RULE-STOCH-ZONE']]}")
    elif rule_id == "RULE-CX-STOCH-VS-POWER":
        body = (f"weekly stochastic K {pv('RULE-STOCH-CROSS', 'STOCH_K'):.2f} is below D "
                f"{pv('RULE-STOCH-CROSS', 'STOCH_D'):.2f} while weekly RSI14 {pv('RULE-RSI-WEEKLY', 'RSI14'):.2f} is "
                f"above 70")
    elif rule_id == "RULE-CX-VOL-TRENDLESS":
        body = (f"a weekly breakout on relative volume {pv('RULE-VOL-BREAKOUT', 'RVOL'):.2f} (confirmed from {hi:.2f}) "
                f"while the weekly trend state is trendless{since}")
    elif rule_id == "RULE-CX-VOL-CHOPPY":
        body = (f"a weekly breakout on relative volume {pv('RULE-VOL-BREAKOUT', 'RVOL'):.2f} (confirmed from {hi:.2f}) "
                f"while the benchmark regime is {label}")
    elif rule_id == "RULE-CX-VOL-MOMENTUM-WEAK":
        body = (f"a weekly breakout on relative volume {pv('RULE-VOL-BREAKOUT', 'RVOL'):.2f} (weak, below {lo:.2f}) "
                f"while weekly ATR14 is {pv('RULE-SYM-ATR-ACCEL', 'ATR_RATIO'):.2f} times its value "
                f"{int(P['ATR_ACCEL_LAG'])} weeks ago (expanding from {P['ATR_ACCEL_THRESHOLD']:.2f})")
    elif rule_id == "RULE-CX-RESUME-CHOPPY":
        ps = x["parents"]["RULE-TREND-CORRECTION"]
        body = (f"the weekly correction against the primary {str(ps.inputs.get('primary', '')).lower()} trend ended in "
                f"the week of {ps.state_since} while the benchmark regime is {label}")
    else:  # RULE-CX-LIQ-SIGNAL
        lim = P["LIQ_ADTV_MIN"]
        body = (f"average volume {pv('RULE-LIQ-ADTV', 'ADTV'):.0f} shares is below {lim:.0f} while a technical signal "
                f"is present: {', '.join(x.get('signals', []))}")
    return f"{head} flagged: {body}"


def extra_context(rule_id: str, state: str, v: dict[str, float]) -> dict[str, Any]:
    """Rule-specific event context (catalogue "in context" items). The benchmark-regime tags (`market_regime`,
    `oscillator_bias`, C8) are added by `evaluate_symbol` (R-CAT-09: tag only, never a per-symbol regime)."""
    if rule_id == "RULE-STOCH-CROSS":
        edge = P["STOCH_CROSS_MARGIN"]
        qualified = (v["K_MIN"] <= P["STOCH_OVERSOLD"] + edge if state == "K_ABOVE_D"
                     else v["K_MAX"] >= P["STOCH_OVERBOUGHT"] - edge)
        return {"zone_qualified": bool(qualified), "STOCH_K": round(v["STOCH_K"], 2), "STOCH_D": round(v["STOCH_D"], 2)}
    if rule_id == "RULE-LIQ-ADTV":
        return {"avg_dollar_volume20": round(v["ADV_USD"], 0)}
    if rule_id == "RULE-DD-SYMBOL":
        dd = v["DD"]
        return {"drawdown_pct": round(dd * 100, 2), "recovery_needed_pct": round(dd / (1 - dd) * 100, 2)}
    if rule_id == "RULE-SYM-ATR-ACCEL":
        return {"atr_change_rate": round(v["ATR_RATIO"], 4)}
    if rule_id == "RULE-SYM-OVERLAP":
        return {"overlap_index": round(v["OVERLAP"], 4)}
    if rule_id == "RULE-TREND-STRUCT":
        return {"structure": state}
    if rule_id == "RULE-SYM-RETRACE":
        return {"retracement_ratio": round(v["RETRACE"], 4)}
    if rule_id == "RULE-VOL-BREAKOUT":
        return {"direction": "UP" if v["BRK_DIR"] > 0 else "DOWN", "rvol": round(v["RVOL"], 4)}
    if rule_id == "RULE-VOL-IMPULSE":
        return {"impulse_volume_ratio": round(v["IMPULSE_RATIO"], 4)}
    if rule_id == "RULE-TREND-ALIGN":
        return {"alignment_score": align_score(v)}
    return {}


