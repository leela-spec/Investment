# B2: Playbook conditions and critical-path spec

As of 2026-12-09. Read-only retrieval. Paths are repo-relative to `C:\GitDev\Investment` unless prefixed `apexai-os-meta/`.
Method note: `qmd collection list` and two `qmd search` calls were run; QMD returned only the new chart-alerting research files for the support/trendline query, so exact slices were taken with `grep -n` / `cat -n` (fallback, per brief).

---

## Q1. Were exact trading-system conditions already extracted?

### Verdict: PARTLY

- Exact **text** rules exist for the technical layer (MA, oscillators, volume, swing-based trend breaks, trailing stops, regime). They are prose with numeric thresholds in `04_playbook/modules/*.md` and JSONL in `03_extract/`.
- **Machine-checkable per-symbol code does not exist** for any of them except raw indicator math (SMA/RSI/ATR/STOCH/volume-SMA) in `ipos/indicators/technical_engine.py`, and that engine is not called by any pipeline code (grep below).
- **Support lines, resistance, trendlines, channels, chart patterns, Fibonacci, "buyable setup": NOT in the seminar rules.** The seminar prefers objective swing pivots over drawn trendlines (`03_extract/process.jsonl:11`, `04_playbook/modules/TRAILING_STOP_POLICIES.md:108,148`).
- Seminar PDF (231 pages) itself is not in the repo: `Sources/` holds only the Elephant-in-the-Room / liquidity / transcript / snapshot files, and `find . -iname "*seminar*"` found nothing. Page refs (p82, p136, p211, ...) in `03_extract/*.jsonl` cannot be re-checked against the PDF from this repo.

### Per-symbol technical conditions

"Per symbol or market-wide" column: the playbook text speaks of "market" / "benchmark" / "price"; no module defines a symbol loop. Marked `generic` where the formula is price-series based and could be run per symbol, `market` where code applies it to the benchmark only.

