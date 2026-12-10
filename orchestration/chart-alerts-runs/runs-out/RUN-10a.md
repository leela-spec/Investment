# RUN-10a: wave 1 of the full playbook rule catalogue

Result: 9/9 wave-1 rules implemented in the existing RULES engine (`ipos/alerts/rules.py`); 258 passed, 0 skipped, 0 failed in `tests/alerts`. Image built, `init-db` applied the migration, `rules-once` seeded 205 new states silently (0 events), `ipos-watch` is up.

## Rules implemented (file:line)

| Rule | classify | text | extra context | Timeframe |
|---|---|---|---|---|
| RULE-MA200-SLOPE | `ipos/alerts/rules.py:141` | `:187` | none | daily |
| RULE-MA-CONTRACTION | `:143` | `:192` | none | daily |
| RULE-MA200-WHIPSAW | `:146` | `:199` | none | daily |
| RULE-STOCH-CROSS | `:149` | `:207` | `:240` (`zone_qualified`, K, D) | weekly |
| RULE-LIQ-ADTV | `:151` | `:210` | `:245` (`avg_dollar_volume20`) | daily |
| RULE-LIQ-PRICE | `:153` | `:214` | none | daily |
| RULE-DD-SYMBOL | `:155` | `:217` | `:247` (`drawdown_pct`, `recovery_needed_pct`) | daily |
| RULE-SYM-ATR-ACCEL | `:160` | `:224` | `:250` (`atr_change_rate`) | weekly |
| RULE-SYM-OVERLAP | `:162` | `:229` | `:252` (`overlap_index`) | weekly |

Supporting code in `rules.py`: `WAVE1_RULE_IDS`/`RULE_IDS` `:38-40`; `RULE_DEFAULTS` `:45`; `warmup()` `:92`; `EMIT_ONLY`/`emits()` `:113-117` ("Emits on" column: CONTRACTION, WHIPSAW and ATR-ACCEL emit only on entry, other changes are stored silently); `dd_thresholds()` `:121`; `pctile()` (C7) `:258`; `derive_daily()` `:271`; `derive_weekly()` `:293`; evaluator hook for index/LIQ and emit filter in `evaluate_symbol`. Indicators come only from `TechnicalEngine` (MA50, MA200, ATR14, STOCH_K/D, VOLUME_MA20); the rest are named computations of catalogue section 2 and the rule rows, vectorised and causal.
Other files: `ipos/alerts/schema.sql` (CHECK widened in `CREATE TABLE` plus an idempotent `DROP/ADD CONSTRAINT rule_state_rule_id_check` migration at the end); `ipos/alerts/events.py` (SYMBOL_RULE context keys extended by the 8 wave-1 context keys; numbers and one boolean); `ipos/alerts/cli.py` (prints "not evaluable" list). Tests: `tests/alerts/test_rules_wave1.py` (new, 83 tests) and `tests/alerts/test_rules.py` (existing tests now name the 4 built rules and the applicable-rule set instead of the hard-coded 4/12/8; no assertion removed or loosened).

## DEFAULT config table (`RULE_DEFAULTS`, `rules.py:45`)

| Name | Value | Source |
|---|---|---|
| MA200_SLOPE_LOOKBACK | 20 sessions | D |
| CONTRACTION_SLOPE_LOOKBACK | 20 sessions | D |
| CONTRACTION_RANGE_WINDOW | 20 sessions | D |
| CONTRACTION_PCTILE_WINDOW | 200 sessions | D |
| CONTRACTION_PCTILE_MAX | 0.25 | D |
| WHIPSAW_NEAR_PCT | 0.02 | D |
| WHIPSAW_WINDOW | 60 sessions | D |
| WHIPSAW_MIN_CROSSINGS | 3 | D |
| STOCH_OVERSOLD / STOCH_OVERBOUGHT | 20 / 80 | Q (OSC:36,35) |
| STOCH_CROSS_WINDOW | 4 weeks | D |
| STOCH_CROSS_MARGIN | 5 points (zones 25 / 75) | D |
| LIQ_ADTV_MIN | 400000 shares | Q (LIQ:43) |
| LIQ_ADTV_WINDOW | 20 sessions | D |
| LIQ_PRICE_MIN | 10.0 | Q (LIQ:47) |
| DD_PEAK_WINDOW | 252 sessions | D |
| DD_CAP | 0.30 | Q (DDG:62) |
| DD_CAUTION_FRAC / DD_RECOVERY_FRAC | 0.50 / 0.80 (limits 0.15 / 0.24) | Q |
| DD_DEFENSIVE_FRAC | 0.90 (limit 0.27) | D |
| ATR_ACCEL_LAG | 4 weeks | D |
| ATR_ACCEL_THRESHOLD | 1.5 | D |
| OVERLAP_WINDOW | 16 weeks | D |
| OVERLAP_HIGH / OVERLAP_LOW | 0.70 / 0.35 | D |

