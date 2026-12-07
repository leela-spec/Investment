---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-CRITICAL-PATH-PAGE-2026-12-07
title: "Critical-path page for IPOS: the research-intake work in one HTML"
description: "Brief for a chat in this repository that builds one critical-path HTML page for the IPOS project (OpenProject #16), checks it with a question-and-answer game, and lands each answer where it belongs."
status: draft
as_of: 2026-12-07
tags: [ipos, critical-path, handover, openproject, qa-game, html]
---

# Critical-path page for IPOS

Start prompt for the new chat: **Open `HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md` from the repository root `C:\GitDev\Investment` and carry it out. I am the owner. Build the draft page first, show it to me, then play the question sheet with me. Write nothing to OpenProject without my word.**

Delegation contract per `EM-09`. The game follows `EM-06` and `EM-06a`; the page follows the Layer 0 critical-path specification. Both live in `apexai-os-meta` and are read-only here (section 2).

**Ground, don't inherit.** Counts, statuses and dates below were read on 2026-12-07. Re-read OpenProject, `PROJECT_STATE.md` and `git log` before you treat any of them as current.

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Write only inside this repository. Never write into `apexai-os-meta` or any other repository; reading them is allowed, copy what you need in.
- Branch: `main` only, direct commits, no feature branches or worktrees. Stage and commit named files only (`git add -- <paths>`); the working tree already holds about 19 unrelated changes, leave them untouched.
- Governing axiom: code computes every number, the language model only narrates. Every number on the page comes from OpenProject, the repository or a command you ran, never from your own estimate, except Gantt bar lengths, which are labelled `[EST]`.
- Scope of the page: project work only. It shows what is built and what is open. It never shows investment views, regimes, stances, order tickets, holdings, amounts, broker or account identifiers, e-mail contents or credentials. `Sources/` is read-only input; never mutate it.
- OpenProject: read first. Every write previews first, needs `--confirmed` and the owner's word for that exact action, and is reread afterwards. Never write PostgreSQL, never use a browser for OpenProject.
- Retrieval: `qmd search "<subject>"` before you re-derive anything. Never `--daemon`.
- Words: a step is never a "phase", an output is never a "chunk". Say "Epic (OP)" for an OpenProject Epic.
- `Explore` and `Plan` subagents see no repo instructions: restate these constraints in their prompt.

## 1. Goal

[P0] One self-contained HTML page shows the IPOS project as a critical path, output first. It has three sections: a Gantt from OpenProject, the critical path, and the residuals. Each step shows its finished output (description, file link, real sample) and, in a highlighted block, what the owner does to get that output, in plain words a non-coder can follow.

Layout: the approved Skill Tree page, "spine and panel". Steps sit on the left joined by connectors; the selected one opens on the right as a nested list: goal, outputs, then each output's fields. Solid connectors are stored OpenProject relations; dashed ones are proposals.

Done first (draft before final): the page rendered from a data file with the real rows of section 3, shown to the owner. The per-step Markdown files come last (section 7).

What exists today (2026-12-07):

| Source | State |
|---|---|
| OpenProject #16 Investment / IPOS | One Epic, #223 "IPOS — Research Intake & Evidence Operations", with nine children #224 to #228 and #230 to #233. Statuses: #224 In progress, #232 In specification, the other seven New. Nothing is dated. |
| Stored relations (recorded in the mapping handover; confirm each by id) | #226 requires #224 (92); #227 follows #226 (93); #233 follows #226 (94) and #231 (95); #232 follows #233 (96); #227 follows #232 (97). No relation on #225, #228 or #230. |
| Repository | `PROJECT_STATE.md` (last updated 2026-11-05) records the macro pipeline, advisor, backtest, portfolio and automation work as done, ADR-003 (Karakeep retired) as ratified and codified on 2026-11-03, and the WEB.DE research poller as operational on 2026-11-05. Treat these as claims to check, not facts. |

## 2. Inputs, ranked

