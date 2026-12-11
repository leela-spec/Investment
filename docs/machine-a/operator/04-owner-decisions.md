---
okf_version: "0.2"
type: Decision
id: MA-OPS-OWNER-DECISIONS
title: "Machine A: owner decision sheet"
description: "One page with every open owner decision for Machine A, each answerable in one line, with its evidence and one reply template."
status: draft
as_of: 2026-12-11
tags: [ipos, machine-a, operator, owner-decisions]
---

# Machine A: owner decision sheet

## Bottom line

- **16 decisions are open and the owner has answered none of them.** Each takes one line; this page lists them with the evidence one click away and one reply template (section 3).
- **Read the [data-integrity note](../data-integrity-2026-12-11.md) first.** It explains in plain words that seed values are stored as real data, which weeks are wrong, and why three new decisions come first: **HVF** (apply the holiday-vintage fix), **ARF** (apply the archive-replay fix), **ARQ** (move 13 seed files out of `data/archive`). They change the numbers you read now or the next Friday runs. All three wait until the 2026-12-11 run is reviewed; the default for each is "do not apply". Nothing is applied.
- **Then answer D3, D5 and MAP.** Together they gate the dashboard axes and band labels (E1, E3, E6) and start the longest chain (E2 to E5 to E7 to E9, about 13 days estimated). D4 is next.
- **Two owner actions are not decisions:** set `FRED_API_KEY` in the Friday task's environment (A1), and keep a weekly copy of two public data files (A3). No Windows command needs a normal PowerShell for these steps (section 4). E8R asks which route gives the 9 placeholder inputs real data; its default is the key as planned. Silence keeps every default; no default counts as a decision.

The same page as a phone-readable file: [owner-decisions.html](owner-decisions.html). The owner has answered none of these as of 2026-12-11.

## 1. Decisions

