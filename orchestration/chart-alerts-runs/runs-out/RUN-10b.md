# RUN-10b — wave 2 of the full playbook rule catalogue

Result: 9/9 rules implemented (RULE-TRL-POLICY is wired but inert until a regime provider exists, see item 5.7); pytest 347/347 passed.

## 1. Rules implemented (ipos/alerts/rules.py unless noted)

| Rule | Declared / classify / text | Notes |
|---|---|---|
| RULE-TREND-STRUCT | rules.py:40 (WAVE2_RULE_IDS), :155 (STATES), :219 (classify), :306 (text) | pivots via `swing_pivots` :453, `swing_snapshots` :467, `structure_of` :495, columns by `derive_pivot_columns` :526 |
| RULE-TREND-BREAK | :156, :317 (text), :601 (`advance`, machine steps 1-5) | side state in `rule_state.inputs` |
| RULE-SYM-RETRACE | :157, :221, :337 | |
| RULE-VOL-BREAKOUT | :157, :223, :341, pulse rule :128 | every non-NONE week is an event |
| RULE-VOL-IMPULSE | :158, :227, :350 | `impulse_ratio` :512 |
| RULE-TRL-RELHILO | :159, :356, :665 (`advance`) | level + breach only |
| RULE-TRL-DON14 | :159, :356, :677 | level + breach only |
| RULE-TRL-DON10 | :160, :356, :677 | level + breach only |
| RULE-TRL-POLICY | :161, :366, :644 (`advance`), NEEDS_REGIME :124 | stored tag, no event |

Other files: ipos/alerts/schema.sql (rule-id CHECK, inline :175 and the single idempotent ALTER :193, all 22 ids), ipos/alerts/events.py (CONTEXT_KEYS['SYMBOL_RULE'] + structure, transition, direction, retracement_ratio, rvol, impulse_volume_ratio, level_distance_pct, orientation), tests/alerts/test_rules_wave2.py (new), tests/alerts/test_rules.py and test_rules_wave1.py (scoped, see 5.13).
Side state (R-CAT-07): `rule_state.inputs` jsonb (TREND-BREAK: pre_break_dir, break_week, H_star, L_star; TRL: orientation, ratchet_level). No new table.

## 2. DEFAULT config table (rules.py:48 `RULE_DEFAULTS`, wave-2 keys)

| Key | Default | Meaning |
|---|---|---|
| SW1_L | 1 | weeks left of a weekly pivot |
| SW1_R | 1 | weeks right (confirmation lag) |
| STRUCT_WINDOW | 3 | last 3 confirmed highs / lows |
| STRUCT_MIN_HIGHS | 3 | fewer gives NONE |
| STRUCT_MIN_LOWS | 2 | fewer gives NONE |
| STRUCT_MIN_TREND_PAIRS | 2 | UP needs hh>=2, DOWN needs ll>=2 |
| STRUCT_MIN_COUNTER_PAIRS | 1 | UP needs hl>=1, DOWN needs lh>=1 |
| PIVOT_WARMUP_WEEKS | 25 | weekly warm-up of pivot-based rules |
| RVOL_HIGH | 1.5 | RVOL >= : CONFIRMED |
| RVOL_LOW | 1.0 | RVOL < : WEAK |
| VOL_USABLE_WEEKS | 20 | zero weekly volume inside the window: not evaluable |
| VOL_IMPULSE_RATIO | 1.5 | impulse vs correction volume |
| M_RANGE | 12 | weeks trendless before RANGE |
| RETRACE_MIN / RETRACE_MAX | 0.8 / 1.0 | retracement band, inclusive |
| DON14_N / DON10_N | 14 / 10 | Donchian weeks (warm-up N+1) |

(The 25 earlier wave-1/built keys sit in the same table, unchanged.)

## 3. pytest

`uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts`
-> `347 passed in 166.25s`. Fixtures NVDA, SAP.DE, ^GDAXI; independent pandas/numpy calculation inside the tests recomputes pivots on truncated series per week (causality proof); per-rule last-bar state, one event per transition, no state/event during warm-up, re-run inserts nothing, JSON round trip of side state, stepwise vs catch-up equality, Postgres run + migration test, no order/size field test.

## 4. State counts per rule (live DB after RUN 2, `SELECT rule_id, count(*) FROM rule_state GROUP BY rule_id`)

