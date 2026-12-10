# RUN-10c: wave 3 of the playbook rule catalogue

Status: OK. 15 of 15 wave-3 rules implemented in the existing RULES engine (`ipos/alerts/rules.py`); `pytest tests/alerts` 609 passed of 609. Docker steps ran, state counts below.

## Rules implemented (file:line)

All in `ipos/alerts/rules.py` unless noted; one engine (`evaluate_symbol`, `advance`, `classify`), no second rule engine.

| Rule | Condition | Evaluation | Text |
|---|---|---|---|
| RULE-TREND-ALIGN | `classify` ipos/alerts/rules.py:302, `align_score` :312, weekly structures `attach_weekly` :638, SD3/SW3 columns in `derive_daily`/`derive_weekly` | daily | `_text_wave3` :464 |
| RULE-TREND-CORRECTION | `_advance_correction` :953 (dispatch `advance` :859) | weekly, side state `primary`, `changed_from` (TRACK_CHANGE :170) | `_text_wave3` :471 |
| RULE-MKT-REGIME | `_advance_market` :980 on `RegimeSeries` :783 / `build_regime` :812 (calls `classify_history` of ipos/aggregate/regime.py) | weekly, benchmark only | `_text_wave3` |
| RULE-MKT-CX-TRENDY-RETRACE | `_advance_market` :980 | weekly, benchmark only | `_text_wave3` |
| RULE-MKT-CX-MOM-OVERLAP | `_advance_market` :980 | weekly, benchmark only | `_text_wave3` |
| RULE-CX-RALLY-BELOW-MA200 ... RULE-CX-LIQ-SIGNAL (10 rules) | `_advance_cx` :1023, parents `CX_PARENTS` :172 | daily, parents of the same run (R-CAT-06) | `_text_cx` :495 |

Other edits: `ipos/alerts/schema.sql` (rule-id CHECK in CREATE TABLE and the idempotent `DROP CONSTRAINT IF EXISTS` + `ADD CONSTRAINT rule_state_rule_id_check`, 37 ids; side state lives in `rule_state.inputs`, no new table), `ipos/alerts/events.py` (`CONTEXT_KEYS['SYMBOL_RULE']` += alignment_score, market_regime, oscillator_bias), rule lists `CX_RULE_IDS` :43, `MKT_RULE_IDS` :46, `WAVE3_RULE_IDS` :49, `RULE_IDS`.
New tests: `tests/alerts/test_rules_wave3.py` (262 tests). Edited earlier tests without weakening (scoped to non-wave-3 rules, rule count 37, TRL-POLICY now evaluable, `market_regime`/`oscillator_bias` allowed in context): test_rules.py, test_rules_wave1.py, test_rules_wave2.py.

## DEFAULT config table (`RULE_DEFAULTS`, ipos/alerts/rules.py:56; wave 3 at the end)