| ID | Question | Options | Default if silent | Unblocks | Evidence | Reply example |
|---|---|---|---|---|---|---|
| **HVF** | Apply the draft holiday-vintage fix ([holiday-vintage-fix.patch](../holiday-vintage-fix.patch))? It stops the weekly table from taking seed values on holiday Fridays. | **a)** apply after the 2026-12-11 run is reviewed and before 2026-12-25, ideally before the 2026-12-18 run; **b)** apply later; **c)** do not apply (the dashboard keeps marking the 8 weeks). Effect if applied (measured on a warehouse copy): 213 weekly rows in 139 weeks change; latest base budget 53.85 to 51.75; three 2026 weeks move by 13 to 18 points; 239 of 240 historical budgets shift. | do not apply until the 2026-12-11 run is reviewed (hold). Shown as "HVF default, not decided". | trustworthy history and P12 relations; E3 and E6 numbers; ends the hatched artefact weeks | [data-integrity note](../data-integrity-2026-12-11.md), [runbook](../holiday-vintage-fix.md), [MA-25 report](../../../orchestration/machine-a-runs/runs-out/MA-25.report.md), [RM-17, RM-18](../../../orchestration/machine-a-runs/RULINGS.md) | `HVF: apply after review` or `HVF: hold` |
| **ARF** | Apply the draft archive-replay fix ([archive-replay-fix.patch](../archive-replay-fix.patch))? It stops the run from serving seed files as real data when live sources fail. | **a)** apply after the 2026-12-11 run is reviewed (HVF first); **b)** apply later; **c)** do not apply. Effect if applied: no stored number changes; a replay takes the newest archive file; a replayed seed is stored as `synthetic@` and ignored by the weekly table; the run log names replayed series; status values and exit codes are unchanged. | do not apply until the 2026-12-11 run is reviewed (hold). Shown as "ARF default, not decided". | no new bad vintages from code; safe behaviour when FRED fails (with E8R) | [data-integrity note](../data-integrity-2026-12-11.md), [runbook](../archive-replay-fix.md), [MA-27 report](../../../orchestration/machine-a-runs/runs-out/MA-27.report.md), [MA-29 report](../../../orchestration/machine-a-runs/runs-out/MA-29.report.md), [RM-19](../../../orchestration/machine-a-runs/RULINGS.md) | `ARF: apply after review` or `ARF: hold` |
| **ARQ** | Move the 13 non-FRED-only seed files out of `data/archive/` (an owner data action; no code)? | **a)** move after the 2026-12-11 run is reviewed, when no weekly run is in progress (move, do not delete); **b)** later; **c)** leave them. Each of the 13 series has a real archive in another folder (checked 2026-12-11). The 9 FRED-only seed files stay. Effect: no stored number changes; a failed live run can then replay only a real archive file for those 13 series. | do not move until the 2026-12-11 run is reviewed (hold). Shown as "ARQ default, not decided". | closes the replay path for the 13 series without code; second layer under ARF | [data-integrity note](../data-integrity-2026-12-11.md) (finding 15), [MA-27 report, section 4](../../../orchestration/machine-a-runs/runs-out/MA-27.report.md), [RM-19](../../../orchestration/machine-a-runs/RULINGS.md) | `ARQ: move after review` or `ARQ: hold` |
| **D3** | Where do "bad", "neutral" and "sound" begin on the 0-100 scores? | Modules and inputs: **A** 40/60, **B** 35/65, **C** 45/55, **D** 30/70. Combined budget: against its own history (lower and upper quarter, about 46.5 and 56.2) or against the same fixed cut points (then 87% of weeks read neutral). The memo also sketches five bands at 20/40/60/80; the D3 page does not compare it. | A for modules and inputs; budget against its own history. Shown as "D3 default, not decided". | E1, E3, E6; US-13; band shading on P2 and P3 | [D3 page](../decision-d3-bands.html), [register D3](../dashboard/05-decisions.md). Real-data shadow (shadow only, not used): on 2026-12-04 the scaled budget is 23.18 with real data for the 9 placeholders against 26.92 now; the band numbers above rest on the placeholder version ([MA-19 report](../../../orchestration/machine-a-runs/runs-out/MA-19.report.md)) | `D3: A, budget own-history` |
| **D5** | Is time horizontal and score vertical on every view? | yes; or no, with the axes you want | yes (labelled default) | E1, E3, E6; promotes the Slice 1 prototype into the weekly report | [register D5](../dashboard/05-decisions.md), [user stories Q2](02-user-stories.md) | `D5: yes` |
| **MAP** | Do you accept the rule map's counts (E2 is done when the owner has seen them)? | accept; accept with doubts (name rule ids); reject. Counts: 126 rules, 29 cite a seminar rule (14 clean, 13 direction unverified, 2 contradict: R105, R106); buckets A5 B22 C28 D60 U11; 37 can run on the 22 inputs. | none; E2 stays open and E5 does not start | E2 done, then E5, E7, E9 (the longest chain) | [rule-map.md](../rule-map.md), [step E2](../critical-path/sub-paths/e2-map-series-to-playbook-and-rule-sources.md) | `MAP: accept` or `MAP: accept, doubt R105 R106` |
| **D4** | Which dashboard design, free tool and scoring method? | Design **1** decomposition + 8 small multiples (memo recommends), **2** shared-axis overlay + dispersion strip, **3** snapshot + budget ribbon. Tool: **ECharts** (memo top pick) or **Plotly** (runner-up). Method: keep the current equal-weight 22 to 8 to budget scoring (memo's judgment) or name another. | none. The prototype uses Plotly because it is installed, labelled "D4 not decided" (RM-03). | E4 done; E6 (with D3, D5); all views | [memo, top three options](../dashboard-research-memo-2026-12-10.md), [RM-03](../../../orchestration/machine-a-runs/RULINGS.md), [step E4](../critical-path/sub-paths/e4-dashboard-research-and-tool-decision.md) | `D4: design 1, ECharts, keep method` |
| **PH** | How do the 9 placeholder inputs count in cross-module dispersion and the budget line? | **a)** exclude them from dispersion and contradiction callouts and show a live-only budget next to the stored one; **b)** keep all 22 in, hatched. | none recorded. The prototype marks placeholders and draws a dotted live-only line (MA-05 report, RM-11). DD-05 accepts the placeholders for now. | final form of P2, P3, P4 (US-02, US-03, US-05, US-06, US-10) | [memo, questions for the owner](../dashboard-research-memo-2026-12-10.md), [DD-05](../dashboard/05-decisions.md). Real-data shadow (shadow only, not used): a module tilt sign differs in 142 of 156 weeks, and Credit reads 47.4 with placeholders against 13.5 with real data on 2026-12-04 ([MA-19 report](../../../orchestration/machine-a-runs/runs-out/MA-19.report.md)) | `PH: a` |
| **HZ** | Which change horizon governs your weekly sizing for direction marks and contribution bars? | 1 week; 4-8 weeks | none recorded. The prototype shows 1w and 4w (MA-05 report). | stance markers (US-10) and contribution-to-change bars (US-02) | [memo, questions for the owner](../dashboard-research-memo-2026-12-10.md) | `HZ: 4 weeks` |
| **HIST** | Do you accept recomputed history (240 weeks), with 4 weeks flagged where the stored value differs, or only the 11 stored weeks? | **a)** recomputed weeks shown; the 4 differing weeks (2026-07-17, 09-25, 10-02, 11-27) flagged, stored value on hover; **b)** stored weeks only. 7 of 11 stored weeks reproduce exactly; the 4 others differ because later runs overwrote scores. | a) is in use as an orchestrator ruling (RM-10), not an owner decision. Stored rows are never overwritten. | history views US-05, US-23 and the P2 to P4 timelines | [MA-03 parity table](../../../orchestration/machine-a-runs/runs-out/MA-03.report.md), [RM-10](../../../orchestration/machine-a-runs/RULINGS.md) | `HIST: a` |
| **E8R** | How should the 9 series get real data: set the FRED key in the Friday task (planned), or add a no-key public-CSV fallback to the FRED connector (code change after the Friday run, reviewed)? | **a)** key: you set `FRED_API_KEY` in the Friday task (action A1); no code change. **b)** fallback: the connector gets a no-key route to FRED's public CSV; a code change after the Friday run, reviewed, that alters the weekly run. Facts: all 9 series download without a key (9 of 9); the connector stops without one (`ipos/etl/fred.py:24-26`); under either route FRED serves only 3 years of HY_OAS and IG_OAS. | **a)** key, as planned. Shown as "E8R default, not decided". | E8 (real data for the 9 series); the "Numbers trusted" gate (22 of 22 current); E7 (soft); the rerun of the D3 numbers | [input-availability.md](../input-availability.md), [MA-19 report](../../../orchestration/machine-a-runs/runs-out/MA-19.report.md), [RM-15](../../../orchestration/machine-a-runs/RULINGS.md), [step E8](../critical-path/sub-paths/e8-connect-real-data-for-the-9-placeholder.md) | `E8R: a` or `E8R: b` |
| **D2** | Do the playbook rules only annotate the module tilts, or replace them? | annotate only; replace (step E7 also names a blend) | annotate only | E7; US-30, US-31. Register order: ask after the E5 shadow run | [register D2](../dashboard/05-decisions.md), [step E7](../critical-path/sub-paths/e7-playbook-gate-decision.md), [user stories Q5](02-user-stories.md) | `D2: annotate` |
| **D1** | Which seminar indicators join the 22 inputs? | none; or name series (74 rules each lack exactly one input; one added series unlocks them one at a time) | none, keep 22 | E9; US-31; playbook coverage (V3). Register order: ask after the E5 shadow run | [register D1](../dashboard/05-decisions.md), [rule-map.md](../rule-map.md) | `D1: keep 22` |
| **D6** | What severity weights and stance display does the rules module use? | weights low/med/high as 1/2/3 or other numbers; stance shown as three readings or not | 1/2/3; three readings | V9 rules module; US-30. Register order: ask after the E5 shadow run | [register D6](../dashboard/05-decisions.md), [rules view](../dashboard/07-rules-view.md) | `D6: 1/2/3, three readings` |
| **Q3** | Who picks the module and outcome of a research item? | you by hand; code proposes and you confirm | code proposes, you confirm (spec default, not decided) | US-16, US-17, US-22 (Slice 2) | [user stories Q3](02-user-stories.md), [spec O1](03-research-tracking-spec.md) | `Q3: code proposes` |
| **Q4** | How is a watch item closed, and what counts as resolved? | by hand with a date and a reason code; or another rule you state | you close by hand with a date and a code; resolved means you recorded an end, not that the thesis proved right (spec default, not decided) | US-21, US-22 (Slice 2) | [user stories Q4](02-user-stories.md), [spec O2](03-research-tracking-spec.md) | `Q4: by hand, date, code` |

