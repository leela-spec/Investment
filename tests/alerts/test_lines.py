"""LINES tests on a TickView-schema SQLite built from the pinned CREATE TABLE text.
All drawing rows are SYNTHETIC (see conftest.add_drawing)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from ipos.alerts import lines
from ipos.alerts.lines import LinesError, run_lines
from tests.alerts.conftest import NOW, add_drawing, make_tickview_db

UNIV = {"NVDA", "SAP.DE", "^GDAXI"}
T1, T2 = 1_765_000_000, 1_765_400_000
TWO = [{"time": T1, "price": 190.0}, {"time": T2, "price": 195.0}]
ONE = [{"time": T1, "price": 190.0}]


def snapshot(diff):
    return {ln.key: (ln.symbol, ln.geometry_hash) for ln in diff.upserts}


def test_valid_rows_parse_to_lines(tv):
    d, conn = tv
    add_drawing(conn, 1, "sap.de", "hline", ONE, layout="a", text="support")
    add_drawing(conn, 2, "SAP.DE", "trend", list(reversed(TWO)), layout="b")
    add_drawing(conn, 3, "NVDA", "hray", ONE)
    add_drawing(conn, 4, "NVDA", "ray", TWO)
    add_drawing(conn, 5, "NVDA", "extended", TWO)
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.status == "OK" and res.failure_ids == [] and res.rows == 5
    by = {ln.line_id: ln for ln in diff.upserts}
    assert by[1].symbol == "SAP.DE" and by[1].extension == "FLAT_ALL" and by[1].p2_time_utc is None
    assert by[1].label == "support" and by[1].layout == "a"  # both layouts read (R-LINES-05)
    assert by[2].p1_time_utc < by[2].p2_time_utc and by[2].p1_price == 190.0  # sorted p1 <= p2
    assert by[3].extension == "FLAT_FROM_P1" and by[4].extension == by[5].extension == "SLOPED_ALL"
    assert all(ln.source_sha == lines.TICKVIEW_COMMIT and ln.p1_time_utc.tzinfo for ln in by.values())
    assert lines.DOMAIN_DF5["trend"] == "FROM_P1" and lines.DOMAIN_DF5["extended"] == "ALL"


def test_replay_excluded_and_other_checks(tv):
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "hline", ONE, source="replay-x")
    add_drawing(conn, 2, "NVDA", "hline", ONE)
    add_drawing(conn, 3, "NVDA", "trend", [TWO[0], {"time": T1, "price": 200.0}])  # equal anchor times
    add_drawing(conn, 4, "NVDA", "trend", ONE)  # too few points
    add_drawing(conn, 5, "NVDA", "hline", [{"time": T1, "price": float("nan")}])
    add_drawing(conn, 6, "FOO", "hline", ONE)  # not in universe
    add_drawing(conn, 7, "NVDA", "trend", TWO, timeframe="1h")  # RL-19: sloped only on daily, SYSTEM line
    add_drawing(conn, 8, "NVDA", "hline", ONE, timeframe="1h")  # hline from any timeframe
    add_drawing(conn, 9, "NVDA", "ray", TWO)  # valid control
    conn.execute("INSERT INTO drawings (id, source, symbol, timeframe, kind, points, layout) "
                 "VALUES (10, 'yahoo', 'NVDA', '1D', 'hline', 'not json', '')")
    conn.commit()
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert sorted(ln.line_id for ln in diff.upserts) == [2, 8, 9]
    assert 1 not in {int(s.split(":")[1]) for s in res.skipped}  # replay-: excluded, not even reported
    assert sorted(int(s.split(":")[1]) for s in res.skipped) == [3, 4, 5, 7, 10]  # 6 (FOO): RL-20 silent, counted
    assert res.out_of_universe == 1
    assert set(res.failure_ids) == {"F-LINES-06"}


def test_unsupported_kind_gives_f_lines_06(tv):
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "rect", TWO)
    add_drawing(conn, 2, "NVDA", "hline", ONE)
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.failure_ids == ["F-LINES-06"] and res.skipped == ["line:1"]
    assert "unsupported kind" in res.findings[0].text
    assert [ln.line_id for ln in diff.upserts] == [2]  # others kept


def test_read_only_open_refuses_writes(tv):
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "hline", ONE)
    ro = lines.open_ro(d)
    try:
        assert ro.execute("SELECT count(*) FROM drawings").fetchone()[0] == 1  # reads while writer is open
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            ro.execute("INSERT INTO drawings (source, symbol, timeframe, kind, points) VALUES ('a','b','c','d','e')")
        with pytest.raises(sqlite3.OperationalError):
            ro.execute("DELETE FROM drawings")
    finally:
        ro.close()
    assert conn.execute("SELECT count(*) FROM drawings").fetchone()[0] == 1


def test_missing_layout_column_gives_f_lines_02(tmp_path):
    conn = make_tickview_db(tmp_path, with_layout=False)  # negative control of T-LINES-01
    conn.execute("INSERT INTO drawings (source, symbol, timeframe, kind, points) VALUES ('yahoo','NVDA','1D','hline','[]')")
    conn.commit()
    res, diff = run_lines(tmp_path, UNIV, {7: ("NVDA", "x")}, NOW)
    conn.close()
    assert res.status == "FAILED" and res.failure_ids == ["F-LINES-02"] and "layout" in res.error
    assert diff.upserts == [] and diff.keep_snapshot and diff.removed_ids == []


def test_user_version_mismatch_gives_f_lines_02(tv):
    d, conn = tv
    conn.execute("PRAGMA user_version=3")
    conn.commit()
    res, diff = run_lines(d, UNIV, {}, NOW, expected_user_version=4)
    assert res.failure_ids == ["F-LINES-02"] and "user_version" in res.error and diff.keep_snapshot
    res, _ = run_lines(d, UNIV, {}, NOW, expected_user_version=3)  # matching value passes
    assert res.status == "OK"


def test_unopenable_file_maps_to_f_lines_04_and_keeps_snapshot(tmp_path):
    res, diff = run_lines(tmp_path / "nope", UNIV, {1: ("NVDA", "h")}, NOW)
    assert res.status == "FAILED" and res.failure_ids == ["F-LINES-04"] and diff.keep_snapshot


def test_removed_line_gives_f_lines_03_per_symbol(tv):
    d, conn = tv
    add_drawing(conn, 1, "SAP.DE", "hline", ONE)
    add_drawing(conn, 2, "SAP.DE", "hline", [{"time": T1, "price": 180.0}])
    add_drawing(conn, 3, "NVDA", "hline", ONE)
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.failure_ids == []
    snap = snapshot(diff)
    conn.execute("DELETE FROM drawings WHERE id = 2")
    conn.commit()
    res, diff = run_lines(d, UNIV, snap, NOW)  # read 2
    assert diff.removed_ids == [2] and res.removed == [2] and res.failure_ids == ["F-LINES-03"]
    assert [f.text for f in res.findings] == ["LINES: 1 lines removed for SAP.DE: line_id 2"]
    assert [ln.line_id for ln in diff.upserts] == [1, 3]  # no report for NVDA (all present)
    snap = snapshot(diff)
    conn.execute("DELETE FROM drawings WHERE id = 1")
    conn.commit()
    res, diff = run_lines(d, UNIV, snap, NOW)  # read 3
    assert diff.removed_ids == [1] and "1 lines removed for SAP.DE" in res.findings[0].text


def test_empty_read_gives_f_lines_05_and_keeps_snapshot(tv):
    d, conn = tv
    prev = {1: ("SAP.DE", "h1"), 2: ("NVDA", "h2")}
    res, diff = run_lines(d, UNIV, prev, NOW)  # table empty, snapshot had active lines
    assert res.failure_ids == ["F-LINES-05"] and res.status == "DEGRADED"
    assert diff.keep_snapshot and diff.removed_ids == [] and diff.upserts == []
    # negative control: empty table with an empty snapshot is not an alarm
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.failure_ids == [] and res.status == "OK"
    # non-empty table updates normally
    add_drawing(conn, 9, "NVDA", "hline", ONE)
    res, diff = run_lines(d, UNIV, prev, NOW)
    assert sorted(diff.removed_ids) == [1, 2] and not diff.keep_snapshot


def test_changed_geometry_is_reported_in_diff(tv):
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "hline", ONE)
    _, diff = run_lines(d, UNIV, {}, NOW)
    snap = snapshot(diff)
    conn.execute("UPDATE drawings SET points = ? WHERE id = 1", ('[{"time": %d, "price": 191.5}]' % T1,))
    conn.commit()
    _, diff = run_lines(d, UNIV, snap, NOW)
    assert diff.changed_ids == [1] and diff.removed_ids == []


def test_connection_closed_after_run(tv, monkeypatch):
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "hline", ONE)
    opened = []
    real = lines.open_ro
    monkeypatch.setattr(lines, "open_ro", lambda *a, **k: opened.append(real(*a, **k)) or opened[-1])
    run_lines(d, UNIV, {}, NOW)
    with pytest.raises(sqlite3.ProgrammingError):
        opened[0].execute("SELECT 1")


def test_rl03_defaults():
    assert lines.EXPECTED_USER_VERSION == 4 and lines.DAILY_TIMEFRAME == "1D"


# --- RUN-09b: RL-17..RL-20 (kinds, Fibonacci, scope) -----------------------------------------------------------------
import json  # noqa: E402

from ipos.alerts import events as ev  # noqa: E402
from ipos.alerts import ops  # noqa: E402
from ipos.alerts.models import line_key, split_key  # noqa: E402

# C4 live row 7 (TickView drawings.id 7): fib, binance:BTCUSDT, 1h, p1 = 51077.4244, p2 = 47889.7938, reverse false,
# all 24 level slots stored. Prices and the slot table are REAL (C4 sections 2 and 5); the anchor times are SYNTHETIC
# (C4 does not list them). Visible by default: 0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.
ROW7_P1, ROW7_P2 = 51077.4244, 47889.7938
ROW7_VISIBLE = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]
ROW7_HIDDEN = [1.618, 2.618, 3.618, 4.236, 1.272, 1.414, 2.272, 2.414, 2, 3, 3.272, 3.414, 4, 4.272, 4.414, 4.618,
               4.764]
# C4 section 2 worked check on row 7 (not reversed), rounded to 2 decimals.
C4_WORKED = {0: 47889.79, 0.236: 48642.07, 0.382: 49107.47, 0.5: 49483.61, 0.618: 49859.75, 0.786: 50395.27,
             1: 51077.42, 1.618: 53047.38, 2.618: 56235.01}
BTC = [{"time": T1, "price": ROW7_P1}, {"time": T2, "price": ROW7_P2}]


def row7_options(visible=ROW7_VISIBLE, reverse=False, extra_visible=()):
    slots = [{"value": v, "color": "#888888", "visible": v in visible or v in extra_visible}
             for v in ROW7_VISIBLE + ROW7_HIDDEN]
    assert len(slots) == 24
    return {"levels": slots, "extend": "none", "reverse": reverse, "trendLine": True}


def add_raw(conn, id_, source, symbol, kind, points, timeframe, options=None, layout="5eb68f34b538"):
    conn.execute("INSERT INTO drawings (id, source, symbol, timeframe, kind, points, layout, options) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (id_, source, symbol, timeframe, kind, json.dumps(points), layout,
                  None if options is None else json.dumps(options)))
    conn.commit()


def by_level(diff):
    return {ln.level: ln for ln in diff.upserts}


def test_owner_binance_drawings_are_silently_counted_out_of_universe(tv):  # RL-20: rows 7, 9, 10 of C4
    d, conn = tv
    add_raw(conn, 7, "binance", "BTCUSDT", "fib", BTC, "1h", row7_options())
    add_raw(conn, 9, "binance", "BTCUSDT", "trend", TWO, "1h")
    add_raw(conn, 10, "binance", "BTCUSDT", "trend", TWO, "1h")
    add_drawing(conn, 11, "NVDA", "hline", ONE)  # control: a universe line is still read
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.out_of_universe == 3 and res.findings == [] and res.failure_ids == [] and res.skipped == []
    assert [ln.line_id for ln in diff.upserts] == [11] and res.status == "OK"


def test_fib_level_prices_equal_the_c4_formula(tv):  # RL-18
    d, conn = tv
    # SYNTHETIC variant of row 7: same prices and level slots, but a universe symbol (the real row is binance:)
    add_raw(conn, 7, "yahoo", "NVDA", "fib", BTC, "1h", row7_options())
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.failure_ids == [] and res.out_of_universe == 0
    lv = by_level(diff)
    assert sorted(lv) == sorted(float(v) for v in ROW7_VISIBLE)  # 7 visible levels, hidden ones ignored
    for v in ROW7_VISIBLE:
        assert lv[float(v)].p1_price == pytest.approx(ROW7_P2 + (ROW7_P1 - ROW7_P2) * v, abs=1e-9)
        assert round(lv[float(v)].p1_price, 2) == C4_WORKED[v]  # the worked check in C4 section 2
    ln = lv[0.618]
    assert (ln.line_id, ln.kind, ln.extension, ln.timeframe, ln.p2_time_utc, ln.p2_price) == \
        (7, "fib", "FLAT_FROM_P1", "1h", None, None)
    assert ln.key == "7@0.618" and ln.kind_text == "fib 0.618" and lines.DOMAIN_DF5["fib"] == "FROM_P1"
    assert len({x.geometry_hash for x in diff.upserts}) == 7  # one geometry per sub-line
    assert split_key(ln.key) == (7, 0.618) and line_key(7) == 7 and split_key(3) == (3, None)


def test_fib_domain_starts_at_the_earlier_anchor_whatever_the_draw_order(tv):
    d, conn = tv
    add_raw(conn, 1, "yahoo", "NVDA", "fib", [BTC[1] | {"time": T2}, BTC[0] | {"time": T1}], "1D", row7_options())
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert {ln.p1_time_utc.timestamp() for ln in diff.upserts} == {float(T1)}  # earlier of the two anchor times


def test_fib_reverse_flag_flips_the_formula(tv):  # RL-18: options.reverse
    d, conn = tv
    add_raw(conn, 7, "yahoo", "NVDA", "fib", BTC, "1h", row7_options(reverse=True))
    _, diff = run_lines(d, UNIV, {}, NOW)
    lv = by_level(diff)
    for v in ROW7_VISIBLE:
        assert lv[float(v)].p1_price == pytest.approx(ROW7_P1 + (ROW7_P2 - ROW7_P1) * v, abs=1e-9)
    assert round(lv[0.0].p1_price, 2) == 51077.42 and round(lv[1.0].p1_price, 2) == 47889.79  # ends swap vs C4


def test_hidden_levels_are_skipped_and_shown_extensions_are_read(tv):
    d, conn = tv
    add_raw(conn, 1, "yahoo", "NVDA", "fib", BTC, "1D", row7_options(visible=[0.5, 0.618]))  # 0, 0.236... hidden
    add_raw(conn, 2, "yahoo", "NVDA", "fib", BTC, "1D", row7_options(extra_visible=[1.618, 2.618]))  # owner shows two
    _, diff = run_lines(d, UNIV, {}, NOW)
    got = {}
    for ln in diff.upserts:
        got.setdefault(ln.line_id, set()).add(ln.level)
    assert got[1] == {0.5, 0.618}
    assert got[2] == {0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0, 1.618, 2.618}
    assert round({ln.level: ln.p1_price for ln in diff.upserts if ln.line_id == 2}[1.618], 2) == C4_WORKED[1.618]


def test_default_levels_only_when_options_levels_is_missing(tv):
    d, conn = tv
    add_raw(conn, 1, "yahoo", "NVDA", "fib", BTC, "1D", None)  # old row: options NULL
    add_raw(conn, 2, "yahoo", "NVDA", "fibext", BTC, "1D", {"extend": "none"})  # options without `levels`
    add_raw(conn, 3, "yahoo", "NVDA", "fib", BTC, "1D", {"levels": [{"value": 0.5, "visible": True}]})
    add_raw(conn, 4, "yahoo", "NVDA", "fib", BTC, "1D", {"levels": [{"value": 0.5, "visible": False}]})  # all hidden
    res, diff = run_lines(d, UNIV, {}, NOW)
    got = {}
    for ln in diff.upserts:
        got.setdefault(ln.line_id, []).append(ln.level)
    assert got[1] == [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0] and got[2] == [0.0, 0.618, 1.0, 1.618, 2.618]
    assert got[3] == [0.5]  # `levels` present: the default set is not applied
    assert 4 not in got and res.skipped == ["line:4"] and "no visible level" in res.findings[0].text


def test_horizontal_kinds_are_read_from_any_timeframe(tv):  # RL-17
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "hline", ONE, timeframe="1h")
    add_drawing(conn, 2, "NVDA", "hray", ONE, timeframe="15m")
    add_raw(conn, 3, "yahoo", "NVDA", "fib", BTC, "1h", row7_options())
    add_raw(conn, 4, "yahoo", "NVDA", "fibext", BTC, "4h", None)
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert res.failure_ids == [] and res.skipped == []
    assert {ln.line_id for ln in diff.upserts} == {1, 2, 3, 4} and res.rows == 1 + 1 + 7 + 5
    hray = next(ln for ln in diff.upserts if ln.line_id == 2)
    assert (hray.extension, lines.DOMAIN_DF5["hray"], hray.p1_time_utc.timestamp()) == ("FLAT_FROM_P1", "FROM_P1", T1)


def test_sloped_kinds_off_1d_are_skipped_with_one_redraw_finding_each(tv):  # RL-19
    d, conn = tv
    for i, kind in enumerate(("trend", "ray", "extended"), start=1):
        add_drawing(conn, i, "NVDA", kind, TWO, timeframe="1h")
    add_drawing(conn, 4, "NVDA", "trend", TWO, timeframe="1D")  # control: drawn on 1D
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert [ln.line_id for ln in diff.upserts] == [4]
    assert res.skipped == ["line:1", "line:2", "line:3"] and res.failure_ids == ["F-LINES-06"]
    assert len(res.findings) == 3 and all(f.text.endswith("redraw on 1D to activate") for f in res.findings)
    assert [f.subject_id for f in res.findings] == ["line:1", "line:2", "line:3"]  # one finding per drawing
    # OPS turns each finding into a SYSTEM event keyed (subject, UTC day): one line per drawing and day (RL-19)
    run = "00000000-0000-0000-0000-000000000001"
    day1 = datetime(2026, 12, 9, 6, tzinfo=timezone.utc)

    def event_id(f, now):
        e = ops.sys_event(f"{f.failure_id}:{f.subject_id}", "RAISED", f.text, now, run, {"check": f.failure_id})
        return ev.make_event_id(e.family, e.symbol, e.subject_id, e.state_to, e.session_date)

    f1, f2 = res.findings[0], res.findings[1]
    assert event_id(f1, day1) == event_id(f1, day1 + timedelta(hours=5))  # same day, next hourly run: deduped
    assert event_id(f1, day1) != event_id(f1, day1 + timedelta(days=1)) and event_id(f1, day1) != event_id(f2, day1)


def test_unsupported_kinds_log_for_universe_symbols_and_stay_silent_otherwise(tv):  # RL-20
    d, conn = tv
    for i, kind in enumerate(("channel", "pitchfork", "rect", "text", "vline", "brush"), start=1):
        add_drawing(conn, i, "NVDA", kind, TWO, timeframe="1h")
    for i, kind in enumerate(("channel", "text"), start=20):
        add_raw(conn, i, "binance", "BTCUSDT", kind, TWO, "1h")
    add_drawing(conn, 30, "FOO", "rect", TWO)
    res, diff = run_lines(d, UNIV, {}, NOW)
    assert diff.upserts == [] and res.skipped == [f"line:{i}" for i in range(1, 7)]
    assert all("unsupported kind" in f.text for f in res.findings) and res.out_of_universe == 3
    assert not any(f.subject_id in ("line:20", "line:21", "line:30") for f in res.findings)


def test_fib_sub_line_identity_in_the_snapshot_diff(tv):
    d, conn = tv
    add_raw(conn, 7, "yahoo", "NVDA", "fib", BTC, "1D", row7_options())
    add_drawing(conn, 8, "NVDA", "hline", ONE)
    _, diff = run_lines(d, UNIV, {}, NOW)
    snap = snapshot(diff)
    assert set(snap) == {8} | {f"7@{v:g}" for v in ROW7_VISIBLE}
    conn.execute("UPDATE drawings SET options = ? WHERE id = 7", (json.dumps(row7_options(visible=[0.5, 0.618])),))
    conn.commit()
    res, diff = run_lines(d, UNIV, snap, NOW)  # the owner hides five levels
    assert diff.removed_ids == ["7@0", "7@0.236", "7@0.382", "7@0.786", "7@1"] and diff.changed_ids == []
    assert res.failure_ids == ["F-LINES-03"] and "7@0.382" in res.findings[0].text
    snap = snapshot(diff)
    conn.execute("UPDATE drawings SET points = ? WHERE id = 7",
                 (json.dumps([BTC[0], BTC[1] | {"price": 47000.0}]),))
    conn.commit()
    _, diff = run_lines(d, UNIV, snap, NOW)  # an anchor moves: every remaining sub-line is a changed geometry
    assert sorted(diff.changed_ids) == ["7@0.5", "7@0.618"]


def test_cli_prints_out_of_universe_count(tv, capsys):
    from ipos.alerts import cli
    d, conn = tv
    add_raw(conn, 7, "binance", "BTCUSDT", "fib", BTC, "1h", row7_options())
    res, _ = run_lines(d, UNIV, {}, NOW)
    cli._print_step(res)
    assert "out_of_universe=1" in capsys.readouterr().out


# Postgres: the old schema (line_id primary key, five-kind CHECKs) migrates in place, rows stay valid.
OLD_LINES_DDL = """
DROP TABLE IF EXISTS lines; DROP TABLE IF EXISTS line_state;
CREATE TABLE lines (
    line_id integer PRIMARY KEY, symbol text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('hline', 'hray', 'trend', 'ray', 'extended')),
    p1_time_utc timestamptz NOT NULL, p1_price numeric NOT NULL, p2_time_utc timestamptz, p2_price numeric,
    extension text NOT NULL CHECK (extension IN ('FLAT_ALL', 'FLAT_FROM_P1', 'SLOPED_ALL')),
    timeframe text NOT NULL, layout text NOT NULL, label text, color text,
    geometry_hash text NOT NULL CHECK (geometry_hash ~ '^[0-9a-f]{64}$'),
    source_sha text NOT NULL CHECK (source_sha ~ '^[0-9a-f]{40}$'),
    read_at timestamptz NOT NULL, first_seen_at timestamptz NOT NULL, removed_at timestamptz,
    CHECK ((kind IN ('hline', 'hray') AND p2_time_utc IS NULL AND p2_price IS NULL)
        OR (kind NOT IN ('hline', 'hray') AND p2_time_utc IS NOT NULL AND p2_price IS NOT NULL)));
