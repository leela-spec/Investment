---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-MACHINE-B-CONTINUATION-2026-12-10
title: "Machine B (portfolio to BUY/TRIM/HOLD): continuation after the 2026-12-10 machine verification"
description: "Resume point for Machine B: what exists, what was found, the critical path, what only the owner can decide, and what an agent may do without the owner."
status: draft
as_of: 2026-12-10
tags: [ipos, machine-b, handover, continuation, portfolio, action-matrix, risk-parity, privacy]
---

# Machine B continuation

Start prompt for a new chat: **Open `HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md` from `C:\GitDev\Investment` and continue. I am the owner and not a developer. Lead with the one thing you need from me, in plain words. Change no existing number, file or setting without my word.**

The one thing needed from the owner today: **OD-1, the private data that is already public on GitHub (section 4).** Everything else waits behind it or runs beside it.

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Python is `C:\GitDev\Investment\.venv\Scripts\python.exe -I`. The bare `python` is a stub. Do not build Windows virtual environments from the desktop chat; the owner runs those in a normal PowerShell. A WSL run never touches `.venv`; it runs `uv` only with `--no-project`.
- Work on `main`. No branches, no worktrees. Commit named paths only (`git add -- <paths>`). Other sessions hold uncommitted work in this tree (`docs/machine-c/`, `orchestration/spec-review/`, `orchestration/machine-c-runs/`, `HANDOVER_SPEC_REVIEW_OPERATOR_FLOW_2026-12-10.md`, mail-intake edits); leave it alone.
- **The GitHub repository `leela-spec/Investment` is PUBLIC.** A push publishes. Never commit or push account or depot numbers, broker file names, holdings, amounts, e-mail contents or credentials. `data/` is git-ignored; keep it so. This file holds no private value by design. Before any commit of Machine B documents, run `grep -nEf data/exports/verify_b/private_patterns.txt <file>`; it must return nothing. The pattern file is local and private: never print, quote or commit it.
- Read-only on `Sources/`, `data/warehouse.duckdb` (open with `read_only=True`) and `data/archive/`. Never read `.env` files.
- Governing axiom: code computes every number; the model only narrates.
- **No automated trading, ever.** IPOS never buys, sells or sends an order. Tickets are information; the owner places trades by hand. Add no order, position-size or cash field to any output.
- No OpenProject writes.
- Agents run on Sonnet at medium effort or lower. No Opus, no Haiku.
- Work runs as Goose runs through `orchestration/chart-alerts-runs/Invoke-GooseRun.ps1` (Sonnet, medium effort, tight turn caps, one run at a time). Report each run's cost (`cost_usd` in its `.goose.json`). The desktop chat only orchestrates and checks. Command: `powershell -NoProfile -ExecutionPolicy Bypass -File orchestration\chart-alerts-runs\Invoke-GooseRun.ps1 -Run VB-03 -MaxTurns 30`.
- The run folder is hard-coded to `chart-alerts-runs`, so Machine B prompts are named `VB-xx.prompt.md` there. `VB-01.prompt.md`, the `_VB-*.instructions.generated.md` files and the `*.goose.json` transcripts hold private values and must never be committed. The generated files, the transcripts and `VB-01.prompt.md` are ignored by `orchestration/chart-alerts-runs/.gitignore`.
- Goose sends file contents to the Anthropic API. Give a run only files whose content may leave this machine.
- Search first: `qmd search "<subject>"`. Never `--daemon`, never `--full`.

## 1. Where Machine B stands

