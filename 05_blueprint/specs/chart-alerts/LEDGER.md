---
okf_version: "0.2"
type: Ledger
id: IPOS-LEDGER-ALERTS-001
title: "Chart alerts: measured state per module"
description: "Measured state of the seven chart-alert modules and the tickview service: built, tested, last real run, evidence level, next proof. Specs hold no state; this file does."
tags: [ipos, ledger, state, chart-alerts]
status: draft
as_of: 2026-12-09
---

# Chart alerts: measured state per module

**Bottom line:** All seven modules and `tickview` are built and ran live in the `ipos-alerts` compose project on 2026-12-09. No Telegram token is set, so no message has left IPOS. Two earlier measurements remain: a Yahoo probe on five symbols and a read-only code review of TickView at commit `8056c2f`. State here carries a date and the command or source that produced it. The specs hold the contract ([index.md](index.md)).

State as of 2026-12-09. Re-measure before relying on any row. Tests column: the `tests/alerts` suite, 153 passed (RUN-05 §1); RUN-05 reports no per-module split.

## Wiring and evidence

| Module | Spec | Built | Tests | Last real run | Evidence level | Next proof |
|---|---|---|---|---|---|---|
| PRICE | [price-feed.md](price-feed.md) | Yes: `ipos/alerts/price.py` | In suite (153) | Live hourly run 19:05Z (run_id `7ebde92c-…`): PRICE DEGRADED; RUN-06 `run-once`: `[PRICE] OK rows=30 updated=3 failed=0` | Recorded-fixture tests and live runs; no stored `1h` probe | Failure ids of the 19:05Z PRICE step, read from the 20:05Z hourly log |
| LINES | [line-source.md](line-source.md) | Yes: `ipos/alerts/lines.py` | In suite (153) | Live 19:05Z run: LINES OK; RUN-06 `run-once`: `[LINES] OK lines=6 skipped=0 removed=0` | Read of the real TickView volume at `user_version` 4 with 6 owner-drawn test lines (RUN-06 Part B) | Run the RUN-06 delete command; the next `run-once` reports the six lines removed (F-LINES-03) |
| LINEEVAL | [line-evaluator.md](line-evaluator.md) | Yes: `ipos/alerts/lineeval.py` | In suite (153) | Live 19:05Z run: LINEEVAL OK; RUN-06 `run-once`: `[LINEEVAL] OK evaluated=6 seeded=6 transitions=0 events_inserted=0` | Trend values for 3 symbols on 3 dates match an independent calculation, 9 of 9 within 0.01 (RUN-06 Part B) | A real state change on a bar writes one `CHART_LINE` event; none observed yet |
| RULES | [rule-evaluator.md](rule-evaluator.md) | Yes: `ipos/alerts/rules.py`; indicators from `TechnicalEngine` (TA-Lib 0.8.4) | In suite (153) | RUN-05 `rules-once`: `[RULES] OK evaluated=12 seeded=12 transitions=0 events_inserted=0`; live 19:05Z run: RULES DEGRADED | Four rules seeded on real bars for 3 symbols; state checked against an independent pandas calculation (RUN-05 §3) | Owner checks 3 lines against the playbook (critical path O4); failure ids of the 19:05Z RULES step |
| EVENTS | [event-store.md](event-store.md) | Yes: `ipos/alerts/events.py`; `events` table with update trigger | In suite (153); insert, trigger and `mark_sent` tests on the shared Postgres (RUN-03c) | Startup run 19:08:50Z (run_id `e0f0cd5a-…`): `DIGEST_DRY_RUN_UNCHANGED events=4`, so 4 unsent rows were read | Unsent-row reads and inserts observed live; the `SYSTEM` context filter is looser than R-EVENTS-09 (`events.py:97-98`) | First `mark_sent` after a real Telegram send (owner token) |
| DIGEST | [digest-sender.md](digest-sender.md) | Yes: `ipos/alerts/digest.py` | In suite (153) | RUN-06 `digest-once`: `status=DRY_RUN events=1 parts_sent=0/1`; startup run 19:08:50Z: `DIGEST_DRY_RUN_UNCHANGED events=4` | Dry-run file written only on new events (RL-12); no Telegram message sent, token empty | Owner sets `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`; one real message, then a re-run sends nothing (critical path O3) |
| OPS | [operations.md](operations.md) | Yes: `ipos/alerts/ops.py`; `ipos-watch` service running | In suite (153) | Startup run 19:08:50Z: `RUN_END job=startup state=SUPPRESSED`; live 19:05Z hourly run recorded `SKIPPED` before the RL-15 change (RUN-08) | Scheduler, lock, heartbeat and start-up checks tested (RUN-04 §1); service `Up` (RUN-05 §4) | Observe `RUN_END job=hourly` with `state=DEGRADED` in the 20:05Z log (RUN-08); backup not built (R-OPS-14, F-OPS-08) |
| `tickview` | [line-source.md](line-source.md) (R-LINES-20 to R-LINES-27), [operations.md](operations.md) | Yes: container `ipos-alerts-tickview-1`, healthy | None run by IPOS; upstream test files not run, no CI (C2 §8) | RUN-06 Part B: container healthy; 6 test drawings present (ids 1 to 6), read by `check-lines` as 6 active lines | Container healthy; 6 test drawings present (RUN-06) | Owner deletes the six test drawings with the RUN-06 command; the next `run-once` reports them removed |

