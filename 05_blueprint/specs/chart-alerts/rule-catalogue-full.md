---
type: Specification
id: IPOS-SPEC-ALERT-RULECAT-001
title: "RULECAT: full per-symbol playbook rule catalogue"
description: "Every playbook condition that can be evaluated on daily or weekly price, volume and indicator data, as machine-checkable rows for the RULES evaluator, plus the list of conditions that cannot be computed from prices."
tags: [ipos, spec, chart-alerts, rules, catalogue]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-EVENTS-001]
---

# RULECAT: full per-symbol playbook rule catalogue

**Bottom line:** 37 rules are computable from stored `1d` bars: 4 already built, 33 new; 12 of the 37 are contradiction flags built on other rules. 8 rules use only playbook thresholds; 29 contain at least one `DEFAULT (proposed)` parameter because the playbook gives words ("high", "near", "clearly") or no number. Sentiment, expectancy/CRV and the portfolio drawdown governor are not computable from prices and sit in section 6. This file extends `rule-evaluator.md` section 3; it replaces no requirement there (R-RULES-01 to R-RULES-13 apply to every rule below). Nothing here sizes, enters, exits or orders a position: trailing rules report a level and a breach state only.

## 1. Requirements [P0]

- **R-CAT-01** [P0] RULES MUST evaluate every rule of section 3 for every `UniverseEntry` of an exchange, subject to R-CAT-02 and R-RULES-04, using only `Bar` rows `interval = 1d`, `complete = true`.
- **R-CAT-02** [P0] If a rule's inputs are unavailable for a symbol (for example volume is 0 for an index, or too few pivots), then RULES MUST mark that rule not evaluable for `D`, keep the stored state, and report F-RULES-03. Not evaluable MUST NOT look like a calm state.
- **R-CAT-03** [P0] RULES MUST obtain MA50, MA200, RSI14, ATR14, STOCH_K, STOCH_D and VOLUME_MA20 from `TechnicalEngine.compute_indicators` ([technical_engine.py](../../../ipos/indicators/technical_engine.py)), once on the daily frame and once on the weekly frame (C1). Every other value MUST come from a computation in section 2.
- **R-CAT-04** [P0] A rule with timeframe `weekly` MUST evaluate only on the last session of an ISO week, on completed weeks (C1; R-RULES-07; ASSUMPTIONS DF3).
- **R-CAT-05** [P0] All pivots, levels and percentile baselines MUST be causal: a value at bar `t` MUST use only bars `<= t` (C3).
- **R-CAT-06** [P0] Composite rules (prefix `RULE-CX-`) MUST evaluate after their parent rules in the same run and MUST read the parents' states of that run. If a parent is not evaluable, the composite MUST be not evaluable.
- **R-CAT-07** [P0] Rules that need side state (`RULE-TREND-BREAK`, `RULE-TRL-RELHILO`) MUST persist it in `RuleState.inputs`: `pre_break_dir`, `break_week`, `H_star`, `L_star`, `ratchet_level`, `orientation`.
- **R-CAT-08** [P0] Event `text` MUST NOT contain buy, sell, reduce, add, stop, enter, exit, size (R-RULES-11). Level names in trailing rules use "level" and "breach", never "stop".
- **R-CAT-09** [P1] Market-wide inputs (the benchmark regime, C8) MAY appear only as a `context` tag or as an explicit input named in the rule row. No per-symbol rule MUST compute a symbol regime in v0.1.
- **R-CAT-10** [P1] `ipos/alerts/schema.sql` (`rule_state.rule_id` CHECK, line 147) and `RULE_IDS`, `TIMEFRAME`, `INPUTS`, `WARMUP`, `STATES` in `ipos/alerts/rules.py:35-45` MUST list every rule of section 3 before the build run writes a new `rule_id`.

## 2. Computations [P0]

`C` = daily or weekly `close` of the frame in use. Parameters are config constants; defaults marked `DEFAULT (proposed)` are open owner questions (listed in section 7).

### C1 Weekly resample

- Group daily sessions of the exchange calendar by ISO week (`to_period("W-SUN")`). The week's last session is the group maximum.
- Weekly bar: open = first open, high = max high, low = min low, close = last close, volume = sum volume.
- A week is complete if and only if `D` is its last session. Evaluate weekly rules only then. No partial week (DF3).
- Weekly indicators: `compute_indicators(weekly_df, "weekly")`.
- Weekly reference `t-k` means `k` completed weeks back.

### C2 Evaluation kinds

| Kind | Behavior |
|---|---|
| Level rule | A state exists whenever the rule is evaluable. First state seeds silently (R-RULES-05). An event on a change, limited by the rule's "Emits on" column. |
| Pulse rule | State `NONE` means "no occurrence this bar". `NONE` replaces any state silently. An event only on entry into a non-`NONE` state. |
| Flag rule (`RULE-CX-*`, two `RULE-MKT-CX-*`) | States `CLEAR`, `FLAGGED`. An event on `CLEAR` to `FLAGGED` only. |

### C3 Swing pivots (causal)

Parameters `(frame, L, R)`.

- Pivot high at bar `i`: `high[i] > high[i-k]` for `k = 1..L` and `high[i] >= high[i+k]` for `k = 1..R`.
- Pivot low at bar `i`: `low[i] < low[i-k]` for `k = 1..L` and `low[i] <= low[i+k]` for `k = 1..R`.
- A pivot at bar `i` is known at bar `i+R` (completed). A bar that is both a pivot high and a pivot low is neither.
- Alternation: if two consecutive confirmed pivots have the same type, keep the more extreme (higher high, lower low).
- `last_swing_high(t)`, `last_swing_low(t)`: the latest confirmed pivot known at bar `t-1`. Comparisons of `close_t` use these, never a pivot confirmed at `t`.
- Pivot sets (names used below):

