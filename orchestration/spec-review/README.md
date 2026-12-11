---
type: Runbook
id: IPOS-SPEC-REVIEW-RUNS
title: "Spec review of the four unwired components: run index and gates"
description: "Orchestrator status for executing HANDOVER_SPEC_REVIEW_CONTINUATION_2026-12-07.md with local Sonnet subagents; one gate per run."
status: current
as_of: 2026-12-10
---

# Spec review runs

**Bottom line:** The orchestrator session spawns one local Sonnet agent per run, checks its artifact against the acceptance card, and asks the owner for a verdict before the next run. Phase 0 is done. SR-B1 waits for the owner's approval of the cards.

- Operator flow and resume prompt (current): `HANDOVER_SPEC_REVIEW_OPERATOR_FLOW_2026-12-10.md`
- Original prompts (premises superseded): `HANDOVER_SPEC_REVIEW_CONTINUATION_2026-12-07.md`
- Output contracts: `phase0/ACCEPTANCE_CARDS.md`
- Premise check: `phase0/DRIFT_AUDIT.md` (script `phase0/p0_checks.py`, data `phase0/p0_checks.json`)
- Ledger to update after approvals: `05_blueprint/specs/COMPONENT_LEDGER.md`

## Runs

| Run | Handover steps | Effort | Status | Owner verdict |
|---|---|---|---|---|
| P0 | Output contracts and drift audit (written by the orchestrator, against role) | n/a | done 2026-12-10 | re-check ordered |
| P0-CHECK | Independent agent re-check of P0 | medium | done 2026-12-10: 16 confirmed, 2 refuted, 3 missed drifts; re-run reproduces (only Karakeep counts differ, raised by the new files) | pending |
| P0-FIX | Agent applied the P0-CHECK card defects to `phase0/ACCEPTANCE_CARDS.md` (39 changed lines; cited JSON keys resolve) | medium | done 2026-12-10 | pending: park margins of Card B are the agent's choice |
| SR-B1 | Backtester: independent-source check, data-quality block, label judgment inputs (rest measured by P0-CHECK) | medium | waiting for owner margins | |
| SR-B2 | Backtester 4-6 | high | | |
| SR-A1 | Advisor 1-3 | medium | | |
| SR-A2 | Advisor 4-5 | high | | |
| SR-A3 | Advisor 6-7 | high | | |
| SR-T1 | Telegram 1-4 plus sender overlap | medium | | |
| T5 | Owner question: is `report.html` opened every week? (orchestrator asks) | n/a | | |
| SR-T2 | Telegram 6-7 | high | | |
| SR-K1 | Karakeep 1-4 | medium | | |
| L | Approved ledger rows written by the orchestrator; commit on the owner's word | n/a | | |

## Orchestrator check after each run

1. `git status`: only files under `orchestration/spec-review/<RUN>/` changed.
2. Every card field present in the JSON.
3. Re-run the run's script; the JSON matches.
4. The hand check named on the card.
5. Every report sentence carries class M, R or J; M sentences cite a JSON key.

A run that fails a check is rejected and re-briefed. Prose doesn't patch it.