| Rank | Source | Use it for |
|---|---|---|
| 1 | OpenProject project #16, read-only with the `openproject` skill (`node C:\GitDev\agent-skills\skills\openproject\client\opCall.js`) | status, relations, ids. The client's relation list returns only the first page, so read relations by id. |
| 1 | [`PROJECT_STATE.md`](PROJECT_STATE.md) and [`HANDOVER_OPENPROJECT_IPOS_DEPENDENCY_MAPPING.md`](HANDOVER_OPENPROJECT_IPOS_DEPENDENCY_MAPPING.md) | repository evidence per task; the relation record |
| 2 | [`HANDOVER_STAGE_IMPLEMENTATION.md`](HANDOVER_STAGE_IMPLEMENTATION.md) and [`06_modular_pipeline_alignment/00_INDEX.md`](06_modular_pipeline_alignment/00_INDEX.md) | the active execution frontier |
| 2 | `05_blueprint/decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md`, `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md`, `HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md`, `HANDOVER_WEB_DE_EMAIL_INTEGRATION.md` | the outputs of #224, #226, #231 |
| 3 | `orchestration/state.yaml` and `orchestration/work/RI-*.yaml` | history only: `state.yaml` was last updated 2026-09-30 and still names RI-11 as the active packet. See Q5. |
| 4 (read-only, other repository) | `apexai-os-meta/apex-meta/informatics/final/specs/critical-path-layer0/`: `SPEC-LAYER0-CRITICAL-PATH.okf.md` (invariants L0-01 to L0-10, page contract, folder contract) and `wireframes/` (`v1-spine-panel.html`, `common.js`, `shared.css`, `data.js`) | the template. Copy the four wireframe files into `critical-path/visuals/` so the page works offline. Remove the template's `verify` block and write your own. |
| 4 (read-only, other repository) | `apexai-os-meta/apex-meta/informatics/final/specs/execution-modes/qa-decision-matrix.md` and `bake-off.md` | the game format (`EM-06`, `EM-06a`, `EM-07`) |
| 4 (read-only, other repository) | `Leela-Cloud-2026/docs/audits/handovers/2026-12-06-skill-tree-critical-path-qa-verification-handover.md` and `MasterOfArts/Meta/handovers/HANDOVER_CRITICAL_PATH_PAGE_2026-12-06.md` | the same job already briefed twice. Their answers on Epic naming, Output kind carrier, estimates and parallel steps carry over; do not ask them again. If unanswered, use their defaults. |

Ignore: `Sources/`, `Transcript2Knowledge/`, `ExternalAddonsResearch/`, `Investment-karakeep/`, research archives under `05_blueprint/research/`, and old handovers (`For next chat.md`, `Everything from this chat.md`).

## 3. Starting proposal for the steps (the owner decides membership)

Membership is the owner's decision (L0-07). This is a draft to react to. Every row carries its OpenProject id or `no WP`, and shows the OpenProject status verbatim.

| Step | Output | OpenProject | Order (stored in OpenProject) |
|---|---|---|---|
| I1 Karakeep retired | ADR-003 recorded and the Karakeep code deprecated | #224 (In progress) | first |
| I2 Lean document intake | the Docling and Trafilatura ingestion adapter | #226 | requires #224 (solid) |
| I3 E-mail research intake verified | the e-mail fetch and ingestion adapter proven on real messages | #231 | second input to I4 |
| I4 Intake test harness | an end-to-end intake test run | #233 | follows #226 and #231 (solid) |
| I5 Cockpit | the unified operator dashboard and its information architecture | #232 (Feature, In specification) | follows #233 (solid) |
| I6 Weekly digest | the weekly Telegram digest sent | #227 | follows #226 and #232 (solid) |
| Residual | Activepieces probation | #225 | none |
| Residual | operator-clarity and architecture inventory | #228 | none |
| Residual | FRED macro ingestion and schema alignment | #230 | none |
| Done and reusable | macro pipeline, advisor, backtest, portfolio engines, fixture acceptance, scheduler | `no WP` | not on the path; show names only (see Q4) |

Drift candidates to check, not findings: #224 shows In progress while `PROJECT_STATE.md` says ratified and codified; #231 shows New while the poller is recorded as operational on 2026-11-05. DRIFT means OpenProject is not Closed while the files show the work built. A partly built output is not drift. Check each against the code and the logs before you flag it.