| Set | Frame | L, R | Threshold source |
|---|---|---|---|
| `SW1` | weekly | 1, 1 | quoted: `TRAILING_STOP_POLICIES.md:128,138` "weekly_fractal_3bar", "3-bar fractal pivot" |
| `SW3` | weekly | 3, 3 | DEFAULT (proposed): primary scale must be coarser than `SW1`; playbook names the scales but gives no size (`TREND_BREAKS_TRANSITIONS.md:17-19,36-39`) |
| `SD3` | daily | 3, 3 | DEFAULT (proposed): tertiary scale must be finer than `SW1`; same reason |

- `structure(set)` returns `UP`, `DOWN` or `NONE`. Take the last 3 confirmed highs and the last 3 confirmed lows. `hh` = count of consecutive pairs with a higher high; `hl`, `lh`, `ll` likewise. `UP` if `hh >= 2` and `hl >= 1`; `DOWN` if `ll >= 2` and `lh >= 1`; else `NONE`. Fewer than 3 highs or fewer than 2 lows gives `NONE`. Source: "≥1 higher low and ≥2 higher highs" (`MARKET_CONDITIONS.md:71`), "≥1 lower high and ≥2 lower lows" (`:72`); pair counting follows `ipos/aggregate/regime.py:64-79`; the last-3 window is DEFAULT (proposed): the playbook gives no window.
- Fewer confirmed pivots than the test needs is `NONE`, not an error.

### C4 Relative volume

- `RVOL_w(t) = volume_w(t) / VOLUME_MA20_w(t-1)` on the weekly frame (the baseline excludes the evaluated week).
- Volume is unusable if `VOLUME_MA20_w(t-1)` is NaN or 0, or any of the last 20 weekly volumes is 0. Then every volume-based rule is not evaluable (`TECH_VOLUME_CONFIRMATION.md:67,85`). Indices typically hit this (`configs/alert_universe.yaml` header: index volume may be 0).
- Candle colour MUST NOT enter any volume rule (`TECH_VOLUME_CONFIRMATION.md:34`).
- Thresholds `RVOL_HIGH = 1.5`, `RVOL_LOW = 1.0`: DEFAULT (proposed), the playbook says only "relative volume high/low" (`:51-58`).

### C5 Donchian channel

For `N` completed weeks (weekly frame), at week `t`: `DON_LOW_N(t) = min(low[t-N+1..t])`, `DON_HIGH_N(t) = max(high[t-N+1..t])`. The window includes week `t` (`TRAILING_STOP_POLICIES.md:159`). Because the window includes `t`, a breach test MUST compare `close_t` with `DON_*_N(t-1)`, never with `DON_*_N(t)`. `N = 14` and `N = 10` quoted (`:167-168`).

### C6 Weekly range features

All on the weekly frame, window `W = 16` weeks (`regime.py:38` `LOOKBACK`; DEFAULT (proposed) for symbols).

- `overlap_index = 1 - |C_t - C_{t-15}| / sum(|C_i - C_{i-1}|, i = t-14..t)` (`regime.py:106-108`; close-only form).
- `atr_change_rate = ATR14_w(t) / ATR14_w(t-4)` (process.jsonl "4w ROC of ATR", `MARKET_CONDITIONS.md:16-18`).
- `retracement_ratio = |C_t - P1| / |P1 - P2|` where `P1` is the latest and `P2` the previous confirmed `SW1` pivot price (form of `regime.py:82-92`, with weekly pivots).

### C7 Percentile baseline

`pctile(x_t, window)` = fraction of the previous `window` values (excluding `x_t`) that are `<= x_t`. Used only by `RULE-MA-CONTRACTION`.

### C8 Market regime input (market-wide)

- Source: `ipos/aggregate/regime.py` `classify_from_db(con, benchmark, as_of)` / `classify_history`, benchmark series only. Label set `TRENDY`, `CHOPPY`, `MOMENTUM`, `UNCERTAIN`. The alert pipeline MUST read the label, MUST NOT reimplement it, and MUST NOT apply it to a single symbol as that symbol's regime.
- Tag mapping used by rules and event `context.market_regime` (`TECH_OSCILLATORS.md:46-68`, `TRAILING_STOP_POLICIES.md:71-84`):

| Label | `oscillator_bias` tag | Source |
|---|---|---|
| `CHOPPY` | `MEAN_REVERT` | `TECH_OSCILLATORS.md:48` |
| `TRENDY`, `MOMENTUM` | `TREND_CONFIRM` | `TECH_OSCILLATORS.md:57,65` |
| `UNCERTAIN` | `NEUTRAL` | DEFAULT (proposed): the oscillator module only caps influence (`:98`); `MARKET_CONDITIONS.md:55` says "act like CHOPPY for risk" |

### C9 Not-evaluable and warm-up

Weekly warm-up in weeks: RSI14 15, STOCH 17, VOLUME_MA20 20, ATR14 15 (+4 for `atr_change_rate`), `SW1` structure about 20, `SW3` structure about 45. A shortfall is not an error (R-CAT-02). `min_history_sessions = 300` (about 60 weeks) covers all of these.

## 3. Rule catalogue