| Layer | State | Evidence |
|---|---|---|
| Code reading (inputs, stages, outputs, cross-engine notes) | done; 213 of 213 code quotes in the overview match the files | [machine_b_map.json](data/exports/verify_b/overview/machine_b_map.json), [machine_b_overview.html](data/exports/verify_b/machine_b_overview.html) |
| Consistency checks D01-D15 (16 rows with D04a/D04b) | 10 OK, 4 WARN (D04a stale broker file, D09 sector vs instrument targets, D10 ticket totals vs matrix summary, D12 two zero-value rows without risk data), 2 INFO | overview section B |
| Hand recomputation | 59 example values recomputed by the walkthrough generator, 59 match, 0 differ | [machine_b_walkthrough.html](data/exports/verify_b/machine_b_walkthrough.html) |
| Code drift | `ipos/portfolio/` has no change since the 2026-12-04 snapshot (last commit 2026-09-27; `git log -1 -- ipos/portfolio`; clean in `git status`) | git |
| Task B1 (full holding reconciliation against a broker export) | **done against the 2026-09-25 exports (2026-12-12)**: 32 of 32 exported holdings have a matrix row, module, sector and broker; 15 mapping lines have no position (F12). Still needs a fresh export (OD-7) to confirm today's holdings; the files are 77 days old | snapshot `portfolio.reconciliation`; `tests/test_portfolio_reconcile.py` |
| Task B2 (which target set drives the tickets) | structure answered (F2); which set is authoritative is open (OD-2) | section 3 |
| Task B3 (recompute by hand) | targets and examples recomputed (59/59); whether every B3 item (batch totals, limit-price formula, no ticket above the holding) is covered is **not confirmed** | walkthrough |
| Task B4 (plan sanity) | observation made (F4); the owner has not ruled | section 3 |
| Owner review of the pages | **not started**; verdict log in section 8 is empty | section 8 |
| Public exposure of private data | open, critical (F11, OD-1) | exposure list |

## 2. What exists

All local files under `data/exports/verify_b/` are git-ignored and hold private data. They are named here by path only.

| What | Path |
|---|---|
| **Walkthrough page (read this first)**: seven chapters, one worked example each | [machine_b_walkthrough.html](data/exports/verify_b/machine_b_walkthrough.html) |
| Reference page: inputs, stages, outputs, checks D01-D15 | [machine_b_overview.html](data/exports/verify_b/machine_b_overview.html) |
| Machine-readable map (code quotes, notes, open questions) | [machine_b_map.json](data/exports/verify_b/overview/machine_b_map.json) |
| Walkthrough generator | `data/exports/verify_b/overview/build_walkthrough.py`; run `.venv\Scripts\python.exe -I data\exports\verify_b\overview\build_walkthrough.py` (add `--snapshot <path>` for a newer snapshot) |
| Overview generator | `data/exports/verify_b/overview/build_overview.py`; run `.venv\Scripts\python.exe -I data\exports\verify_b\overview\build_overview.py` (same `--snapshot` option) |
| Public exposure list: 57 lines, commands plus matches; content stays local | [public_exposure_2026-12-10.txt](data/exports/verify_b/public_exposure_2026-12-10.txt) |
| Privacy pattern file (local, private; never print) | `data/exports/verify_b/private_patterns.txt` |
| Run prompt: map | [VB-00a.prompt.md](orchestration/chart-alerts-runs/VB-00a.prompt.md) |
| Run prompt: overview generator | [VB-00b.prompt.md](orchestration/chart-alerts-runs/VB-00b.prompt.md) |
| Run prompt: proxy-group view | [VB-00c.prompt.md](orchestration/chart-alerts-runs/VB-00c.prompt.md) |
| Run prompt: walkthrough generator (holds holding names; never commit, never quote) | [VB-01.prompt.md](orchestration/chart-alerts-runs/VB-01.prompt.md) |
| Run prompt: this handover | [VB-02.prompt.md](orchestration/chart-alerts-runs/VB-02.prompt.md) |
| Original task file (B1-B4; holds private values and is public on GitHub, see F11) | [HANDOVER_VERIFY_B_PORTFOLIO_ACTIONS_2026-12-07.md](HANDOVER_VERIFY_B_PORTFOLIO_ACTIONS_2026-12-07.md) |
| Related handovers | [Machine A](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md), [Machine C verification task](HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md), [chart alerts](HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md) |

Run costs (Goose, Sonnet, from `cost_usd` in each `.goose.json`, kept locally):

