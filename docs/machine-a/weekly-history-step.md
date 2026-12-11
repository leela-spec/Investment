---
okf_version: "0.2"
type: Runbook
id: MA-WEEKLY-HISTORY-STEP
title: Machine A weekly history and dashboard step (draft)
status: applied
as_of: 2026-12-10
owner: machine-a
---

# Machine A weekly history and dashboard step (draft)

> Applied 2026-12-11 with `ipos.history.backfill` added as the first module (it writes the `backfill_*` tables). See [history-and-run-2026-12-11.md](history-and-run-2026-12-11.md).

## Bottom line

A ready patch lets the Friday run rebuild the Machine A history and the dashboard by itself. **It is not applied.** The live script `scripts/run_pipeline_automated.ps1` is unchanged, so the 2026-12-11 run behaves exactly as before. Apply it only after that run reads OK or DEGRADED and you agree.

## What the step does

After the weekly pipeline has finished with exit code 0 and the status file `data/exports/automation_status.json` is already written, the script runs four small programs one after another, each with the same `.venv` Python and the `-I` switch:

1. `ipos.history.build` rebuilds the weekly history tables.
2. `ipos.history.research` adds the research history.
3. `ipos.history.rules` adds the advisor rule hits per week.
4. `ipos.history.dashboard` writes `data/exports/machine-a/dashboard.html`.

Each program has a 5-minute limit. For each one, the script writes one line to the console and to the day's log `logs/scheduled/run_YYYY-MM-DD.log`:

- `history step ipos.history.build: ok`
- or `history step ipos.history.build: exit 1: <last error line>`
- or `history step ...: timeout after 300s`

The programs only read the warehouse; they write only under `data/exports/machine-a/`. Nothing here buys, sells or sends an order.

## When to apply

Apply when both are true:

1. The 2026-12-11 Friday run finished and `data/exports/automation_status.json` shows `execution_status` OK or DEGRADED (not FAILED).
2. You agree to let the weekly run rebuild the history and dashboard.

If the Friday run shows FAILED, fix that first. The new step never runs after a failed pipeline.

## Apply

From the repo folder `C:\GitDev\Investment`:

```
git apply --check docs/machine-a/weekly-history-step.patch
git apply docs/machine-a/weekly-history-step.patch
```

The first line only tests; it changes nothing. If it reports a mismatch on Windows, the checkout uses Windows line endings (CRLF). Then run `git apply --ignore-whitespace docs/machine-a/weekly-history-step.patch` instead. Then commit the change like any other.

## Revert

```
git apply -R docs/machine-a/weekly-history-step.patch
```

Use `-R --ignore-whitespace` if the apply needed it. If you already committed the change, `git revert <commit>` also works.

## Check the next Friday

1. Open `data/exports/machine-a/dashboard.html` in Explorer. Its "Date modified" must be the Friday date.
2. Open `logs/scheduled/run_<Friday date>.log` and scroll to the bottom. Four lines starting with `history step` must each end in `ok`.
3. Open `data/exports/automation_status.json`. `execution_status` and `exit_code` must be the same as they would be without the step.

If a line shows `exit`, `timeout` or `error`, the dashboard may be one week old. The weekly run itself is still valid. Revert the patch or ask for a fix.

## Failure guards

- The step runs only when the pipeline already succeeded (`$ExecutionSuccess`). On FAILED it logs "history steps skipped".
- It sits after the status file is written, so it cannot change the status.
- It never touches `$ExitCode`, `$ExecutionSuccess` or the status file, and it has no `exit` command.
- Each program has its own try/catch and a 5-minute limit; a hung program is killed and logged.
- A failure in one program does not stop the next one.
- An outer try/catch catches anything else and logs one line.
- Log rotation and the final "Returning exit code" line run as before.

## Checks made on 2026-12-10

- `git apply --check docs/machine-a/weekly-history-step.patch` passed in the repo.
- The patched script parses with no errors in Windows PowerShell (parse only, nothing executed).
- The programs themselves were not run through the script; the first real test is the Friday after you apply.
- Open point: the patched `-I` flag ignores the working folder and relies on the editable `ipos` install in `.venv` (`_editable_impl_ipos.pth` is present). If a step logs `No module named ipos`, remove `-I` in the patch line `$hp.Arguments`.