Module paths are under `04_playbook/modules/`. Abbreviations: **MA** `TECH_MOVING_AVERAGES.md`, **OSC** `TECH_OSCILLATORS.md`, **VOL** `TECH_VOLUME_CONFIRMATION.md`, **TRB** `TREND_BREAKS_TRANSITIONS.md`, **TRL** `TRAILING_STOP_POLICIES.md`, **DDG** `DRAW_DOWN_AND_RECOVERY_GOVERNOR.md`, **LIQ** `EXECUTION_LIQUIDITY_FILTERS.md`, **MKT** `MARKET_CONDITIONS.md`. Scope: `S` per symbol; `S+M` per symbol with a market-wide tag in context; `M` market-wide. `d` daily, `w` weekly. Threshold source: `Q` quotes the playbook; `D` is `DEFAULT (proposed)`. Where a row says `Q + D`, the quoted part is named first.

### 3.1 Moving averages (MA)

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-MA200` (built) | MA:39-46 | S | d | `C < MA200` is `NEGATIVE`; `C >= MA200` is `POSITIVE`. `risk_governor_flag` = state `NEGATIVE` (tag only) | `close`, `MA200` (200 d) | `NEGATIVE`, `POSITIVE` | either change | Q: "If `price < MA200`" / "If `price >= MA200`" (`MA:40,45`). Confirmation count 1 (DF4); the optional "2 weekly closes" (`MA:92`) stays off |
| `RULE-MA50-200` (built) | MA:48-50 | S | d | `MA50 > MA200` is `SUPPORTIVE`; `MA50 < MA200` is `WEAKER`; equality keeps stored state | `MA50`, `MA200` (200 d) | `SUPPORTIVE`, `WEAKER` | any change | Q: "If `MA50 > MA200`: trend supportive" (`MA:49-50`) |
| `RULE-MA200-SLOPE` | MA:53, 71 | S | d | `MA200_t > MA200_{t-20}` is `RISING`; `<` is `FALLING`; equality keeps stored state | `MA200` (220 d) | `RISING`, `FALLING` | either change | D: lookback 20 sessions; playbook says "MA slope" and "MA200 slope not deteriorating" with no number |
| `RULE-MA-CONTRACTION` | MA:57-65, 75 | S | d | `slope_abs = abs(MA50_t / MA50_{t-20} - 1)`; `range20 = (max(high[t-19..t]) - min(low[t-19..t])) / C_t`. `CONTRACTION` if `pctile(slope_abs, 200) <= 0.25` and `pctile(range20, 200) <= 0.25`; else `NONE` | `MA50`, `high`, `low`, `close` (270 d) | `NONE`, `CONTRACTION` | `NONE` to `CONTRACTION` (setup tag, pulse kind) | D: "flat slope + compressed range" has no number; percentile of own history keeps it scale-free |
| `RULE-MA200-WHIPSAW` | MA:74 | S | d | `near = abs(C_t / MA200_t - 1) <= 0.02`; `crossings` = sessions in the last 60 where `sign(C - MA200)` differs from the prior session. `WHIPSAW` if `near` and `crossings >= 3`; else `CLEAR` | `close`, `MA200` (260 d) | `CLEAR`, `WHIPSAW` | `CLEAR` to `WHIPSAW` | D: playbook "price near MA200; frequent crossings" has no number |

### 3.2 Oscillators (OSC)

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-STOCH-ZONE` (built) | OSC:34-36, 73-75 | S+M | w | slow stochastic (14,3,3): `K > 80` `OVERBOUGHT`; `K < 20` `OVERSOLD`; else `NEUTRAL`. Context tag `oscillator_bias` (C8) | `STOCH_K` (17 w) | `OVERBOUGHT`, `OVERSOLD`, `NEUTRAL` | any change | Q: "Overbought: **>80**", "Oversold: **<20**" (`OSC:35-36`). %K per DF2 |
| `RULE-RSI-WEEKLY` (built) | OSC:39-42, 86-89 | S+M | w | `RSI14 > 70` `ABOVE_70` (this is the Power Zone, momentum confirmation, not a sell signal); `RSI14 < 30` `BELOW_30`; else `BETWEEN` | `RSI14` (15 w) | `ABOVE_70`, `BELOW_30`, `BETWEEN` | any change | Q: "**Power Zone (weekly): RSI > 70 = momentum confirmation**", "Oversold: **<30**" (`OSC:42,41`) |
| `RULE-STOCH-CROSS` | OSC:37, 77-81 | S+M | w | `K_ABOVE_D` if `K_t > D_t`; `K_BELOW_D` if `K_t < D_t`; equality keeps stored state. `zone_qualified` (context): for a change to `K_ABOVE_D`, `min(K[t-3..t]) <= 25`; for a change to `K_BELOW_D`, `max(K[t-3..t]) >= 75` | `STOCH_K`, `STOCH_D` (17 w) | `K_ABOVE_D`, `K_BELOW_D` | either change, with `zone_qualified` and `oscillator_bias` in context | Q + D: crossover and 20/80 zones quoted (`OSC:37,50-51,78-79`); "near or after" has no number, so the 4-week window and 5-point margin are D |

