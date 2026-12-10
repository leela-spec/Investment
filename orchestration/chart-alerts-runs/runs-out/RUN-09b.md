# RUN-09b report

Result: 175 passed / 175 total (no skips; the Postgres tests ran).

## Changes (file:line)

- `orchestration/chart-alerts-runs/RULINGS.md`: new rows RL-17, RL-18, RL-19, RL-20 (between RL-16 and RL-21).
- `ipos/alerts/models.py:16-18` `LINE_KINDS` + `SLOPED_KINDS`, `FIB_KINDS`; `:64-96` `Line.level`, `Line.key`, `Line.kind_text`, `line_key`, `split_key`, `key_order` (identity `(line_id, level)`: int `7` for plain lines, `"7@0.618"` for a sub-line); `:131-132` `StepResult.removed` keys and `out_of_universe`.
- `ipos/alerts/lines.py:28` reads the `options` column; `:34-37` `EXTENSION`/`FIB_DEFAULT_LEVELS`; `:41-42` `DOMAIN_DF5` fib/fibext from p1; `:117` fib keeps draw order; `:124-156` `fib_levels` (reverse flag `options.reverse`, hidden levels, defaults only when `options.levels` is missing) and `fib_price` (C4 formula); `:158-198` `parse_validate` (RL-17 horizontal kinds from any timeframe, RL-19 sloped off 1D -> "redraw on 1D to activate", RL-20 unsupported kind finding, non-universe source/symbol counted silently); `:201-216` `_fib_lines` (one flat sub-line per visible level from the earlier anchor); `:218-250` `diff_snapshot`/`SnapshotDiff` keyed by line key; `:275` `res.out_of_universe`; `:282-312` Postgres `load_active`/`save_snapshot` on `(line_id, COALESCE(level,'NaN'))`.
- `ipos/alerts/schema.sql:19-62` `lines` without PK, `level` column, `lines_identity_idx`, widened kind CHECK, `lines_p2_check`, `lines_level_check` (idempotent: add column, build new identity, drop `lines_pkey`/`lines_check`); `:79-82` `line_state.fib_level`, `line_state_identity_idx`, drop `line_state_pkey`.
- `ipos/alerts/lineeval.py:277` `LineStateRow.fib_level`; `:281-283` columns; `:297-303` `load_states` keyed by line key; `:318` upsert on `(line_id, COALESCE(fib_level,'NaN'))`; `:376,:389` state rows carry `fib_level`; `:395-398` event text `(fib 0.618)`, `subject_id` = `7@0.618` (dedupe key), `source_ref` `lines:7@0.618`; `:441-478` per-key state, skip findings, evaluated/seeded/transitions; `:492-494` check-lines head `line 7@0.618 NVDA fib 0.618`.
- `ipos/alerts/cli.py:30-31` LINES step line prints `out_of_universe=N`.
- `ipos/alerts/events.py`, `digest.py`: unchanged; the sub-line identity reaches `event_id` through `subject_id` and the digest through the event text.
- Tests: `tests/alerts/test_lines.py` (RL-17..RL-20 block at the end, from `ROW7_*` fixture; adjusted `test_replay_excluded_and_other_checks`, `snapshot` helper); `tests/alerts/test_lineeval.py` end (`test_fib_level_touch_gives_one_event_named_fib_0_618`).

Test fixtures: BTCUSDT row 7 prices and the 24 level slots are the real owner values from C4 (anchor times synthetic); the NVDA 1D fib (`300 -> 100`) is synthetic and marked so in the test docstring.

## Tests

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts` -> `175 passed in 20.49s`.
Deviation (known baseline, see RUN-09): without `--with jinja2` collection fails because `tests/conftest.py:92` imports `ipos.export.report`, which needs jinja2; `requirements.txt` has none.
Covered: level prices equal the C4 formula and the C4 worked check (not reversed and reversed); hidden levels skipped; defaults only without `options.levels`; 1h hline/hray/fib/fibext read; 1h trend/ray/extended skipped with one "redraw on 1D to activate" finding each (SYSTEM event id dedupes per drawing and UTC day); non-universe symbol counted and silent; unsupported kinds logged for universe symbols only; snapshot diff by `(line_id, level)`; Postgres migration of an old `lines`/`line_state` table (existing row stays valid, level NULL, idempotent re-apply); one `fib 0.618` touch gives one event, one state row per level, no duplicate on re-run.

## Docker run

`docker compose build ipos-watch`, `init-db` ("schema applied"), `run-once`, `check-lines`, `up -d ipos-watch` all ran; the container is Up and its startup run ended `state=SUPPRESSED failures=-`.

run-once:
```
[PRICE] status=OK failure_ids=- rows=282 updated=23 failed=0 short=0
[LINES] status=OK failure_ids=- lines=6 skipped=0 removed=0 out_of_universe=3
[LINEEVAL] status=OK failure_ids=- evaluated=6 seeded=0 transitions=0 skipped=0 events_inserted=0 events_ignored=0
```

check-lines:
```
line 1 NVDA hline: value 128.5614 on 2026-12-09, state TOUCHED (ABOVE)
line 2 NVDA trend: value 126.9480 on 2026-12-09, state APPROACHING (ABOVE)
line 3 SAP.DE hline: value 191.2878 on 2026-12-09, state APPROACHING (ABOVE)
line 4 SAP.DE trend: value 175.4000 on 2026-12-09, state CLEAR_ABOVE
line 5 ^GDAXI hline: value 25715.5072 on 2026-12-09, state APPROACHING (ABOVE)
line 6 ^GDAXI trend: value 24354.8874 on 2026-12-09, state CLEAR_ABOVE
```

## The owner's three Binance drawings

Rows 7 (fib), 9 and 10 (trend), all `binance:BTCUSDT` on 1h, fall under RL-20: BTCUSDT is not in the universe and the source is not `yahoo`, so TickView drawings 7, 9 and 10 are skipped silently, with no finding and no SYSTEM line. The live LINES step counts them as `out_of_universe=3`. They stay unread until BTCUSDT joins the universe and the owner draws it under a Yahoo symbol; a fib on a universe symbol then yields one sub-line per visible level on any timeframe.

## Notes

- Column naming: `lines.level` (as asked); `line_state.fib_level`, because `line_state.level` already holds the line value (price).
- A fib or fibext with no visible level gives one F-LINES-06 finding ("has no visible level").
- Key format uses 10 significant digits (`7@0.618`, `7@1`); `Line.key` is the plain `line_id` for non-fib lines, so existing ids, tests and events are unchanged.