CREATE TABLE line_state (
    line_id integer PRIMARY KEY, symbol text NOT NULL, state text NOT NULL, side text, geometry_hash text NOT NULL,
    level numeric, last_bar_ts timestamptz NOT NULL, state_changed_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL);
"""


def test_schema_migrates_an_old_lines_table_in_place(pg_scratch):
    from ipos.alerts import migrate
    pg, _ = pg_scratch()
    pg.execute(OLD_LINES_DDL)
    sha, geo = "a" * 40, "b" * 64
    pg.execute("INSERT INTO lines VALUES (1, 'NVDA', 'hline', now(), 190, NULL, NULL, 'FLAT_ALL', '1D', '', NULL, NULL, "
               "%s, %s, now(), now(), NULL)", (geo, sha))
    pg.execute("INSERT INTO line_state VALUES (1, 'NVDA', 'CLEAR_ABOVE', NULL, %s, 190, now(), now(), now())", (geo,))
    assert migrate.migrate(pg) == [1, 2, 3, 4]  # no schema_migrations yet: the baseline upgrades the old tables in place
    assert migrate.migrate(pg) == []  # idempotent: nothing pending the second time
    assert pg.execute("SELECT line_id, level FROM lines").fetchall() == [(1, None)]  # existing row valid, level NULL
    assert pg.execute("SELECT line_id, fib_level FROM line_state").fetchall() == [(1, None)]
    assert lines.load_active(pg) == {1: ("NVDA", geo)}
    row = {"id": 1, "source": "yahoo", "symbol": "NVDA", "timeframe": "1h", "kind": "fib", "layout": "", "text": None,
           "color": None, "points": json.dumps(BTC), "options": json.dumps(row7_options())}
    fib, _, _ = lines.parse_validate([row], UNIV, NOW)
    lines.save_snapshot(pg, lines.SnapshotDiff(upserts=fib), NOW)  # same line_id 1, now seven sub-lines beside it
    lines.save_snapshot(pg, lines.SnapshotDiff(upserts=fib), NOW)  # upsert again: no duplicate
    assert pg.execute("SELECT count(*) FROM lines WHERE line_id = 1").fetchone()[0] == 8
    assert set(lines.load_active(pg)) == {1} | {f"1@{v:g}" for v in ROW7_VISIBLE}
    lines.save_snapshot(pg, lines.SnapshotDiff(removed_ids=[1, "1@0.5"]), NOW)
    assert set(lines.load_active(pg)) == {f"1@{v:g}" for v in ROW7_VISIBLE if v != 0.5}
