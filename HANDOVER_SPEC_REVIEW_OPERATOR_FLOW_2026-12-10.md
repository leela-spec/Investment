---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-SPEC-REVIEW-OPERATOR-FLOW-2026-12-10
title: "Spec review operator flow: check the three machines first, then work the four components in"
description: "Operator walk-through of the four component review cards (backtester, advisor, Telegram digest, Karakeep) placed in the owner's sequence: finish and check machines A, B, C, then work the reviewed components into them. Supersedes the premises of HANDOVER_SPEC_REVIEW_CONTINUATION_2026-12-07.md."
status: draft
as_of: 2026-12-10
tags: [ipos, handover, spec-review, operator-flow, machines, orchestration]
---

# Spec review: operator flow

**Bottom line:** Check and finish machines A, B and C first; work the four components in afterwards (owner, 2026-12-10). Two cards need no machine and can start now: the backtester check SR-B1 (after you confirm its park margins) and the Karakeep disposition SR-K1. The advisor and the Telegram digest wait for Stage 1, because both read the machines' output. Machine A is mostly checked, machine C is traced but unanswered, machine B is not started.

Evidence classes: **(M)** measured, key in `orchestration/spec-review/P0-CHECK/p0_check.json` (cited as `p0_check.json:<key>`); **(R)** read, `path:line` or artifact path; **(J)** judgment.

Owner's sequencing instruction, verbatim: "We first need to check, finish the rest of the pipelines most likely, and then work that in."

## Where we stand