| rule_id | states | | rule_id | states |
|---|---|---|---|---|
| RULE-DD-SYMBOL | 23 | | RULE-TREND-BREAK | 23 |
| RULE-LIQ-ADTV | 22 | | RULE-TREND-STRUCT | 23 |
| RULE-LIQ-PRICE | 22 | | RULE-TRL-DON10 | 14 |
| RULE-MA200 | 23 | | RULE-TRL-DON14 | 14 |
| RULE-MA200-SLOPE | 23 | | RULE-TRL-RELHILO | 14 |
| RULE-MA200-WHIPSAW | 23 | | RULE-TRL-POLICY | 0 (absent) |
| RULE-MA50-200 | 23 | | RULE-VOL-BREAKOUT | 23 |
| RULE-MA-CONTRACTION | 23 | | RULE-VOL-IMPULSE | 14 |
| RULE-RSI-WEEKLY | 23 | | | |
| RULE-STOCH-CROSS | 23 | | | |
| RULE-STOCH-ZONE | 23 | | | |
| RULE-SYM-ATR-ACCEL | 23 | | | |
| RULE-SYM-OVERLAP | 23 | | | |
| RULE-SYM-RETRACE | 23 | | | |

`rules-once`: status=DEGRADED, failure F-RULES-03 (evaluated=148 seeded=148 transitions=0 events_inserted=0). The 9 symbols whose latest weekly structure is NONE (NVDA, SAP.DE, ^GDAXI, PANW, TEM, KC, KNTK, ALV.DE, MUX.DE) carry no TRL-RELHILO/DON14/DON10/VOL-IMPULSE state (not evaluable, R-CAT-02). RULE-TRL-POLICY is listed under "not evaluable (never applies)" for every symbol.

## 5. Ambiguities and resolutions (no spec edits)

1. Structure NONE read literally: fewer than 3 confirmed highs or fewer than 2 confirmed lows gives NONE for both UP and DOWN; UP is tested before DOWN.
2. "Last 20 weekly volumes zero": zero volume anywhere in weeks t-20..t (20 baseline weeks plus the evaluated week) makes the volume rules not evaluable.
3. Context key `stop_distance_pct` of the catalogue is stored as `level_distance_pct`: R-CAT-08 and the existing forbidden-key test ban `stop` in event context.
4. RULE-VOL-BREAKOUT is a pulse rule: every non-NONE week is an event, also from the same state.
5. STRUCT uses pivots confirmed up to t; `last_swing_high/low` use pivots known at t-1 (C3).
6. "Weeks since break" counts completed weekly bars, not calendar days.
7. RULE-TRL-POLICY needs the C8 benchmark regime, which needs the IPOS DuckDB (fact_ohlc) that is absent in the container, and the owner has designated no benchmark. Implemented a module hook `REGIME_LABEL` (default None). Without it the rule is reported not evaluable for every symbol (no state, no finding, no event); with a provider it maps TRENDLESS->NONE, CHOPPY/UNCERTAIN->NONE, MOMENTUM->DONCHIAN_10, TRENDY clean->REL_HILO, otherwise DONCHIAN_14 (tests monkeypatch the hook). Wave 3 (C8) must wire it. Owner decision needed: benchmark choice.
8. Trailing rules: Event.level = level_t; text names the previous-week level (threshold) as breach reference and the new level.
9. ^GDAXI fixture has historic volume (only the last row is 0): volume rules are data-driven, no special case for indices.
10. Not-evaluable weekly wave-2 rules keep the stored state and skip that week (older rules keep `break`), so one persistent NONE structure cannot stall the cursor; the F-RULES-03 finding is raised every run, which marks the run DEGRADED for such symbols (finding text still reads "indicator value missing for ..."; a wording tweak is a candidate follow-up).
11. STRUCT_MIN_* / STRUCT_WINDOW config names are mine: the catalogue states these C3 constants inline without a name.
12. RELHILO at seed: previous level = the seed candidate; the breach is tested close vs candidate. Orientation change, TREND-BREAK BREAK week and skipped (unevaluable) weeks reseed the ratchet silently.
13. Older tests (test_rules.py, test_rules_wave1.py) were scoped to the built+wave-1 rules through an `evaluate` wrapper and count helpers (`old`, `only_wave2_findings`, `count_earlier_states`), because wave-2 rules legitimately yield F-RULES-03 findings and extra states on the fixtures (NVDA structure NONE). Assertions were not weakened; `evaluate_all` exposes the full outcome and the wave-2 file asserts it. One SYMBOL_RULE event count excludes wave-2 ids because NVDA has a genuine STRUCT UP->NONE transition between the two time slots.
14. No order, size, cash or position field exists in state, event context or text (tested).

## 6. Docker (RUN 2)

`docker compose build ipos-watch` built ipos-alerts/ipos-watch:2026-12-09; init-db "schema applied" (the migration ran on the live DB with the 22-id CHECK); rules-once as above; `docker compose up -d ipos-watch` started the container.
