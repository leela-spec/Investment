VB-00b: write the generator that renders the Machine B operator overview as one local HTML page. Read-only on all IPOS code and data; run no pipeline; start nothing. Model: Sonnet.

WHY
The owner (not a developer) must see in one page what goes into Machine B, how each number is computed, what comes out, and where values or code may have drifted, so they can check each item before any verification run. Governing axiom: code computes every number; the LLM only narrates. Every number on the page must come from the generator reading files at render time. Type no number from the snapshot into the code or the page.

PRIVACY (binding; the repository is public)
- Write only into /mnt/c/GitDev/Investment/data/exports/verify_b/ (gitignored). The page holds holdings data and stays on this machine.
- The page loads nothing from the internet: no CDN, no web fonts, no external scripts or images. Inline CSS only; a small inline script is fine.
- Machine B stages tickets for the owner to place by hand. You show the existing staged tickets read-only; add no order logic.

READ
- /mnt/c/GitDev/Investment/data/exports/verify_b/overview/machine_b_map.json (written by VB-00a; the descriptions, stage list, code refs and quotes).
- /mnt/c/GitDev/Investment/data/exports/snapshots/2026-12-04/snapshot.json (keys: as_of, portfolio, macro_portfolio_decision, action_matrix, riskfolio, staged_orders). Inspect its structure with a short script; do not paste values into code.
- /mnt/c/GitDev/Investment/data/exports/snapshots/2026-12-04/report.md (section titles only).
- The input files named in the map (for file facts only: exists, size, modified time, sha256). Do not parse the broker PDF.

WRITE
1. /mnt/c/GitDev/Investment/data/exports/verify_b/overview/build_overview.py
   - Python 3.12, standard library only (json, hashlib, subprocess for git, html, pathlib, datetime, re, csv).
   - Arguments: --snapshot <path to snapshot.json> (default the 2026-12-04 one), --out <html path> (default data/exports/verify_b/machine_b_overview.html). Repo root is derived from the script location (four levels up) so it runs from Windows and WSL.
2. /mnt/c/GitDev/Investment/data/exports/verify_b/machine_b_overview.html, produced by running the script.

PAGE CONTENT (in this order)
A. Header: snapshot as_of, generated-at time, HEAD commit now, commit the map was written at, age of the broker files in days at snapshot date and today. One line: "Numbers computed by build_overview.py from the files listed; descriptions from machine_b_map.json (LLM-written; code quotes machine-checked below)."
B. Drift and consistency checks (a table: id, check, value found, compared with, status OK / WARN / INFO, source). Status is a fact, never a verdict like "bug". Tolerance 0.05 percentage points or 1 EUR. Checks:
   - D01 map code quotes: for every code_quote in the map, read the file at code_ref and compare (stripped). Show counts; list each mismatch in a sub-table.
   - D02 code changed since the snapshot: `git log --format=%h %ad %s --date=short --since=<snapshot as_of>` on every file named in the map's code refs. List commits or "none".
   - D03 map commit equals HEAD.
   - D04 input freshness: portfolio.freshness from the snapshot, and broker file modified dates.
   - D05 portfolio.total_value_eur vs the sum of action_matrix.items current_value_eur.
   - D06 sum of macro_portfolio_decision.sector_allocations target_weight_pct vs macro_portfolio_decision.risk_budget.
   - D07 sum of action_matrix.items target_weight_pct vs the same risk budget.
   - D08 sum of action_matrix.items risk_parity_weight_pct (expected about 100).
   - D09 per sector: sector-table target_weight_pct vs the sum of action-matrix target_weight_pct over items with that sector. Join on the sector id field the items actually carry; if the ids do not join, say so in the row. Show all sectors.
   - D10 staged_orders batch 1 release vs action_matrix.summary net_trim_eur; batch 2 deploy vs net_buy_eur; show the difference only.
   - D11 action rule recompute: for each item, derive the action from delta_weight_pct, target_weight_pct and the rebalance threshold read from action_matrix.summary (delta < -threshold: TRIM, or SELL if target is 0; delta > +threshold: BUY, or HOLD (GATED) if adds are gated; else HOLD). Count matches and list mismatches. Label: "automatic consistency check, not the operator verdict".
   - D12 riskfolio: whether the riskfolio block is present, how many assets carry a proxy, how many use the default proxy SPX (ipos/portfolio/returns.py:138; list them by name), how many have no risk data.
   - D13 action_matrix.summary.actual_risk_weight_pct and optimization_mode, shown as INFO.
   - D14 the four report sections ("Portfolio vs. Stance", "Macro-to-Portfolio Decision Flow", "Action Matrix", "Riskfolio-Lib Risk Diagnostics") present in report.md.
C. Flow: three columns (Inputs, Stages, Outputs) built from the map as HTML boxes with ids, and under each stage "from ..." and "to ..." ids. No diagram library.
D. Inputs table: id, name, locator, how found, file facts (exists, size, modified, sha256 first 12 chars), read_at, meaning, and an empty "Your check" column.
E. One card per stage, in order: purpose; entry and called_from; parameters (name, value, source, quote match yes/no); calculations (plain words, formula, code quote, match yes/no); fallbacks, with fallbacks where visible_in_output is "no" highlighted; the outputs it produces with their present-in-snapshot status.
F. Outputs table: id, locator, produced_by, written_at, present in the snapshot (yes/no), row count or key figures, meaning, and an empty "Your check" column.
G. Actual values, as tables read from the snapshot at render time:
   - the sector table (all fields of sector_allocations);
   - the full action matrix (name, instrument, module, sector, current value and weight, risk-parity weight, target weight, delta weight and value, action, action units, unit price, notes);
   - staged tickets (batch, all ticket fields);
   - riskfolio per-asset diagnostics.
   Totals rows are computed by the script.
H. Cross-engine notes and open questions from the map, verbatim.
Code refs show as `path:line` text plus a link `vscode://file/C:/GitDev/Investment/<path>:<line>`.
Style: readable, light and dark via prefers-color-scheme, tables scroll horizontally on narrow screens, numbers right-aligned with thousands separators.

RUN AND VERIFY
- From WSL run: `cd /mnt/c/GitDev/Investment && ./.venv/Scripts/python.exe -I data/exports/verify_b/overview/build_overview.py` (Windows Python 3.12 through WSL interop; do not create or change .venv). If interop path handling fails, run it with `python3` instead and say so.
- Check the page has sections A-H, that `grep -c "http" machine_b_overview.html` finds only vscode:// links and no http(s) resources, and that the script contains no hard-coded value copied from the snapshot.
- Write nothing else; edit no other file.

Reply with one line: VB-00b OK checks=<n> ok=<n> warn=<n> quote_mismatches=<n> html_bytes=<n>