### 3.3 Volume confirmation (VOL)

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-VOL-BREAKOUT` | VOL:51-58, 62-67 | S+M | w | Breakout up at week `t`: `C_t > last_swing_high(t)` (`SW1`) and `C_{t-1} <= last_swing_high(t)`. Breakout down mirrors with `last_swing_low`. If no breakout: `NONE`. Else quality from `RVOL_w` (C4): `>= 1.5` `CONFIRMED`; `< 1.0` `WEAK`; between `UNRATED`. Direction in context | `close`, `volume`, `VOLUME_MA20` (weekly), `SW1` (25 w) | `NONE`, `CONFIRMED`, `WEAK`, `UNRATED` | entry into any non-`NONE` state (pulse) | D: playbook has no breakout definition and no volume number ("breakout + relative volume high" `VOL:53`). `UNRATED` is the unspecified middle band. Market regime tag in context (`MKT:91`: CHOPPY penalizes breakouts) |
| `RULE-VOL-IMPULSE` | VOL:43-45, 62-67 | S | w | `structure(SW1)` must be `UP` or `DOWN` (else not evaluable). Impulse leg = latest completed `SW1` leg in the structure direction, correction leg = latest against it; a leg runs from the bar after one pivot through the next pivot. `ratio = mean(volume of impulse leg) / mean(volume of correction leg)`. `ratio >= 1.5` `FAVORS_IMPULSE`; `ratio <= 1/1.5` `FAVORS_CORRECTION`; else `BALANCED` | `volume`, `SW1` (25 w) | `FAVORS_IMPULSE`, `FAVORS_CORRECTION`, `BALANCED` | any change | D: 1.5; playbook "higher volume" and "strongly favors impulses" (`VOL:44,66`) have no ratio |

Rule constraints with no signal of their own: low volume in consolidation MUST NOT produce an event (`VOL:47-49`); volume MUST NOT define direction (`VOL:32-33`).

### 3.4 Trend breaks and transitions (TRB)

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-TREND-STRUCT` | TRB:17-19; MKT:69-72 | S | w | `structure(SW1)` (C3) | `high`, `low` weekly (25 w) | `UP`, `DOWN`, `NONE` | any change (`NONE` to a direction is "trend formed") | Q + D: "≥1 higher low and ≥2 higher highs", "≥1 lower high and ≥2 lower lows" (`MKT:71-72`), pivot rule weekly 3-bar fractal; last-3 window D |
| `RULE-TREND-BREAK` | TRB:43-52, 56-69 | S | w | Side state `{pre_break_dir, break_week, H_star, L_star}` (R-CAT-07). Machine below | `close`, `SW1` pivots (25 w) | `UPTREND`, `DOWNTREND`, `TRENDLESS`, `RANGE`, `NO_STRUCTURE` | `UPTREND` or `DOWNTREND` to `TRENDLESS` (transition `BREAK`, dir in context); `TRENDLESS` or `RANGE` to a trend (transition `RESUME_OLD` or `COUNTERTREND`); `TRENDLESS` to `RANGE`; `NO_STRUCTURE` to a trend (`TREND_FORMED`) | Q + D: break definitions quoted (below); close confirmation is the playbook's optional note (`TRB:52`), used here as the default basis; `RESUME_OLD` level and `M_RANGE = 12` weeks are D |
| `RULE-TREND-ALIGN` | TRB:85-95 | S | d | Directions `dir_primary = structure(SW3)`, `dir_secondary = structure(SW1)`, `dir_tertiary = structure(SD3)`. `alignment_score = max(count(dir == UP), count(dir == DOWN))` over the three. `3` `ALIGNED`; `2` `PARTIAL`; `<= 1` `MISALIGNED`. Weekly structures use the last completed week | `SW3`, `SW1` (weekly), `SD3` (daily) (45 w) | `ALIGNED`, `PARTIAL`, `MISALIGNED` | any change | Q + D: count formula and "alignment_score = 3" quoted (`TRB:88-91`); scale sizes (C3) D |
| `RULE-TREND-CORRECTION` | TRB:72-81 | S | w | `P = structure(SW3)`; `NONE` is not evaluable. Secondary status `s2` from `RULE-TREND-BREAK` (`SW1`): `WITH` if state is the trend in direction `P`, or `TRENDLESS` with `pre_break_dir != P`; `AGAINST` if state is the trend opposite `P`, or `TRENDLESS` with `pre_break_dir == P`; else `OTHER`. `AGAINST` gives `CORRECTION`; `WITH` gives `STABLE`; `OTHER` keeps stored state | `SW3`, `SW1`, `RULE-TREND-BREAK` state (45 w) | `STABLE`, `CORRECTION` | either change (`STABLE` to `CORRECTION` = correction starts; `CORRECTION` to `STABLE` = resumption signal). Direction `P` in context | Q + D: logic quoted ("primary trend intact", "directly lower trend breaks against it", `TRB:74-75,80`); scale definitions D |

`RULE-TREND-BREAK` machine (evaluated on each completed week `t`, in this order):

1. Seed: `structure(SW1)` `UP` gives `UPTREND`, `DOWN` gives `DOWNTREND`, `NONE` gives `NO_STRUCTURE`. Silent.
2. `UPTREND` and `C_t < last_swing_low(t)`: to `TRENDLESS`; store `pre_break_dir = UP`, `break_week = t`, `L_star = last_swing_low(t)`, `H_star = last_swing_high(t)`. Quoted: "in uptrend AND **break the last swing low**" then "TRENDLESS" (`TRB:45-46`).
3. `DOWNTREND` and `C_t > last_swing_high(t)`: to `TRENDLESS`; `pre_break_dir = DOWN`, store `L_star`, `H_star` likewise (`TRB:48-50`).
4. `TRENDLESS` or `RANGE`: `RESUME_OLD` if `pre_break_dir = UP` and `C_t > H_star` (or `DOWN` and `C_t < L_star`), then back to the old trend state. Else `COUNTERTREND` if `structure(SW1)` equals the opposite of `pre_break_dir`, then to that trend state. Else, from `TRENDLESS` only, if `t - break_week >= 12`, to `RANGE`. Source names: `RESUME_OLD`, `COUNTERTREND`, `RANGE` (`TRB:60-62`). Test rules and `M_RANGE` are D.
5. `NO_STRUCTURE` and `structure(SW1)` not `NONE`: to that trend state (`TREND_FORMED`).

### 3.5 Trailing levels (TRL), report-only