Formulas, warm-up lengths (`warmup()`) and event texts read this table at call time; tests change it through `monkeypatch` (LIQ, WHIPSAW, ATR-ACCEL).

## Pytest summary

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts -o addopts="" -rs`
Result: `258 passed in 71.07s`, 0 skipped (Postgres reachable, so the real-DB tests ran). Before: 175 tests; wave 1 adds 83 (`test_rules_wave1.py`).
Per rule, on NVDA, SAP.DE and ^GDAXI (LIQ rules on the two equities): state on the last bar against an independent pandas/numpy calculation (explicit loops for C7 percentile, crossings, overlap; own Wilder ATR; own slow stochastic), one event per transition (expected list from the independent series), warm-up length equals the first valid bar of the independent series, no state or event before 300 bars and none before the seed while stepping through the warm-up, and a re-run writes nothing (in memory and in Postgres). Rules without a real transition on the fixtures (LIQ x2, WHIPSAW on equities, ATR-ACCEL) are driven through the config table on the same real bars.

## State counts per rule (read-only query, `rule_state`, 23 symbols)

| rule_id | states |
|---|---|
| RULE-MA200 | 23 |
| RULE-MA50-200 | 23 |
| RULE-STOCH-ZONE | 23 |
| RULE-RSI-WEEKLY | 23 |
| RULE-MA200-SLOPE | 23 |
| RULE-MA200-WHIPSAW | 23 |
| RULE-MA-CONTRACTION | 23 |
| RULE-STOCH-CROSS | 23 |
| RULE-LIQ-ADTV | 22 |
| RULE-LIQ-PRICE | 22 |
| RULE-DD-SYMBOL | 23 |
| RULE-SYM-ATR-ACCEL | 23 |
| RULE-SYM-OVERLAP | 23 |
| total | 297 (13 x 23 - 2 for ^GDAXI) |

`rules-once`: `status=OK evaluated=205 seeded=205 transitions=0 events_inserted=0`; `events` holds 0 SYMBOL_RULE rows.

## Catalogue ambiguities and resolutions (no spec edits)

1. **Index and the LIQ rules.** R-CAT-02 says report F-RULES-03; section 3.7 says `^` symbols are not evaluable. A finding per run would make the step DEGRADED for ^GDAXI permanently. Resolution: structural non-applicability produces no state and no finding; it appears in `SymbolOutcome.not_evaluable`, `RulesResult.not_evaluable` and the `rules-once` output. Transient missing inputs still use F-RULES-03.
2. **Zero volume on an equity.** `ADTV` = `VOLUME_MA20` where it is above 0; zero is "no data" and follows the F-RULES-03 path, not `FAIL`.
3. **STOCH-CROSS warm-up.** Catalogue says 17 weeks; TA-Lib slow %D first holds a value at the 18th bar. `warmup()` returns 18 (the test compares it with the independent series). No effect in practice (300-session floor is about 60 weeks).
4. **`recovery_needed_pct`.** The formula `dd / (1 - dd)` yields a fraction; the name says percent. Stored and worded as percentage points (x100); `drawdown_pct` likewise.
5. **`oscillator_bias` (C8).** Needs the benchmark regime (`regime.py`, wave 3, IPOS DB outside the alert container). R-CAT-09 says MAY; wave 1 omits it, `zone_qualified` is set.
6. **Side state (R-CAT-07).** No wave-1 rule needs it (only TREND-BREAK and TRL-RELHILO do, wave 2). `rule_state.inputs` (jsonb) is already the store the catalogue names; no table added.
7. **Event context keys.** `events.CONTEXT_KEYS["SYMBOL_RULE"]` allowed 4 keys; the catalogue's "in context" items (`zone_qualified`, `recovery_needed_pct`) need more. Added 8 keys (numbers and one boolean, none order/size/cash).
8. **`sign(C - MA200)` in WHIPSAW.** Implemented literally (a tie counts as its own sign, unlike RULE-MA200 where a tie is POSITIVE). A float tie does not occur on real data.
9. **Zero path in OVERLAP.** If the 15-step path sums to 0 the value is NaN, so the rule is not evaluable (F-RULES-03).
10. **Pulse rules and `state_since`.** A silent change (e.g. CONTRACTION to NONE) updates `state` and `state_since`; no event, no `seeded` flag.
11. **Level field.** `Event.level` carries MA200 for MA200, MA200-SLOPE and MA200-WHIPSAW; empty for the other wave-1 rules.
12. **LIQ-PRICE currency.** Nominal 10 in quote currency, as the catalogue says (owner review open, section 7).
