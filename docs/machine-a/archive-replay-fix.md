---
okf_version: "0.2"
type: Runbook
id: MA-ARCHIVE-REPLAY-FIX
title: Archive replay serves seed data as real - fix (applied 2026-12-11)
status: applied
as_of: 2026-12-11
owner: machine-a
---

# Archive replay serves seed data as real - fix (applied 2026-12-11)

Patch file: `docs/machine-a/archive-replay-fix.patch` (6 files: 5 in `ipos/`, 1 new test file). Nothing in `ipos/`, `scripts/`, `configs/`, `tests/` was changed in the working tree. The patch was built and tested on a temp copy.

## Bottom line (for the owner)

- **The problem (MA-27).** When every live source of a series fails, the run replays an archive file. It took the first source in the registry chain that has any file. For 22 series that file is a synthetic seed (`data/archive/{fred,stooq}/<ID>/2026-07-24.parquet`), and the replay was stored as a real vintage `<ID>@<as_of>`. It wrote `<ID>@2026-10-02` (22 series) and `T10Y3M@2026-11-27`, and it can happen on any normal Friday.
- **The fix, three changes.**
  - **A. Newest file wins.** A replay now takes the newest archive file across the whole source chain, not the first source's file. `ustreasury/T10Y3M/2026-11-20.parquet` now beats `fred/T10Y3M/2026-07-24.parquet`.
  - **B. Seed guard.** A replay that equals the synthetic seed is stored as `synthetic@<ID>@<as_of>`. The canonical SQL already ignores `synthetic@` vintages on real runs, so a replayed seed can no longer become a weekly value. The rows are still kept.
  - **C. Status line.** The run now names replayed series outside the known nine (`replayed archive: [...]`) and lists every seed replay (`seed replay: [...]`) in the pull row of `run_log` and in the CLI output. Status values and exit codes are unchanged.
- **What it does to the 9 FRED-only series.** After the patch, a missing FRED key no longer produces "real" values for them. But the nine keep being served until their *old* real-labelled seed vintages are relabelled; the patch alone does not touch stored history. Once relabelled (done only on a copy), the nine disappear from the weekly table and the run keeps working with 13 series and 5 modules. The risk budget moves by -0.65 in the latest week (26.92 to 26.27), and the confidence figure jumps from 69 to 87 because the stale series drop out. See "Consequence for the 9 series".
- **Tests.** 12 new tests, all pass after; before the patch the test file cannot import, and with the missing names stubbed 9 of the 12 fail on behaviour (the other 3 guard unchanged behaviour: tie order, single-source replay, no archive). 56 existing tests in the touched areas: identical result before and after. Full suite on the temp copy (`tests/alerts` excluded: `exchange_calendars` not installed): 402 passed / 13 failed before, 413 passed / 13 failed after, the same 13 failures (pre-existing, environment-dependent; not diagnosed here).
- **Applied 2026-12-11.** Code commit 085976a; 21 tests pass (12 new + etl, failsafe, canonical); MA-27 detection query returns 14. Original draft note: the warehouse and archive were not written (sha256 and mtime of `data/warehouse.duckdb` identical at start and end of the draft work).

## What each change does