## 4. Process

0. **How to talk to the owner.** The owner is not reading tool output. Lead each message with the one thing you need, in plain words, then at most five short lines of findings. Do the checking silently. Do not name client commands, pagination or file internals; say what you found, what it means for the page and what you changed. Ask one thing at a time.
1. **Ground.** Re-read OpenProject #16 (tasks and the six relations, by id) and the files in section 2. Compare each status with the repository evidence. Report a mismatch as a DRIFT row; never fix it silently.
2. **Draft first.** Copy the template, write `data.js` with the rows of section 3, render the page, and show the owner. Check it with headless Chrome (dump the page and count the nodes), not only by reading the data.
3. **Write the owner blocks.** For every output, a numbered "YOU, THE OWNER" block, each step with one to three bullets that say what to open, what to decide and what counts as OK. Explain jargon in place (what Docling, Trafilatura, a fixture and a work package are). The last step names the OpenProject status change.
4. **Verify.** Run the five paths of `L0-10`: Epic (can the owner tell when it is finished), Output (every file link opens and matches its sample), Relation (every solid connector is a stored OpenProject relation), Drift, Reader (a newcomer can follow each bullet). Hand Output, Relation and Drift to a fresh isolated reviewer that does not see this file's recommendations. Do Epic and Reader with the owner. First ask three comprehension questions, each as "clear or unclear?", and reword the page for any "unclear".
5. **Play the sheet** (section 5). One reply sheet, answered by letters; every recommendation is a default accepted by silence. Running persona: the owner in a 20-minute Saturday sync deciding what to show and what to close. Examples use only numbers from this repository and OpenProject.
6. **Land the answers** (section 6) and close out: verify against section 7, commit named files only, return the Continuation.

## 5. Question sheet (seed deck; expand to the stated level)

Reply format: `1B 2A 3A ...`, or silence to accept every default. Expand L2 and L3 questions with a worked example per option on real rows, evidence labelled measured, recorded or inferred, the cost to reverse each option and what would change the recommendation. A fresh reviewer re-scores the `I/E/R` of every L3 question from evidence alone.

**Q1: What a step is when the tracker holds one Epic.** L2 (I75/E70/R25)
- A The single Epic (OP) #223 is the one step; the nine tasks are its outputs. (I55/E70/R15)
- B The tasks of the stored chain are the steps, grouped under a heading "Epic #223"; the page marks them "Task under Epic #223". The Skill Tree page already does this for task groups with no Epic. (I80/E80/R15)
- C Create sub-Epics (intake, test, cockpit) first and use those. (I75/E55/R55)
- Recommendation: B. Notes: A: hides the order that OpenProject already stores between the tasks; C: a bulk write before you have seen the page.