Reply examples show the format only. They do not record an answer. HVF, ARF and ARQ relate to E8R as follows: HVF repairs stored history, ARF and ARQ prevent new seed data, E8R (key or fallback) gives the 9 placeholders real data; they can be answered in any combination, and none is decided ([data-integrity note](../data-integrity-2026-12-11.md)).

**Not on this sheet.** Six smaller items stay at their spec defaults: expiry after N weeks, an OPEN item going straight to RESOLVED, the decision gate and TRIGGERED items, the five resolution codes, `HIGH_PRIORITY_REVIEW`, and Machine C's three answers ([spec, open owner items O3 to O8](03-research-tracking-spec.md)). The memo's extra clause on how strongly the S&P 500 regime label overrides the budget is not listed; the regime scaler review is open as QA-A5 ([handover, residuals](../../../HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md)). Q1, Q2 and Q5 of the user stories are D3, D5 and D2 here.

## 2. Order: which answers unblock the most

HVF, ARF and ARQ come first because they change the numbers you read now or the next Friday runs; the rest of the ranking counts the critical-path steps and Slice 1 to 3 stories that name the answer as a gate, among answers the register allows now. D2, D1 and D6 wait for the E5 shadow run ([register, order of decisions](../dashboard/05-decisions.md)).

| Rank | ID | Gates | Why |
|---|---|---|---|
| 1 | HVF, then ARF, then ARQ | no critical-path step directly; HVF changes the stored weekly values (E3, E6 numbers) | They decide whether seed data stays in the history you read. All three wait for the review of the 2026-12-11 run; HVF has a date (before 2026-12-25). Defaults: do not apply. |
| 2 | D3 | E1, E3, E6, US-13 (4) | Fixes the meaning of the bands on every view. |
| 3 | D5 | E1, E3, E6 (3) | E3 and E6 wait for D3 and D5 together; the handover asks for one reply. |
| 4 | MAP | E2, E5 (2); E7 and E9 follow in the chain | Ties D4 on direct gates. It wins on the critical path: the chain is the longest, about 13 days estimated. D4 only gates E6, which also waits for D3 and D5. |
| 5 | D4 | E4, E6 (2) | Needed before E6 starts. |
| 6 | E8R | E8 (1); the "Numbers trusted" gate | The default route (key) is already planned; answer only if you prefer the no-key fallback. |
| 7 | PH, HZ, HIST | none directly | Fix the final form of the prototype panels; the prototype ships under labelled defaults meanwhile. |
| 8 | D2, D1, D6 | E7, E9, V9; US-30, US-31 | Ask after the E5 shadow run. |
| 9 | Q3, Q4 | US-16, US-17, US-21, US-22 (Slice 2) | Gate no code today: Slice 1 register work is held for the Machine C session (RM-14). |

