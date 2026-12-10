# RUN-08: terminal-state label of hourly runs

Ruling: RL-15 (`orchestration/chart-alerts-runs/RULINGS.md:29`). Source: `05_blueprint/specs/chart-alerts/FLOWS.md` terminal states.

## Change

| File:line | Change |
|---|---|
| `ipos/alerts/ops.py:256` | Dry run with failure IDs maps to `DEGRADED` (was `SKIPPED`). |
| `ipos/alerts/ops.py:250` | Docstring updated to match the new mapping. |
| `tests/alerts/test_ops.py:125` | Parametrized row `(D("DRY_RUN"), ["F-OPS-09"])` expects `DEGRADED` (was `SKIPPED`). |
| `tests/alerts/test_ops.py:259` | New test `test_dry_run_with_a_failed_step_ends_degraded_not_skipped` (RL-15). |
| `tests/alerts/test_ops.py:308` | Terminal-state sequence: the dry-run hourly with three failed steps expects `DEGRADED`. Aborted-body and overlap-lock expectations unchanged. |
| `orchestration/chart-alerts-runs/RULINGS.md:29` | Row RL-15 appended. |

Note: `test_ops.py:125` and `:308` encoded the old mapping, so they had to change. The task named only one new test; these two edits are the minimum needed to keep the suite consistent with RL-15.

## Pytest

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`

- Baseline before edit: 1 failed, 152 passed (153 total).
- After edit: 1 failed, 153 passed (154 total).
- Failure: `tests/alerts/test_price.py::test_df12_skip_rule_on_real_config`. Pre-existing and unrelated. It asserts the universe has 3 entries (`NVDA`, `SAP.DE`, `^GDAXI`), but `configs/alert_universe.yaml` now has 23. Not fixed here (out of scope).

## Docker

Command: `docker compose build ipos-watch && docker compose up -d ipos-watch && sleep 30 && docker compose logs --tail 6 ipos-watch` in `deploy/chart-alerts`.

Image built: `ipos-alerts/ipos-watch:2026-12-09`. Container `ipos-alerts-ipos-watch-1` recreated and started.

Log lines:

```
ipos-watch-1  | 2026-12-09T19:08:50Z SCHEDULE run_id=- calendars=XETR,XNAS,XNYS rules=on sending=dry-run next_slots=2026-12-09T20:05Z:IN_SESSION:XETR+XNAS+XNYS;... next_heartbeat=2026-12-10T17:00:00+00:00
ipos-watch-1  | 2026-12-09T19:08:50Z UNIVERSE run_id=- detail=universe: 3 entries skipped (needs_owner_check): NBIS, KPTI, NVO
ipos-watch-1  | 2026-12-09T19:08:50Z RUN_START run_id=e0f0cd5a-3567-42cd-b5ff-70800bf2e169 job=startup scheduled_for=- exchanges_due=-
ipos-watch-1  | 2026-12-09T19:08:50Z DIGEST_DRY_RUN_UNCHANGED run_id=e0f0cd5a-3567-42cd-b5ff-70800bf2e169 events=4 file=/app-data/alert-digests/2026-12-09T19-05-00Z.md
ipos-watch-1  | 2026-12-09T19:08:50Z RUN_END run_id=e0f0cd5a-3567-42cd-b5ff-70800bf2e169 job=startup state=SUPPRESSED failures=-
```

The universe line lists NBIS, KPTI and NVO as skipped.

## Not yet observed

- The only run after restart is the startup run (`SUPPRESSED`, unaffected by RL-15).
- The live hourly `DEGRADED` label is not yet observed. The next hourly slot is `2026-12-09T20:05Z`. Check `RUN_END ... job=hourly state=DEGRADED` in the next log tail.

## Adjacent gap (reported, not built)

`terminal_state` cannot tell "all steps failed" from "some steps failed". RL-15 says `SKIPPED` applies when all steps failed. With the change, a dry run where every step fails also yields `DEGRADED`. Non-dry runs with no digest already map to `SUPPRESSED` regardless. A step-level check belongs in a later change.