**Q2: Which steps are on the critical path (owner's decision).** L3 (I85/E60/R35)
- A The stored chain I1 to I6, with I3 as the second input to I4; #225, #228 and #230 are residuals. (I85/E70/R20)
- B All nine tasks. (I50/E50/R40)
- C Only I4 onward. (I55/E55/R30)
- Recommendation: A. Reasoning: all six relations recorded for #16 lie inside this chain; the other three tasks have none (confirm by id in step 1). Notes: B: claims an order the tracker does not hold; C: drops the two steps I4 waits for.

**Q3: DRIFT: who closes what the repository shows built?** L2 (I80/E80/R30)
- A You, after you have looked at each one. (I80/E85/R15)
- B An agent, on commit and log evidence. (I65/E65/R50)
- C Leave it until the next reconciliation pass. (I40/E60/R30)
- Recommendation: A. Notes: B: status changes need your word; C: leaves the tracker and the repository disagreeing.

**Q4: Work already built that has no work package** (macro pipeline, advisor, backtest, portfolio engines, fixture acceptance, scheduler). L1 (I65/E70/R20)
- A One collapsed "Done and reusable" group below the residuals, names only, `no WP`. (I65/E80/R10)
- B Put them on the path as finished steps. (I40/E60/R30)
- C Leave them off. (I30/E70/R10)
- Recommendation: A. Notes: B: a finished step does not belong on a path to what is open; C: the page then looks as if the project had only nine tasks.

**Q5: Which file is the progress authority** (`state.yaml` was last updated 2026-09-30; `PROJECT_STATE.md` 2026-11-05; OpenProject mapping 2026-11-07). L1 (I70/E75/R20)
- A OpenProject for status; `PROJECT_STATE.md` for repository evidence; `state.yaml` history only. (I75/E80/R15)
- B `state.yaml`. (I30/E40/R55)
- C `PROJECT_STATE.md` for both. (I50/E60/R35)
- Recommendation: A. Notes: B: stale by two months and names a packet that is no longer active; C: `PROJECT_STATE.md` is prose, so OpenProject would lose the final word on status.

**Q6: What the page covers.** L1 (I65/E70/R20)
- A Building IPOS only (research intake and evidence operations). (I70/E80/R10)
- B Also the weekly run (the Saturday pipeline and the order-ticket gate). (I40/E50/R45)
- C Two pages. (I45/E55/R30)
- Recommendation: A. Notes: B: the weekly run is scheduled and has its own operator gate; mixing it in would put holdings-adjacent steps on a shareable page; C: the weekly run has no open work package.

**Q7: Retire the old plan-control pointer.** L1 (I40/E65/R15)
- A After you accept the page, add a one-line banner to `HANDOVER_INITIAL_PLAN_CONTROL.md` pointing to it. (I45/E70/R10)
- B Never; leave that file untouched. (I30/E80/R5)
- C Move that file to an archive. (I35/E40/R45)
- Recommendation: A. Notes: B: leaves two plausible starting points; C: the file is an audit contract others cite.

## 6. Where each answer lands

| Answers | Owner | How |
|---|---|---|
| Q1, Q2, Q4, Q6 | `critical-path/` | one sub-path file per accepted step; the rest stays a residual |
| Q3 | OpenProject | a status change only on your word, with a comment naming the commit |
| Q5 | `PROJECT_STATE.md` | one line saying which file owns what; update it at the end of the session as that file's rule requires |
| Q7 | `HANDOVER_INITIAL_PLAN_CONTROL.md` | one banner line, after acceptance |
| Any new task or relation | OpenProject | previews under the `openproject` skill's eight-field authoring rule (goal, source authority, input, process, skills, output format, subtasks and critical path, definition of done); `--confirmed` only on your word; order as real `follows` relations |

Record a decision or rule in the file that owns it, not in the page or in this handover.

## 7. Output and definition of done

Output: `critical-path/` with `index.md` (flat OKF frontmatter, one row per file), `visuals/critical-path.html` plus its `data.js`, `common.js` and `shared.css`, and one `sub-paths/<slug>.md` per accepted step (frontmatter with `epic_id` and `critical`; sections Goal, Outputs, Relations, Next action). Status is never stored in those files; it is read from OpenProject.

Done when all of these hold, checked by the independent reviewer and not by a script that only matches strings:

1. The page opens from disk with no network and no link into another repository, and every row of section 3 that you accepted is on it.
2. Every file link opens, and every sample is a real excerpt (otherwise it shows "sample missing"). No holdings, amounts, account identifiers, e-mail contents or credentials appear anywhere on the page.
3. Every solid connector matches an OpenProject relation; every other order is dashed.
4. You answered every question or accepted its default, and each answer is in its section 6 target.
5. No OpenProject write happened without `--confirmed` and a reread.
6. `uv run python scripts/qa_repo.py` was run once at the end. Report any failure that was already there before your change separately from one you introduced.

## Continuation (six fields)

- **Goal:** you work from the page; `Tasks -> Subtasks`: write one worked sub-path file for #226, review it with you, then the rest.
- **Input:** the answered sheet; the Layer 0 folder contract.
- **Process:** output first: goal, outputs, done-when, then tasks.
- **Skills:** `openproject` for previews; none other.
- **Output:** the completed `critical-path/` folder.
- **Redraft:** the #226 sub-path file reviewed with you before the others.