| # | Condition | Exact formula / threshold as written | Scope | Cadence | Source text (path:line) | Implemented? | Tested? |
|---|---|---|---|---|---|---|---|
| 1 | 200 MA investment filter | `price < MA200` -> `ma_trend_filter=NEGATIVE`, `risk_governor_flag=true`; `price >= MA200` -> POSITIVE. Optional: 2 weekly closes to confirm | generic (price vs own MA) | weekly | `04_playbook/modules/TECH_MOVING_AVERAGES.md:36-44,91-92`; `03_extract/rules.jsonl:25` | SMA200 math only: `ipos/indicators/technical_engine.py:15,64-66`. Flag/filter logic: text only | SMA values: `tests/test_m14_technical_engine.py:38` (golden). Filter: none |
| 2 | 50 vs 200 MA cross | `MA50 > MA200` supportive; `MA50 < MA200` weaker (secondary confirmation) | generic | weekly | `TECH_MOVING_AVERAGES.md:46-49`; `03_extract/indicators.jsonl:6` | SMA50 math only: `technical_engine.py:14,61-62`. Cross flag: text only | none for cross |
| 3 | MA contraction (setup tag) | "flat slope + compressed range"; no numeric threshold | generic | weekly | `TECH_MOVING_AVERAGES.md:56-67`; `rules.jsonl:26` | text only | none |
| 4 | Slow Stochastic zones | Overbought `>80`, oversold `<20` (14,3,3) | generic | weekly | `04_playbook/modules/TECH_OSCILLATORS.md:33-37`; `rules.jsonl:27-28` | K/D math: `technical_engine.py:18,76-79`. Zone/regime gating: text only | math in golden test `test_m14...:38`; gating none |
| 5 | Stochastic %K/%D crossover | bull cross near/after `<20` supportive; bear cross near/after `>80` caution; "near" undefined | generic | weekly | `TECH_OSCILLATORS.md:37,77-81`; `rules.jsonl:29-30` | text only | none |
| 6 | RSI zones | `>70` overbought, `<30` oversold (context flags, not actions) | generic | weekly | `TECH_OSCILLATORS.md:39-42,83-84`; `rules.jsonl:31-32` | RSI14 math: `technical_engine.py:16,68-70`. Flags: text only | math golden only |
| 7 | RSI Power Zone | weekly `RSI > 70` = momentum confirmation, not contrarian; best in TRENDY/MOMENTUM | generic | weekly | `TECH_OSCILLATORS.md:42,86-89`; `rules.jsonl:33` | text only | none |
| 8 | Volume breakout confirmation | breakout + "relative volume high" = CONFIRMED (+15 conf); low = WEAK (-15). "high/low" and baseline have NO number in the rule | generic | weekly | `04_playbook/modules/TECH_VOLUME_CONFIRMATION.md:51-58,62-67`; `rules.jsonl:19-20` | Volume SMA20 math only: `technical_engine.py:19,82-84`; no rel-volume threshold, no breakout flag | math golden only |
| 9 | Impulse vs correction volume | impulse volume > correction volume raises trend confidence; no ratio number | generic | weekly | `TECH_VOLUME_CONFIRMATION.md:43-45` | text only | none |
| 10 | Trend structure minimum | uptrend: >=1 higher low and >=2 higher highs; downtrend: >=1 lower high and >=2 lower lows; trend exists after 3 consecutive moves | generic (swing points) | weekly | `rules.jsonl:93,120,124`; `process.jsonl:41`; `MARKET_CONDITIONS.md:92` area (rule `rule_trend_exists_after_three_consecutive_moves`) | Close-only pivot (k=1) version for the benchmark: `ipos/aggregate/regime.py:51-80` (`up` if hh>=2 and hl>=1; `down` if ll>=2 and lh>=1) | `tests/test_regime.py:34,41` (regime-level) |
| 11 | Uptrend break | in uptrend AND price breaks last swing low -> BREAK -> TRENDLESS. Downtrend mirror with last swing high. Weekly-close confirmation optional | generic (swing points) | weekly | `04_playbook/modules/TREND_BREAKS_TRANSITIONS.md:43-52`; `rules.jsonl:4-5` | text only (no `transition_state`, no BREAK/TRENDLESS in code; grep for TRENDLESS in `ipos/` hits only comments in advisor/regime) | none |
| 12 | Post-break state machine | BREAK -> TRENDLESS -> {RESUME_OLD, COUNTERTREND, RANGE}; correction/resumption via lower-timescale trend break | generic | weekly | `TREND_BREAKS_TRANSITIONS.md:56-83` | text only | none |
| 13 | Multi-timescale alignment | `alignment_score = count(primary==secondary==tertiary direction)`; 3 = raise confidence | generic | weekly | `TREND_BREAKS_TRANSITIONS.md:85-95`; `rules.jsonl:1-3` | text only | none |
| 14 | CRV floor | `expected_reward/risk < 1.3` -> do not enter/scale | per trade | n/a | `TREND_BREAKS_TRANSITIONS.md:99-108`; `rules.jsonl:13-14` | text only (`grep -rn -i -E "crv|1.3b|reward" --include=*.py ipos` finds no CRV code) | none |
| 15 | Trailing stop REL_HILO | long stop = last confirmed swing low; `stop_t = max(stop_{t-1}, candidate)`; objective pivot e.g. 3-bar fractal | per position | weekly | `04_playbook/modules/TRAILING_STOP_POLICIES.md:38-42,136-153`; `process.jsonl:28-29` | text only. Only a string label `swing_based` in `ipos/aggregate/regime.py:31`; passed to `ipos/portfolio/action_matrix.py:269` and `order_staging.py:216` as a policy name, no stop level computed | none |
| 16 | Trailing stop Donchian | long stop = lowest low of last N weeks; N=14 TRENDY, N=10 MOMENTUM | per position | weekly | `TRAILING_STOP_POLICIES.md:55-69,155-173`; `process.jsonl:30` | text only (no `donchian` anywhere in `ipos/`) | none |
| 17 | Initial stop by regime | CHOPPY far/wide; TRENDY last swing low/high; MOMENTUM `1-2 ATR` | per position | weekly | `04_playbook/modules/MARKET_CONDITIONS.md:96-103`; `rules.jsonl:117` | labels only: `regime.py:28-35` (`last_swing`, `1_2_atr`, `wide_buffer`); ATR14 math `technical_engine.py:72-74` | regime label tests only |
| 18 | Regime CHOPPY/TRENDY/MOMENTUM/UNCERTAIN | CHOPPY: retracement in [0.8,1.0] and overlap high; MOMENTUM: ATR change high and overlap very low; TRENDY: HH/HL or LH/LL with low overlap | **market** (benchmark series only) | weekly | `MARKET_CONDITIONS.md:50-69` | YES: `ipos/aggregate/regime.py:148-186` (thresholds overlap >=0.7, accel >=1.5, overlap <=0.4/0.5; hysteresis); benchmark only (`regime.py:233-266`) | `tests/test_regime.py:34-67`, `tests/test_ohlc_regime.py:26-71` |
| 19 | Liquidity gate | `ADTV >= 400k shares/day` (example), `price >= $10` (example) | per symbol | weekly | `04_playbook/modules/EXECUTION_LIQUIDITY_FILTERS.md:43,47` | not checked in code | none |