| Change | File | Behaviour | Test (`tests/test_archive_replay.py`) |
|---|---|---|---|
| A | `ipos/etl/base.py`: new `archive_latest_across(entry)`, `run_fallback` uses it, `archive_latest` unchanged in behaviour | candidates = every `*.parquet` of every source of the chain; sort by file-name stem (the pull date) descending, ties by chain position; first non-empty file wins | `test_replay_prefers_newest_file_across_sources` (fred 2026-07-24 vs ustreasury 2026-11-20 -> the 11-20 file), `test_replay_tie_goes_to_chain_order`, `test_replay_older_first_source_only_still_replays`, `test_replay_without_any_archive_is_empty_errored` |
| B | `ipos/etl/fixtures.py`: `frame_equals_seed(entry, df, tol=1e-9)`; `ipos/etl/pull.py`: `SeriesPullReport.seed_replay`, prefix `synthetic@` when `from_archive` and frame equals `generate_series(entry)` | the check runs only for archive replays; live pulls keep their real vintage; `report.synthetic` stays false (that flag still means `--seed-offline`) | `test_frame_equals_seed`, `test_replayed_seed_is_stored_synthetic_replayed_real_keeps_real_vintage`, `test_live_pull_equal_to_seed_is_not_relabelled`, `test_recency_plus_guard_real_newer_archive_is_not_seed` |
| C | `ipos/run.py`: `FRED_ONLY_NINE`, `replay_summary(reports)`, `pull_status_detail(...)`, `RunResult.replayed` and `.seed_replay`; `ipos/cli.py`: two extra print lines in `ipos-weekly` | `replayed` = `from_archive` and not in the nine; `seed_replay` = every seed replay (including the nine); the `run_log` pull detail becomes `missing=[] stale=[...] replayed archive: [...] seed replay: [...]` (the last two only when non-empty) | `test_known_nine_matches_documented_placeholders`, `test_replay_summary_separates_known_nine_from_the_rest`, `test_pull_status_detail_wording`, `test_weekly_run_all_dead_reports_replays_and_keeps_degraded_status` (full `run_weekly`, all connectors dead: status `DEGRADED`, no `FAILED_ATTEMPT`, T10Y3M named as replayed and not as seed) |

Exit-code rules are untouched: `FAILED_ATTEMPT` still needs a series with zero rows (`ipos/run.py` critical_missing). A seed replay has rows, so a critical series such as `HY_OAS` does not fail the run.

Interaction with existing code (read, not changed): `ipos/history/build.py` `detect_placeholder_history` derives placeholder series from `synthetic@` vintages. A seed replay stored as `synthetic@` has seed values, so it matches that logic. `ipos/export/snapshot.py` sets `synthetic_data` only when the *current week's canonical* row has a `synthetic@` vintage; canonical excludes those on real runs, so the flag stays false.

## Consequence for the 9 series (read from the code, computed on a copy)

**Code path (fact).**

1. Pull: the nine still replay their seed file every week (no FRED key, no other archive). B stores it as `synthetic@<ID>@<as_of>`. The report has rows, so the series is "stale", not "missing". `HY_OAS` is critical, but only a zero-row series counts as critical-missing, so the run does not fail. Status stays `DEGRADED` (as today).
2. Canonical (`canonical_weekly.sql`): `synthetic@` rows are excluded on a real run. A series whose only vintages are synthetic gets no `fact_weekly` rows.
3. Compute (`ipos/transforms/run.py` `compute`): it scores only series present in `fact_weekly`. No weekly rows means no `fact_score` rows. The run does not skip the week and does not abort.
4. Aggregate (`ipos/aggregate/modules.py`): module score = weighted mean over the module's scored members; a module without any scored member is dropped; the risk budget is renormalised over the remaining modules (`covered`, equal weights 0.125 each).

**Important: B alone does not change the stored nine.** The warehouse already holds real-labelled seed vintages for the nine (MA-27: 22 vintages `@2026-10-02`, plus the earlier weekly ones). Canonical keeps serving them. The nine drop out only after those vintages are relabelled `synthetic@` (or purged) **and** their `fact_weekly` rows are deleted (`build_canonical` only does INSERT OR REPLACE and never deletes old weekly rows). That is an owner action on the live warehouse and is not part of this patch.

**Computed on a copy** (`data/exports/machine-a/shadow/warehouse_seedguard.duckdb`, a copy of the 2026-12-05 warehouse; scripts `ma29_seedguard.py`, `ma29_snapshot.py`, `ma29_detect.py` in the same folder). Steps: verify that every non-synthetic row of the nine equals the seed (9 of 9 series: yes, 220 rows each, UMCSENT 55); relabel those vintages `synthetic@`; delete the nine's `fact_weekly` rows; rerun canonical, compute, regime and aggregate for the 10 stored weeks 2026-09-25 .. 2026-12-04. The baseline is the same copy before relabelling. Both sides use the unpatched canonical SQL (holiday fix not applied).

