---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-ARCHIVE-SUPERSEDED-2026-12-10
title: "Archive everything old and superseded so the repository has one source of truth"
description: "Brief for another AI chat to classify and move old, superseded handovers, packets and root files into archive/, fix every live link in the same change, and leave one current source per subject."
status: draft
as_of: 2026-12-10
tags: [ipos, handover, archive, single-source-of-truth, cleanup]
---

# Archive old and superseded files

Start prompt for a new chat: **Open `HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md` from `C:\GitDev\Investment` and carry it out. I am the owner and not a developer. Show me a classification table first. Move nothing until I answer the batch of questions in section 4. Do not create or change anything in OpenProject.**

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Windows 11. Use `C:\GitDev\Investment\.venv\Scripts\python.exe -I` for Python. The bare `python` is a stub.
- Work on `main`. No branches, no worktrees. Move files with `git mv` so history stays. Commit named paths only (`git add -- <paths>`); never `git add -A`.
- Never delete a file. Never rewrite a file in full; change a link with a minimal edit.
- Other sessions have uncommitted work in this tree (for example `docs/machine-a/`, `docs/machine-c/`, `orchestration/spec-review/`). Leave every path you did not classify untouched. Run `git status --short` first and again at the end.
- `Sources/` and `data/` are read-only. Do not archive them.
- Do not touch OpenProject. No work package, no comment, no relation.
- Governing axiom unchanged: code computes every number, the model only narrates.
- Search first: `qmd search "<name>"`. Never `--daemon`, never `--full`.

## 1. Goal

[P0] After this task, each subject has exactly one current file. Anything old, superseded or no longer relevant sits under `archive/`, indexed in `archive/README.md`. No live document links to an archived file.

Owner's rule, in his words: anything super old, not relevant any more and superseded goes to the archive, so there is one single source of truth.

## 2. Classification rules

Put every candidate in exactly one bucket.

| Bucket | Test | Action |
|---|---|---|
| ACTIVE | still the owner of a current subject, or the job is not finished | keep in place |
| SUPERSEDED | a newer file covers the same subject and says so, or the code or decision it describes was retired | move to `archive/<YYYY-MM-DD>/<original path>` |
| HISTORY | finished task or old research with no current reader | move to `archive/<YYYY-MM-DD>/<original path>` |
| ASK | you cannot tell from the files | list it in the batch of section 4 with a default |

Evidence per file, in the table: the line or commit that shows the bucket (`git log -1 --format=%ad -- <file>`, the status line inside the file, the file that replaces it).

Mandatory live-link step: before moving a file, run `grep -rn "<filename>" --include=*.md --include=*.yaml --include=*.py --include=*.ps1 .` and `qmd search "<filename>"`. Update every live link to the file that replaces it, in the same commit (the files `AGENTS.md`, `PROJECT_STATE.md`, `HANDOVER.md`, `README.md`, `orchestration/state.yaml` and `06_modular_pipeline_alignment/00_INDEX.md` are the main readers).

## 3. Where to look (leads, not verdicts)

The first pass on 2026-12-10 moved nothing, because live index files still name almost every handover. The inventory is in [archive/README.md](archive/README.md). Leads from that pass and from the Machine A work:

