---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-VERIFY-B-PORTFOLIO-ACTIONS-2026-12-07
title: "Machine B (portfolio to BUY/TRIM/HOLD): prove the plan consistent and current"
description: "Self-contained continuation prompt for Machine B only. Reconciles holdings to the broker files, resolves the contradiction between the sector targets and the action-matrix targets, and hand-recomputes trade sizes. Read-only until the operator says otherwise."
status: draft
as_of: 2026-12-07
tags: [ipos, machine-b, verification, handover]
---

# Machine B: portfolio to BUY / TRIM / HOLD

Start prompt for a new chat: **Open `HANDOVER_VERIFY_B_PORTFOLIO_ACTIONS_2026-12-07.md` from `C:\GitDev\Investment` and carry it out. I am the owner and I am not a developer: explain every finding in plain words, show me the real file or number, and wait for my verdict before each next task. Change no file and write nowhere except the verdict log in this file without my word.**

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Use `C:\GitDev\Investment\.venv\Scripts\python.exe -I` for Python. PDF text: `C:\Program Files\Git\mingw64\bin\pdftotext.exe -layout`.
- Read-only on `Sources/`, `data/inbox/`, `data/warehouse.duckdb` (open `read_only=True`). `main` only, no branches or worktrees. Leave unrelated uncommitted changes alone.
- No holdings, amounts, account or depot numbers, names or addresses leave the operator's machine: no external services, no published pages.
- The system never trades. Orders are staged for manual execution. Do not suggest or perform trades, and give no personal investment advice; you check that the code does what its rules say.
- Governing axiom: code computes every number; the LLM only narrates and cross-checks.
- Scope: Machine B only. Take Machine A's risk budget (26.92) and stance numbers as given inputs; do not re-verify them (that is `HANDOVER_VERIFY_A_MARKET_MACHINE_2026-12-07.md`). Take the alert register as a given input (that is `HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md`).

## 1. What Machine B is (plain words)

It takes your holdings and the macro risk budget and produces a Monday plan. Rule (`ipos/portfolio/action_matrix.py`): risk budget 26.92% caps risk assets at 26.92% of the portfolio, the rest is cash. The cap is split between holdings by "risk parity" weights (Riskfolio-Lib, computed in `ipos/portfolio/returns.py`), target % = risk-parity share x 26.92%. Delta = target - current. Delta below -1% is TRIM (SELL if target is zero), above +1% is BUY (HOLD (GATED) if adds are gated), inside the band is HOLD. Shares = euro delta / current price. `ipos/portfolio/order_staging.py` then turns the plan into 17 tickets (batch 1 = sells, batch 2 = buys, limit price with a 0.5% buffer). `ipos/portfolio/decision.py` separately builds a sector view (headwind/tailwind, sector targets, gating).

Inputs: Smartbroker PDF `data/inbox/3370191001-2026-09-25T15-15-35.459Z.pdf` (parsed by `ipos/etl/portfolio_csv.py`), Zero CSV `data/inbox/ZERO-pos-25.09.2026.csv`, `configs/portfolio_mapping.yaml`. Note: the broker PDF is in `data/inbox/`, not in `Sources/` (that folder has only research notes).

Output (same run, `data/exports/snapshots/2026-12-04/`): `report.md` / `report.html` sections "Portfolio vs. Stance", "Macro-to-Portfolio Decision Flow", "Action Matrix", "Riskfolio-Lib Risk Diagnostics"; `snapshot.json` keys `portfolio`, `macro_portfolio_decision`, `action_matrix`, `riskfolio`, `staged_orders`.

## 2. Baseline already established (carried; re-verify)

- Reconciliation (preview, operator verdict pending): 7 of 7 sampled holdings match PDF value to the euro (Tempus AI 10,602; BNP MiniL Gold 7,513; Definium 6,380; Coinshares XBT 3,276; MS TurboL Copper 3,056; MS DiscC SoFi 1,072; Micron 953). PDF stated total 36,411.09 equals the sum of its 24 lines; plus Zero CSV 3,837.21 = 40,248.30; report says 40248.
- The statement is dated 2026-09-25, 70 days old; the report warns of it. All trade sizes use September prices.
- Hand check of one trade: Tempus AI delta -10,058.65 / price 70.68 = -142.3, report says TRIM -142.
- Plan totals: sell about 32,101 EUR (14 trims), buy about 4,616 EUR (3 buys), 15 holds, net cash change +27,477 EUR (about 68% of the portfolio), `actual_risk_weight_pct` 100.
- **Contradiction found, not yet triaged:** sector-table targets (`macro_portfolio_decision.sector_allocations`) vs the sum of action-matrix instrument targets: Defense and Industrials 0.43 vs 9.07; Technology 8.80 vs 1.97; Crypto 5.50 vs 0.91; Energy and Commodities 8.63 vs 11.25; Healthcare 3.57 vs 3.71. The sector table says shrink Defense, the matrix says BUY Knaus Tabbert (+143) and VanEck Defense ETF (+31). Knaus risk-parity weight 18.53%, target 4.99%. Cause hypothesis: matrix uses `use_risk_parity=True` (`ipos/run.py`), sector table uses its own tilt rules (`decision.py` `compute_sector_tilts`). Unproven.

## 3. Tasks (one at a time; show the real artifact, then wait)

### B1. Reconcile every holding, not a sample
1. Parse all 24 PDF lines and 8 CSV rows; compare ISIN, shares, cost basis, value to the 32 action-matrix rows in `snapshot.json`. Show the full side-by-side table in plain words. Report match count and mismatches.
2. Report which holdings carry a share count in the output and which only a value, and what cost basis the output carries (the report shows none).
3. Ask the operator for a fresh broker export if they want a current check; do not guess a filename.

### B2. Resolve the contradiction
1. Trace which engine's targets drive the 17 tickets (`order_staging.py` reads the action matrix). Quote the lines.
2. Show the operator the two target sets side by side for all 5 sectors, and a one-paragraph explanation of why they differ.
3. Ask: which is authoritative (action-matrix risk parity, sector table, or reconcile them)? Do not decide or edit.

### B3. Recompute by hand
1. Recompute Knaus Tabbert's target: risk-parity weight x risk budget, delta, euros, shares. Same for Palo Alto Networks (HOLD inside the band) and one SELL/TRIM row.
2. Verify the 17 tickets: batch totals (32,127.51 release, 4,650.77 deploy), the limit-price formula (0.5% buffer), and that no ticket exceeds the position held.

### B4. Plan sanity (observations only, no advice)
1. State plainly what the plan does: convert about 68% of the portfolio to cash because the risk budget is 26.9. Check this follows from the rules and not from a bug (`actual_risk_weight_pct` 100 treats every holding, including derivatives and crypto ETPs, as one risk bucket).
2. Report any rule that looks inconsistent with `05_blueprint/` or `04_playbook/modules/`. Present as findings, not instructions.

Stop after B4.

## 4. Verdict log (this file is the record)

| Task | Artifact checked | Real value found | Independent source | Verdict | Notes |
|---|---|---|---|---|---|
| B1 | | | | | |
| B2 | | | | | |
| B3 | | | | | |
| B4 | | | | | |

## Continuation

- **Goal:** operator knows whether the Monday plan follows its own rules, matches the broker, and which target set is authoritative.
- **Input:** this file; `snapshot.json`; the two broker files; `configs/portfolio_mapping.yaml`; `ipos/portfolio/`.
- **Process and Skills:** direct inspection, DuckDB read-only; no skill needed.
- **Output:** filled verdict log; any accepted fix as its own small reviewed patch.
- **Redraft:** B2's side-by-side target table in plain words, shown before B3.
