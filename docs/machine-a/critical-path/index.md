---
okf_version: "0.2"
title: "Machine A critical path bundle"
description: "Routes to the Machine A critical path: the meta path, one file per step and the page."
tags: [ipos, machine-a, critical-path, index]
---

# Machine A critical path

Start with the page, then the meta path. The step files hold the detail.

## Critical rules

- [P0] Every step starts from its finished output, written before its tasks.
- [P0] Order is proposed until it exists as an OpenProject relation.
- [P0] No percent complete. A step is done when its evidence exists.

## Files

| What | File |
|---|---|
| The page: Gantt, lines, step panels, residuals | [critical-path.html](visuals/critical-path.html) |
| Position, step table, gates, deviations | [META-CRITICAL-PATH.okf.md](META-CRITICAL-PATH.okf.md) |
| Dependency graph for Markdown preview | [critical-path.mmd](visuals/critical-path.mmd) |
| E1 Decide axes and bands | [e1](sub-paths/e1-decide-axes-and-bands.md) |
| E2 Map series to playbook and rule sources | [e2](sub-paths/e2-map-series-to-playbook-and-rule-sources.md) |
| E3 Module history and per-module blocks | [e3](sub-paths/e3-module-history-and-per-module-blocks.md) |
| E4 Dashboard research and tool decision | [e4](sub-paths/e4-dashboard-research-and-tool-decision.md) |
| E5 Rules shadow run and rules module | [e5](sub-paths/e5-rules-shadow-run-and-rules-module.md) |
| E6 Dashboard prototype on stored history | [e6](sub-paths/e6-dashboard-prototype-on-stored-history.md) |
| E7 Playbook gate decision | [e7](sub-paths/e7-playbook-gate-decision.md) |
| E8 Connect real data for the 9 placeholder series | [e8](sub-paths/e8-connect-real-data-for-the-9-placeholder.md) |
| E9 Widen the inputs with the seminar's own indicators | [e9](sub-paths/e9-widen-the-inputs-with-the-seminar-s-own.md) |

Related: [task-spec.md](../task-spec.md), [dashboard bundle](../dashboard/index.md), [operator bundle and owner decision sheet](../operator/index.md).

## Failure guards

- Do not edit a step file by hand when the page data changed. Edit `_build/cp_data.py` and run `.venv/Scripts/python.exe docs/machine-a/critical-path/_build/cp_gen.py`. It rewrites the page, the meta path and the step files.
- Do not mark a step done without its evidence.
