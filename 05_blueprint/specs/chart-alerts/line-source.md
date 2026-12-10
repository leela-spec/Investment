---
type: Specification
id: IPOS-SPEC-ALERT-LINES-001
title: "LINES: TickView drawing tool and line reader"
description: "Runs TickView as the owner's drawing tool, reads its SQLite drawings read-only, and writes Line records to Postgres table lines."
tags: [ipos, spec, chart-alerts, lines, tickview]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-LINEEVAL-001]
---

# LINES: TickView drawing tool and line reader

**Bottom line:** The owner draws lines in the `tickview` service. LINES reads the `drawings` table read-only each run, validates the schema against the pinned TickView commit, and hands `Line` records to LINEEVAL. LINES never writes to TickView and never uses TickView alerts.

## 1. Requirements [P0]

- **R-LINES-01** [P0] When OPS triggers a run (E12), LINES MUST read all line drawings from the TickView SQLite file (E03) and write the `Line` snapshot to `lines`.
- **R-LINES-02** [P0] LINES MUST open the file read-only with a `file:` URI and `mode=ro`, MUST NOT write to it, and MUST NOT use `immutable=1` because TickView keeps writing.
- **R-LINES-03** [P0] At start-up and at the start of every run, LINES MUST run `PRAGMA table_info(drawings)` and MUST abort the read with F-LINES-02 if a required column is missing.
- **R-LINES-04** [P0] LINES MUST select explicit columns and MUST NOT use `SELECT *` ([C2 §2]: ALTER-based migrations, `layout` added 2026-12-02).
- **R-LINES-05** [P0] LINES MUST read drawings of all saved layouts, MUST exclude `source` values starting with `replay-`, and MUST accept only `source = 'yahoo'` ([C2 §2], [C2 §7]). Other `source` values are reported as skipped (F-LINES-06); `replay-` rows are excluded silently (RULINGS RL-05; RUN-03b #6).
- **R-LINES-06** [P0] LINES MUST accept only kinds `hline`, `hray`, `trend`, `ray`, `extended` ([C2 §2]) and MUST report every other kind as skipped (F-LINES-06).
- **R-LINES-07** [P0] LINES MUST skip and report a drawing that is unusable: symbol not in the universe, `points` not valid JSON, fewer points than the kind needs, non-finite price, or equal anchor times on a sloped kind (F-LINES-06).
- **R-LINES-08** [P0] If a line was active in the previous snapshot and is absent now, then LINES MUST set `removed_at`, MUST report one removal per symbol (F-LINES-03) and MUST NOT silently drop it. This rule does not apply when the whole read is empty (R-LINES-09).
- **R-LINES-09** [P0] If the whole read returns zero rows while the previous snapshot had active lines, then LINES MUST keep the previous snapshot unchanged (F-LINES-05).
- **R-LINES-10** [P1] LINES MUST accept `hline` from any `timeframe` and MUST accept every other kind only from `timeframe` = `daily_timeframe_value`; other combinations are skipped (F-LINES-06).
- **R-LINES-11** [P1] LINES MUST close the SQLite connection at the end of every run and MUST run the read as one short transaction.
- **R-LINES-12** [P1] LINES MUST NOT read or write the TickView tables `alerts` and `alert_log`; TickView alerts are unused.
- **R-LINES-13** [P0] LINES MUST NOT attach order, holdings or broker data to a `Line`.

### `tickview` service requirements [P0]

- **R-LINES-20** [P0] The `tickview` image MUST be built from TickView commit `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` on a Python 3.12 base ([DB4]; TickView supports Python 3.12 and 3.13 only, [C2 §1]). TickView ships no Dockerfile, so the repo MUST carry one. The image MUST install from a constraints file produced by `uv pip compile`, which pins the transitive versions (`yfinance>=0.2` and `nicegui<5` are open ranges that drift at each rebuild).
- **R-LINES-21** [P0] The service MUST start with `python main.py --port 8095` and MUST NOT use `--native` or `--open` ([C2 §1]).
- **R-LINES-22** [P0] Compose MUST publish only `127.0.0.1:8095:8095`. TickView has no authentication and no `--host` option, so loopback is the only protection ([C2 §6]).
- **R-LINES-23** [P0] `TICKVIEW_DATA_DIR` MUST point to a named volume mounted read-write in `tickview` and read-only in `ipos-watch` ([DB5]; env name [C2 §2]).
- **R-LINES-24** [P0] The `tickview` container MUST have no `config.yaml` `telegram` section and no Telegram token, so TickView sends no message ([C2 §4]).
- **R-LINES-25** [P0] The owner MUST NOT create alerts in TickView. The alert engine stays idle with zero active alerts ([C2 §3]: one stream task per active alert).
- **R-LINES-26** [P1] The service MUST use `restart: unless-stopped` and a healthcheck on the UI port ([C3 §1] convention). The service MUST NOT be pinned to `latest`.
- **R-LINES-27** [P1] A TickView version change MUST update `tickview_commit` and the expected schema in section 8 in the same change.

## 2. Input contract [P0]

Source: TickView SQLite `drawings` ([C2 §2], [SRC02]).

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `id` | integer | AUTOINCREMENT key | `drawings.id` | sample missing |
| `source` | text | provider name | `drawings.source` | `yahoo` |
| `symbol` | text | upper-case Yahoo ticker | `drawings.symbol` | `SAP.DE` |
| `timeframe` | text | chart timeframe at creation | `drawings.timeframe` | `1D` (RULINGS RL-03) |
| `kind` | text | line kind | `drawings.kind` | `trend` |
| `points` | text (JSON) | `[{"time": UTC seconds, "price": float}]` | `drawings.points` | sample missing |
| `layout` | text | saved layout id | `drawings.layout` | sample missing |
| `color`, `text` | text, nullable | UI color, label | `drawings.color`, `drawings.text` | sample missing |

Anchors are snapped to existing chart bars by TickView ([C2 §3], [SRC06] `snapPoint`).

## 3. Output contract [P0]

`Line` is owned here. Table `lines`. Key: `line_id`. Idempotent: yes (upsert per run). Max age: `lines_max_age` (section 8); LINEEVAL treats a `Line` with older `read_at` as stale (F-LINES-01).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `line_id` | integer | TickView drawing id | `drawings.id` | sample missing |
| `symbol` | text | Yahoo ticker | upper-cased `drawings.symbol`; matches `UniverseEntry.symbol` | `SAP.DE` |
| `kind` | text | one of five kinds | `drawings.kind` | `hline` |
| `p1_time_utc`, `p1_price` | timestamptz, numeric | UTC, linear price | `points[0]`, sorted so `p1_time <= p2_time` | sample missing |
| `p2_time_utc`, `p2_price` | timestamptz, numeric, null for `hline`, `hray` | same | `points[1]` | null |
| `extension` | text | `FLAT_ALL`, `FLAT_FROM_P1`, `SLOPED_ALL` | table below | `SLOPED_ALL` |
| `timeframe`, `layout` | text | as stored | `drawings` | sample missing |
| `label`, `color` | text, nullable | display only | `drawings.text`, `drawings.color` | null |
| `geometry_hash` | text | sha256 hex | over `kind`, `p1`, `p2` | sample missing |
| `source_sha` | text | 40-hex commit | `tickview_commit` | `8056c2f1...` |
| `read_at` | timestamptz | UTC | read time | sample missing |
| `first_seen_at`, `removed_at` | timestamptz, `removed_at` nullable | UTC | snapshot lifecycle | sample missing |

Extension semantics per kind. TickView's own alert math: `hline` and `hray` use the constant `points[0].price`; `trend`, `ray`, `extended` extrapolate without clamping in both directions ([C2 §3], `logic/alerts.py:112-138`). IPOS keeps the level formulas and applies the domain column of the table below: `hray` has a level only from the `p1` session onward and none before it.

| Kind | `extension` | Domain of the level |
|---|---|---|
| `hline` | `FLAT_ALL` | every session, price `p1_price` |
| `hray` | `FLAT_FROM_P1` | sessions on or after the `p1` session (TickView draws `hray` right of `p1` only; its alert math returns `p1.price` at every time) |
| `trend`, `ray` | `SLOPED_ALL` | from the `p1` session onward (RULINGS RL-02), unclamped straight line through p1, p2 |
| `extended` | `SLOPED_ALL` | every session, unclamped straight line through p1, p2 |

Domain of the level by TickView kind (RULINGS RL-02): `trend` and `ray` have a level from `p1` onward, between `p1` and `p2` and beyond `p2`, and none left of `p1`; `extended` and `hline` have a level in every session; `hray` has a level from `p1` onward. The code derives the domain from `kind` (`lines.DOMAIN_DF5`); the `extension` value does not select it.

The formula (DB9) lives in [line-evaluator.md](line-evaluator.md). The visual segment or ray extent of `trend` and `ray` is not used (section 10).

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-LINES-01 | SQLite file locked, missing or unreadable (volume empty, busy) | `sqlite3` error on open or query, other than `unable to open database file` (F-LINES-04) (RULINGS RL-05; RUN-03b #3) | keep previous snapshot; mark `read_at` unchanged; report to OPS | SYSTEM event via OPS; LINEEVAL evaluates the old snapshot until `lines_max_age` passes |
| F-LINES-02 | Schema differs from the pinned commit | required column missing in `PRAGMA table_info`, or `PRAGMA user_version` differs from `expected_user_version` | no read; keep snapshot; fail the LINES step | SYSTEM event via OPS (error text lists the missing column) |
| F-LINES-03 | A line was active last run and is absent now (one line or all lines of a symbol) | snapshot diff per line, only when the read returned rows (else F-LINES-05) | set `removed_at`; keep history; report one removal per symbol | one informational SYSTEM event `N lines removed for <symbol>` listing the removed `line_id`s (owner action, not an error) |
| F-LINES-04 | `tickview` UI down or stopped; with TickView stopped the `-wal` and `-shm` files are deleted and a read-only open fails with `unable to open database file` | HTTP or TCP check from `ipos-watch` to `tickview:8095`; the open error `unable to open database file` maps here, not to F-LINES-02; a missing file or an empty volume maps here too (RULINGS RL-05; RUN-03b #3) | continue reading SQLite while it opens; if the open fails, keep the previous snapshot; the owner cannot draw | SYSTEM event; shown in heartbeat |
| F-LINES-05 | Whole read empty while snapshot had active lines | row count of all `drawings` rows (replay, skipped and unusable rows included) is 0 and previous active count over 0; if only unusable rows remain, previous lines are removed (F-LINES-03) and F-LINES-06 is raised (RULINGS RL-05; RUN-03b #5) | keep snapshot; do not set `removed_at` | SYSTEM event |
| F-LINES-06 | Drawing unusable or unsupported | R-LINES-06, 07, 10 checks | skip the drawing, keep others | SYSTEM event listing `line_id` and reason, once per drawing and day |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `check_tickview` | HTTP probe | UI up or down | F-LINES-04 |
| 2 | `open_ro` | file URI, `mode=ro` | connection | F-LINES-01 |
| 3 | `check_schema` | `PRAGMA table_info`, `user_version` | pass or fail | F-LINES-02 |
| 4 | `read_drawings` | explicit-column SELECT | raw rows | F-LINES-01 |
| 5 | `parse_validate` | raw rows, universe | `Line` list, skipped list | F-LINES-06 |
| 6 | `diff_snapshot` | `Line` list, `lines` | upserts, removals | F-LINES-03, F-LINES-05 |
| 7 | `hand_off` | active `Line` list | E04 to LINEEVAL; skipped and removed lists to OPS | none |

## 6. Interfaces [P1]

Edges owned: E03, E04, E13, E14 (observed only), E21 (hourly HTTP probe of the `tickview` UI, F-LINES-04). Definitions: [INTERACTIONS.md](INTERACTIONS.md). `UniverseEntry` is owned by [price-feed.md](price-feed.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real `tickview.db` sample is stored; fixtures are `sample missing` until the trial (A1) produces one.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-LINES-01 | R-LINES-03 | sample missing (`tickview.db` at the pinned commit) | start-up check | pass | copy without column `layout` returns F-LINES-02 and no `Line` |
| T-LINES-02 | R-LINES-05 | sample missing (rows: `yahoo`, `replay-x`, two layouts) | read | replay row absent; both layouts present | row with `source = 'replay-x'` never becomes a `Line` |
| T-LINES-03 | R-LINES-07 | sample missing (sloped kind with equal anchor times) | read | skipped with F-LINES-06; others kept | valid sloped drawing is kept |
| T-LINES-04 | R-LINES-08 | snapshot with 2 lines on SAP.DE and rows for other symbols; read 2 drops one SAP.DE line; read 3 drops the other | read three times | read 2: 1 `removed_at` set, SYSTEM report `1 lines removed for SAP.DE`; read 3: same for the second line | symbol with all lines present reports no removal |
| T-LINES-05 | R-LINES-09 | snapshot with lines, empty table | read | snapshot unchanged; F-LINES-05 | non-empty table updates normally |
| T-LINES-06 | R-LINES-02 | sample missing (`tickview.db` in WAL mode under writer) | read while a writer commits | read succeeds with no write attempt | `immutable=1` open is rejected by review |
| T-LINES-07 | R-LINES-22 | compose file | static check | published port string equals `127.0.0.1:8095:8095` | bare `8095:8095` fails |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `tickview_commit` | `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` | git SHA | LINES |
| `drawings_path` | `/tickview-data/tickview.db` (mount path chosen here; file name [C2 §2]) | path | LINES |
| Required columns | `id, source, symbol, timeframe, kind, points, layout` | columns | LINES |
| `expected_user_version` | 4 (RULINGS RL-03) | integer | LINES |
| `daily_timeframe_value` | `1D` (RULINGS RL-03) | string | LINES |
| `sqlite_busy_timeout` | to verify | seconds | LINES |
| `lines_max_age` | 6 hours (RULINGS RL-09) | duration | LINES |
| UI bind | `127.0.0.1:8095` | host port | [DB4] |

## 9. Platform notes [P2]

Engine today: WSL2 Docker, Ubuntu 26.04 ([C3 §6]). Put the named volume on the engine's ext4 storage, not on `/mnt/c` (9p) ([C3 §6]). Windows browser reaches the UI at `127.0.0.1:8095` only if WSL forwarding works (VERIFY). On Kubuntu, access by SSH tunnel is OPEN ([C3 table]). TickView's data layer polls Yahoo when the UI shows a chart, so the UI shares the Yahoo IP quota with PRICE ([C2 integration table]).

## 10. Open items [P3]

- VERIFIED while TickView runs: a read-only mount (`:ro`) of a WAL-mode SQLite file allows reads while TickView writes, across two containers on one volume; a write attempt gives `attempt to write a readonly database`. With TickView stopped the same mount fails with `unable to open database file` (F-LINES-04). The mount MUST be the directory, not the file, so `-wal` and `-shm` sit on the same mount. Fallback `immutable=1` only while TickView is stopped.
- RULED (RULINGS RL-03): the stored `timeframe` literal for the daily chart is `1D`. VERIFY: `source` literal (`yahoo`).
- VERIFIED: TickView draws `hray` right of `p1` only; its own alert math returns `p1.price` at every time, so active TickView alerts and IPOS lines can differ left of `p1`. IPOS keeps `FLAT_FROM_P1`.
- VERIFY: NiceGUI default bind is all interfaces in non-native mode ([C2 §6], not confirmed for the installed version), so loopback depends on the Compose publish rule.
- VERIFIED: `uv pip install --only-binary :all: -r requirements.txt` at the pinned commit succeeds on Python 3.12 without GUI libraries (`nicegui[native]` pulls pywebview 6.2.1, pure Python on Linux, no Qt or GTK); `python main.py --port 8095` starts headless and `GET /` returns 200. The image build itself is not run.
- VERIFY: HTTP path for the healthcheck returns 200 (`@ui.page("/")` only, [C2 §6]).
- VERIFY: Docker publish to `127.0.0.1` is reachable from the Windows host under WSL NAT ([C3 §5]: OpenProject uses `0.0.0.0` for WSL NAT forwarding).
- VERIFY: SQLite open `?mode=ro` URI and busy-timeout behavior on both Linux and Windows ([C2 §7] marks it unverified).
- RULED (RULINGS RL-02): a `trend` line has a level from `p1` onward, including between `p1` and `p2`; the domain per kind is in section 3.
- OPEN: detect active TickView alerts (`alerts.active = 1`) as a warning; not in D0. Owner: owner.
- Anchors beyond the last bar or before the first bar use TickView's calendar-day step; LINEEVAL maps them as stated in [line-evaluator.md](line-evaluator.md) R-LINEEVAL-03.

## Traceability

[DB4], [DB5]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). [SRC02], [SRC03], [SRC06]: files `02_`, `03_`, `06_` in `research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/tickview-code/`.

## Failure guard

[P0] A drawing that disappears, changes shape or cannot be read MUST NOT stop being monitored without an owner-visible SYSTEM event. A removal is informational, not an error. A silent empty line list is a defect.