| Run | What | Cost USD |
|---|---|---|
| VB-00a | map | 1.26 |
| VB-00b | overview generator | 0.52 |
| VB-00c | proxy-group view | 0.14 |
| VB-01 | walkthrough generator | 0.52 |
| VB-02 | this handover | 0.64 |
| **Total (VB-00a to VB-02)** | | **3.08** |

## 3. Findings

Confirmed against the code on 2026-12-10 (`sed -n` and `grep -n` on the cited lines). Impact: critical, high, medium, low.

| ID | Impact | In plain words | Evidence |
|---|---|---|---|
| F1 | high | Risk parity is solved over 7 stand-in index series (COPPER, DAX, GOLD, NDX, RUT, SPX, WTI), not over the holdings. Each holding gets its stand-in's weight split by value; its volatility is its stand-in's. Many holdings on one stand-in share one slice; a lone holding gets a whole slice. All crypto-sector instruments sit on the Nasdaq-100 stand-in (NDX). This drives every instrument target. Holdings missing from the map would default to SPX; 0 current holdings are affected (D12). | `ipos/portfolio/returns.py:138` (SPX default), `:215` (volatility), `:219-221` (split by value) |
| F2 | high | The sector targets in the report never set a trade. The action matrix takes only the sector labels and computes each target from risk parity. The two target sets disagree for every sector (D09: 0 of 6 within tolerance). Which set is authoritative is an owner decision (OD-2). | `ipos/portfolio/action_matrix.py:197-198` (labels only), `:204-205` (target from risk parity) |
| F3 | high | The contradictions gate can never block a purchase. Both callers of `evaluate_decision` omit the contradictions; the default is an empty list, so the gate always passes. | `ipos/run.py:238`; `ipos/portfolio/decision.py:167`, `:173`; `ipos/portfolio/action_matrix.py:139` |
| F4 | high | Every holding with a positive value counts as a risk asset (actual risk weight 100). With the risk budget of 26.92 (base 53.85 times scaler 0.5) the plan moves about two thirds of the portfolio to cash. The code comment says "mapped risk assets"; the sum covers all positive holdings. | `ipos/portfolio/action_matrix.py:100-102`; snapshot 2026-12-04, `action_matrix.summary` |
| F5 | medium | The inbox loader combines every matching broker file in `data/inbox`; its docstring says the latest file wins. The freshness warning looks at one file only. An old and a new export of the same broker would be summed. | `ipos/etl/portfolio_csv.py:281` (combine), `:4` (docstring), `:67-69` (freshness uses the last file) |
| F6 | medium | Machine B runs twice per weekly run. The run's own pass keeps only summaries; `build_snapshot` recomputes everything, and that second copy is what `snapshot.json` and the reports show. | `ipos/run.py:274`, `:300`; `ipos/export/snapshot.py:351`, `:422` |
| F7 | medium | The ticket note "Trim X %" is percentage points of the whole portfolio, not of the position. A note of a few points can mean selling most of a small position. | `ipos/portfolio/action_matrix.py:213` (`delta_pct = target_wt - curr_wt`), `:229` (note text) |
| F8 | medium | Ticket prices are the broker-statement value divided by quantity, not live quotes. Purchases are not checked against sale proceeds; the code only reports the net cash change. | `ipos/portfolio/action_matrix.py:183`; `ipos/portfolio/order_staging.py:264` |
| F9 | low | The currency-conversion warning banner cannot be reached: a row that is not converted keeps its original currency and aggregation then raises, so the warning is never shown. | `ipos/aggregate/portfolio.py:70` (raise), `:146` (relabel only on success) |
| F10 | low | `snapshot.json` records no code commit, so a snapshot cannot be tied to the code that made it. Its top-level keys include only `schema_version` and `scoring_version`. | `ipos/export/snapshot.py` (no commit field; `grep -in commit` finds none); snapshot 2026-12-04 keys |
| F11 | **critical, owner only** | Private data is already public on GitHub: `git grep` on `origin/main` finds the broker account number and holding names or amounts in tracked files, including the original Machine B task file and a full September snapshot and report under `implementation-runs/`. The local list has the commands. | [public_exposure_2026-12-10.txt](data/exports/verify_b/public_exposure_2026-12-10.txt) (57 lines; content not quoted here) |