| Lead | Why it may be superseded | Check |
|---|---|---|
| `HANDOVER_OPENPROJECT_IPOS_DEPENDENCY_MAPPING.md` | its own status says executed (2026-11-07) | still linked from `PROJECT_STATE.md` |
| `HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md` | the Karakeep parts are replaced by `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md` and ADR-003 | still linked from `AGENTS.md` and `orchestration/state.yaml` |
| `HANDOVER_VERIFY_A_MARKET_MACHINE_2026-12-07.md` | replaced as the Machine A plan by [docs/machine-a/](docs/machine-a/task-spec.md) | confirm with the owner |
| `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md`, `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md` | verification handovers whose Machine A part is now in [docs/machine-a/findings.md](docs/machine-a/findings.md) | confirm with the owner; keep the B and C parts until those are done |
| `HANDOVER_MARKET_ASSESSMENT_TO_REPORT.md` | no live link, but it explains how the weekly assessment works; check whether the Machine A spec replaces it | ASK |
| `HANDOVER_TARGET_PRODUCT_EXECUTION_2026-09-24.md` | oldest handover, linked from `HANDOVER.md` | read and decide |
| `HANDOVER_MACHINE_A_CONTINUATION_2026-12-10.md` | status `superseded` since 2026-12-11; replaced by `HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md` | move with `git mv` only after the live links to it (critical path, operator docs, dashboard bundle, Machine B handover) point to the new file |
| `HANDOVER_INITIAL_PLAN_CONTROL.md` | the critical-path handover proposes a banner, not an archive (its question Q7) | keep; do not archive |
| Root files `For next chat.md`, `Everything from this chat.md` | `PROJECT_STATE.md` says it supersedes `For next chat.md` | candidates |
| Root files `IPOS Blueprint.md`, `IPOS Blueprint Update.md`, `Automated Investment Playbook.md`, `DR Finance Update through elephant in the room.md` | early plans; a sub-agent found `IPOS Blueprint.md` and `Automated Investment Playbook.md` identical | compare with `fc` or `git diff --no-index`; keep one |
| `KARAKEEP_CAPABILITY_MAP.md`, `PROPOSED_INTEGRATION.md`, `POC_RESULTS.md`, `EXECUTIVE_VERDICT.md`, `CURRENT_IPOS_GAP_MAP.md`, `MCDA.json`, `MACHINE_READABLE_DECISION.json`, `MANIFEST.json` | Karakeep is retired (ADR-003); several are one-off decision records | read each |
| `docs/architecture/04_CONSOLIDATED_PIPELINE_ALIGNMENT.md` and `06_modular_pipeline_alignment/spec/04_CONSOLIDATED_PIPELINE_ALIGNMENT.md` | same name in two places | compare; keep one |
| `docs/ipos-notes/IPOS_*.md` and `ipos/IPOS_*.md` | same file names in two places | compare; keep one |
| `orchestration/work/RI-*.yaml`, `orchestration/state.yaml` | `state.yaml` was last updated 2026-09-30 and still names RI-11 active | read before touching; propose, do not move without the owner |

Do not archive: `docs/machine-a/`, `docs/machine-c/`, `docs/ipos-overview/`, `orchestration/spec-review/`, anything dated after 2026-12-08, and the active handovers named in `AGENTS.md` unless the owner says so.

## 4. Process

1. Run `git status --short`. Record the unrelated dirty paths.
2. Build the classification table for the leads above and for any other root file or folder you find (`ls` the repository root and `orchestration/`). Columns: path, subject, bucket, evidence, replacing file, live links found.
3. Show the owner the table. Ask one batch of questions: every ASK row, each with a default that silence accepts. Lead with the one thing you need, in plain words.
4. Move the accepted files with `git mv` into `archive/<YYYY-MM-DD>/<original path>`.
5. Fix every live link in the same edit. Remove nothing from the live files except the link or the line that points to an archived file.
6. Update `archive/README.md`: one row per moved file with reason and replacing file. Keep the existing kept-files table current.
7. Re-index: `qmd update`. Move any QMD collection path that points to a moved folder.
8. Verify (section 5). Commit named paths only, one commit for the moves and links.

## 5. Done when

1. Every moved file is under `archive/`, and `git log --follow` still shows its history.
2. `grep -rn "<moved filename>"` over `*.md`, `*.yaml`, `*.py`, `*.ps1` outside `archive/` returns nothing.
3. `archive/README.md` lists every moved file with a reason and the file that replaces it.
4. Each subject you touched has one current file; say which in the report.
5. `.venv\Scripts\python.exe scripts\qa_repo.py` was run once at the end. Report a failure that existed before your change separately from one you caused.
6. `git status --short` shows no change outside the paths you moved or linked.

## Continuation (six fields)

- **Goal:** one source of truth per subject; superseded and finished files archived with their links fixed.
- **Input:** this file; [archive/README.md](archive/README.md); `PROJECT_STATE.md`; `AGENTS.md`; `orchestration/state.yaml`.
- **Process and Skills:** direct inspection, `git`, `qmd`; no skill required.
- **Output:** the classification table shown to the owner, the moved files, the updated `archive/README.md`, one commit.
- **Redraft:** the table for the first five leads, shown before anything moves.