Not found in any seminar rule, playbook, config or code (grep for support/resistance/trendline/Unterstuetzung/Widerstand/channel/fibonacci/chart pattern in `04_playbook`, `configs`, `ipos`, `03_extract`, `Automated Investment Playbook.md`): support line, resistance line, sloped trendline, trend channel, horizontal level, chart pattern (flag, head and shoulders, triangle), Fibonacci, gap rules, "buyable setup" entry checklist. The only hits are: (a) the preference for pivots over drawn trendlines (`process.jsonl:11`, `TRAILING_STOP_POLICIES.md:108,148`), and (b) "support/resistance" mentioned as reliability context for liquidity (`process.jsonl:13`, `rules.jsonl:38`). `Sources/` grep for trendline/support line/resistance/Unterstuetzungslinie/Widerstandslinie returned no files.

### Exact and machine-checkable today vs prose only

- **Machine-checkable today (code + golden test)**: SMA50, SMA200, RSI14, ATR14, Slow Stochastic 14,3,3 and Volume SMA20 values from OHLCV with warmup flags (`ipos/indicators/technical_engine.py:29-94`; tests `tests/test_m14_technical_engine.py:38-83`). Close/OHLC regime label for the benchmark (`ipos/aggregate/regime.py`). These produce numbers, not signals.
- **Wiring gap**: `TechnicalEngine` is referenced only by its own tests and the research copy in `05_blueprint/research/.../deep_research_bundle/` (grep `TechnicalEngine\|technical_engine`). The 22-indicator registry has no `tech_*` entries (`grep -n tech configs/registry.yaml configs/modules.yaml configs/weights.yaml` returned nothing); `tech_*` IDs exist only in `03_extract/indicators.jsonl`.
- **Exact thresholds, prose only (no code)**: items 1-3, 5-9, 11-17 above. Items with exact numbers: MA 50/200, stoch 80/20, RSI 70/30, CRV 1.3, Donchian N=10/14, 1-2 ATR, swing counts (>=1 HL & >=2 HH). Items with NO number written: "relative volume high/low", "MA contraction", "near oversold", "clearly above MA200", "volume trend vs correction ratio".
- `needs_verification=true` is set in the extract for relative HiLo, trailing contradictions and CRV-trailing link (`TRAILING_STOP_POLICIES.md:191-195`).

### Market-wide (macro) rulebooks in `ipos/advisor/rule_engine.py`

`rule_engine.py:35-38` docstring says "126 seminar rules and 44 process steps". Rulebook counts from the section headers (`rule_engine.py:128,186,257,314,362,400,438,498`):

| Rulebook | IDs | Count | Line |
|---|---|---|---|
| 1 Equity risk appetite | R001-R018 | 18 | 128 |
| 2 Rates and duration | R019-R036 | 18 | 186 |
| 3 Credit | R037-R052 | 16 | 257 |
| 4 FX / dollar | R053-R066 | 14 | 314 |
| 5 Commodities | R067-R078 | 12 | 362 |
| 6 Positioning (COT) | R079-R092 | 14 | 400 |
| 7 ISM and macro fundamentals | R093-R110 | 18 | 438 |
| 8 Global liquidity | R111-R126 | 16 | 498 |
| Total | | 126 (asserted `rule_engine.py:557`) | |