| F12 | high | **Mapping lines with no position were invisible (found 2026-12-12).** 15 ISINs are in `configs/portfolio_mapping.yaml` but in neither newest broker export (Smartbroker PDF and Zero CSV, both 2026-09-25), so the matrix correctly has no row for them: Nebius Group, Lumentum, Allianz, Bloom Energy, Mutares, Munich Re, Novo Nordisk, Xetra-Gold, Amundi Commodity ETF, Deutsche Rohstoff, Kinetik, Petrobras (written from the July depot overview), and IREN, AMD, SoFi stock (in the June Zero export, not the September one). All 32 exported holdings have a matrix row, a module, a sector and a broker; the parsed PDF total equals the total printed on the PDF (36,411.09 EUR) and the CSV total equals its column sum, so no row was lost in parsing. Nothing flagged the 15 gaps; the research resolver then called Nebius and Lumentum HELD because it treats every `mappings:` key as held. Whether they are closed or missing from an export is an owner fact (OD-7). Fixed in Machine B: `portfolio.reconciliation` in the snapshot lists them every run (see section 6, item 6). **Open, other session's file:** `ipos/research/resolve.py:134-136` (all mapping keys become `held_isins`) and `:149-152` (only top-level `*.csv` of the inbox, never the Smartbroker PDF) should take HELD from `load_positions()` instead. | `ipos/portfolio/reconcile.py`; `ipos/research/resolve.py:134-136`, `:149-152`; snapshot 2026-12-11 `portfolio.reconciliation` |

Not confirmed (dropped or limited):
- Whether the walkthrough's 59 recomputed values cover every B3 item (batch totals, the 0.5 % limit-price formula, no ticket above the holding). The generator output says 59 of 59; the B3 coverage was not mapped.
- The exact contents of the exposure list; only its line count (57) and that `git grep` on `origin/main` returns matches (count of matching files: more than zero) were checked, not the account number itself.
- Open questions the map lists and nobody traced: whether an exception in portfolio loading aborts the whole weekly run, the two Portfolio-Performance/activity adapters, whether the proxy series are weekly (the 52 annualisation factor assumes it), and consumers of the snapshot keys in `ipos/ai/bundle.py`. See `open_questions` in the map.

## 4. Owner decisions

The owner answered **none** as of 2026-12-10. An agent never decides one and never records a default as a decision. The owner replies in one line, for example `OD-3: keep`.

**OD-1. The public exposure (F11).** Do I make the repository private, remove the private data from the whole history, or accept that it is public?
- (a) Make the repository private: stops further reading at once; copies already taken (clones, forks, caches, search engines) stay out of reach.
- (b) Rewrite history to remove the files and values, then force-push: removes them from the repository; changes every commit hash, breaks other clones, and GitHub-side caches may persist for a time.
- (c) Accept: nothing changes; the data stays public.
- Combined (a)+(b) is possible. The account number cannot be re-issued by IPOS; whether to contact the broker is the owner's call.
- Depends on: every later push; an agent runs no history command (section 0); the removal list is the exposure file.

**OD-2. Which target set is authoritative, and is risk parity over stand-in indexes wanted (F1, F2)?**
- (a) Keep today: instrument targets from risk parity over the 7 stand-ins; the sector table stays display only (relabel it as display only on the page).
- (b) Make the sector table authoritative: sector targets drive trades; risk parity splits within a sector.
- (c) Reconcile: show each sector's target as the sum of its instrument targets, so one set exists.
- Separately: keep the 7-stand-in method, or solve risk parity over the holdings themselves, or split each stand-in's slice equally instead of by value.
- Changes: every instrument target and ticket. Depends on: OD-3, OD-4, task B2, the sector view in the report.

