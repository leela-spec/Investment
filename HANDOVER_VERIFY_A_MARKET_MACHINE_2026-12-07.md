---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-VERIFY-A-MARKET-MACHINE-2026-12-07
title: "Machine A (market data to risk budget): prove the numbers real"
description: "Self-contained continuation prompt for Machine A only. Diagnoses the 9 placeholder indicators, the misleading OK status, and hand-recomputes one score and the risk budget. Read-only until the operator says otherwise."
status: draft
as_of: 2026-12-07
tags: [ipos, machine-a, verification, handover]
---

# Machine A: market data to risk budget

Start prompt for a new chat: **Open `HANDOVER_VERIFY_A_MARKET_MACHINE_2026-12-07.md` from `C:\GitDev\Investment` and carry it out. I am the owner and I am not a developer: explain every finding in plain words, show me the real file or number, and wait for my verdict before each next task. Change no file and write nowhere except the verdict log in this file without my word.**

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Use `C:\GitDev\Investment\.venv\Scripts\python.exe -I` for Python (it has duckdb). The bare `python` on PATH is an empty stub.
- Read-only on `Sources/`, `data/warehouse.duckdb` (open with `read_only=True`), `data/archive/`. Work on `main`, no branches or worktrees. The tree carries unrelated uncommitted changes: leave them alone; stage nothing unless told.
- Never ask for, read, or type API keys or credentials. If a key is needed, tell the operator to set it themselves.
- Do not bypass bot checks (Stooq blocks automated requests; skip it).
- An output counts as verified only if (1) a real file opens and reads end to end, (2) a number in it is hand-checked against an independent real source (FRED `fredgraph.csv`, Yahoo directly), (3) it carries a real run timestamp, not a fixture replay.
- Governing axiom: code computes every number; the LLM only narrates and cross-checks.
- Scope: Machine A only. Do not evaluate Machine B (portfolio actions) or C (research alerts).

## 1. What Machine A is (plain words)

Every Friday it asks 22 fixed questions (interest rates, VIX, stock indices, jobless claims, oil, gold…) defined in `configs/registry.yaml`. It downloads the answers, scores each 0 to 100 against its own multi-year history (`ipos/transforms/scoring.py`), averages them into 8 module scores, blends them into a base risk budget (53.8), multiplies by a regime scaler (CHOPPY = 0.5, `ipos/aggregate/regime.py`), and writes the report: risk budget 26.9. Entry point `ipos/run.py` (`run_weekly`), scheduled by `scripts/register_scheduler.ps1`.

Real output of the 2026-12-04 run (all under `data/exports/snapshots/2026-12-04/`): `report.html`, `report.md`, `snapshot.json`, `snapshot.min.json`, `prompt_bundle.md`; plus `data/exports/latest.html`, `data/exports/automation_status.json`, `logs/scheduled/run_2026-12-05.log`, database `data/warehouse.duckdb`.

## 2. Baseline already established (carried from the first verification; re-verify, do not trust)

- 13 of 22 indicators fresh. DGS10 = 5.08 matches FRED for 2026-12-03; VIXCLS matches FRED 11-27..12-03 (12-04 value 21.67 not yet on FRED; another session found it on Yahoo `^VIX`).
- 9 of 22 are placeholder data frozen at 2026-07-17: DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL. Report value vs real FRED latest: DFF 4.499 vs 3.89; HY_OAS 3.8965 vs 3.48; IG_OAS 0.6933 vs 0.93; ICSA 234,813.1962 vs 181,000; NFCI -0.014 vs -0.407; DTWEXBGS 132.0054 vs 123.9881; UMCSENT 64.872 vs 48.0; WALCL 7,615,230 vs 6,737,773; WRESBAL 3,326,082 vs 2,905,422.
- Cause seen so far: `FRED_API_KEY` unset; `ipos/etl/fixtures.py` generates synthetic data anchored 2026-07-17; the warehouse holds those values re-stamped under real vintage names (`DFF@2026-12-04` etc.); the only archive file for them is `data/archive/fred/<id>/2026-07-24.parquet`. `scripts/purge_synthetic.py` documents this bug class. Registry comment (2026-07-27) says DBnomics no longer carries FRED, so these series are FRED-only.
- `automation_status.json` says `execution_status: OK`, exit 0; the run log says `status=DEGRADED`.

## 3. Tasks (one at a time; show the real artifact, then wait)

### A1. Confirm the diagnosis of the 9 fake series
1. Show the operator, for ICSA: the warehouse rows (`fact_observation`), the archive parquet, and the real FRED value side by side.
2. Trace in `ipos/etl/pull.py` and `ipos/etl/base.py` (`run_fallback`) exactly why a failed FRED pull ends in synthetic values presented as real vintages. Quote the lines.
3. Report which of three things is true: key missing only / fallback chain re-stamps synthetic data / both.
4. Present options and ask: (a) operator sets the FRED key, then re-run, (b) fail loudly instead of falling back to synthetic data, (c) accept. Do not choose.

### A2. Status honesty
1. Show where `automation_status.json` is written (`scripts/run_pipeline_automated.ps1`) and why exit 0 becomes `OK` while the run is `DEGRADED`.
2. Propose the smallest change (status `DEGRADED` when stale count > 0). Ask the operator; do not edit.

### A3. Recompute by hand
1. Recompute the DGS10 score (10.667) from its own history in `fact_weekly` using the method in `scoring.py` (z-score, tanh, inverted). Show the arithmetic.
2. Recompute the risk budget: module scores in `report.md` averaged to 53.8, times 0.5 equals 26.9. Show the arithmetic and the module weights from `configs/` (`registry.weights`).
3. State the risk budget's sensitivity: re-compute it with the 9 fake series excluded or replaced by the real FRED values from section 2, read-only, in a scratch script outside the repo. Report the difference. This is the number the operator needs to judge how much the fake data matters.

### A4. Regime check
1. Find the regime benchmark (`REGIME_BENCHMARK` in `ipos/run.py`) and show the real price series the classifier used.
2. Show why it said CHOPPY (the measurements in `report.md`: efficiency_ratio 0.1912, overlap_index 0.8088). Judge, with the operator, whether CHOPPY is plausible.

Stop after A4. Propose next steps only from what was found.

## 4. Verdict log (this file is the record; no separate log)

| Task | Artifact checked | Real value found | Independent source | Verdict | Notes |
|---|---|---|---|---|---|
| A1 | | | | | |
| A2 | | | | | |
| A3 | | | | | |
| A4 | | | | | |

## Continuation

- **Goal:** operator knows, with real numbers, how much of the risk budget rests on fake inputs and what to do about it.
- **Input:** this file; `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md` row 1 (earlier combined check, carried as baseline); `configs/registry.yaml`; `ipos/etl/`.
- **Process and Skills:** direct file and code inspection, DuckDB read-only; no skill needed.
- **Output:** filled verdict log; any accepted fix proposed as its own small patch, reviewed before commit.
- **Redraft:** A3 sensitivity result, shown to the operator in plain words first.