- Process steps: `PROCESS_STEPS` S01-S44 (`rule_engine.py:565-619`); mostly workflow checks (data pulled, report written, human sign-off); 37 return an unconditional `True` per `PROJECT_STATE.md:10`.
- Per symbol? **No.** Inputs are `AdvisorState` module scores, regime and indicator scores (`rule_engine.py:21-23`); the output is posture tilts per stance dimension (`rule_engine.py:24-25`). Zero rules reference a per-symbol price series, MA, RSI or swing point (grep of `rsi|ma200|stoch|swing|donchian|trailing|atr|sma|volume` in the file matches only rule names such as "Small-cap", "IG OAS").
- Not wired: `PROJECT_STATE.md:10` states "the weekly pipeline does not call the standalone 126-rule advisor".
- The "126" in `rule_engine.py` (macro R001-R126) and the 126 lines of `03_extract/rules.jsonl` coincide in count; the extract file is a mix (trend, technical, risk, sentiment, macro). The code's R-IDs have no explicit mapping to extract IDs (`PROJECT_STATE.md:10`: "Explicit mappings to canonical seminar rule/process IDs ... not established").

### Answer to the owner's belief

The owner is right that rules were extracted and partly built, but what was built is the macro engine (126 rules, regime classifier, scoring), not per-symbol chart conditions. The technical conditions exist as exact prose with a few exact numbers; only the indicator arithmetic is coded and tested; none of the signal logic (cross, power zone, break, trailing, breakout) is coded. Support, resistance and trendlines are not part of the extracted seminar rules at all.

---

## Q2. Critical-path spec format

### Which file is the spec