| Item | State | Artifact | Verified or claimed |
|---|---|---|---|
| Phase 0: drift audit and acceptance cards | Done 2026-12-10. Written by the orchestrator, against its role | `orchestration/spec-review/phase0/DRIFT_AUDIT.md`, `phase0/ACCEPTANCE_CARDS.md` | Re-checked by P0-CHECK |
| P0-CHECK: independent re-check | Done. 16 confirmed, 2 refuted (H7 "all paths exist"; the 29% linear estimate), 3 missed drifts | `P0-CHECK/P0-CHECK.md` section 1 and 4, `P0-CHECK/p0_check.json` | Verified: re-run reproduces; only the Karakeep counts differ, raised by new files (R: `orchestration/spec-review/README.md` runs table) |
| P0-FIX: card defects applied | Done. Cited JSON keys resolve | `phase0/ACCEPTANCE_CARDS.md` | Verified by the orchestrator (key and margin check) |
| Owner verdict on P0, P0-CHECK, P0-FIX | Pending | README runs table | Open |
| Park margins of Card B (3.0 pp, 0.01 Sharpe) | An agent chose them, not you. SR-B1 waits on you | `ACCEPTANCE_CARDS.md:36` | Open decision |
| Review runs SR-B1 to SR-K1, T5, L | None started | README runs table | Not started |
| Ledger rows | Still the 2026-12-07 smoke state; no row updated | `05_blueprint/specs/COMPONENT_LEDGER.md` | Claimed only (the ledger's scratch script sits in a temp folder, `p0_check.json:misc.ledger_scratch_script_exists`) |
| Tests for the four components | None cover the backtester or Telegram; the advisor matches are the word "advisor" in alerts tests (M: `p0_check.json:advisor.tests_dir_files_matching_component`, P0-CHECK.md section 4 item 3) | `tests/` | Verified absent |
| Commit state | Nothing committed. Other sessions' files are modified and untracked: `docs/machine-a/`, `docs/machine-c/`, `docs/ipos-overview/`, `scripts/run_pipeline_automated.ps1` | `git status` | Read only; may be in flux |

Premises of the 2026-12-07 handover that no longer hold (R: P0-CHECK.md):

- It says "closes only". Production classifies from weekly OHLC (`ipos/aggregate/regime.py:262-273`, `p0_check.json:backtest.fact_ohlc_spx`).
- It calls Yahoo an independent source. The warehouse SPX is Yahoo-sourced (`configs/registry.yaml:257-260`). The card now names FRED `SP500`.
- It says scratch scripts stay outside the repo. Your 2026-12-10 ruling: they live under `orchestration/spec-review/<RUN>/` (`ACCEPTANCE_CARDS.md:75-80`).
- It says run the backtester first. Your instruction now puts the machines first.
- Its named paths and tools: `ROADMAP_FUTURE_STEPS.md` sits in `06_modular_pipeline_alignment/`; `okf_validator.py` is not in the repo (`p0_check.json:extra2.okf_validator_in_repo` false).

## Sequence

### Stage 0: owner decisions now

| # | Decision | Options | Blocks |
|---|---|---|---|
| 0.1 | Verdict on P0, P0-CHECK, P0-FIX | accept / reject | everything below |
| 0.2 | Park margins for the scaler test: keep 3.0 pp max drawdown and 0.01 Sharpe, or change them. Change them before SR-B1, not after | keep / set your own | SR-B1 |
| 0.3 | T5: do you open `report.html` every week? | yes / no | Telegram verdict |
| 0.4 | Owner-only fixes outside this review (R: `HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md:58-60`): the Windows jobs exit 103 (no Python found), so the weekly run and the email poller are down; `FRED_API_KEY` unset; Telegram bot not created | do or defer | Stage 1 re-runs on machine A |
| 0.5 | Confirm the card timing in Stage 2 below | confirm / change | the order of runs |

### Stage 1: check and finish machines A, B, C

Existing verify handovers: `HANDOVER_VERIFY_A_MARKET_MACHINE_2026-12-07.md`, `HANDOVER_VERIFY_B_PORTFOLIO_ACTIONS_2026-12-07.md`, `HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md`, with the shared plan `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md`. All four verdict logs are empty or "proposed" (R: those files, section "Verdict log"). Status below comes from other artifacts.

| Machine | Status | Evidence | Open |
|---|---|---|---|
| A: market data to risk budget | Mostly checked (J) | R: `docs/machine-a/findings.md` E1-E12. Arithmetic reproduces (E6, E6b: 53.85 times 0.5 = 26.92). Regime label reproduces (E7). 13 of 22 inputs verified; 9 are frozen placeholders (E1; `p0_check.json:advisor.snapshot_indicators_stale` = 9). Suite 294 of 298 pass, 4 environment failures (E9) | QA-A1 answered "accept for now" (findings.md:22). QA-A2 status patch applied but not run (E11, uncommitted). QA-A3 to QA-A5 unanswered. QA-A5 rests on E10, which uses the engine's alignment (see Important table, row 2). Weekly job down (0.4) |
| B: portfolio to BUY/TRIM/HOLD | Not started (M/R) | R: verdict log empty (`HANDOVER_VERIFY_B_PORTFOLIO_ACTIONS_2026-12-07.md:63-70`); no `docs/machine-b/` exists. Only a preview: 7 of 7 sampled holdings match the broker PDF (same file, line 35, "operator verdict pending") | B1 full reconciliation, B2 untriaged contradiction between sector targets and action-matrix targets, B3 hand recompute, B4 sanity. Broker statement dated 2026-09-25 |
| C: research to alert register | Traced, not decided (J) | R: `docs/machine-c/evidence/` (V0, C1-C5, W2), `data/private/machine-c/docs/machine-c/spec.md`. Register 7 notes, 3 trace to real emails; both ACTION notes 378 and 372 days old and OPEN; 0 of 633 staged-order fields change because of alerts (spec.md:42) | 13 owner questions, Q1-Q12 plus housekeeping Q13 (spec.md:192-263). Unreconciled: spec says the poller exits cleanly with "0 new" for 14 days (spec.md:42); the chart-alerts handover says it is down since 2026-12-09 19:00 (`HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md:52`) |

Order inside Stage 1 (J): close A first (three answers needed), then B (untouched, and A's budget drives it), then C (twelve answers plus Q13; Q8 is the register-read failure at `ipos/portfolio/decision.py:160`). Stage 1 is the other sessions' work; the orchestrator here only asks you to place it before Stage 2.

### Stage 2: work the components in

| Card | Touches | Already measured | Open | Do we need it? (J) | Recommendation |
|---|---|---|---|---|---|
| **B: backtester** | A (regime scaler, risk budget); chart alerts (second classifier consumer) | M: scaler with budget lagged one week: max drawdown -31.65 vs exposure-matched -33.99; Sharpe 0.5366 vs 0.5475 (`p0_check.json:backtest.prod.scaled_budget_lagged_one_week`, `.exposure_matched_engine_avg`). As the engine applies it: -34.76 and 0.5287 (`.scaled_as_engine_applies`). Accuracy 22.59% against a base rate of 36.96% (`backtest.prod.accuracy.pct`, `.always_most_common_realized_label_pct`) | SR-B1: independent source check (FRED `SP500`), data-quality block, own JSON. SR-B2: label judgment and critical path. Your margins (0.2) | Yes. It is the only test of the scaler, and the scaler is the one multiplier on the weekly budget. Rests on the M numbers above: the scaler behaves like a fixed half position, not a timing tool (also `docs/machine-a/findings.md` E10) | **Run now:** SR-B1 only, after 0.2. SR-B2 after Stage 1 |
| **A: advisor** | A (wire after aggregate; `docs/machine-a/task-spec.md:69`, T2), reads B's inputs indirectly | M: 126 rules, 7 fired, 79 skipped (`advisor.verdict`); skip classes 75 in `registry_120` only, 4 in neither registry (`advisor.skip_classes_counts`); no candidate id has warehouse rows (`extra.missing_ids_in_120_with_any_row_in_fact_weekly_or_observation` empty); posture HEDGED with rules, NEUTRAL without (`extra2.posture_with_all_rules`, `.posture_with_no_rules`); 37 of 44 steps constant-true yet "44/44 steps passed" (`advisor.process_steps_constant_true`, `advisor.summarize_line`); no `R###` ids in the seminar source file (`extra2.rules_jsonl_ids_matching_R_number`) | SR-A1 (skip reasons, stale inputs, silent spread rules, step table), SR-A2 (trace of 3 rules to the seminar), SR-A3 (answers, path). Spread source decision (Important table, row 8). Machine A's own default is "annotate only" (`docs/machine-a/task-spec.md:127`) | Conditional. It changes the posture today, so it is not parkable on the card's own test (`ACCEPTANCE_CARDS.md:50`). But its inputs are 9 stale of 22, its provenance is unestablished, and 79 rules cannot run (J, rests on the M items). Useful only as an annotation once inputs are real | **After Stage 1.** SR-A1 is mostly measured already, so it is short |
| **T: Telegram digest** | B (ticket lines and cash figures come from the staged orders); A (regime, scaler, budget); the chart-alert sender | M: 15 ticket lines per report in the last 3 reports, each with value and limit tokens (`telegram.per_report.<date>.ticket_lines`); 8 of 9 section deletions print a default, 0 say "missing" (`telegram.deleted_section_test`); empty report still yields 457 characters (`telegram.empty_report_digest_chars`); the digest function has no test and no caller (`telegram.sender_overlap.export_telegram.tests`); no real send recorded by either sender (R: `orchestration/chart-alerts-runs/runs-out/RUN-04.md:60`; test T-DIGEST-09 open, `05_blueprint/specs/chart-alerts/digest-sender.md:132`) | SR-T1 (own measurement), T5 question (0.3), SR-T2 (critical path). Bot does not exist (0.4) | Not as a separate sender. Value is "convenience, not decision value" (R: `COMPONENT_LEDGER.md` value table). A second sender duplicates `ipos/alerts/sender.py:1-3` (same call, same env vars, `telegram.sender_overlap`) (J) | **After Stage 1**, as a merge-or-park decision. Park the standalone sender until the bot exists and T5 is answered |
| **K: Karakeep** | C (`ipos/etl/karakeep.py` is lane 2 of machine C, `data/private/machine-c/docs/machine-c/spec.md` node N2); live operating files | M: 107 files outside the excluded folders (`karakeep.count_excl_spec_review_outputs`); 37 under `.agents/` (`karakeep.by_top_dir`); Docling and Trafilatura appear in no code (`karakeep.docling_trafilatura_hits_code_and_pyproject` empty); ADR cites a test file that does not exist (R: `P0-CHECK.md` Card K) | SR-K1: grouped dispositions. Whether `ipos/etl/karakeep.py` stays for machine C lane 2 (your call) | No. Retired by ADR-003 (R: `orchestration/state.yaml:71-77`). Cleanup only, and it removes a wrong line from `AGENTS.md:39` that every new session reads (J) | **Run now, any time.** Read-only; edits only on your word |

## Operator walk-through

Per card: open the card, read the result, pick an option, tell the orchestrator. The orchestrator then briefs one Sonnet subagent (medium; high for SR-B2, SR-A2, SR-A3, SR-T2), checks the artifact against the card, and asks you for the verdict. It writes no ledger row until you approve.

**Card B: backtester** (`phase0/ACCEPTANCE_CARDS.md:22`)

1. Open the Card B table, rows "Park / drop result" and "Headline alignment".
2. Open `P0-CHECK/P0-CHECK.md`, "Measurement block: exposure-matched baseline" (line 33).
3. Look at: the scaler vs the matched baseline, both alignments, on `prod`. Lagged: drawdown 2.3 pp better, Sharpe lower (0.5366 vs 0.5475). As coded: drawdown worse, Sharpe lower.
4. Decide on margins (0.2). (J) Today's numbers sit near both thresholds: a drawdown margin below 2.3 pp together with a Sharpe margin above about 0.011 would flip the result to "keep". Set your margins on what you care about, not on this result.
5. Options: **wire** (keep the scaler, SR-B1 confirms), **fix first** (correct the alignment at `ipos/backtest/engine.py:263`, then re-test), **park** (treat the scaler as a fixed half position, change it).
6. The orchestrator then runs SR-B1 (its own script and JSON, independent source check, data-quality block), re-runs it, recomputes one source close and one `avg_risk_budget`, and asks for your verdict. SR-B2 follows after Stage 1.

**Card A: advisor** (`ACCEPTANCE_CARDS.md:40`)

1. Open the Card A table, row "Park result", and `P0-CHECK.md` Card A bullets (line 80).
2. Look at: posture HEDGED with the rules and NEUTRAL without; the 3 high-severity rules R003, R038, R064 cause it (`extra2.high_severity_fired_ids`); R038 reads HY_OAS, one of the 9 stale ids (`extra.stale_indicator_ids`).
3. Options: **wire** after the aggregate step (annotate only, `docs/machine-a/task-spec.md:127`), **fix first** (stale flag, spread source, step table), **park** until the inputs are real. The park test fails today, so "park" needs your reason, not the card's.
4. The orchestrator then runs SR-A1, SR-A2, SR-A3 in Stage 2, checks that fired, skipped and not-fired add to 126, and opens one traced rule's source line by hand.

**Card T: Telegram digest** (`ACCEPTANCE_CARDS.md:53`)

1. Answer T5 first: do you open `report.html` every week?
2. Open the Card T table, rows "Required JSON fields" and "Park result". Do not ask for ticket contents; the card forbids printing them.
3. Look at: the count of ticket lines per report, the 8 of 9 deletions that print a default, the sender overlap table (`telegram.sender_overlap`).
4. Options: **wire** with tickets opt-in and default off (spec rule `05_blueprint/specs/telegram-digest.md:26`), **fix first** (fail-loud, `telegram-digest.md:32`), **merge** into the chart-alert sender, **park**. If T5 is "yes", the digest is convenience and parking is the cheap answer.
5. The orchestrator then runs SR-T1 and, after your verdict, SR-T2. No run sends anything or reads `.env`. One real send stays yours, with your own token.

**Card K: Karakeep** (`ACCEPTANCE_CARDS.md:65`)

1. Open the Card K table. Note the exclusion list in the command; it is why the count is 107 and not 112 (`karakeep.count_all_excl_sources_and_two_dirs`).
2. Look at: the files by class (code, test, live operating file, `.agents/`, plan, archive) and the three live operating files.
3. Options per item: **delete**, **archive**, **correct**, **keep**. Decide separately whether `ipos/etl/karakeep.py` and its test stay for machine C lane 2.
4. The orchestrator then runs SR-K1 (read-only), re-runs the grep with the exclusions, compares the count with 107, and hands you the table. No delete or edit without your word.

## Important now for the machines

Nothing in this table is applied. Each row is a proposal.

| # | Finding | Machine | Why it matters now | Proposed action (nothing applied) | Who decides |
|---|---|---|---|---|---|
| 1 | 7 wrong SPX rows of vintage `SPX@2026-10-02` in `fact_weekly` (dates 2023-04-07 to 2026-07-03, off by -23.5% to +40.7%; M: `p0_check.json:extra.weeks_prod_vs_fact_weekly_over_0p5pct`). They pass the "real vintages only" filter | A (data); B-card input | They create the three worst weekly returns of the fallback series (`extra.worst3_weekly_returns_fallback`). The weekly SPX closes feeding machine A's regime check and E10 (`docs/machine-a/findings.md` E10) include them. Max drawdown is unaffected (-56.2441 in both inputs, P0-CHECK.md section 4 item 1). Production reads `fact_ohlc` and does not touch them | Flag, do not delete. SR-B1 proposes a value-agreement filter against `fact_ohlc` | Owner (data fix needs your word) |
| 2 | Look-ahead at `ipos/backtest/engine.py:263`: the budget is `budgets[1:]` against returns, so each return is sized with a budget that already saw its closing price (R: P0-CHECK.md measurement block). The ledger's "38% suppression" rests on it | A | Weekly risk budget 26.9 is base 53.85 times the CHOPPY scaler 0.5 (R: findings.md E6b). The backtest cannot show that the halving times anything better than a fixed half position: as coded the scaler is worse than the matched baseline on both measures; lagged it is better on drawdown (-31.65 vs -33.99) and still lower on Sharpe (0.5366 vs 0.5475) (`backtest.prod.*`). The classifier predicts CHOPPY in 1254 of the evaluated weeks (`backtest.prod.accuracy.predicted_label_counts`). QA-A5 (findings.md:26) cites the as-coded figure | Card B: SR-B1 headline uses the lagged alignment, shows both. Later, correct the alignment and the comment at `engine.py:263`. Re-ask QA-A5 with the new figures | Owner: margins (0.2) and QA-A5 |
| 3 | The regime classifier has a second consumer: chart-alert rules call `classify_history` with highs and lows (R: `ipos/alerts/rules/derive.py:15,252`; M: `p0_check.json:misc.classify_history_consumers` lists regime.py, backtest engine, derive.py and 3 test files) | A and chart alerts | A change to the classifier label rules moves alert behaviour, not only the weekly budget. The backtest's closes-only fallback does not match what alerts use | SR-B1 runs the production OHLC input. Any classifier or scaler change goes through `ipos/aggregate/regime.py` as the single owner (`RISK_SCALER` is defined twice: `regime.py:25`, `rule_engine.py:43`) | Owner |
| 4 | Telegram default digest carries ticket lines (15 per report) and cash figures (3 currency markers in the summary line) (M: `telegram.per_report.<date>.ticket_lines`, `.ticket_summary_currency_markers`). Two senders exist (R: `ipos/alerts/sender.py:1-3`) | B (ticket and cash data); C-side sender | Spec rule P0 says tickets and cash reach Telegram only on your opt-in (`telegram-digest.md:26`). No real send is recorded, so the leak is possible, not seen (J, bounded: `orchestration/` text and logs only, `p0_check.json:extra.D2_files_with_delivered_or_real_send_done` empty) | Opt-in flag, default off, or merge into the alert sender. Do not create the bot token or send before this is decided | Owner (privacy); architect (server) |
| 5 | Fail-loud defect: a missing Regime line prints "Scaler: 1.0" (default set at `ipos/export/telegram.py:91`, read at `:109-111`; M: `telegram.deleted_section_test."Regime line".prints_scaler_1_0_default` true); 8 of 9 deletions print a default | A output (regime, scaler, budget) | A reader sees scaler 1.0 (no halving) where the report said 0.5 or nothing. Spec rule P1 requires "missing" (`telegram-digest.md:32`) | Print an explicit "missing" for each section; test it. After the merge-or-park verdict | Owner |
| 6 | Stale inputs in the advisor: `AdvisorState` has no stale field; R038 (HY OAS widening) reads `HY_OAS` and fires; HY_OAS is one of 9 stale ids (M: `extra.stale_indicator_ids`; R: `ipos/advisor/rule_engine.py:261-262`). R092 "positioning data stale" fires whenever the three COT ids are absent, so it reports the registry choice (R: `extra.R092_block`) | A | The HEDGED posture rests partly on a stale id; 3 high-severity rules drive it (`extra2.high_severity_fired_ids`). QA-A1 was answered "accept for now" (findings.md:22), so this carries into the advisor | SR-A1 lists fired rules that read stale ids. Before wiring: a stale flag in `AdvisorState`; or set `FRED_API_KEY` (0.4) | Owner |
| 7 | `AGENTS.md`, `PROJECT_STATE.md` and `orchestration/state.yaml` still name Karakeep (M: `extra2.karakeep_live_rule_files`). Narrowed (J): `AGENTS.md:39` lists it as a running container service, which contradicts ADR-003. `state.yaml:77` says retired, but `:48-49` says RI-11 "decides whether Karakeep remains relevant" and `:149` keeps a Karakeep route. `PROJECT_STATE.md` mixes both (`:15`, `:48-50`) | C | Every new session reads `AGENTS.md` first and may treat Karakeep as live | SR-K1 classes each line as contradiction or consistent and proposes exact edits. Apply only on your word | Owner |
| 8 | The advisor spec names `agg_module` as the source of `module_spread` (R: `05_blueprint/specs/advisor-rule-engine.md:41`). `agg_module` has no spread column (M: `advisor.agg_module_columns`); the real source is `ipos/aggregate/contradictions.py:163-175`. 5 rules (R013, R036, R046, R063, R077) return False, not skipped, without a spread (`advisor.spread_rules_result_with_empty_spread`); with real spreads 9 rules fire (`advisor.verdict_with_real_spreads`) | A | Blocks the "wire after aggregate" design until a spread source is chosen | SR-A1 flags the spec error; fix the spec after the owner picks the source | Owner |
| 9 | Windows weekly job and email poller exit 103 (no Python found) (R: `HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md:52,58`) | A and C | Saturday's weekly run and the poller do not run; Stage 1 re-checks need fresh output | Owner runs the repair in a normal PowerShell, not from Claude (memory: never build venvs from the desktop session) | Owner |
| 10 | Two ACTION notes open 378 and 372 days; `decision.py:160` returns "no alerts" on any read error (R: `data/private/machine-c/docs/machine-c/spec.md:42`, Q8 at `:233`) | C | Alerts change 0 of 633 staged-order fields, but the report header shows "Active Research Alerts: 2" (`data/private/machine-c/docs/machine-c/spec.md:42`) | Answer Q1 to Q12; Q8 first | Owner |

## Resume prompt

Paste this into a new desktop chat in `C:\GitDev\Investment`.

```
You are the orchestrator for the IPOS spec review. I am the owner and not a developer.
Role: orchestrate only. Do not write code, specs, ledger rows or measurement scripts
yourself. Brief local Agent-tool subagents (Sonnet; effort medium, high for judgment
steps; never Opus or Haiku), check each artifact, and ask me for a verdict per step.
Checking an artifact means: files exist, re-run the run's script, recompute one number
by hand.

Rules: no Goose, no WSL, no API-key runs. Everything lives in the repo; run scripts go
under orchestration/spec-review/<RUN>/. Python only
C:\GitDev\Investment\.venv\Scripts\python.exe; never rebuild the venv. Stay on main, no
branch, no worktree, commit only when I say so. Warehouse read_only=True. Do not read
.env files or touch Sources/. Send nothing to Telegram. Treat other sessions' modified
files (docs/machine-a/, docs/machine-c/, docs/ipos-overview/,
scripts/run_pipeline_automated.ps1) as read-only.

Read first, in this order:
1. HANDOVER_SPEC_REVIEW_OPERATOR_FLOW_2026-12-10.md (this flow, the sequence)
2. orchestration/spec-review/README.md (run index)
3. orchestration/spec-review/phase0/ACCEPTANCE_CARDS.md (the contracts)
4. orchestration/spec-review/P0-CHECK/P0-CHECK.md (measured numbers)

My sequencing rule: first check and finish machines A, B, C; then work the components
in. Cards: B backtester and K Karakeep may run now; A advisor and T Telegram wait for
Stage 1.

Next pending gate: Stage 0 of the flow handover. Ask me, one at a time: (0.1) verdict on
P0, P0-CHECK, P0-FIX; (0.2) the park margins for the scaler test (3.0 pp, 0.01 Sharpe:
keep or change); (0.3) do I open report.html every week. After 0.2, brief SR-B1 per
Card B. Briefs are short; the cards are the contracts. Update the run index README
after each verdict. Stop after each run and wait.
```

## Continuation

- **Goal:** you hold a verdict per component (wire, fix first, merge or park) placed in your sequence: machines A, B, C checked first, components worked in after. Tasks: Stage 0 decisions, then SR-B1 and SR-K1, then Stage 1 with the machine sessions, then SR-A and SR-T runs.
- **Input and Assumptions:** `orchestration/spec-review/README.md`, `phase0/ACCEPTANCE_CARDS.md`, `P0-CHECK/P0-CHECK.md` and `p0_check.json`, `05_blueprint/specs/COMPONENT_LEDGER.md`, the three verify handovers and the machine docs listed above. Assumptions: the Windows jobs stay down until you repair them (0.4); the other sessions' machine documents are drafts and may change; the park margins stay unset until 0.2. Excluded: `Sources/`, `.env` files, any send.
- **Process and Skills:** local Sonnet subagents per run; checks per README "Orchestrator check after each run" (git status, card fields in JSON, script re-run, one hand check, M/R/J classes); skills: none required. `apex-governed-authoring` only if you approve a spec change.
- **Output:** per run, `orchestration/spec-review/<RUN>/` with script, JSON and report; your verdict recorded in the README runs table; ledger rows in `05_blueprint/specs/COMPONENT_LEDGER.md` only after your approval; commits only on your word.
- **Redraft:** SR-B1 is the first worked example: Card B fields, your margins, a lagged and an as-coded result side by side.

Failure guard: [P0] Do not let the orchestrator measure, code or patch; a run that fails its card check is rejected and re-briefed, never fixed in prose.