Orientation: `structure(SW1)` `UP` gives a level below price (`LONG` orientation); `DOWN` gives a level above price (`SHORT`); `NONE` is not evaluable. These are chart levels of the symbol, not positions. An orientation change reseeds silently.

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-TRL-RELHILO` | TRL:38-42, 136-141 | S+M | w | `candidate = last_swing_low(t)` (`LONG`) or `last_swing_high(t)` (`SHORT`). `level_t = max(level_{t-1}, candidate)` (`LONG`) or `min(level_{t-1}, candidate)` (`SHORT`); `level` resets to `candidate` at seed, on orientation change and when `RULE-TREND-BREAK` emits `BREAK`. State `BREACHED` if `C_t < level_{t-1}` (`LONG`) or `C_t > level_{t-1}` (`SHORT`); else `HOLDING`. Level and `stop_distance_pct = abs(C_t - level_t) / C_t` in context | `close`, `SW1` (25 w) | `HOLDING`, `BREACHED` | `HOLDING` to `BREACHED` (return silent) | Q + D: level and max-ratchet formula quoted (`TRL:139-141`); breach on a completed weekly close and the ratchet reset are D (no position, no entry date) |
| `RULE-TRL-DON14` | TRL:55-59, 155-168 | S+M | w | `LONG`: `level_t = DON_LOW_14(t)`; `BREACHED` if `C_t < DON_LOW_14(t-1)`. `SHORT`: `DON_HIGH_14`, `BREACHED` if `C_t > DON_HIGH_14(t-1)`. Else `HOLDING` | `high`, `low`, `close` weekly (15 w) | `HOLDING`, `BREACHED` | `HOLDING` to `BREACHED` | Q + D: `N = 14` and `stop_t = MIN(low_{t-N+1} ... low_t)` quoted (`TRL:159,167`); breach test is D (the quoted formula has no breach definition) |
| `RULE-TRL-DON10` | TRL:55-59, 155-168 | S+M | w | as `RULE-TRL-DON14` with `N = 10` | `high`, `low`, `close` weekly (11 w) | `HOLDING`, `BREACHED` | `HOLDING` to `BREACHED` | Q + D: `N = 10` quoted (`TRL:168`); breach test D |
| `RULE-TRL-POLICY` | TRL:71-84, 175-179; MKT:94-97 | S+M | w | Tag only. `clean = structure(SW1) != NONE and RULE-TREND-BREAK != TRENDLESS`. If `RULE-TREND-BREAK = TRENDLESS` or regime is `CHOPPY` or `UNCERTAIN`: `NONE`. Else regime `MOMENTUM`: `DONCHIAN_10`. Else regime `TRENDY` and `clean`: `REL_HILO`. Else regime `TRENDY`: `DONCHIAN_14` | C8 regime label, `RULE-TREND-BREAK`, `RULE-TREND-STRUCT` | `REL_HILO`, `DONCHIAN_14`, `DONCHIAN_10`, `NONE` | none (stored for the digest context, no event) | Q + D: mapping quoted (`TRL:176-179`); "swings are clean" has no number, so `clean` is D |

Not reported: Supertrend-like trailing for `MOMENTUM` (`MKT:97`, no period or multiplier), `atr_band` (`TRL:129`).

### 3.6 Drawdown (DDG), per symbol analogue

The playbook drawdown governor is portfolio-level (section 6). The one price-computable piece is the drawdown ladder, applied here to a symbol's own price as a distance-from-peak flag. Applying a portfolio threshold to a single instrument is a DEFAULT (proposed) owner decision (section 7).

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-DD-SYMBOL` | DDG:60-66, 53-56 | S | d | `peak_t = max(close[t-251..t])`; `dd_t = 1 - C_t / peak_t`; `cap = 0.30`. `DEFENSIVE` if `dd >= 0.27`; `RECOVERY` if `dd > 0.24`; `CAUTION` if `dd > 0.15`; else `NORMAL`. Context: `recovery_needed_pct = dd / (1 - dd)` | `close` (252 d) | `NORMAL`, `CAUTION`, `RECOVERY`, `DEFENSIVE` | any change | Q + D: cap 30, "`CAUTION` when drawdown > 50% of cap", "`RECOVERY` when drawdown > 80% of cap" (`DDG:62-65`) quoted; `DEFENSIVE` "approaches cap" = 90% of cap is D; 252-session peak window and the per-symbol use are D; `recovery_needed_pct` is arithmetic for "larger losses require disproportionately larger gains" (`DDG:55`) |

### 3.7 Execution and liquidity filters (LIQ)

