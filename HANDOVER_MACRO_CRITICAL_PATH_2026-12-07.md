---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-MACRO-CRITICAL-PATH-2026-12-07
title: "Macro critical path: what IPOS has actually built, and where the next real-output value sits"
description: "Orientation handover across the whole IPOS pipeline (quant engine, portfolio, research intake) so the operator can judge, step by step, what is real versus claimed, and where the next highest-impact real-output step lies. Companion to HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md, which executes the detail-level checks this file only proposes."
status: draft
as_of: 2026-12-07
tags: [ipos, critical-path, handover, macro, orientation]
---

# Macro critical path for IPOS

Start prompt for a new chat: **Open `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md` from the repository root `C:\GitDev\Investment`. I am the owner. This is orientation only — do not run or fix anything from this file. If I ask for verification, open the companion file instead.**

## 0. Why this file exists

The operator has watched a year of AI-driven work on this repository: real engineering mixed with architectural churn (containers built then retired), and claims of "done" resting on self-authored tests rather than inspected real output. This file is not another status report to trust. Every line below is labelled:

- **VERIFIED** — read from live code or a live artifact in a Claude Code session, with a path/line.
- **CLAIMED** — carried over from `PROJECT_STATE.md` or another handover, not independently checked. Treat as a hypothesis, not a fact.

Ground, don't inherit: re-read the cited files before treating any CLAIMED line as current.

## 1. The three workstreams, restated

| Workstream | What it does | Status |
|---|---|---|
| **A — Quant engine** | Pulls ~22 (120 candidate) macro indicators, scores them, classifies a market regime, runs 126 seminar rules through `ipos/advisor/rule_engine.py`, backtests it. Output: a weekly snapshot + report. | CLAIMED done, 271 tests green. Not independently inspected yet. |
| **B — Portfolio** | Ingests real broker exports (Smartbroker, Zero, Portfolio Performance), tracks cost basis, runs Riskfolio-Lib risk-parity optimization, gates rebalancing, stages order tickets. | CLAIMED done, independent adversarial verifier PASS x6. Not independently inspected yet. |
| **C — Research intake & evidence** | Turns research (email, eventually web/video) into source-grounded claims and `WatchItem` rows that gate B's rebalancing. OpenProject Epic `#223`, 9 child tasks. | Partially VERIFIED (the C-to-B contract, see Section 2). Intake breadth itself (sources, volume, real claims produced) is CLAIMED only. |

## 2. VERIFIED: how C actually connects to B

Not through orchestration machinery — through one shared file.

- `ipos/evidence/schemas.py:59-78` defines `WatchItem` / `RegisterDocument`: the schema for `data/action_watch_register.json`.
- `ipos/portfolio/decision.py:147-161` (`load_open_register_actions`) reads that file, keeps only rows where `status == "OPEN"` and `item_class == "ACTION"`, and matches them to a sector by the free-text `instrument_or_topic` field. A match flips that sector's gate from allowing buys to `HOLD (GATED)`.
- **Finding:** `load_open_register_actions` wraps its read in `except Exception: return []` (`decision.py:160`). A malformed, stale, or schema-mismatched register file does not raise an error — it silently reports "no open alerts, gate PASS." A real thesis-invalidation signal from C can vanish into this with no warning. This is a concrete instance of the failure mode the operator is worried about: not "the code is fake," but "the code fails closed in the wrong direction, silently."

This is the single most important fact in this file: the whole value of C depends on one JSON file being well-formed and on `instrument_or_topic` strings actually matching the sector taxonomy. Neither was checked yet. That is item 1 of the companion verification handover's step 3.

## 3. VERIFIED: what real output currently exists on disk

A basic search for the weekly artifacts described in `PROJECT_STATE.md` and `HANDOVER_CODEX_BMAD_ORCHESTRATION.md` ("report.html 323 KB", "static interactive report.html") found:

| File | Last modified | Note |
|---|---|---|
| `data/exports/automation_status.json` | 2026-12-05 09:54 | Recent — the automated scheduler touched something two days before this handover. |
| `ipos/report/explorer.html` | 2026-08-25 12:32 | A generator-input template, not a dated run output; stale since August. |
| `report.html` / `snapshot.json` (claimed primary output) | **not found** in `data/` or `ipos/` at search depth 3 | Either gitignored under an unsearched path, or the claim does not match what is actually on disk. **Unresolved — first check in the companion handover.** |

Do not treat "not found" as proof of failure — it may simply be the wrong search path. Treat it as proof that the claim has not yet been checked.

## 4. Where the churn happened (not on the critical path)

Karakeep (deployed, then retired per `05_blueprint/decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md`), Activepieces (probation), and a WSL2/Postgres consolidation declared "Canonical Ratified Specification" on 2026-09-28 (`06_modular_pipeline_alignment/00_INDEX.md`) then partly reversed by that same ADR five weeks later. This consumed real time and tokens and produced no artifact the operator uses today. It is explicitly off the critical path below. No further action on it unless it blocks an item in Section 5.

## 5. Critical path (the goal, defined)

Ranked by: does proving this step real unblock the most downstream value, at the lowest cost to check.

1. **Prove A's actual latest real output exists and is correct** — cheapest, highest-leverage; everything downstream (B's inputs, C's gating) is meaningless if A's numbers aren't real. Blocked on: locating the real `report.html`/`snapshot.json` (Section 3).
2. **Prove B's reconciliation against the real broker PDF** — operator confirmed the source PDF is available in `Sources/`. Second cheapest, and the step with real money consequences if wrong.
3. **Prove/harden the C-to-B register gate** — confirm `instrument_or_topic` strings produced by real intake actually match the sector taxonomy in `configs/portfolio_mapping.yaml`, and decide whether to fix the silent-failure swallow in `decision.py:160`.
4. **Only after 1-3 pass:** decide whether to expand C's intake breadth (more sources). This is the most research-churned, least-grounded area — do not invest further here until the gate it feeds (step 3) is proven reliable. Expanding an unverified gate's inputs is the pattern that produced the mess.
5. **Infrastructure/orchestration layer** (Karakeep/Activepieces/WSL2/OpenProject topology docs) — explicitly off the critical path. No action unless something in 1-4 is blocked by it.

## Continuation

- **Goal:** execute steps 1-3 above, one at a time, with the operator confirming each before the next.
- **Input:** this file; `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md` (the executable companion).
- **Process and Skills:** `apex-research-cycle` (checkpoint/critical-path reconciliation); ground every claim in a real artifact, never a test-pass or prior "PASS" claim.
- **Output:** a filled verdict log in the companion file; any code fix (e.g. the silent-failure swallow) proposed separately, not bundled into the verification pass.
- **Redraft:** step 1 (locate and inspect the real weekly output) is the first worked example.