| Item | Before | After relabel |
|---|---|---|
| Series scored on 2026-12-04 | 22 | 13 (COPPER DAX DGS10 EURUSD GOLD NDX RUT SPX T10Y2Y T10Y3M US10Y_STOOQ VIXCLS WTI) |
| Modules in the budget | 8 | 5 (Credit, Fundamentals, Liquidity dropped; each remaining module weight 0.125 -> 0.2) |
| Risk budget 2026-12-04 (regime-scaled) | 26.92 | 26.27 (-0.65) |
| Base budget 2026-12-04 | 53.85 | 52.54 |
| Overall confidence 2026-12-04 | 69.09 | 86.74 |
| FX module / RatesLiquidity module | 41.03 / 28.00 | 51.92 / 10.67 (DTWEXBGS and DFF removed) |
| Risk budget over the 10 stored weeks | - | weekly difference between -0.65 and +1.82 |
| `build_snapshot` + `validate` on the copy | - | pass; 13 indicators; `degraded` true, `synthetic_data` false |

**Does it change the budget? Yes, a little, and it changes what the budget means.** The latest week moves by -0.65 points; the largest move over the 10 weeks is +1.82 (2026-09-25). Five modules carry the whole budget instead of eight. The confidence jumps by about 18 points because the average runs over the remaining (fresh) series only; nothing in the aggregate penalises the missing coverage. Read the higher confidence as a side effect, not as better information. `HY_OAS` and `IG_OAS` (credit) are not in the snapshot any more; I did not check rules or alerts that read them.

**Limits.** The shadow ran the budget chain and the snapshot build, not a full `run_weekly` on the copy. Pull-stage behaviour is covered by the end-to-end unit test with a tmp archive.

## Order relative to `holiday-vintage-fix.patch`

- **No requirement either way.** The two patches touch different files: holiday = `ipos/transforms/sql/canonical_weekly.sql` + `tests/test_canonical_holiday_vintage.py`; this patch = `ipos/cli.py`, `ipos/etl/{base,fixtures,pull}.py`, `ipos/run.py`, `tests/test_archive_replay.py`. No overlapping hunks.
- **No conflict.** On a temp copy of the working tree: `git apply --check holiday` passed, `git apply holiday` applied, `git apply --check archive-replay` passed, `git apply archive-replay` applied. The reverse order also passed. After both, `tests/test_archive_replay.py`, `test_canonical_holiday_vintage.py`, `test_canonical.py`, `test_etl.py`, `test_failsafe.py`: 23 passed.
- **Recommended order: holiday first, then this one.** The holiday fix repairs the weekly values already damaged by the stored bad vintages. This patch stops new ones. They do not substitute for each other: the holiday fix does not stop a new bad vintage; this patch does not repair the 14 stored ones.
- **Shared dependency (existing code, no patch needed):** canonical already excludes `synthetic@` on real runs. B relies on that rule; the holiday patch keeps it (`cand` CTE).

## Apply and revert

Apply (from `C:\GitDev\Investment`, on `main`; the working tree has other uncommitted changes, which this patch does not touch):

```
git apply --check docs/machine-a/archive-replay-fix.patch
git apply docs/machine-a/archive-replay-fix.patch
```

Revert (undoes the 5 edits and deletes the new test file):

```
git apply -R docs/machine-a/archive-replay-fix.patch
```

Apply before a Friday run that could be offline. If the holiday patch is also wanted, apply it first (see above).

## Checks after applying

1. Tests: `.venv\Scripts\python.exe -I -m pytest tests/test_archive_replay.py tests/test_etl.py tests/test_failsafe.py tests/test_canonical.py -q` (expect all pass). Reference result on the temp copy: 12 new tests pass; the 56 selected existing tests pass before and after; full suite 13 failures before and after (identical list, outside this change).
2. MA-27 detection query (read-only; new rows mean a new bad vintage). On a patched run the replayed seeds are `synthetic@`, so the query's `NOT LIKE 'synthetic@%'` filter excludes them:

```sql
SELECT vintage_id FROM fact_observation
WHERE vintage_id NOT LIKE 'synthetic@%'
  AND split_part(vintage_id,'@',1) NOT IN
      ('DFF','DTWEXBGS','HY_OAS','ICSA','IG_OAS','NFCI','UMCSENT','WALCL','WRESBAL')
GROUP BY vintage_id
HAVING max(obs_date) <= DATE '2026-07-17'
   AND try_cast(right(vintage_id,10) AS DATE) > DATE '2026-07-24';
```

   Expected: 14 rows (the stored `@2026-10-02` x13 and `T10Y3M@2026-11-27`), checked on the copy. The count must stay 14 after later runs. The query does not find the stored vintages of the nine (they are excluded by its NOT IN list); use the `run_log` line in check 3 for them.
3. After the next scheduled run: `SELECT detail FROM run_log WHERE stage='pull' ORDER BY as_of_date DESC LIMIT 1;` must show `seed replay: [` with the nine (and `replayed archive: [` only if a series outside the nine replayed). `SELECT count(*) FROM fact_observation WHERE vintage_id = 'synthetic@DFF@<as_of>'` should be 220 on a run with no FRED key (UMCSENT 55).
4. `git status --short` must show the 5 `ipos/` files and `tests/test_archive_replay.py` as the only additions from this patch.

## Owner data-hygiene option (described, not done)

Move the 13 seed files of series that have a real archive in another source out of `data/archive/` (for example into `data/archive_quarantine/`; `data/` is git-ignored):

- `data/archive/fred/{T10Y2Y,T10Y3M,DGS10,VIXCLS,WTI}/2026-07-24.parquet` (5)
- `data/archive/stooq/{COPPER,DAX,EURUSD,GOLD,NDX,RUT,SPX,US10Y_STOOQ}/2026-07-24.parquet` (8)

Leave the 9 FRED-only files (`fred/{DFF,DTWEXBGS,HY_OAS,ICSA,IG_OAS,NFCI,UMCSENT,WALCL,WRESBAL}`) until the FRED-key decision. With change A this move is a second safeguard, not a requirement: a real newer file already wins. It matters only for a series whose real source never archived anything, or where a real file and a seed file share a date. It also removes the path by which a test or script that wrote with `pull_date` 2026-07-24 could recontaminate the replay.

## Failure guards

- **G1 Seed match is exact.** B needs the same dates and values (1e-9) as `generate_series`. A seed file with a different window (shorter or longer) is not detected and would still be stored as real. The MA-27 detection query remains the backstop; check 2 above.
- **G2 File-name date decides A.** The recency key is the file-name stem. A mistyped future name (for example `2099-01-01.parquet`) would win. Archive files are written only by `archive_write` with ISO pull dates; no other writer is known.
- **G3 Unchanged history.** B does not fix stored vintages. Until the owner relabels or purges the nine's old vintages (and deletes their `fact_weekly` rows), the nine stay in the budget as before.
- **G4 `FRED_ONLY_NINE` is a fixed list** (same members as `ipos.history.build.DOCUMENTED_PLACEHOLDERS`; a test asserts equality). After a FRED key arrives and the nine go live, update both lists; otherwise a replay of one of them is not named in `replayed archive`.
- **G5 Corrupt archive file.** A raises on an unreadable newest file, as the old code did for the newest file of the first source. Behaviour in that case is unchanged (not hardened by this patch).
- **G6 `run_log` detail format** gains two optional fragments. No code in `ipos/` or `scripts/` parses it (grep of `stale=` and `missing=`: only `ipos/run.py` writes it).
- **G7 Test side effects.** The new end-to-end test uses a tmp archive and a tmp database, and the same `EXPORTS_DIR` patching as `tests/test_failsafe.py`. Like that test it does not patch the other export writers; on the temp copy it left no file besides an empty `data/inbox/` directory.