Equities only. Symbols starting with `^` (indices) are not evaluable (`LIQ:46`; `rule_gate_scope_equities_only`). `UniverseEntry` has no instrument-type field (price-feed.md), so the ETF dollar-volume form is not evaluated (section 6).

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-LIQ-ADTV` | LIQ:43-44, 58-61 | S | d | `ADTV_t = VOLUME_MA20_t` (daily, shares). `ADTV_t >= 400000` `PASS`; else `FAIL`. Context: `avg_dollar_volume20 = mean(close * volume, 20)` | `VOLUME_MA20` (20 d) | `PASS`, `FAIL` | either change | Q + D: "**ADTV ≥ 400k shares/day** (example threshold)" (`LIQ:43`); the playbook gives no averaging window, 20 sessions is D |
| `RULE-LIQ-PRICE` | LIQ:46-47, 63-65 | S | d | `C_t >= 10` `PASS`; else `FAIL` (nominal 10 in the symbol's quote currency) | `close` | `PASS`, `FAIL` | either change | Q: "**price ≥ $10** (example threshold)" (`LIQ:47`). Currency is D: the playbook quotes dollars, the universe holds XETR symbols in EUR |

### 3.8 Market conditions (MKT)

| rule_id | Module, path:line | Scope | TF | Exact condition | Inputs (warm-up) | States | Emits on | Threshold source |
|---|---|---|---|---|---|---|---|---|
| `RULE-MKT-REGIME` | MKT:50-72, 106-114 | M | w | Label of the benchmark from `regime.py` (C8), evaluated on the last session of each week | benchmark weekly series, `regime.py` | `TRENDY`, `CHOPPY`, `MOMENTUM`, `UNCERTAIN` | none in v0.1; stored and shown as `context.market_regime` on per-symbol events (a market event family needs the owner's decision) | Q + D: retracement `[0.8, 1.0]`, "3 consecutive moves", `regime_confidence < 40` quoted (`MKT:58,69,114`); overlap and ATR constants (`regime.py:156-163`: 0.7, 0.6, 1.5, 0.35, 0.4, 0.5) are code values, not playbook text |
| `RULE-SYM-RETRACE` | MKT:34, 57-59, 119 | S | w | `retracement_ratio` (C6, `SW1`). `0.8 <= ratio <= 1.0` `IN_BAND`; else `OUT_BAND`. Value in context | `close`, `SW1` (25 w) | `IN_BAND`, `OUT_BAND` | either change | Q: "`retracement_ratio ∈ [0.8, 1.0]`" (`MKT:58`) |
| `RULE-SYM-OVERLAP` | MKT:33, 59, 66 | S | w | `overlap_index` (C6, `W = 16`). `>= 0.7` `HIGH`; `<= 0.35` `LOW`; else `MID` | `close` weekly (16 w) | `HIGH`, `MID`, `LOW` | any change | D: playbook says "overlap_index high", "very low"; the 0.7 and 0.35 values come from `regime.py:157,159`, not from the playbook |
| `RULE-SYM-ATR-ACCEL` | MKT:44-46, 62 | S | w | `atr_change_rate` (C6). `>= 1.5` `EXPANDING`; else `NORMAL` | `ATR14` weekly (19 w) | `NORMAL`, `EXPANDING` | `NORMAL` to `EXPANDING` | D: playbook "ATR rises quickly", "atr_change_rate high"; 1.5 matches `regime.py:159` |
| `RULE-MKT-CX-TRENDY-RETRACE` | MKT:119 | M | w | `RULE-MKT-REGIME = TRENDY` and `0.85 <= retracement_ratio <= 0.95` of the benchmark (`RegimeResult.features["retracement_ratio"]`) | `regime.py` features | `CLEAR`, `FLAGGED` | none (stored, digest header at the owner's choice) | D: playbook "retracement_ratio ~ 0.9"; band +/- 0.05 |
| `RULE-MKT-CX-MOM-OVERLAP` | MKT:120 | M | w | `RULE-MKT-REGIME = MOMENTUM` and benchmark `overlap_index >= 0.6` | `regime.py` features | `CLEAR`, `FLAGGED` | none | D: playbook "overlap remains high"; 0.6 from `regime.py:179` |

### 3.9 Cross-rule contradiction flags (composites)

States `CLEAR`, `FLAGGED` (C2). Emit on `CLEAR` to `FLAGGED`. Evaluate daily on the latest parent states (R-CAT-06). Parent thresholds are inherited. The flag names a condition to look at; it recommends nothing. The playbook calls these "trigger investigation".

| rule_id | Module, path:line | Scope | Condition | Parents | Source |
|---|---|---|---|---|---|
| `RULE-CX-RALLY-BELOW-MA200` | MA:80-81; OSC:104-105 | S | `RULE-MA200 = NEGATIVE` and `RULE-RSI-WEEKLY = ABOVE_70` | MA200, RSI-WEEKLY | Q (both parents quoted) |
| `RULE-CX-MA-VS-STRUCTURE` | MA:82-83 | S | `RULE-MA50-200 = SUPPORTIVE` and `RULE-TREND-BREAK = TRENDLESS` | MA50-200, TREND-BREAK | D (parent D) |
| `RULE-CX-CONTRACTION-CHOP` | MA:84-85 | S+M | `RULE-MA-CONTRACTION = CONTRACTION` and benchmark regime in {`CHOPPY`, `UNCERTAIN`} and `RULE-VOL-BREAKOUT != CONFIRMED` | MA-CONTRACTION, VOL-BREAKOUT, C8 | D |
| `RULE-CX-OSC-TRENDLESS` | OSC:106-107 | S | `RULE-TREND-BREAK = TRENDLESS` and (`RULE-RSI-WEEKLY != BETWEEN` or `RULE-STOCH-ZONE != NEUTRAL`) | TREND-BREAK, RSI-WEEKLY, STOCH-ZONE | D: "strong oscillator signals" has no number |
| `RULE-CX-STOCH-VS-POWER` | OSC:99 | S | `RULE-STOCH-CROSS = K_BELOW_D` and `RULE-RSI-WEEKLY = ABOVE_70` | STOCH-CROSS, RSI-WEEKLY | Q |
| `RULE-CX-VOL-TRENDLESS` | VOL:72-73 | S | `RULE-VOL-BREAKOUT = CONFIRMED` and `RULE-TREND-BREAK = TRENDLESS` | VOL-BREAKOUT, TREND-BREAK | D |
| `RULE-CX-VOL-CHOPPY` | VOL:74-75 | S+M | `RULE-VOL-BREAKOUT = CONFIRMED` and benchmark regime `CHOPPY` | VOL-BREAKOUT, C8 | D |
| `RULE-CX-VOL-MOMENTUM-WEAK` | VOL:76-77 | S | `RULE-VOL-BREAKOUT = WEAK` and `RULE-SYM-ATR-ACCEL = EXPANDING` | VOL-BREAKOUT, SYM-ATR-ACCEL | D |
| `RULE-CX-RESUME-CHOPPY` | TRB:115-116 | S+M | `RULE-TREND-CORRECTION` changed `CORRECTION` to `STABLE` within the last completed week and benchmark regime `CHOPPY` | TREND-CORRECTION, C8 | D |
| `RULE-CX-LIQ-SIGNAL` | LIQ:70-74 | S | `RULE-LIQ-ADTV = FAIL` and (`RULE-VOL-BREAKOUT = CONFIRMED` or `RULE-RSI-WEEKLY != BETWEEN` or `RULE-STOCH-CROSS` change with `zone_qualified`) | LIQ-ADTV, VOL-BREAKOUT, RSI-WEEKLY, STOCH-CROSS | D: "strong technical signals" has no number |

## 4. Rules by module

| Module (playbook) | Rules (count) | Quoted-only | Contain DEFAULT |
|---|---|---|---|
| TECH_MOVING_AVERAGES | MA200, MA50-200, MA200-SLOPE, MA-CONTRACTION, MA200-WHIPSAW (5) | 2 | 3 |
| TECH_OSCILLATORS | STOCH-ZONE, RSI-WEEKLY, STOCH-CROSS (3) | 2 | 1 |
| TECH_VOLUME_CONFIRMATION | VOL-BREAKOUT, VOL-IMPULSE (2) | 0 | 2 |
| TREND_BREAKS_TRANSITIONS | TREND-STRUCT, TREND-BREAK, TREND-ALIGN, TREND-CORRECTION (4) | 0 | 4 |
| TRAILING_STOP_POLICIES | TRL-RELHILO, TRL-DON14, TRL-DON10, TRL-POLICY (4) | 0 | 4 |
| DRAW_DOWN_AND_RECOVERY_GOVERNOR | DD-SYMBOL (1) | 0 | 1 |
| EXPECTANCY_CRV | none (section 6) | 0 | 0 |
| EXECUTION_LIQUIDITY_FILTERS | LIQ-ADTV, LIQ-PRICE (2) | 1 | 1 |
| MARKET_CONDITIONS | MKT-REGIME, SYM-RETRACE, SYM-OVERLAP, SYM-ATR-ACCEL, MKT-CX-TRENDY-RETRACE, MKT-CX-MOM-OVERLAP (6) | 1 | 5 |
| SENTIMENT_POSITIONING | none (section 6) | 0 | 0 |
| Cross-module composites (`RULE-CX-*`) | 10 | 2 | 8 |
| Total | 37 | 8 | 29 |

Count note: a rule counts as quoted-only when its decision threshold is quoted and no DEFAULT parameter changes its output. `RULE-LIQ-PRICE` counts as quoted-only with the currency caveat. `RULE-CX-RALLY-BELOW-MA200` and `RULE-CX-STOCH-VS-POWER` inherit quoted parents (2 of the 8). Section 3 per-row source cells carry the detail.

## 5. Build order

| Wave | Rules | Reason |
|---|---|---|
| 1 | the 4 built, `RULE-MA200-SLOPE`, `RULE-MA200-WHIPSAW`, `RULE-MA-CONTRACTION`, `RULE-STOCH-CROSS`, `RULE-LIQ-ADTV`, `RULE-LIQ-PRICE`, `RULE-DD-SYMBOL`, `RULE-SYM-ATR-ACCEL`, `RULE-SYM-OVERLAP` | engine columns plus C1 only, no pivots |
| 2 | `RULE-TREND-STRUCT`, `RULE-TREND-BREAK`, `RULE-SYM-RETRACE`, `RULE-VOL-BREAKOUT`, `RULE-VOL-IMPULSE`, `RULE-TRL-*` | needs C3 pivots and side state (R-CAT-07) |
| 3 | `RULE-TREND-ALIGN`, `RULE-TREND-CORRECTION`, all `RULE-CX-*`, `RULE-MKT-REGIME`, `RULE-MKT-CX-*` | needs parents, `SW3`, `SD3`, and the benchmark regime |

## 6. Not computable from prices

| Playbook condition | Module, path:line | Missing input |
|---|---|---|
| Portfolio drawdown ladder, `risk_mode`, caps NORMAL 100 / CAUTION 70 / RECOVERY 40 / DEFENSIVE 25 | DDG:62-66, 88-93 | portfolio equity or value series (`realized_drawdown_pct`, peak), `trading_capital`; R-RULES-12 forbids reading holdings |
| Max risk per trade `30% / 18 = 1.67%` | DDG:68-71 | `assumed_max_losing_streak`, policy `max_drawdown_cap_pct` as a configured owner value |
| Portfolio and position risk caps | DDG:73-76 | `max_portfolio_risk_pct`, `max_initial_position_risk_pct`, position data |
| Diversification score, correlation risk flag, concentration contradictions | DDG:45-51, 99-100 | exposures by bucket, region and sector; holdings. Return correlation between universe symbols is computable but the playbook gives no threshold and concentration needs position weights |
| `risk_budget_cap = risk_budget_suggested` overrides | DDG:84-92 | `risk_budget_suggested` and `regime_confidence` from the weekly macro pipeline (IPOS DB, not the alert Postgres) |
| CRV floor `expected_reward / risk < 1.3` | EXPECTANCY_CRV:51-57; TRB:99-108 | entry price, defined stop (risk) and target or reward scenario per proposed action; IPOS holds none |
| Expectancy `E = p_win * avg_win_R - (1 - p_win) * avg_loss_R`, `crv_gate_pass` | EXPECTANCY_CRV:44, 25 | `assumed_win_rate`, `avg_win_R`, `avg_loss_R` (trade history) |
| Trailing level of an active position, ratchet from entry, CRV-trailing link | TRL:99-103, 206-208 | positions and entry dates. The symbol-level levels of `RULE-TRL-*` replace this for the chart view only |
| Initial stop `1-2 ATR` (MOMENTUM), "far away" (CHOPPY) | MKT:99-102 | entry price; "far away" has no number. `ATR14` is available as context only |
| Stop tightness `TIGHT`/`MEDIUM`/`WIDE`; contradictions "Donchian N too small", "trailing very wide" | TRL:33, 88-94, 197-205 | numeric thresholds for "tight", "wide", "very small N"; and a trailing policy chosen by the owner |
| `ma_trend_filter` states `STRONG_POSITIVE`, `NEUTRAL`; "price clearly above MA200" | MA:24, 71 | a numeric definition; only `NEGATIVE` and `POSITIVE` have conditions (`MA:40-46`) |
| Confidence heuristics and scores (`ma_confidence`, `oscillator_score`, `volume_confirmation_score`, `transition_confidence`, `regime_confidence`) | MA:69-75; OSC:93-99; VOL:62-67; MKT:106-114 | these are weekly-report scores, not alert conditions; not catalogued |
| Per-symbol regime label (TRENDY/CHOPPY/MOMENTUM/UNCERTAIN) and `risk_scaler` | MKT:50-72, 83-87 | `regime.py` classifies the benchmark only; a symbol-level classification needs an owner decision on the code constants (section 7). `risk_scaler`, position size and entry style are execution policy, excluded |
| Macro contradictions (TRENDLESS but macro risk-on/off; high alignment with inverted yield curve and tight liquidity; UNCERTAIN but other modules strong) | TRB:113-118; MKT:121 | macro module scores, yield-curve and liquidity indicators from the weekly pipeline |
| Liquidity tier `MED`; ETF average dollar volume; non-equity proxies (open interest, bid-ask, turnover) | LIQ:24, 44, 20-21 | a numeric `MED` band; instrument type (equity/ETF) in `UniverseEntry`; open interest, bid-ask and turnover feeds. `execution_size_cap` and slippage are execution policy, excluded |
| AAII sentiment survey, bullish/bearish extremes | SENTIMENT_POSITIONING:13-15, 55-59 | `sentiment_aaii_sentiment_survey` series (AAII sentiment.xls) and 5-year history for percentile extremes |
| NAAIM exposure index | SENTIMENT_POSITIONING:16-17, 61-67 | `sentiment_naaim_exposure_index` series and 5-year history |
| CNN Fear and Greed (near 0 / near 100) | SENTIMENT_POSITIONING:18-20, 36-46 | `sentiment_cnn_fear_greed_index` value (external composite, 0-100; "Do NOT rebuild components") |
| CBOE Put/Call ratio `> 1.1` | SENTIMENT_POSITIONING:21-22, 48-53 | `sentiment_cboe_put_call_ratio_pcratcbo` series (StockCharts `!PCRATCBO`); no such series in the price feed |
| Sentiment agreement and contradictions (2+ indicators at extremes; extreme fear with low Put/Call; AAII vs NAAIM; fear with inverted curve) | SENTIMENT_POSITIONING:69-77 | all four feeds above, plus rates and liquidity indicators |

## 7. Open items [P3]

- DEFAULT (owner review pending): every `D` cell in section 3 and the pivot scales `SW3`, `SD3` (C3), `RVOL_HIGH 1.5`, `RVOL_LOW 1.0` (C4), `W = 16` (C6). Owner: owner. All are config constants, reversible.
- DEFAULT (owner review pending): per-symbol use of the drawdown ladder (`RULE-DD-SYMBOL`) and of the liquidity gates on EUR-quoted symbols (`RULE-LIQ-PRICE`, `RULE-LIQ-ADTV`). The playbook values are portfolio and USD examples.
- DEFAULT (owner review pending): breach and break basis is the completed weekly close (the playbook offers it as optional, `TRB:52`). An intraday-low basis would alert earlier and more often.
- OPEN: per-symbol regime. The benchmark regime is a market-wide input (C8). A symbol regime would reuse `regime.py` constants (calibrated on one benchmark). Not built; R-CAT-09.
- OPEN: `Bar` close is unadjusted (R-PRICE-04). A split restates history and corrupts MA200, drawdown and Donchian levels until PRICE restates (F-PRICE-06). Owner: PRICE.
- OPEN: alert volume. Roughly 37 rules times the universe size produce more transitions than the 4 built rules. The "Emits on" column is the only throttle in v0.1; digest grouping is DIGEST's decision.
- OPEN: event `Event.family` for market-wide changes (`RULE-MKT-REGIME`) is not defined in event-store.md. v0.1 uses a context tag.

## Traceability

Playbook: [04_playbook/modules/](../../../04_playbook/modules/) (10 files). Extract: [03_extract/rules.jsonl](../../../03_extract/rules.jsonl), [03_extract/process.jsonl](../../../03_extract/process.jsonl). Built rules and notes DF1-DF4: [rule-evaluator.md](rule-evaluator.md), [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). Inventory: [B2 Q1](../../research/2026-12-07-chart-level-alerting/findings/B2_playbook_conditions_and_critical_path_spec.md). Engine: [technical_engine.py](../../../ipos/indicators/technical_engine.py). Regime: [regime.py](../../../ipos/aggregate/regime.py).

## Failure guard

[P0] RULES MUST NOT let an unevaluable rule look like a calm one: a rule with missing volume, too few pivots, an unusable benchmark regime or a not-yet-evaluated parent MUST keep its stored state, MUST appear in the skip report, and MUST NOT emit an event.