## 3. Reply template

Copy the block, fill the blanks, send it back.

```text
HVF:  ____   (apply after the 2026-12-11 run is reviewed | hold | later, date)
ARF:  ____   (apply after review | hold | later, date)
ARQ:  ____   (move the 13 files after review | hold | later, date)
D1:   ____   (keep 22 | add: series names)
D2:   ____   (annotate | replace | blend)
D3:   ____   (A | B | C | D | other cut points; budget own-history | budget fixed cut points)
D4:   ____   (design 1 | 2 | 3; ECharts | Plotly; keep method | other)
D5:   ____   (yes | no, axes)
D6:   ____   (weights low/med/high; three readings yes | no)
Q3:   ____   (by hand | code proposes)
Q4:   ____   (by hand, date, code | other rule)
PH:   ____   (a: exclude and live-only budget | b: all 22 hatched)
HZ:   ____   (1 week | 4-8 weeks)
MAP:  ____   (accept | accept, doubt rule ids | reject)
HIST: ____   (a: recomputed, 4 weeks flagged | b: stored weeks only)
E8R:  ____   (a: key in the Friday task | b: no-key public-CSV fallback in the connector)
```

Fill in the lines you can answer and delete the rest. A deleted or blank line keeps its default and stays open. Reply in one message; write no holdings, amounts or account data.

