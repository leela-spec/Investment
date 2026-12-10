"""RULES catalogue: rule ids per wave, the config table, per-rule tables (timeframe, inputs, states) and classification."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable, Optional

RETRY_WINDOW = timedelta(hours=6)  # a session that closed this recently and is not evaluable yet is retried
BUILT_RULE_IDS = ("RULE-MA200", "RULE-MA50-200", "RULE-STOCH-ZONE", "RULE-RSI-WEEKLY")
WAVE1_RULE_IDS = ("RULE-MA200-SLOPE", "RULE-MA200-WHIPSAW", "RULE-MA-CONTRACTION", "RULE-STOCH-CROSS",
                  "RULE-LIQ-ADTV", "RULE-LIQ-PRICE", "RULE-DD-SYMBOL", "RULE-SYM-ATR-ACCEL", "RULE-SYM-OVERLAP")
WAVE2_RULE_IDS = ("RULE-TREND-STRUCT", "RULE-TREND-BREAK", "RULE-SYM-RETRACE", "RULE-VOL-BREAKOUT",
                  "RULE-VOL-IMPULSE", "RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10", "RULE-TRL-POLICY")
CX_RULE_IDS = ("RULE-CX-RALLY-BELOW-MA200", "RULE-CX-MA-VS-STRUCTURE", "RULE-CX-CONTRACTION-CHOP",
               "RULE-CX-OSC-TRENDLESS", "RULE-CX-STOCH-VS-POWER", "RULE-CX-VOL-TRENDLESS", "RULE-CX-VOL-CHOPPY",
               "RULE-CX-VOL-MOMENTUM-WEAK", "RULE-CX-RESUME-CHOPPY", "RULE-CX-LIQ-SIGNAL")
MKT_RULE_IDS = ("RULE-MKT-REGIME", "RULE-MKT-CX-TRENDY-RETRACE", "RULE-MKT-CX-MOM-OVERLAP")
# Wave 3 (RUN-10c): parents first (R-CAT-06): RULE-TREND-CORRECTION reads RULE-TREND-BREAK, every composite reads rules
# listed before it.
WAVE3_RULE_IDS = ("RULE-TREND-ALIGN", "RULE-TREND-CORRECTION") + MKT_RULE_IDS + CX_RULE_IDS
# Order matters: RULE-TREND-BREAK runs before the TRL rules, which read its break weeks and states of the same run (C2, R-CAT-06 spirit).
RULE_IDS = BUILT_RULE_IDS + WAVE1_RULE_IDS + WAVE2_RULE_IDS + WAVE3_RULE_IDS  # R-CAT-10: schema.sql lists the same ids

# One config table for every wave-1 parameter (rule-catalogue-full.md section 3 rows, C6, C7). Source tag: Q = quoted
# from the playbook, D = DEFAULT (proposed), owner review pending (catalogue section 7). Change a value here only;
# every formula, warm-up length and event text below reads this table at call time.
RULE_DEFAULTS: dict[str, Any] = {
    "MA200_SLOPE_LOOKBACK": 20,  # D sessions: MA200_t against MA200_{t-20}
    "CONTRACTION_SLOPE_LOOKBACK": 20,  # D sessions: slope_abs = |MA50_t / MA50_{t-20} - 1|
    "CONTRACTION_RANGE_WINDOW": 20,  # D sessions: range20 = (max high - min low) / close over 20 sessions
    "CONTRACTION_PCTILE_WINDOW": 200,  # D sessions: own-history baseline of C7
    "CONTRACTION_PCTILE_MAX": 0.25,  # D: both percentiles must be <= 0.25
    "WHIPSAW_NEAR_PCT": 0.02,  # D: |close / MA200 - 1| <= 2%
    "WHIPSAW_WINDOW": 60,  # D sessions in which crossings are counted
    "WHIPSAW_MIN_CROSSINGS": 3,  # D
    "STOCH_OVERSOLD": 20,  # Q (OSC:36) zone edge used by the cross qualifier
    "STOCH_OVERBOUGHT": 80,  # Q (OSC:35)
    "STOCH_CROSS_WINDOW": 4,  # D weeks: K[t-3..t]
    "STOCH_CROSS_MARGIN": 5,  # D points: zone edge +/- 5 (25 and 75)
    "LIQ_ADTV_MIN": 400000,  # Q shares per day (LIQ:43, example threshold)
    "LIQ_ADTV_WINDOW": 20,  # D sessions: ADTV = VOLUME_MA20 (TechnicalEngine)
    "LIQ_PRICE_MIN": 10.0,  # Q (LIQ:47, example threshold; nominal, in the symbol's quote currency)
    "DD_PEAK_WINDOW": 252,  # D sessions: peak = max(close[t-251..t])
    "DD_CAP": 0.30,  # Q (DDG:62) cap of the playbook ladder
    "DD_CAUTION_FRAC": 0.50,  # Q: CAUTION when drawdown > 50% of cap  -> 0.15
    "DD_RECOVERY_FRAC": 0.80,  # Q: RECOVERY when drawdown > 80% of cap -> 0.24
    "DD_DEFENSIVE_FRAC": 0.90,  # D: DEFENSIVE when drawdown >= 90% of cap -> 0.27 ("approaches cap")
    "ATR_ACCEL_LAG": 4,  # D weeks: atr_change_rate = ATR14_w(t) / ATR14_w(t-4) (process.jsonl "4w ROC of ATR")
    "ATR_ACCEL_THRESHOLD": 1.5,  # D (regime.py:159)
    "OVERLAP_WINDOW": 16,  # D weeks (regime.py:38 LOOKBACK)
    "OVERLAP_HIGH": 0.70,  # D (regime.py:157)
    "OVERLAP_LOW": 0.35,  # D (regime.py:159)
    # --- wave 2 (C3 pivots, C4 relative volume, C5 Donchian, C6 retracement, section 3.4 / 3.5 rows) ---
    "SW1_L": 1,  # Q weeks left of a weekly pivot: 3-bar fractal (TRL:128,138)
    "SW1_R": 1,  # Q weeks right of a weekly pivot (confirmation lag of the pivot)
    "STRUCT_WINDOW": 3,  # D: structure uses the last 3 confirmed highs and the last 3 confirmed lows
    "STRUCT_MIN_HIGHS": 3,  # Q/D: fewer than 3 confirmed highs gives NONE (C3)
    "STRUCT_MIN_LOWS": 2,  # Q/D: fewer than 2 confirmed lows gives NONE (C3)
    "STRUCT_MIN_TREND_PAIRS": 2,  # Q (MKT:71-72): UP needs hh >= 2, DOWN needs ll >= 2
    "STRUCT_MIN_COUNTER_PAIRS": 1,  # Q (MKT:71-72): UP needs hl >= 1, DOWN needs lh >= 1
    "PIVOT_WARMUP_WEEKS": 25,  # D weeks of history before an SW1-based rule holds a state (catalogue "25 w")
    "RVOL_HIGH": 1.5,  # D (C4): relative volume at or above is CONFIRMED
    "RVOL_LOW": 1.0,  # D (C4): relative volume below is WEAK
    "VOL_USABLE_WEEKS": 20,  # Q (VOL:67,85): a zero weekly volume in the last 20 weeks (plus the evaluated week) makes volume rules not evaluable
    "VOL_IMPULSE_RATIO": 1.5,  # D (VOL:44,66): impulse versus correction leg volume
    "M_RANGE": 12,  # D weeks trendless before TRENDLESS becomes RANGE
    "RETRACE_MIN": 0.8,  # Q (MKT:58) retracement_ratio band, inclusive
    "RETRACE_MAX": 1.0,  # Q (MKT:58)
    "DON14_N": 14,  # Q weeks (TRL:167)
    "DON10_N": 10,  # Q weeks (TRL:168)
    # --- wave 3 (C3 scales SW3 and SD3, C8 benchmark regime, section 3.4 / 3.8 / 3.9 rows) ---
    "SW3_L": 3,  # D weeks left of a primary-scale (weekly) pivot: coarser than SW1 (TRB:17-19,36-39)
    "SW3_R": 3,  # D weeks right of a primary-scale pivot
    "SD3_L": 3,  # D sessions left of a tertiary-scale (daily) pivot: finer than SW1
    "SD3_R": 3,  # D sessions right of a tertiary-scale pivot
    "TREND_ALIGN_ALIGNED": 3,  # Q (TRB:88-91): alignment_score = 3 is ALIGNED
    "TREND_ALIGN_PARTIAL": 2,  # Q/D: score 2 is PARTIAL, 1 or less MISALIGNED
    "TREND_ALIGN_WARMUP_WEEKS": 45,  # catalogue "45 w": SW3 structure needs about 45 weeks (C9)
    "SW3_WARMUP_WEEKS": 45,  # weeks before RULE-TREND-CORRECTION holds a state (SW3 structure)
    "WEEK_SESSIONS": 5,  # sessions per week: converts a weekly warm-up into the daily bars of a daily composite
    "MKT_BENCHMARK": "^GDAXI",  # D: the C8 benchmark symbol (IPOS pipeline: SPX; the watch universe holds ^GDAXI as its only index)
    "REGIME_WARMUP_WEEKS": 24,  # D weeks (regime.py: LOOKBACK 16 + 8 hysteresis weeks) before the regime label is used
    "REGIME_MAX_AGE_DAYS": 7,  # D: a regime week older than this against the evaluated session is not usable
    "TRENDY_RETRACE_MIN": 0.85,  # D (MKT:119 "retracement_ratio ~ 0.9", band +/- 0.05)
    "TRENDY_RETRACE_MAX": 0.95,  # D
    "MOM_OVERLAP_MIN": 0.60,  # D (MKT:120 "overlap remains high"; regime.py:179)
    "CX_CHOP_LABELS": ("CHOPPY", "UNCERTAIN"),  # D (C8): benchmark regimes read as choppy by the CHOP composites
}
# C8 tag mapping: benchmark regime label to the `oscillator_bias` context tag (TECH_OSCILLATORS.md:46-68).
OSCILLATOR_BIAS = {"CHOPPY": "MEAN_REVERT", "TRENDY": "TREND_CONFIRM", "MOMENTUM": "TREND_CONFIRM",
                   "UNCERTAIN": "NEUTRAL"}  # UNCERTAIN: D (catalogue C8)
OSC_RULES = frozenset({"RULE-STOCH-ZONE", "RULE-RSI-WEEKLY", "RULE-STOCH-CROSS"})  # S+M rules that carry the tag
P = RULE_DEFAULTS  # short alias


TIMEFRAME = {"RULE-MA200": "daily", "RULE-MA50-200": "daily", "RULE-STOCH-ZONE": "weekly",
             "RULE-RSI-WEEKLY": "weekly", "RULE-MA200-SLOPE": "daily", "RULE-MA200-WHIPSAW": "daily",
             "RULE-MA-CONTRACTION": "daily", "RULE-STOCH-CROSS": "weekly", "RULE-LIQ-ADTV": "daily",
             "RULE-LIQ-PRICE": "daily", "RULE-DD-SYMBOL": "daily", "RULE-SYM-ATR-ACCEL": "weekly",
             "RULE-SYM-OVERLAP": "weekly", **{r: "weekly" for r in WAVE2_RULE_IDS},
             "RULE-TREND-ALIGN": "daily", "RULE-TREND-CORRECTION": "weekly", **{r: "weekly" for r in MKT_RULE_IDS},
             **{r: "daily" for r in CX_RULE_IDS}}
# Names read from the indicator row (engine columns plus the derived columns of derive_daily / derive_weekly).
INPUTS = {"RULE-MA200": ("close", "MA200"), "RULE-MA50-200": ("MA50", "MA200"), "RULE-STOCH-ZONE": ("STOCH_K",),
          "RULE-RSI-WEEKLY": ("RSI14",), "RULE-MA200-SLOPE": ("MA200", "MA200_LAG"),
          "RULE-MA200-WHIPSAW": ("close", "MA200", "MA200_DEV", "CROSSINGS"),
          "RULE-MA-CONTRACTION": ("SLOPE_PCTILE", "RANGE_PCTILE"),
          "RULE-STOCH-CROSS": ("STOCH_K", "STOCH_D", "K_MIN", "K_MAX"), "RULE-LIQ-ADTV": ("ADTV", "ADV_USD"),
          "RULE-LIQ-PRICE": ("close",), "RULE-DD-SYMBOL": ("close", "PEAK", "DD"),
          "RULE-SYM-ATR-ACCEL": ("ATR14", "ATR_LAG", "ATR_RATIO"), "RULE-SYM-OVERLAP": ("OVERLAP",),
          "RULE-TREND-STRUCT": ("STRUCT",), "RULE-TREND-BREAK": ("close", "STRUCT"), "RULE-SYM-RETRACE": ("RETRACE",),
          "RULE-VOL-BREAKOUT": ("BRK_DIR", "RVOL"), "RULE-VOL-IMPULSE": ("IMPULSE_RATIO",),
          "RULE-TRL-RELHILO": ("close", "ORIENT"),
          "RULE-TRL-DON14": ("close", "ORIENT", "DON14_LOW", "DON14_HIGH", "DON14_LOW_PREV", "DON14_HIGH_PREV"),
          "RULE-TRL-DON10": ("close", "ORIENT", "DON10_LOW", "DON10_HIGH", "DON10_LOW_PREV", "DON10_HIGH_PREV"),
          "RULE-TRL-POLICY": ("STRUCT",),
          # wave 3: TREND-ALIGN reads the weekly structures as of the last completed week (attach_weekly) and the daily SD3
          # structure; the market and composite rules read parent states and the benchmark regime, no indicator column
          "RULE-TREND-ALIGN": ("W_STRUCT_SW3", "W_STRUCT_SW1", "STRUCT_SD3"),
          "RULE-TREND-CORRECTION": ("close", "STRUCT_SW3"),
          **{r: () for r in MKT_RULE_IDS + CX_RULE_IDS}}
# Read when finite, never a reason for "not evaluable" (a swing level or a count that may legitimately be absent).
OPTIONAL_INPUTS = {"RULE-TREND-STRUCT": ("ST_HH", "ST_HL", "ST_LH", "ST_LL"), "RULE-TREND-BREAK": ("LSH", "LSL"),
                   "RULE-VOL-BREAKOUT": ("BRK_LEVEL",), "RULE-TRL-RELHILO": ("LSH", "LSL")}
EQUITY_ONLY = frozenset({"RULE-LIQ-ADTV", "RULE-LIQ-PRICE", "RULE-CX-LIQ-SIGNAL"})  # LIQ:46: symbols starting with "^" are not evaluable
LEVEL_FIELD = {"RULE-MA200": "MA200", "RULE-MA200-SLOPE": "MA200", "RULE-MA200-WHIPSAW": "MA200",
               "RULE-VOL-BREAKOUT": "BRK_LEVEL"}
# C8 override hook for RULE-TRL-POLICY: label of the benchmark for a completed week, or None. Wave 3 feeds the label from
# the benchmark's `RegimeSeries` (regime.py); the hook, when set, replaces it for RULE-TRL-POLICY only (owner or test).
# Without hook and series RULE-TRL-POLICY is reported "not evaluable" and holds no state (R-CAT-02, R-CAT-09).
NEEDS_REGIME = frozenset({"RULE-TRL-POLICY"})
# Rules with side state (R-CAT-07) or orientation memory: evaluated by `advance`, not by `classify`.
SIDE_RULES = frozenset({"RULE-TREND-BREAK", "RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10",
                        "RULE-TRL-POLICY", "RULE-TREND-CORRECTION"}) | frozenset(MKT_RULE_IDS + CX_RULE_IDS)
# A not-evaluable week or session of these rules keeps the stored state and is skipped, so a persistent gap cannot stall
# the cursor (R-CAT-02); the older rules keep their cursor at the gap.
SKIP_RULES = frozenset(WAVE2_RULE_IDS + WAVE3_RULE_IDS)
# Rules whose last state change is remembered in `inputs["changed_from"]` (side state owned by RULES, R-CAT-07): the
# composites read it ("changed within the last completed week").
TRACK_CHANGE = frozenset({"RULE-STOCH-CROSS", "RULE-TREND-CORRECTION"})
# Parents of the composites (R-CAT-06) and the ones that also read the benchmark regime (C8).
CX_PARENTS = {
    "RULE-CX-RALLY-BELOW-MA200": ("RULE-MA200", "RULE-RSI-WEEKLY"),
    "RULE-CX-MA-VS-STRUCTURE": ("RULE-MA50-200", "RULE-TREND-BREAK"),
    "RULE-CX-CONTRACTION-CHOP": ("RULE-MA-CONTRACTION", "RULE-VOL-BREAKOUT"),
    "RULE-CX-OSC-TRENDLESS": ("RULE-TREND-BREAK", "RULE-RSI-WEEKLY", "RULE-STOCH-ZONE"),
    "RULE-CX-STOCH-VS-POWER": ("RULE-STOCH-CROSS", "RULE-RSI-WEEKLY"),
    "RULE-CX-VOL-TRENDLESS": ("RULE-VOL-BREAKOUT", "RULE-TREND-BREAK"),
    "RULE-CX-VOL-CHOPPY": ("RULE-VOL-BREAKOUT",),
    "RULE-CX-VOL-MOMENTUM-WEAK": ("RULE-VOL-BREAKOUT", "RULE-SYM-ATR-ACCEL"),
    "RULE-CX-RESUME-CHOPPY": ("RULE-TREND-CORRECTION",),
    "RULE-CX-LIQ-SIGNAL": ("RULE-LIQ-ADTV", "RULE-VOL-BREAKOUT", "RULE-RSI-WEEKLY", "RULE-STOCH-CROSS"),
}
CX_NEEDS_REGIME = frozenset({"RULE-CX-CONTRACTION-CHOP", "RULE-CX-VOL-CHOPPY", "RULE-CX-RESUME-CHOPPY"})
PULSE_RULES = frozenset({"RULE-VOL-BREAKOUT"})  # C2: every non-NONE occurrence is an event, also from the same state


def warmup(rule_id: str) -> int:
    """Bars of the rule's own timeframe needed before the engine and the derived columns hold a value (C9). A composite
    is daily: its warm-up is the longest parent warm-up in daily bars (weekly parents at WEEK_SESSIONS per week)."""
    if rule_id in CX_PARENTS:
        need = [warmup(p) * (int(P["WEEK_SESSIONS"]) if TIMEFRAME[p] == "weekly" else 1) for p in CX_PARENTS[rule_id]]
        if rule_id in CX_NEEDS_REGIME:
            need.append(int(P["REGIME_WARMUP_WEEKS"] * P["WEEK_SESSIONS"]))
        return max(need)
    return {"RULE-MA200": 200, "RULE-MA50-200": 200, "RULE-STOCH-ZONE": 17, "RULE-RSI-WEEKLY": 15,
            "RULE-MA200-SLOPE": 200 + int(P["MA200_SLOPE_LOOKBACK"]),
            "RULE-MA200-WHIPSAW": 200 + int(P["WHIPSAW_WINDOW"]),
            "RULE-MA-CONTRACTION": 50 + int(P["CONTRACTION_SLOPE_LOOKBACK"]) + int(P["CONTRACTION_PCTILE_WINDOW"]),
            "RULE-STOCH-CROSS": 18, "RULE-LIQ-ADTV": int(P["LIQ_ADTV_WINDOW"]), "RULE-LIQ-PRICE": 1,
            "RULE-DD-SYMBOL": int(P["DD_PEAK_WINDOW"]), "RULE-SYM-ATR-ACCEL": 15 + int(P["ATR_ACCEL_LAG"]),
            "RULE-SYM-OVERLAP": int(P["OVERLAP_WINDOW"]),
            **{r: int(P["PIVOT_WARMUP_WEEKS"]) for r in ("RULE-TREND-STRUCT", "RULE-TREND-BREAK", "RULE-SYM-RETRACE",
                                                          "RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE", "RULE-TRL-RELHILO",
                                                          "RULE-TRL-POLICY")},
            "RULE-TRL-DON14": int(P["DON14_N"]) + 1, "RULE-TRL-DON10": int(P["DON10_N"]) + 1,
            "RULE-TREND-ALIGN": int(P["WEEK_SESSIONS"] * P["TREND_ALIGN_WARMUP_WEEKS"]),
            "RULE-TREND-CORRECTION": int(P["SW3_WARMUP_WEEKS"]),
            **{r: int(P["REGIME_WARMUP_WEEKS"]) for r in MKT_RULE_IDS}}[rule_id]


CONTEXT_COLUMNS = ("close", "MA200", "RSI14", "ATR14")  # event-store.md section 8
STATES = {"RULE-MA200": ("NEGATIVE", "POSITIVE"), "RULE-MA50-200": ("SUPPORTIVE", "WEAKER"),
          "RULE-STOCH-ZONE": ("OVERBOUGHT", "OVERSOLD", "NEUTRAL"),
          "RULE-RSI-WEEKLY": ("ABOVE_70", "BELOW_30", "BETWEEN"),
          "RULE-MA200-SLOPE": ("RISING", "FALLING"), "RULE-MA200-WHIPSAW": ("CLEAR", "WHIPSAW"),
          "RULE-MA-CONTRACTION": ("NONE", "CONTRACTION"), "RULE-STOCH-CROSS": ("K_ABOVE_D", "K_BELOW_D"),
          "RULE-LIQ-ADTV": ("PASS", "FAIL"), "RULE-LIQ-PRICE": ("PASS", "FAIL"),
          "RULE-DD-SYMBOL": ("NORMAL", "CAUTION", "RECOVERY", "DEFENSIVE"),
          "RULE-SYM-ATR-ACCEL": ("NORMAL", "EXPANDING"), "RULE-SYM-OVERLAP": ("HIGH", "MID", "LOW"),
          "RULE-TREND-STRUCT": ("UP", "DOWN", "NONE"),
          "RULE-TREND-BREAK": ("UPTREND", "DOWNTREND", "TRENDLESS", "RANGE", "NO_STRUCTURE"),
          "RULE-SYM-RETRACE": ("IN_BAND", "OUT_BAND"), "RULE-VOL-BREAKOUT": ("NONE", "CONFIRMED", "WEAK", "UNRATED"),
          "RULE-VOL-IMPULSE": ("FAVORS_IMPULSE", "FAVORS_CORRECTION", "BALANCED"),
          "RULE-TRL-RELHILO": ("HOLDING", "BREACHED"), "RULE-TRL-DON14": ("HOLDING", "BREACHED"),
          "RULE-TRL-DON10": ("HOLDING", "BREACHED"),
          "RULE-TRL-POLICY": ("REL_HILO", "DONCHIAN_14", "DONCHIAN_10", "NONE"),
          "RULE-TREND-ALIGN": ("ALIGNED", "PARTIAL", "MISALIGNED"), "RULE-TREND-CORRECTION": ("STABLE", "CORRECTION"),
          "RULE-MKT-REGIME": ("TRENDY", "CHOPPY", "MOMENTUM", "UNCERTAIN"),
          **{r: ("CLEAR", "FLAGGED") for r in ("RULE-MKT-CX-TRENDY-RETRACE", "RULE-MKT-CX-MOM-OVERLAP") + CX_RULE_IDS}}
# "Emits on" column: a transition not listed here still updates the state, silently (pulse and one-way rules).
EMIT_ONLY = {"RULE-MA-CONTRACTION": {("NONE", "CONTRACTION")}, "RULE-MA200-WHIPSAW": {("CLEAR", "WHIPSAW")},
             "RULE-SYM-ATR-ACCEL": {("NORMAL", "EXPANDING")},
             "RULE-TRL-RELHILO": {("HOLDING", "BREACHED")}, "RULE-TRL-DON14": {("HOLDING", "BREACHED")},
             "RULE-TRL-DON10": {("HOLDING", "BREACHED")}, "RULE-TRL-POLICY": set(),  # POLICY is a stored tag, no event
             # wave 3: the market-wide rules are stored, shown as context.market_regime, and emit nothing in v0.1 (C2)
             **{r: set() for r in MKT_RULE_IDS}, **{r: {("CLEAR", "FLAGGED")} for r in CX_RULE_IDS}}


def emits(rule_id: str, old: str, new: str) -> bool:
    if rule_id in PULSE_RULES:  # entry into a non-NONE state, C2
        return new != "NONE"
    return rule_id not in EMIT_ONLY or (old, new) in EMIT_ONLY[rule_id]


def dd_thresholds() -> tuple[float, float, float]:
    """(CAUTION, RECOVERY, DEFENSIVE) drawdown limits from the cap and its fractions (0.15, 0.24, 0.27 by default)."""
    cap = P["DD_CAP"]
    return (round(cap * P["DD_CAUTION_FRAC"], 10), round(cap * P["DD_RECOVERY_FRAC"], 10),
            round(cap * P["DD_DEFENSIVE_FRAC"], 10))


# --- classification (catalogue table, strict thresholds as the playbook writes > and <) -----------------------
def classify(rule_id: str, v: dict[str, float], previous: Optional[str]) -> Optional[str]:
    """New state of one rule, or None when the rule keeps its stored state (MA50 equals MA200)."""
    if rule_id == "RULE-MA200":
        return "NEGATIVE" if v["close"] < v["MA200"] else "POSITIVE"  # DF1: C >= MA200 is POSITIVE
    if rule_id == "RULE-MA50-200":
        return "SUPPORTIVE" if v["MA50"] > v["MA200"] else "WEAKER" if v["MA50"] < v["MA200"] else previous
    if rule_id == "RULE-STOCH-ZONE":
        k = v["STOCH_K"]
        return "OVERBOUGHT" if k > 80 else "OVERSOLD" if k < 20 else "NEUTRAL"
    if rule_id == "RULE-RSI-WEEKLY":
        r = v["RSI14"]
        return "ABOVE_70" if r > 70 else "BELOW_30" if r < 30 else "BETWEEN"
    if rule_id == "RULE-MA200-SLOPE":
        return "RISING" if v["MA200"] > v["MA200_LAG"] else "FALLING" if v["MA200"] < v["MA200_LAG"] else previous
    if rule_id == "RULE-MA-CONTRACTION":
        top = P["CONTRACTION_PCTILE_MAX"]
        return "CONTRACTION" if v["SLOPE_PCTILE"] <= top and v["RANGE_PCTILE"] <= top else "NONE"
    if rule_id == "RULE-MA200-WHIPSAW":
        return ("WHIPSAW" if v["MA200_DEV"] <= P["WHIPSAW_NEAR_PCT"] and v["CROSSINGS"] >= P["WHIPSAW_MIN_CROSSINGS"]
                else "CLEAR")
    if rule_id == "RULE-STOCH-CROSS":
        return "K_ABOVE_D" if v["STOCH_K"] > v["STOCH_D"] else "K_BELOW_D" if v["STOCH_K"] < v["STOCH_D"] else previous
    if rule_id == "RULE-LIQ-ADTV":
        return "PASS" if v["ADTV"] >= P["LIQ_ADTV_MIN"] else "FAIL"
    if rule_id == "RULE-LIQ-PRICE":
        return "PASS" if v["close"] >= P["LIQ_PRICE_MIN"] else "FAIL"
    if rule_id == "RULE-DD-SYMBOL":
        caution, recovery, defensive = dd_thresholds()
        dd = v["DD"]
        return "DEFENSIVE" if dd >= defensive else "RECOVERY" if dd > recovery else "CAUTION" if dd > caution \
            else "NORMAL"
    if rule_id == "RULE-SYM-ATR-ACCEL":
        return "EXPANDING" if v["ATR_RATIO"] >= P["ATR_ACCEL_THRESHOLD"] else "NORMAL"
    if rule_id == "RULE-SYM-OVERLAP":
        o = v["OVERLAP"]
        return "HIGH" if o >= P["OVERLAP_HIGH"] else "LOW" if o <= P["OVERLAP_LOW"] else "MID"
    if rule_id == "RULE-TREND-STRUCT":
        return {1.0: "UP", -1.0: "DOWN"}.get(v["STRUCT"], "NONE")
    if rule_id == "RULE-SYM-RETRACE":
        return "IN_BAND" if P["RETRACE_MIN"] <= v["RETRACE"] <= P["RETRACE_MAX"] else "OUT_BAND"
    if rule_id == "RULE-VOL-BREAKOUT":
        if v["BRK_DIR"] == 0:
            return "NONE"
        return "CONFIRMED" if v["RVOL"] >= P["RVOL_HIGH"] else "WEAK" if v["RVOL"] < P["RVOL_LOW"] else "UNRATED"
    if rule_id == "RULE-VOL-IMPULSE":
        r = v["IMPULSE_RATIO"]
        return ("FAVORS_IMPULSE" if r >= P["VOL_IMPULSE_RATIO"] else "FAVORS_CORRECTION"
                if r <= 1 / P["VOL_IMPULSE_RATIO"] else "BALANCED")
    if rule_id == "RULE-TREND-ALIGN":  # TRB:88-91: score = max(count UP, count DOWN) over the three scales
        score = align_score(v)
        return ("ALIGNED" if score >= P["TREND_ALIGN_ALIGNED"] else "PARTIAL" if score >= P["TREND_ALIGN_PARTIAL"]
                else "MISALIGNED")
    raise KeyError(rule_id)


ALIGN_COLUMNS = ("W_STRUCT_SW3", "W_STRUCT_SW1", "STRUCT_SD3")  # primary weekly, secondary weekly, tertiary daily


def align_score(v: dict[str, float]) -> int:
    dirs = [v[k] for k in ALIGN_COLUMNS]
    return max(sum(d > 0 for d in dirs), sum(d < 0 for d in dirs))



def min_history_sessions() -> int:
    """R-RULES-04, [DB7]: daily sessions needed before any rule has a state. Read from the package at call time so a
    caller or test can lower it (`ipos.alerts.rules.MIN_HISTORY_SESSIONS`)."""
    from . import MIN_HISTORY_SESSIONS

    return MIN_HISTORY_SESSIONS


def regime_hook() -> Optional[Callable[[date], Optional[str]]]:
    """The optional regime-label override. It lives on the package (`ipos.alerts.rules.REGIME_LABEL`) so callers and
    tests set it there; it is read at call time."""
    from . import REGIME_LABEL

    return REGIME_LABEL