**OD-3. The crypto stand-in (F1).** Should all crypto products stay on the Nasdaq-100 series?
- (a) Keep; (b) add a separate crypto series (needs a data series, a Machine A input question); (c) leave crypto out of risk parity and handle it by a fixed rule.
- Changes: the size of the slice that crypto and the other NDX holdings share. Depends on: OD-2.

**OD-4. Should every holding count as risky (F4)?**
- (a) Keep: the whole portfolio is the risk asset and the budget applies to all of it; (b) classify some holdings as not risky (for example hedges), so the budget applies to the rest; (c) set the budget on a different base.
- Changes: the actual risk weight, every delta, and how much the plan moves to cash. Depends on: what Machine A's budget means ([Machine A handover](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md)); OD-2.

**OD-5. Should the contradictions gate be wired (F3)?**
- (a) Wire it: evaluate contradictions before the decision step, so Gate 3 can block purchases; (b) leave it and mark it as unused in the docs and the code; (c) leave it silent.
- Changes: some weeks purchases would be blocked or labelled. Depends on: Machine A contradiction rules; the order of stages in `ipos/run.py`.

**OD-6. One broker file or all matching files in `data/inbox` (F5)?**
- (a) All files, as today (needs the inbox to hold exactly one current export per broker); (b) the latest file per broker only; (c) an explicit list in a config file.
- Changes: which holdings enter the totals; with (a), a stale duplicate is double counted. Depends on: OD-7 (a fresh export must not land next to the old one under (a)).

**OD-7. A fresh broker export for task B1.** Will the owner export a current statement from each broker?
- (a) Yes: the owner places the files in `data/inbox/`, moves the old ones out by hand, and names the new ones to the agent (an agent never guesses a file name); (b) not now: B1 stays open and every number stays at the 2026-12-04 snapshot.
- Changes: enables B1; the next Friday run uses the new files. Depends on: OD-6.

**OD-8. Ticket notes and price source (F7, F8).** Should the "Trim X %" note say percentage points of the portfolio and also show the share of the position? Should the plan warn when purchases exceed sale proceeds, and should prices come from live quotes?
- Options per question: keep, change the wording only, or change the logic.
- Changes: ticket text or a new warning; no target. Depends on: OD-2.

## 5. Critical path

All order is proposed. Nothing is in OpenProject.

| Order | Who | Step | Gate | Done when |
|---|---|---|---|---|
| 1 | owner | OD-1: decide the public exposure | none | the owner has chosen a, b or c and, if a or b, has executed it; no agent touches git history |
| 2 | owner | read the walkthrough, fill the verdict log (section 8) | none; may run beside step 1 | every row of section 8 has a verdict |
| 3 | owner | OD-7: export a fresh statement from each broker; move old files out of `data/inbox/`; name the new files | step 2 helps but is not required | files are in `data/inbox/` and named to the agent |
| 4 | agent | B1: full reconciliation of every holding against the new export, as a read-only Goose run (next free name `VB-03`); output written under `data/exports/verify_b/` only; the chat reports counts, never values | step 3; one run, turn cap 30 or less | match count and mismatches reported; side-by-side table exists locally; cost reported |
| 5 | owner | OD-2 to OD-6 and OD-8, one line each | steps 2 and 4 supply the evidence | each answer recorded in section 4 with date |
| 6 | agent | each accepted change as its own small reviewed patch with a test; the desktop chat reviews the diff before commit | the matching OD answered | test passes on Windows `.venv`; named-path commit; the generators re-run |

Section 6 items run beside this path at any time.

How Machine B relates to the others:
- **Machine A feeds B** the risk budget. B's targets and tickets inherit it: base budget times the regime scaler (0.5 in CHOPPY), and 9 of Machine A's 22 inputs are frozen placeholders. Verifying B does not verify the budget. See [Machine A handover](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md) and [critical path](docs/machine-a/critical-path/index.md). OD-4 depends on what that budget means.
- **Machine C feeds B** the alert register (open register actions and sector labels shape the labels and ticket text, not the targets). See [Machine C verification task](HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md) and [chart alerts](HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md). OD-5 depends on the contradiction rules.