## 4. Owner actions that are not decisions

| ID | Action | Effect | Evidence | Note |
|---|---|---|---|---|
| **A1** | Set `FRED_API_KEY` in the environment the Friday task runs in (about 10 minutes). Do not send the key to anyone or write it in a reply. | Starts E8 by route a): the 9 placeholder inputs become real. After that the agent reruns the D3 numbers. | [step E8](../critical-path/sub-paths/e8-connect-real-data-for-the-9-placeholder.md), [handover, section 3](../../../HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md) | Open: whether the scheduler can see the variable is unknown ([findings E12](../findings.md)). Setting the key fixes the connector, not the data: the data needs no key at its source ([input-availability.md](../input-availability.md)). |
| **A2** | No Windows command needs a normal PowerShell for the Machine A steps on this page. The handover reserves a normal PowerShell for building Windows virtual environments; it names no such command now. | The test environment lacks three packages (`openbb`, `fastparquet`, `exchange_calendars`). Installing them is optional and is yours to run in a normal PowerShell; the handover gives no command. | [handover, binding constraints and residuals](../../../HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md) | Nothing to do for the Friday run on 2026-12-11; the agent checks its status file afterwards. |
| **A3** | Keep a weekly copy of the HY_OAS and IG_OAS public CSV files (FRED serves only a rolling 3-year window of both). | If you do not, every week that FRED drops from the start of the window and no local copy holds is lost for good, and neither the key nor the fallback brings it back. A dated copy of the nine public files from 2026-12-10 exists locally (`data/exports/machine-a/fred-public/2026-12-10/`, git-ignored). No repository script makes a weekly copy today (`grep -rl fredgraph` over `*.py`, `*.ps1`, `*.sh` finds an analysis script and a test). | [input-availability.md](../input-availability.md), [MA-19 report, doubt 1](../../../orchestration/machine-a-runs/runs-out/MA-19.report.md) | Not a decision. The agent can run the copy on request; no schedule exists. |

## Failure guards

- Do not read a default, a reply example or a recommendation as an answer. Only the owner's reply is an answer.
- Do not record an answer until the owner sends it. The agent then writes it into [05-decisions.md](../dashboard/05-decisions.md) with the owner's name and date and regenerates the critical path.
- Do not apply D3, D4 or D5 in a weekly report before the owner answers; the prototype labels them "default, not decided".
- Do not apply `holiday-vintage-fix.patch` or `archive-replay-fix.patch` and do not move any file in `data/archive/` before the owner answers HVF, ARF or ARQ and the 2026-12-11 run is reviewed. A reply example is not an answer.
- Do not use "A 7" from RM-07 for the rule map. [rule-map.md](../rule-map.md) after MA-10 holds the current counts (A5, 29 cited).
- The memo heading promises three questions; the file holds two numbered ones (`sed -n 136,141p docs/machine-a/dashboard-research-memo-2026-12-10.md`). This sheet lists those two as PH and HZ.
- Never put the FRED key, holdings, amounts, e-mail content or account data into a reply or this repository: the repository is public.
