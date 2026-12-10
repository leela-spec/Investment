---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-SPEC-REVIEW-CONTINUATION-2026-12-07
title: "Spec review: discover each unwired component, judge its value, define its critical path"
description: "Start prompts for four independent chats, one per built-but-unwired component (advisor, backtester, Telegram digest, Karakeep disposition). Each chat discovers the component on real data, answers the value questions, and proposes a critical path for the operator to approve."
status: draft
as_of: 2026-12-07
tags: [ipos, handover, spec-review, critical-path, continuation]
---

# Spec review: one chat per component

**Bottom line:** Run four independent chats, one per prompt below. Each chat reads one spec, runs the component on real data, shows you the result, answers five value questions, and proposes a critical path. You decide: wire, fix first, or park. No chat writes code or changes a spec without your word.

The specs and the measured-state ledger are in [05_blueprint/specs/](05_blueprint/specs/index.md). The ledger rows cite the commands behind each number. Re-measure before you trust a number.

## How to use this file

1. Open a new chat in `C:\GitDev\Investment`.
2. Paste one prompt block from section 2, 3, 4 or 5.
3. Read the chat's artifact and cross-check. Give a verdict per step.
4. The chat records the verdict in its component's row of [COMPONENT_LEDGER.md](05_blueprint/specs/COMPONENT_LEDGER.md) only after you say so.

Order suggestion, by leverage: backtester first (it tests the regime scaler that Lane A rests on), advisor second, Telegram third, Karakeep last (cleanup only).

## 1. Binding constraints (every prompt repeats them; a chat may not see AGENTS.md)

- Work in `C:\GitDev\Investment` on `main`. Create no branch and no worktree. Commit nothing unless told.
- Read-only against `Sources/` and `data/warehouse.duckdb`. Open the warehouse with `read_only=True`.
- Put scratch scripts outside the repo, in the session scratchpad.
- Write no code, spec or ledger edit without the operator's word.
- Code computes every number. The LLM only narrates.
- An output counts as verified only when a real file opens end to end, at least one number is cross-checked by hand against an independent real source, and it carries a real run timestamp.
- A green test or a prior "PASS" is not evidence. Find the artifact.
- Never send holdings, amounts or credentials to any external service.

## 2. Prompt: backtester

```
Open C:\GitDev\Investment. I am the owner. Review one component: the regime backtester.
Read first: 05_blueprint/specs/backtester.md, then the BACKTEST rows of
05_blueprint/specs/COMPONENT_LEDGER.md, then ipos/backtest/engine.py.

Constraints: stay on main, no branch, no worktree, commit nothing. Read-only on
data/warehouse.duckdb (read_only=True). Scratch scripts go in the session scratchpad.
Write no repo file without my word. Real vintages only: exclude any vintage whose id
starts with "synthetic".

Goal: I understand what the backtester says about the regime scaler, whether I can
trust it, and what must happen before it may influence a decision.

Steps (one at a time; show me the real output and wait for my verdict):
1. Re-run the backtest on SPX weekly closes from fact_weekly, real vintages only.
   Show: row count, date span, regime accuracy, confusion matrix, average risk budget,
   time in market, static vs scaled max drawdown.
2. Test the claim "the scaler suppresses drawdown". Add an exposure-matched baseline:
   buy-and-hold held at the same constant average exposure the scaler produced.
   Report whether the scaler beats it. Show both numbers side by side.
3. Cross-check the benchmark series: compare 3 SPX weekly closes against an independent
   source (Yahoo ^GSPC; Stooq is bot-blocked, do not bypass it).
4. Judge the realized-regime label (net move 3%, accel 1.25x, efficiency 0.4): is it an
   external truth or the engine marking its own homework? Say what a better label would be.
5. Answer five questions in two lines each: adds value, ceremony, efficient, integrated,
   fit in the architecture.
6. Propose a critical path: the ordered steps to make this a decision tool (tests, a
   transaction-cost parameter, the baseline, a recorded result), each with a done
   criterion I can check. Mark each step required, optional or drop.

Output: a short report in chat plus a proposed COMPONENT_LEDGER BACKTEST update that I
approve before you write it.
Stop after step 6. Propose nothing beyond it.
```

## 3. Prompt: rule advisor