## 6. Done without the owner

Only items that are obvious, reversible, change no number and no trade output, and touch no private data in git.

| # | What | Why safe | Exact files |
|---|---|---|---|
| 1 | Characterization tests that pin today's behaviour for F1 (proxy split by value), F2 (sector table does not set targets) and F3 (gate passes without contradictions). Tests only. Use small synthetic positions; no real data | tests add no behaviour and no number; if the owner later changes the behaviour (OD-2, OD-5), the test is updated in that patch | new `tests/test_machine_b_characterization.py` (to be created); reads `ipos/portfolio/returns.py`, `action_matrix.py`, `decision.py`; run on the Windows `.venv` |
| 2 | Correct the false docstring: state that the loader combines all matching files (current behaviour), and point to OD-6. Comment only | no code path changes; the text matches the code today | `ipos/etl/portfolio_csv.py:4-5` |
| 3 | Re-run both generators after each Friday snapshot | read-only on code and data; outputs stay in git-ignored `data/` | `data/exports/verify_b/overview/build_overview.py`, `build_walkthrough.py` (commands in section 2) |
| 4 | Add the code commit to `snapshot.json` (F10). **Small reviewed patch**: the desktop chat reviews the diff first | adds one field, changes no number; the snapshot schema tests must still pass | `ipos/export/snapshot.py`; test in `tests/` |
| 5 | **Done 2026-12-10.** `VB-01.prompt.md` is in the run folder's ignore list (`git check-ignore` confirms) | stops an accidental commit of holding names; the file stays on disk | `orchestration/chart-alerts-runs/.gitignore` |