- **Authoritative spec (read-only, other repo)**: `apexai-os-meta/apex-meta/informatics/final/specs/critical-path-layer0/SPEC-LAYER0-CRITICAL-PATH.okf.md` (`id: SPEC-LAYER0-CRITICAL-PATH-v0.2`, status draft, line 4-8). The IPOS handover cites it as "the Layer 0 critical-path specification" (`HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md:16,56`). The IPOS folder it prescribes, `c:\GitDev\Investment\critical-path\` (spec line 63), does **not exist yet** (`ls critical-path` failed).
- **Tracker-binding rules**: global skill reference `C:/Users/gehma/.claude/skills/apex-research-cycle/references/critical-path.md` (EM-15 §10.1-10.3).
- **IPOS "macro critical path" (the one with steps 1-5)**: `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md:59-67`. It is an orientation list, not a Layer 0 page. Detail checks live in `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md` (+ `HANDOVER_VERIFY_A/B/C_*`).
- Not the spec: `PROJECT_STATE.md`, `05_blueprint/00_MASTER_PLAN.md`, `orchestration/state.yaml` (last updated 2026-09-30, `orchestration/state.yaml:5`; the handover ranks it "history only", `HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md:55`). `grep -i critical PROJECT_STATE.md` and the master plan returned no critical-path section.

### Required structure and fields (Layer 0 spec)

Core invariants (`SPEC-LAYER0-CRITICAL-PATH.okf.md:22-32`):
- L0-01 Output-first: authoring order "goal, then outputs (description, file link, real sample), then 'Done when', and only then Tasks and Subtasks". An Epic with no named output is a residual.
- L0-02 OpenProject vocabulary: step = Epic, gate = Milestone, work = Task, parts = Subtasks; state is the OP status shown verbatim.
- L0-03 Two-tier authority (EM-15): OpenProject holds commitments; repo holds output files and samples; every row carries its OP id or `no Epic yet` / `no WP`; never restate OP titles.
- L0-04 Output fields: **what**, **in plain words**, **files** ("link required" when missing), **sample** ("sample missing" when absent, never invented), **operator** (numbered steps, 1-3 plain bullets each, last step names the OP status change), **to define** (`OPEN: <question>`), **done when** (one observable test), **evidence** (commits, ledger rows). Each output has an Output kind.
- L0-05 Output kinds: Draft · needs verification; Final · needs integration; Decision · needs operator; Evidence · proof of done.
- L0-06 Done is a mark: OP status Closed; no percent complete.
- L0-07 Operator owns membership. L0-08 no weekly flow/time-blocking.
- L0-09 Zero mutation by default; writes preview, `--confirmed`, reread.
- L0-10 Verify before commit: EM-06 Q&A game; five paths: Epic, Output, Relation, Drift, Reader.
- L0-11 Lines stay separate, Gantt shared.

Page contract (`:36-48`): Section 1 Gantt from OpenProject (undated bars tagged `[EST]`, `[NO-OP-DATES]` badge); Section 2 critical path (spine, solid connector = stored OP relation `requires|follows|blocks`, dashed = proposal; right panel tree Goal -> outputs -> fields; footer Next action, Sync check, Exit criteria); Section 3 Residuals.

Folder contract (`:71-80`): `critical-path/META-CRITICAL-PATH.okf.md`, `sub-paths/<slug>.md`, `visuals/critical-path.html`, `visuals/critical-path.mmd`, `layer0-export.json`. IPOS variant per the IPOS handover (`HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md:151`): `index.md`, `visuals/critical-path.html` + `data.js`, `common.js`, `shared.css`, `sub-paths/<slug>.md` (frontmatter `epic_id`, `critical`; sections Goal, Outputs, Relations, Next action; status never stored).

Sub-path file contract (`spec:84-89`): flat OKF frontmatter with `epic_id` and `critical` (`true|false`); sections in order **Goal** (one sentence with done-when), **Outputs** (per output: OP id, Output kind, L0-04 fields), **Relations** (`requires/follows/blocks`, each "stored in OpenProject" or "proposed"), **Next action and Exit criteria**.

Failure-mode guards (`spec:113-116`): Output Completeness, Dependency Isolation (never conflate parent with follows), Tracker Drift (DRIFT = OP not Closed while repo shows built), Zero Synthetic IDs / `[OP-OFFLINE]`.

EM-15 tracker rules (`references/critical-path.md:28-35,39-50`): every row carries tracker id or `no WP`; the path holds no decision/rule/finding (link instead); shared state words `open|ruled|built|deferred|dropped`, tracker wins; each row scoped by its proof (command, test, file or operator verdict that closes it); on state change write tracker comment naming commit and evidence in the same unit of work; diff plan vs tracker before every handover.

Handover-style critical path (what the IPOS macro file actually uses): front matter `okf_version, type: Handover, id, title, description, status, as_of, tags`; section "Binding constraints (restated)"; labels **VERIFIED** (path/line) vs **CLAIMED** (`HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md:18-23`); ranked steps "by: does proving this step real unblock the most downstream value, at the lowest cost to check" (`:61`); a six-field/five-field **Continuation** (Goal, Input, Process and Skills, Output, Redraft; `:69-75`). Verification handover adds: "An output counts as verified only if: (1) a real file exists that opens and reads end to end, (2) at least one number is cross-checked by hand against an independent real source, (3) the artifact carries a real run timestamp, not a fixture replay" (`HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md:20`) and a **Verdict log** table with columns `Step | Artifact checked | Real value found | Cross-check source | Verdict | Notes` (`:56`). Machines A/B/C use `Task | Artifact checked | Real value found | Independent source | Verdict | Notes` (`HANDOVER_VERIFY_A_MARKET_MACHINE_2026-12-07.md:64`).

### One short real example (repo)

From the verdict log (`HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md:58`): Step 1 | `data/exports/snapshots/2026-12-04/snapshot.json` + `report.html` + `report.md` | 13 of 22 indicators fresh, DGS10 = 5.08 | FRED direct DGS10 5.08 | "Proposed: PARTIAL" (operator verdict pending).

From the Layer 0 step table (`HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md:68`): `| I1 Karakeep retired | ADR-003 recorded and the Karakeep code deprecated | #224 (In progress) | first |`.

### Existing critical-path steps and status (macro steps 1-5)

Source list: `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md:63-67`. Status below is from the verdict logs as of this read.

| Step | Content | Status / evidence |
|---|---|---|
| 1 | Prove A's real output | Executed once: verdict "Proposed: PARTIAL", operator verdict pending. Fresh values match (DGS10, T10Y2Y, VIX 3/3); 9 of 22 indicators stale or synthetic re-stamped (`HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md:58`). Follow-up diagnosis tasks A1-A4 have empty verdict rows (`HANDOVER_VERIFY_A_...:64-69`). |
| 2 | Prove B's broker reconciliation | Not run: verdict row empty (`HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md:59`; B1-B4 empty, `HANDOVER_VERIFY_B_...:65-70`). |
| 3 | Prove/harden C-to-B register gate | Not run: row empty (`...CONTINUATION...:60`; C1-C5 empty, `HANDOVER_VERIFY_C_...:71-77`). Known finding to triage: `decision.py:160` swallow (`HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md:39`). |
| 4 | Widen C's intake only after 1-3 pass | Blocked on 3 (`:66`). |
| 5 | Infrastructure/orchestration | Explicitly off path (`:67`). |
| 6 (proposed, not applied) | Chart-structure watchdog, behind step 3 | Proposal only: `05_blueprint/research/2026-12-07-chart-level-alerting/PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md` section 3; no OpenProject work package. |