```
Open C:\GitDev\Investment. I am the owner. Review one component: the macro rule advisor.
Read first: 05_blueprint/specs/advisor-rule-engine.md, the ADVISOR rows of
05_blueprint/specs/COMPONENT_LEDGER.md, then ipos/advisor/rule_engine.py.

Constraints: stay on main, no branch, no worktree, commit nothing. Read-only on the
warehouse and on data/exports. Scratch scripts go in the session scratchpad. Write no
repo file without my word.

Goal: I understand what the advisor would tell me each week, whether the rules are real
or placeholders, and what it takes to make it part of the weekly run, or whether to park it.

Steps (one at a time; show me the real output and wait for my verdict):
1. Build an AdvisorState from data/exports/snapshots/2026-12-04/snapshot.json and call
   advise(). Show: posture, tilts, confidence, fired rules with names, skipped-rule count.
2. Sort the skipped rules by reason: (a) indicator missing from configs/registry.yaml but
   present in configs/registry_120.yaml, (b) indicator in neither, (c) predicate error.
   Show the counts and 5 examples per group. Name the registry decision this forces.
3. List the 44 process steps. Show which are constant-true and which can fail. For each
   constant-true step say: give it a real predicate, or remove it.
4. Pick 3 fired rules. For each, trace the rule back to its seminar source in the rulebooks
   and check by hand that the threshold in code matches the source.
5. Compare the advisor posture with the report's own stance for 2026-12-04. Say where they
   agree, where they differ, and whether the difference is information.
6. Answer five questions in two lines each: adds value, ceremony, efficient, integrated,
   fit in the architecture.
7. Propose a critical path: ordered steps with done criteria (registry decision, golden
   tests, the call site in ipos/run.py after the aggregate step, a report section, the
   single owner for RISK_SCALER). Mark each required, optional or drop. Include "park it"
   as a real option with its cost.

Output: a short report in chat plus a proposed COMPONENT_LEDGER ADVISOR update that I
approve before you write it.
Stop after step 7. Propose nothing beyond it.
```

## 4. Prompt: Telegram digest

```
Open C:\GitDev\Investment. I am the owner. Review one component: the Telegram weekly digest.
Read first: 05_blueprint/specs/telegram-digest.md, the TELEGRAM rows of
05_blueprint/specs/COMPONENT_LEDGER.md, then ipos/export/telegram.py.

Constraints: stay on main, no branch, no worktree, commit nothing. Send NOTHING to
Telegram in this session: dry_run=True only. Do not read or print TELEGRAM_BOT_TOKEN or
chat ids. Never enter credentials anywhere. Treat the order-ticket lines as private:
show me their shape and count, not their contents, unless I ask. Write no repo file
without my word.

Goal: I decide whether this digest is worth wiring, what may leave my machine, and what
must change first.

Steps (one at a time; wait for my verdict):
1. Run dispatch_weekly_digest(dry_run=True) on the latest report.md. Show the message
   structure with ticket lines masked, the character count, and which report sections
   were found or missing.
2. Privacy: list every kind of data in the message (instrument names, shares, limits,
   values, cash totals). Tell me which of them the spec rule forbids by default, and
   propose the smallest change: an opt-in flag, default off.
3. Robustness: run the extractor on the last 3 available report.md files and on a copy
   with one section deleted. Show what happens. Check that a missing section is reported
   as missing, not printed as a default value (the "Fail loud" rule).
4. Check Telegram legacy Markdown handling: list characters in the message that can make
   the API reject it (underscore, asterisk, bracket) and say whether the current text can
   trigger that. Say plainly what you could not test without sending.
5. Value question for me: do I open report.html every week anyway? Ask me. If yes, the
   digest is convenience only. Say so.
6. Answer five questions in two lines each: adds value, ceremony, efficient, integrated,
   fit in the architecture.
7. Propose a critical path: opt-in flag, tests, a fail-open call as the last step of
   ipos/run.py, one real send that I trigger myself with my own token, and a recorded
   result in the ledger. Mark each required, optional or drop. Include "park it".

Output: a short report in chat plus a proposed COMPONENT_LEDGER TELEGRAM update that I
approve before you write it.
Stop after step 7. Propose nothing beyond it.
```

## 5. Prompt: Karakeep disposition (small)

```
Open C:\GitDev\Investment. I am the owner. Close out one retired component: the Karakeep
connector. Read first: 05_blueprint/decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md
and the KARAKEEP rows of 05_blueprint/specs/COMPONENT_LEDGER.md.

Constraints: stay on main, no branch, no worktree, commit nothing, delete nothing without
my word. Read-only until I decide.

Goal: I can decide, with the evidence in front of me, what to do with the leftovers.

Steps (wait for my verdict after each):
1. List every file and doc that still names Karakeep: ipos/etl/karakeep.py,
   tests/test_karakeep_adapter.py, ROADMAP_FUTURE_STEPS.md step 1, the M07 plan, other docs.
   Show the grep command and its output.
2. Check ADR-003 against the repo: the test file it cites, and the replacement intake stack
   it names (Docling, Trafilatura, Obsidian Web Clipper). Say what exists in code and what
   is paper only.
3. Propose one disposition per item: delete, archive, correct, or keep. Show the exact
   edits, but apply none.
4. Tell me how the replacement research intake works today, from real files, in five lines.

Output: a disposition table for my approval. Stop after step 4.
```

## Continuation

- **Goal:** the operator has a verdict (wire, fix first, or park) and an approved critical path for each of the four components.
- **Input and Assumptions:** the spec bundle and ledger in `05_blueprint/specs/`; the real 2026-12-04 snapshot and report; the warehouse read-only. Assumption: ledger numbers are hypotheses until re-measured.
- **Process and Skills:** direct file and code inspection; `apex-governed-authoring` only if the operator approves a spec change; validate any spec edit with `okf_validator.py --target 05_blueprint/specs`.
- **Output:** per component, a short report, a proposed ledger update and a critical path with checkable done criteria.
- **Redraft:** the backtester prompt, step 2 (exposure-matched baseline), is the first worked example.

Failure guard: [P0] Do not let a chat turn "discover" into "build". A step that writes code, edits a spec or sends a message before the operator's verdict is out of scope.
