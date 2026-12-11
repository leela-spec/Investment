# Machine A documents (market data to risk budget)

Resume point: [HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md](../../HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md) (the one file a new chat opens). Read first after it: [data-integrity-2026-12-11.md](data-integrity-2026-12-11.md). This page indexes every Machine A file; the status of each layer is in the handover.

| Question | File |
|---|---|
| Where are we and what is next? | [critical-path/index.md](critical-path/index.md), [critical-path.html](critical-path/visuals/critical-path.html) |
| What is Machine A supposed to do? | [spec.md](spec.md) |
| What was checked and what is open? | [findings.md](findings.md) |
| What are the tasks? | [task-spec.md](task-spec.md) |
| Why does the dashboard look the way it is planned? | [dashboard/index.md](dashboard/index.md) |
| Should the playbook rules be added? | [playbook-integration-plan.md](playbook-integration-plan.md), [playbook-value.html](playbook-value.html) |
| Where do "sound" and "bad" begin (D3, undecided)? | [decision-d3-bands.html](decision-d3-bands.html) |
| Deep research for the dashboard | [research-pack/00_PROMPT.md](research-pack/00_PROMPT.md), [research-pack.zip](research-pack.zip) |
| What did earlier dashboard work cover? | [dashboard-prior-research.md](dashboard-prior-research.md) |
| Which series feed which playbook rule and module? | [series-trace.csv](series-trace.csv) |
| How were the numbers computed? | [analysis/README.md](analysis/README.md) |
| Picture of Machine A in one page | [overview.html](overview.html) |
| What really works today, checked against code and data (2026-12-11 reality audit)? | [reality-audit-2026-12-11.md](reality-audit-2026-12-11.md) |
| What changed on 2026-12-11 (HVF applied, seed purged, live run, 17-year backfill) | [history-and-run-2026-12-11.md](history-and-run-2026-12-11.md) |
| What is wrong with some stored weekly values (seed data stored as real data), and which owner actions HVF, ARF and ARQ follow? | [data-integrity-2026-12-11.md](data-integrity-2026-12-11.md) |
| Which 16 owner decisions are open, with one reply template? | [operator/04-owner-decisions.md](operator/04-owner-decisions.md), [operator/owner-decisions.html](operator/owner-decisions.html) |
| How is research and everything else tracked over time (inventory, stories, research tracking spec)? | [operator/index.md](operator/index.md) |
| How does one week and one research e-mail move through Machine A? | [operator/data-flow.html](operator/data-flow.html) |
| Which rules map to which series (126 rules, 22 series)? | [rule-map.md](rule-map.md), [rule-map.csv](rule-map.csv), [rule-map-series.csv](rule-map-series.csv) |
| Do the 9 placeholder series exist at their public source? | [input-availability.md](input-availability.md) |
| What did the dashboard research memo recommend? | [dashboard-research-memo-2026-12-10.md](dashboard-research-memo-2026-12-10.md) |
| Draft patches, NOT applied: holiday vintage (HVF); ARF (archive replay) applied 2026-12-11; not applied: weekly history step, fail-loud | [holiday-vintage-fix.md](holiday-vintage-fix.md), [archive-replay-fix.md](archive-replay-fix.md), [weekly-history-step.md](weekly-history-step.md), [qa-a3-draft.patch](qa-a3-draft.patch) (each `.patch` sits beside its `.md`) |
| Who ran what, at what cost, under which rulings? | [../../orchestration/machine-a-runs/QUEUE.md](../../orchestration/machine-a-runs/QUEUE.md), [RULINGS.md](../../orchestration/machine-a-runs/RULINGS.md), [RUNLOG.md](../../orchestration/machine-a-runs/RUNLOG.md) |
| Saved orchestrator chat of the 2026-12-10/11 sprint | [chat_record.md](../../05_blueprint/research/2026-12-10-machine-a-goose-sprint/chat_record.md) |

## Folders, code and commands

| What | Where | Command (from `C:\GitDev\Investment`) |
|---|---|---|
| History layer (module, regime, budget, series, research, rules, relations, dashboard) | [ipos/history/](../../ipos/history/) | `.venv\Scripts\python.exe -I -m ipos.history.build`, `.research`, `.rules`, `.dashboard` |
| Tests of the history layer | [tests/test_machine_a_history.py](../../tests/test_machine_a_history.py) and four sibling `test_machine_a_*.py` files | `.venv\Scripts\python.exe -I -m pytest tests/test_machine_a_*.py` |
| Critical path (generated) | [critical-path/](critical-path/index.md) | edit `critical-path/_build/cp_data.py`, then `.venv\Scripts\python.exe -I docs\machine-a\critical-path\_build\cp_gen.py` |
| Dashboard reasoning bundle | [dashboard/](dashboard/index.md) | none |
| Analysis scripts behind the numbers | [analysis/](analysis/README.md) | see its README |
| Goose runs | [orchestration/machine-a-runs/](../../orchestration/machine-a-runs/QUEUE.md) | `bash orchestration/machine-a-runs/run.sh <RUN-ID> <MaxTurns>` (from WSL) |

## Local-only outputs (git-ignored; rebuild on demand)

- `data/exports/machine-a/dashboard.html`: the 12-panel offline dashboard.
- `data/exports/machine-a/history/`, `history_real/` (real-data shadow), `history_fixed/` (holiday-fix shadow): CSVs and `manifest.json`.
- `data/exports/machine-a/fred-public/2026-12-10/`: dated copy of the nine public FRED CSVs.
- `data/exports/machine-a/shadow/` and `review/`: warehouse copy and scratch scripts; review screenshots.

## Failure guards

- The repository is public. Do not add account numbers, broker file names, holdings or credentials here.
- Do not treat a default as an owner decision. All 16 decisions on the decision sheet are open.
- Do not apply a draft patch or move a file in `data/archive/` without the owner's answer.