Commands and reports behind the Built, Tests and Last real run columns (run from `C:\GitDev\Investment`; each cited run report holds the output):

- `grep -c "needs_owner_check: false" configs/alert_universe.yaml` returns 21 (RUN-06 Part A; 23 entries before RUN-06).
- `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`: 153 passed (RUN-05 §1). RUN-08 after the RL-15 change: 153 passed, 1 failed (`test_price.py::test_df12_skip_rule_on_real_config`, pre-existing), 154 total.
- `pytest tests/test_m14_technical_engine.py`: 4 passed, unchanged (RUN-05 §1).
- `docker compose ps` in `deploy/chart-alerts` (RUN-05 §4): `ipos-alerts-ipos-watch-1` Up; `ipos-alerts-tickview-1` healthy.
- TickView drawings: `KlineCache.add_drawing` in `ipos-alerts-tickview-1` added 6 test drawings (ids 1 to 6); `check-lines` lists 6 active lines (RUN-06 Part B).

## Measurements

### F1: Yahoo probe, 2026-12-09

| Item | Record |
|---|---|
| Date | 2026-12-09 11:19 UTC ([ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md) F1) |
| Command | Script `C:\Users\gehma\AppData\Local\Temp\claude\5380db6ccb48ef4d\007c511d-58da-4bcd-9118-fcb45d3c3ed6\scratchpad\t0\probe.py` (file time 12:19 local, matches 11:19 UTC). Interpreter: the IPOS venv with `yfinance` 1.7.0, per ASSUMPTIONS F1. The exact invocation line was not recorded. |
| What it ran | `yf.download` for NVDA, SPY, SAP.DE, SIE.DE, ^GDAXI with `period="5d"`, `interval="5m"`, `auto_adjust=False`, `threads=True`; then `interval="1d"` from 2021-01-01 for NVDA and SAP.DE |
| Result (as reported in ASSUMPTIONS F1) | 5 symbols in 1.7 s, no gaps, XETRA 20 minutes behind, daily history back to 2021 |
| Output stored | No. Only the ASSUMPTIONS summary exists; the script is in a session scratch folder, outside Git. |
| Not covered | Interval `1h` (the interval DB7 uses); 40 to 50 symbols; repeated polling over days (ASSUMPTIONS A3); stored bars; `complete` flag behavior |
| Evidence level | Probe only. Re-run from a stored script and keep the printed output before any row relies on it. |

### C2: TickView code review at commit `8056c2f`, 2026-12-09

| Item | Record |
|---|---|
| Date and commit | 2026-12-09; `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` (main, committed 2026-12-07T21:33:06Z) |
| Command | `gh api repos/svopex/TickView/...` and raw file reads, read only; nothing cloned, installed or run. Method and excerpts: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md); saved excerpts in `05_blueprint/research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/tickview-code/` (files 00 to 06) |
| Findings | Python 3.12 or 3.13 only; no Docker, systemd, CI or packaging file; no authentication on the UI; no `--host` option; SQLite `data/tickview.db` in WAL mode, folder set by `TICKVIEW_DATA_DIR`; `drawings` kinds `hline`, `hray`, `trend`, `ray`, `extended`; line math by calendar seconds, not trading days; its Telegram path stays off with an empty `telegram` section (C2 §1 to §6) |
| Unverified (code read only) | Container build, bind address in a container, read-only reads of a live WAL file, drawing-edit pickup, Yahoo load (C2 §8 "Not done") |
| Evidence level | Code read, version-matched to the pinned commit, not run |

## Measured findings

| Module | Finding | Command or source |
|---|---|---|
| RULES, OPS | `pyproject.toml` declares no TA-Lib, `yfinance`, Postgres driver, scheduler or exchange calendar library. The Windows venv holds `ta_lib` 0.7.1 and `yfinance` 1.7.0 undeclared. | `grep -n -i -E "ta-lib\|talib\|yfinance\|psycopg\|exchange\|apscheduler" pyproject.toml` prints nothing (exit 1), 2026-12-09; `ls .venv/Lib/site-packages \| grep -i -E "talib\|ta_lib\|yfinance"` lists both |
| DIGEST | `send_telegram_message` always sends `parse_mode` `Markdown`. | `grep -n "parse_mode" ipos/export/telegram.py` returns line 237, 2026-12-09 |
| RULES | The playbook MA inputs are named `tech_ma_50w` and `tech_ma_200w`, "200-period; weekly". The design brief and the engine assume daily bars. | `grep -n "tech_ma" 03_extract/indicators.jsonl` lines 4 to 6, 2026-12-09 |
| PRICE | The F1 probe used `5m` and `1d`, not `1h`. | Script `probe.py` (path in section F1), read 2026-12-09 |
| all | 2026-12-09 verification V1 + V2: 35 claims checked, 27 verified, 5 contradicted (C04, C09, C14, C20, C24), 3 unverifiable (C12, C21, C23); applied by RUN-02 | `05_blueprint/research/2026-12-07-chart-level-alerting/findings/E1_verification_V1.md`, `E1_verification_V2.md` |

## Failure guard

[P0] Update a row only with a dated command or artifact. A row that says "built" or "verified" without an executed command and a stored output is a claim, not state.
