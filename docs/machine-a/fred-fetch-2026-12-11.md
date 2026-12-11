# FRED fetch for the 9 FRED-only series, 2026-12-11

Result: all 9 series pulled live from FRED (source tag `fred`, not archive replay, not stale). No series failed.

## Commands run
1. `cp data/warehouse.duckdb data/warehouse.pre-fred-2026-12-11.duckdb` (254,816,256 bytes; did not exist before).
2. The project's own ingest path, `ipos.etl.pull.pull_all` (the function behind `ipos-pull`), called from a scratch
   script (outside the repo) with the registry reduced to the 9 ids, `as_of` = 2026-12-11, `.env` loaded by `ipos.cli._load_dotenv`,
   run as `.venv\Scripts\python.exe -I <script>`. Reason for the subset: plain `ipos-pull` would also replay 13 seed-backed
   series under new real-looking vintages and add new bad vintages. `init_db` (schema/dim_series sync) ran first; no migrations.
   Scoring, aggregation and export did not run. No row was written by hand. The API key was never printed or written.
3. Read-only DuckDB queries before and after (scratch scripts outside the repo).

## Before / after (latest observation; row count = stored rows for the series)
| Series | Before date | Before value | After date | After value | Rows before | Rows after | Added |
|---|---|---|---|---|---|---|---|
| DFF | 2026-07-17 | 4.499 | 2026-12-09 | 3.89 | 2640 | 29100 | 26460 |
| DTWEXBGS | 2026-07-17 | 132.0054 | 2026-12-04 | 124.5892 | 2640 | 7885 | 5245 |
| HY_OAS | 2026-07-17 | 3.8965 | 2026-12-10 | 3.76 | 2640 | 3426 | 786 |
| ICSA | 2026-07-17 | 234813.1962 | 2026-12-05 | 193000 | 2640 | 5767 | 3127 |
| IG_OAS | 2026-07-17 | 0.6933 | 2026-12-10 | 0.97 | 2640 | 3425 | 785 |
| NFCI | 2026-07-17 | -0.014 | 2026-12-04 | -0.422 | 2640 | 5558 | 2918 |
| UMCSENT | 2026-06-26 | 64.872 | 2026-10-01 | 48.0 | 660 | 1338 | 678 |
| WALCL | 2026-07-17 | 7615229.6686 | 2026-12-09 | 6743107 | 2640 | 3892 | 1252 |
| WRESBAL | 2026-07-17 | 3326081.5219 | 2026-12-09 | 2992295 | 2640 | 3892 | 1252 |

Source tag: the table has no source column; the tag is the vintage id. The newest vintage of each series is now `<ID>@2026-12-11`
(real, from FRED; was `<ID>@2026-11-20`, seed-derived). 1,275,107 total rows in `fact_observation` (was 1,232,604); the added 42,503 are
exactly the sum of the Added column (full FRED history for each series). New rows on `@2026-12-11` vintages for any other series: 0.

## Seed data still present
- Old seed rows were not deleted or replaced (the key includes the vintage): 3,630 `synthetic@...` rows remain for these 9 ids
  plus 12 older real-labelled seed vintages per series (newest `@2026-11-20`). The newest vintage is expected to win in the canonical
  weekly table, but the older seed vintages are still stored. Relabelling or deleting them is a separate owner decision (not done).
- `data/archive/`: the 9 seed files `fred/<ID>/2026-07-24.parquet` are untouched (mtime 2026-09-26). The fetch added one
  new file per series, `data/archive/fred/<ID>/2026-12-11.parquet` (git-ignored); it is now the latest replay source.
- The other 13 seed-backed series (8 quote-feed ids and 5 FRED-chain ids) were not fetched and still replay seed data
  on a full run. That includes the 14 bad vintages, which stay in the warehouse.
- UMCSENT is monthly with publication lag; its newest observation is 2026-10-01, which is expected from FRED.

## 14-bad-vintage detection query
Run read-only on `data/warehouse.duckdb` with the exact query from `data-integrity-2026-12-11.md` (finding 18).
Before: 14 rows. After: 14 rows. Count unchanged; no new bad vintage added.

## Not done / untouched
- No git-tracked file edited. No patch (HVF, ARF, ARQ) applied. No full weekly run. The 2026-12-11 weekly scores and risk budget
  are therefore not yet recomputed from the new data; that needs the weekly run (owner call).
- Rollback: restore `data/warehouse.pre-fred-2026-12-11.duckdb` over `data/warehouse.duckdb`.