| Name | Value | Note |
|---|---|---|
| `MA200_SLOPE_LOOKBACK` | `20` | D sessions: MA200_t against MA200_{t-20} |
| `CONTRACTION_SLOPE_LOOKBACK` | `20` | D sessions: slope_abs = /MA50_t / MA50_{t-20} - 1/ |
| `CONTRACTION_RANGE_WINDOW` | `20` | D sessions: range20 = (max high - min low) / close over 20 sessions |
| `CONTRACTION_PCTILE_WINDOW` | `200` | D sessions: own-history baseline of C7 |
| `CONTRACTION_PCTILE_MAX` | `0.25` | D: both percentiles must be <= 0.25 |
| `WHIPSAW_NEAR_PCT` | `0.02` | D: /close / MA200 - 1/ <= 2% |
| `WHIPSAW_WINDOW` | `60` | D sessions in which crossings are counted |
| `WHIPSAW_MIN_CROSSINGS` | `3` | D |
| `STOCH_OVERSOLD` | `20` | Q (OSC:36) zone edge used by the cross qualifier |
| `STOCH_OVERBOUGHT` | `80` | Q (OSC:35) |
| `STOCH_CROSS_WINDOW` | `4` | D weeks: K[t-3..t] |
| `STOCH_CROSS_MARGIN` | `5` | D points: zone edge +/- 5 (25 and 75) |
| `LIQ_ADTV_MIN` | `400000` | Q shares per day (LIQ:43, example threshold) |
| `LIQ_ADTV_WINDOW` | `20` | D sessions: ADTV = VOLUME_MA20 (TechnicalEngine) |
| `LIQ_PRICE_MIN` | `10.0` | Q (LIQ:47, example threshold; nominal, in the symbol's quote currency) |
| `DD_PEAK_WINDOW` | `252` | D sessions: peak = max(close[t-251..t]) |
| `DD_CAP` | `0.30` | Q (DDG:62) cap of the playbook ladder |
| `DD_CAUTION_FRAC` | `0.50` | Q: CAUTION when drawdown > 50% of cap  -> 0.15 |
| `DD_RECOVERY_FRAC` | `0.80` | Q: RECOVERY when drawdown > 80% of cap -> 0.24 |
| `DD_DEFENSIVE_FRAC` | `0.90` | D: DEFENSIVE when drawdown >= 90% of cap -> 0.27 ("approaches cap") |
| `ATR_ACCEL_LAG` | `4` | D weeks: atr_change_rate = ATR14_w(t) / ATR14_w(t-4) (process.jsonl "4w ROC of ATR") |
| `ATR_ACCEL_THRESHOLD` | `1.5` | D (regime.py:159) |
| `OVERLAP_WINDOW` | `16` | D weeks (regime.py:38 LOOKBACK) |
| `OVERLAP_HIGH` | `0.70` | D (regime.py:157) |
| `OVERLAP_LOW` | `0.35` | D (regime.py:159) |
| `SW1_L` | `1` | Q weeks left of a weekly pivot: 3-bar fractal (TRL:128,138) |
| `SW1_R` | `1` | Q weeks right of a weekly pivot (confirmation lag of the pivot) |
| `STRUCT_WINDOW` | `3` | D: structure uses the last 3 confirmed highs and the last 3 confirmed lows |
| `STRUCT_MIN_HIGHS` | `3` | Q/D: fewer than 3 confirmed highs gives NONE (C3) |
| `STRUCT_MIN_LOWS` | `2` | Q/D: fewer than 2 confirmed lows gives NONE (C3) |
| `STRUCT_MIN_TREND_PAIRS` | `2` | Q (MKT:71-72): UP needs hh >= 2, DOWN needs ll >= 2 |
| `STRUCT_MIN_COUNTER_PAIRS` | `1` | Q (MKT:71-72): UP needs hl >= 1, DOWN needs lh >= 1 |
| `PIVOT_WARMUP_WEEKS` | `25` | D weeks of history before an SW1-based rule holds a state (catalogue "25 w") |
| `RVOL_HIGH` | `1.5` | D (C4): relative volume at or above is CONFIRMED |
| `RVOL_LOW` | `1.0` | D (C4): relative volume below is WEAK |
| `VOL_USABLE_WEEKS` | `20` | Q (VOL:67,85): a zero weekly volume in the last 20 weeks (plus the evaluated week) makes volume rules not evaluable |
| `VOL_IMPULSE_RATIO` | `1.5` | D (VOL:44,66): impulse versus correction leg volume |
| `M_RANGE` | `12` | D weeks trendless before TRENDLESS becomes RANGE |
| `RETRACE_MIN` | `0.8` | Q (MKT:58) retracement_ratio band, inclusive |
| `RETRACE_MAX` | `1.0` | Q (MKT:58) |
| `DON14_N` | `14` | Q weeks (TRL:167) |
| `DON10_N` | `10` | Q weeks (TRL:168) |
| `SW3_L` | `3` | D weeks left of a primary-scale (weekly) pivot: coarser than SW1 (TRB:17-19,36-39) |
| `SW3_R` | `3` | D weeks right of a primary-scale pivot |
| `SD3_L` | `3` | D sessions left of a tertiary-scale (daily) pivot: finer than SW1 |
| `SD3_R` | `3` | D sessions right of a tertiary-scale pivot |
| `TREND_ALIGN_ALIGNED` | `3` | Q (TRB:88-91): alignment_score = 3 is ALIGNED |
| `TREND_ALIGN_PARTIAL` | `2` | Q/D: score 2 is PARTIAL, 1 or less MISALIGNED |
| `TREND_ALIGN_WARMUP_WEEKS` | `45` | catalogue "45 w": SW3 structure needs about 45 weeks (C9) |
| `SW3_WARMUP_WEEKS` | `45` | weeks before RULE-TREND-CORRECTION holds a state (SW3 structure) |
| `WEEK_SESSIONS` | `5` | sessions per week: converts a weekly warm-up into the daily bars of a daily composite |
| `MKT_BENCHMARK` | `"^GDAXI"` | D: the C8 benchmark symbol (IPOS pipeline: SPX; the watch universe holds ^GDAXI as its only index) |
| `REGIME_WARMUP_WEEKS` | `24` | D weeks (regime.py: LOOKBACK 16 + 8 hysteresis weeks) before the regime label is used |
| `REGIME_MAX_AGE_DAYS` | `7` | D: a regime week older than this against the evaluated session is not usable |
| `TRENDY_RETRACE_MIN` | `0.85` | D (MKT:119 "retracement_ratio ~ 0.9", band +/- 0.05) |
| `TRENDY_RETRACE_MAX` | `0.95` | D |
| `MOM_OVERLAP_MIN` | `0.60` | D (MKT:120 "overlap remains high"; regime.py:179) |
| `CX_CHOP_LABELS` | `("CHOPPY", "UNCERTAIN")` | D (C8): benchmark regimes read as choppy by the CHOP composites |

Also in rules.py: `OSCILLATOR_BIAS` (CHOPPY MEAN_REVERT, TRENDY and MOMENTUM TREND_CONFIRM, UNCERTAIN NEUTRAL), `OSC_RULES`, `MIN_HISTORY_SESSIONS = 300`.

## pytest

`cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts`
Result: `609 passed in 249.04s`. Wave-3 file: 262 tests. Per rule and fixture (NVDA, SAP.DE, ^GDAXI, 45 cases): last-bar state and every written state against an independent pandas calculation (SW3/SD3/SW1 pivots recomputed on the truncated series per week/session; parents from the independent wave-1/2 calculations; regime = `classify_history` on weekly OHLC built in the test); one event per transition; no state or event in warm-up; re-run writes nothing (also after a JSON round trip); stepwise = catch-up; Postgres run with re-run; truth tables for all 10 composites, TREND-CORRECTION and MKT rules (band and overlap boundaries); schema migration; text and no order/size field checks.

## Docker run (step 2)

`docker compose build ipos-watch`, `init-db` (schema applied), `rules-once`, `up -d ipos-watch`: all succeeded; container `ipos-alerts-ipos-watch-1` started.

## State counts per rule_id (step 3, read-only via `ipos.alerts.db.connect`)

Total 714 states.

| rule_id | states |
|---|---|
| RULE-TREND-ALIGN | 23 |
| RULE-TREND-CORRECTION | 7 |
| RULE-MKT-REGIME | 1 (^GDAXI = CHOPPY) |
| RULE-MKT-CX-TRENDY-RETRACE | 1 (^GDAXI = CLEAR) |
| RULE-MKT-CX-MOM-OVERLAP | 1 (^GDAXI = CLEAR) |
| RULE-CX-RALLY-BELOW-MA200 | 23 |
| RULE-CX-MA-VS-STRUCTURE | 23 |
| RULE-CX-CONTRACTION-CHOP | 23 |
| RULE-CX-OSC-TRENDLESS | 23 |
| RULE-CX-STOCH-VS-POWER | 23 |
| RULE-CX-VOL-TRENDLESS | 23 |
| RULE-CX-VOL-CHOPPY | 23 |
| RULE-CX-VOL-MOMENTUM-WEAK | 23 |
| RULE-CX-RESUME-CHOPPY | 7 |
| RULE-CX-LIQ-SIGNAL | 22 (equity-only; index excluded) |
| earlier rules (unchanged) | MA200, MA50-200, MA200-SLOPE, MA200-WHIPSAW, MA-CONTRACTION, STOCH-ZONE, STOCH-CROSS, RSI-WEEKLY, DD-SYMBOL, SYM-ATR-ACCEL, SYM-OVERLAP, SYM-RETRACE, TREND-STRUCT, TREND-BREAK, VOL-BREAKOUT, TRL-POLICY: 23 each; LIQ-ADTV, LIQ-PRICE: 22; TRL-RELHILO, TRL-DON14, TRL-DON10, VOL-IMPULSE: 14 |

TREND-CORRECTION and RESUME-CHOPPY hold 7 states: the other 16 symbols have no primary weekly (SW3) structure or no usable trend-break state, so the rules are not evaluable there (R-CAT-02, reported as F-RULES-03, no calm state).

## Catalogue ambiguities and resolutions (no spec edits)

1. **Benchmark symbol (C8).** The catalogue names none. IPOS pipeline uses SPX; the alert universe holds ^GDAXI as its only index. Resolved: config `MKT_BENCHMARK = '^GDAXI'` (D). To use SPX, add `^GSPC` to the universe and change the config value.
2. **MKT-* storage.** `rule_state` key is (symbol, rule_id). MKT rules are market-wide (M scope): stored once under the benchmark symbol; other symbols skip them silently. No events in v0.1 (catalogue); the label shows as `context.market_regime` on every per-symbol event.
3. **Regime for a session of another exchange.** Latest completed benchmark week with date on or before the session, at most `REGIME_MAX_AGE_DAYS = 7` old, needing `REGIME_WARMUP_WEEKS = 24` weeks (regime.py LOOKBACK 16 + 8 hysteresis); otherwise the regime-reading rules are not evaluable. `classify_history` is called, not reimplemented.
4. **REGIME_LABEL hook (wave 2).** Kept for the wave-2 tests; it overrides only RULE-TRL-POLICY. Composites and context tags read the C8 series. RULE-TRL-POLICY is now evaluable in live data (RUN-10b noted it awaited this wiring).
5. **SW3 / SD3 scale sizes.** Catalogue marks them D: SW3 = 3/3 weekly, SD3 = 3/3 daily (SW1 stays 1/1); weekly structures for TREND-ALIGN use the last completed week on or before the session.
6. **TREND-ALIGN warm-up.** "45 w" converted to 5 x 45 daily bars (plus the global 300 sessions). Composite warm-up = longest parent warm-up (weekly parents x `WEEK_SESSIONS`).
7. **TREND-CORRECTION `OTHER`.** Keeps the stored state; without a stored state it is not evaluable. Context `direction` = P.
8. **"Changed within the last completed week"** (RESUME-CHOPPY; the stochastic part of LIQ-SIGNAL, for which the catalogue gives no window) is implemented as: state changed in the parent's own latest completed week, via `inputs['changed_from']` plus `state_since == last_session_date`. A silent seed is not a change.
9. **TRENDY-RETRACE with `retracement_ratio` None** under label TRENDY: not evaluable (never CLEAR); non-TRENDY labels give CLEAR. Band 0.85 to 0.95 and overlap 0.6 are D values from the catalogue rows.
10. **Not-evaluable semantics** follow wave 2: the week or session is skipped, the stored state is kept, F-RULES-03 is reported (this marks a run DEGRADED; the wording "indicator value missing" is unchanged). No-replay seeding: a rule not evaluable at its seed seeds at the newest point in a later run.
11. **Context tags on old events.** `market_regime` is added to every per-symbol event, `oscillator_bias` to STOCH-ZONE, RSI-WEEKLY, STOCH-CROSS events (C8 mapping; UNCERTAIN to NEUTRAL is D). This changes the context of earlier rules by design; the earlier tests were scoped accordingly.
12. **Context key `stop_distance_pct`** (catalogue) already exists as `level_distance_pct` from wave 2; no stop/order words anywhere in wave-3 texts or keys (R-CAT-08).