Layer 0 page for Epic #223 (nine tasks I1-I6 + residuals): handover status `draft`; `critical-path/` folder not created (`ls critical-path` failed), `HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md:7`.

### Fit for a chart-level alerting step

Under the Layer 0 spec a chart-alerting step would need: an OpenProject Epic (OP) or `no Epic yet` marker, outputs each with what / files / sample / done-when written before tasks, relations marked stored or proposed. The existing proposal already places it as a dashed, `no WP` group (`PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md` section 4).

---

## Search log

Commands run from `C:\GitDev\Investment` (Git Bash):
1. `qmd collection list`
2. `qmd search "Unterstützung" -c ipos-authority -n 5` -> no results
3. `qmd search "support resistance trendline" -n 8` -> hits only in `ipos-former-blueprints` (chart-level-alerting research, TradingView integration)
4. `ls; ls 04_playbook 04_playbook/modules 03_extract configs`
5. `wc -l` on modules, `03_extract/*`, `rule_engine.py`, `technical_engine.py`; `ls ipos ipos/aggregate ipos/indicators Transcript2Knowledge`
6. `cat -n` of `TECH_MOVING_AVERAGES.md`, `TECH_OSCILLATORS.md`, `TECH_VOLUME_CONFIRMATION.md`, `TREND_BREAKS_TRANSITIONS.md`, `TRAILING_STOP_POLICIES.md`, `ipos/indicators/technical_engine.py`
7. `grep -n -i -E "unterst|support|resist|widerstand|trendlin|trendkanal|channel|fibonacci|pattern|formation|breakout|ausbruch|pivot|swing|stop|gap" 03_extract/rules.jsonl`; same for `process.jsonl` / `indicators.jsonl`
8. `grep -rn -i -l -E "trendline|support/resistance|support and resistance|Unterstützung|Widerstand" 04_playbook configs ipos "Automated Investment Playbook.md" Transcript2Knowledge`; `grep -rli ... Sources`
9. `grep -n` of rule_engine.py structure (`def|class|RULES|PROCESS`), `sed -n 1,34p` and `565,620p`, keyword grep for `rsi|ma200|stoch|swing|donchian|trailing|atr|sma|volume`
10. `grep -rn -i -E "swing|donchian|trailing|talib|TechnicalEngine|technical_engine|power_zone|ma200|trend_break|TRENDLESS|choppy" --include=*.py ipos scripts`; `grep -rn "TechnicalEngine\|technical_engine"` repo-wide
11. `sed -n 1,200p ipos/aggregate/regime.py`; `grep -n "def test"` on `tests/test_m14_technical_engine.py`, `test_regime.py`, `test_ohlc_regime.py`
12. `grep -n -i "tech|MA200|rsi" configs/registry.yaml configs/modules.yaml configs/weights.yaml` -> none (the `tech_` hits for registry_120 counted 0)
13. `grep -n` of rule ids in `rules.jsonl` for line numbers; `sed -n` of `MARKET_CONDITIONS.md:50-70,96-104`
14. `find . -iname "*seminar*"`; `ls Sources`
15. `cat -n` of `HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md`, `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md`, `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md`; verdict-log sections of `HANDOVER_VERIFY_A/B/C_*`
16. `cat -n apexai-os-meta/.../critical-path-layer0/SPEC-LAYER0-CRITICAL-PATH.okf.md`; `cat -n C:/Users/gehma/.claude/skills/apex-research-cycle/references/critical-path.md`
17. `ls critical-path` (absent); `grep -n -i "critical" PROJECT_STATE.md 05_blueprint/00_MASTER_PLAN.md` (no critical-path section); `head` of `PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md`
18. `grep -rn -i -E "crv|1.3b|reward" --include=*.py ipos` -> only an unrelated comment at `ipos/transforms/run.py:205`; CRV floor is text only.