| 6 | **Done 2026-12-12 (F12).** `portfolio.reconciliation` (export vs mapping vs matrix; status OK, MISMATCH, STALE_MAPPING) is built in `build_snapshot` and refreshed on a stored snapshot by `python -m ipos.export.research_block --as-of <date>`; the holdings-with-research page shows it. The Smartbroker PDF parser now stops on an unreadable row ("refusing partial holdings") instead of dropping it or storing value 0. No target, weight or order changed (stored matrix identical before and after). The next weekly run recomputes the matrix itself: `orchestration\machine-a-runs\run.sh` (or the weekly `python -m ipos.run`) writes a snapshot that carries the block. Report html and md do not render the block yet: that needs a small edit in `ipos/report/html.py` and `ipos/export/report.py` (other session's files) | adds a data block and a refusal on unreadable PDF rows; no number moves | `ipos/portfolio/reconcile.py`, `ipos/export/snapshot.py`, `ipos/export/research_block.py`, `ipos/portfolio/research_view.py`, `ipos/etl/portfolio_csv.py`, `tests/test_portfolio_reconcile.py` |

Moved to section 4 (they change a number, a trade output or the behaviour): wiring the contradictions gate (OD-5), relabelling the sector table or changing targets (OD-2), the "Trim X %" wording (OD-8), the unreachable currency banner (F9; deleting or fixing it needs the owner's word on which).

## 7. What to watch out for

- The pages show the 2026-12-04 snapshot, with September prices and broker files that were 70 days old. Re-run the generators with `--snapshot` after a newer snapshot.
- Older documents about Machine B were written by LLM chats and may be wrong. Trust the code and the map.
- Goose sends file contents to the Anthropic API. Never give a run a file with private data it does not need.
- Other sessions hold uncommitted work in this tree. Commit named paths only. The untracked run prompts `VB-00a` to `VB-02` carry no holdings by design; run the pattern grep on each before committing it, and never commit `VB-01.prompt.md`.
- Never let an agent decide an OD item. An agent presents evidence, waits, and records the owner's answer.
- A passing test or a matching page is evidence, not a verdict. The owner's verdict log is the record.

## 8. Verdict log for the owner

Verdict: OK, not OK, or unsure. Leave empty until reviewed.

| Item | What to look at | Verdict | Note |
|---|---|---|---|
| Chapter 1 | Your holdings come in: every holding is read, none missing | | |
| Chapter 2 | Each holding gets labels: group, sector, display name, broker look right | | |
| Chapter 3 | How much risk is allowed (from Machine A): the budget and what it means | | |
| Chapter 4 | The sector view (display only): the sector table and its labels | | |
| Chapter 5 | Splitting the risk budget (risk parity): the stand-in groups and slices | | |
| Chapter 6 | Target and action: target equals slice times budget; the action thresholds | | |
| Chapter 7 | Tickets to place by hand: batch order, limit prices, notes | | |
| F1 | Risk parity over 7 stand-ins, not holdings (proxy-group view in the overview) | | |
| F2 | Sector targets are display only; the two sets disagree | | |
| F3 | Contradictions gate never blocks a purchase | | |
| F4 | Every holding counts as risky; about two thirds goes to cash | | |
| F5 | Inbox combines all broker files; docstring says latest | | |
| F6 | Machine B runs twice; the second result is shown | | |
| F7 | "Trim X %" means points of the portfolio | | |
| F8 | Prices are statement values; no check of purchases against sale proceeds | | |
| F9 | Currency warning banner unreachable | | |
| F10 | `snapshot.json` has no code commit | | |
| F11 | Private data already public (read the exposure list locally) | | |

## 9. Impact of the Machine A sprint (2026-12-11)

Bottom line: B's budget input will move when Machine A's open decisions are answered, and B's volatility input reads the warehouse by a path that no Machine A patch guards. Nothing here is decided or applied. Current Machine A state: [HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md); evidence: [data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md).

**What B consumes from A.**
- The scaled risk budget (base budget times the regime scaler): `overall_info["risk_budget"]` at `ipos/portfolio/action_matrix.py:84,90` and `ipos/portfolio/decision.py:412`; the base budget is echoed at `action_matrix.py:287-288`. On 2026-12-04 it is 26.92 (53.85 times 0.5; [findings.md](docs/machine-a/findings.md) E6b).
- Daily values of 7 stand-in index series (COPPER, DAX, GOLD, NDX, RUT, SPX, WTI): `ipos/portfolio/returns.py:14,75-83` reads `fact_observation` directly and averages `value` over all vintages of each date, with no vintage filter. All 7 are among the 13 series that have a seed file in `data/archive/` ([data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md) finding 10).

**How the seed contamination and the two draft patches change B's inputs** (all measured on warehouse copies, none applied):

| Change | Effect on the budget input | Effect on B's stand-in series |
|---|---|---|
| HVF, holiday-vintage fix ([patch](docs/machine-a/holiday-vintage-fix.patch)) | base 53.85 to 51.75; scaled about 25.9 at an unchanged scaler (arithmetic: 51.75 times 0.5, not run); 239 of 240 historical budgets shift | none: the patch touches only `ipos/transforms/sql/canonical_weekly.sql` and its test (`grep '^diff' docs/machine-a/holiday-vintage-fix.patch`) |
| ARF, archive-replay fix ([patch](docs/machine-a/archive-replay-fix.patch)) | none by itself | later seed replays are stored as `synthetic@`; B's query does not exclude them, so they would still enter its average; the size of any effect is not measured |
| ARQ, move 13 seed files (owner data action) | none | closes the replay path for all 7 stand-ins; stored bad vintages stay |
| E8R, real data for the 9 placeholders (shadow, [MA-19.report.md](orchestration/machine-a-runs/runs-out/MA-19.report.md)) | scaled 26.92 to 23.18; base 53.85 to 46.37 | none |

- Not computed: HVF and real data together (each shadow still contains the other effect). Arithmetic for F4 only (every holding counted risky, cash share equal to 100 minus the budget): 73.1 at 26.92, 74.1 at 25.9, 76.8 at 23.18. These are not B runs.
- Not measured: how far the stored seed vintages change B's volatilities, because B averages across vintages and the bad ones hold 4,895 rows of seed values ([data-integrity-2026-12-11.md](docs/machine-a/data-integrity-2026-12-11.md) finding 3). A read-only comparison on a warehouse copy would settle it; it is a proposal for the owner, not a task started.

**What B should wait for.**
- Machine A's owner answers on HVF, ARF, ARQ and E8R ([04-owner-decisions.md](docs/machine-a/operator/04-owner-decisions.md)), and the review of the 2026-12-11 weekly run. Re-run the two generators with `--snapshot` only after a snapshot that follows those answers, not before.
- OD-4 (what the budget applies to) depends on what Machine A's budget means; the budget has 9 of 22 inputs from placeholders (51% of the base weight, [findings.md](docs/machine-a/findings.md) E5), so settle OD-4 knowing that.
- B1 needs a fresh broker export (OD-7) in any case.

**Register file in git.** `git ls-files data/action_watch_register.json` prints the path: the file is tracked in the public repository (`.gitignore:5` un-ignores it; last commit `6a9e712`). Its content is not quoted here. Machine A's own code states that the `instrument_or_topic` values are free text that can name a holding (`ipos/history/research.py`, `build_deny_list` docstring); weigh this under OD-1.

## Continuation (five fields)

- **Goal:** the owner decides OD-1 first, reviews the walkthrough, supplies a fresh export; B1 runs read-only; each accepted OD becomes one small tested patch. No automated trading.
- **Input:** this file; the walkthrough and overview pages under `data/exports/verify_b/`; the map; [Machine A handover](HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md); `ipos/portfolio/` code.
- **Process and Skills:** Goose runs through `Invoke-GooseRun.ps1`, one at a time, cost reported; direct file inspection with `sed -n` and `grep -n`; `qmd` for search; `apex-governed-authoring` for any governed file; the pattern grep before every commit.
- **Output:** the verdict log filled; OD answers recorded in section 4; the B1 reconciliation (counts in chat, table local); characterization tests and the other section 6 items; per-OD patches.
- **Redraft:** the B1 match count and mismatch list in plain words, shown to the owner before step 5 starts.

## Failure guards

- Do not treat this file as a status report. Re-read the code at the cited lines before acting; line numbers move.
- Do not publish private data. The repository is public.
- Do not record a default as an owner decision.
- Do not start an OD patch before the owner answered the OD.

## Inputs from Machine C (2026-12-11)

Machine C (research cut into typed highlight records) demonstrated 18 records from 3 real sources. Only 7 of the 90 landings reach Machine B: 5 work today and 2 need building (`data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/aggregate.json`, key `counts.landings_by_group_status`). Research changes no order number today: with the real register against an empty one, 0 of 633 staged-order fields differ (`data/private/machine-c/docs/machine-c/evidence/V0_value_trace.md`). Detail: `HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md` sections 6 and 7.2. It replaces the Machine C links elsewhere in this file, which point to the older verification task (now superseded).

| Slot | Status | What it needs |
|---|---|---|
| B2 sector penalty (x0.80) from an OPEN ACTION | EXISTS; fires only if the owner files the view as an OPEN ACTION that maps to one of 6 sectors; a WATCH reaches nothing | owner decisions: sign of the effect on a bullish call; whether a crowding warning may cut a tilt (`ipos/portfolio/decision.py:352-356`) |
| B3 register gate count and rationale | EXISTS, text only | owner decision: whether an OPEN ACTION past its expiry still counts as an active alert |
| B5 dated gate on adds for a named sector | BUILD, 1 record | owner decision on earnings-date pauses; `allow_adds` is one global boolean today (`ipos/portfolio/decision.py:177-206`) |
| B7 research tag on the action row | EXISTS, label only | owner decision on filing a crowding remark as an ACTION |
| B8 research reference on a staged ticket | BUILD, not recommended | tickets stay information only; `ipos/portfolio/order_staging.py:44-65` has no research field |
| B6 instrument target influenced by a sector view | no record lands here; BUILD plus owner policy | your OD-2 (which target set is authoritative) first |

Machine C asks nothing of Machine B before your OD-1 to OD-8 are answered. None of the Machine C decisions listed is answered.
