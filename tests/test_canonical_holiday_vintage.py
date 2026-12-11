"""MA-25: a market-holiday Friday must not be filled from an older vintage.

Vintages are full-history pulls. On a holiday Friday the newest vintage has no
row, but an older vintage may hold a row for that very Friday (2026-10-02
vintage, values unrelated to the market). The weekly value must then be the
newest vintage's last observation before the holiday (the Thursday), not the
older vintage's Friday row."""

from __future__ import annotations

import datetime as dt

from ipos.config.load import load_registry
from ipos.transforms.run import build_canonical
from ipos.warehouse.db import connect, init_db

SID = "DTWEXBGS"
OLD = f"{SID}@2026-10-02"   # older vintage A: weekly Friday rows, one wrong
NEW = f"{SID}@2026-12-04"   # newer vintage B: daily rows, skips Good Friday
T0 = dt.datetime(2026, 10, 3, 8)
T1 = dt.datetime(2026, 12, 5, 8)


def _insert(con, rows):
    con.executemany(
        "INSERT INTO fact_observation "
        "(series_id, obs_date, value, vintage_id, ingested_at, source_hash) "
        "VALUES (?, ?, ?, ?, ?, 'h')",
        [(SID, d, v, vid, ts) for d, v, vid, ts in rows],
    )


def _weekly(con):
    return {
        r[0]: (r[1], r[2], r[3])
        for r in con.execute(
            "SELECT as_of_date, value, vintage_id, obs_date FROM fact_weekly "
            "WHERE series_id = ? ORDER BY as_of_date",
            [SID],
        ).fetchall()
    }


def test_holiday_friday_uses_newest_vintage_thursday(tmp_path):
    reg = load_registry()
    db = tmp_path / "w.duckdb"
    init_db(reg, db)
    D = dt.date
    with connect(db) as con:
        _insert(con, [
            # vintage A: Friday-only, 2026-04-03 (Good Friday) value is wrong
            (D(2026, 3, 20), 120.0, OLD, T0),
            (D(2026, 3, 27), 121.0, OLD, T0),
            (D(2026, 4, 3), 90.0, OLD, T0),
            (D(2026, 4, 10), 123.0, OLD, T0),
            # vintage B: starts 03-25, no row on 2026-04-03
            (D(2026, 3, 25), 120.5, NEW, T1),
            (D(2026, 3, 27), 121.0, NEW, T1),
            (D(2026, 4, 1), 121.4, NEW, T1),
            (D(2026, 4, 2), 121.8, NEW, T1),
            (D(2026, 4, 6), 122.2, NEW, T1),
            (D(2026, 4, 10), 123.0, NEW, T1),
        ])
        build_canonical(con, D(2026, 4, 10))
        wk = _weekly(con)

    # holiday Friday: B's Thursday, not A's wrong Friday row
    assert wk[D(2026, 4, 3)] == (121.8, NEW, D(2026, 4, 2))
    # normal Fridays: B (newest) as before
    assert wk[D(2026, 3, 27)][1] == NEW
    assert wk[D(2026, 4, 10)] == (123.0, NEW, D(2026, 4, 10))
    # before B's first obs_date, the older vintage still supplies the week
    assert wk[D(2026, 3, 20)] == (120.0, OLD, D(2026, 3, 20))


def test_older_vintage_still_fills_dates_after_newer_vintage_ends(tmp_path):
    """A newer but shorter pull must not hide later rows of an older vintage."""
    reg = load_registry()
    db = tmp_path / "w.duckdb"
    init_db(reg, db)
    D = dt.date
    with connect(db) as con:
        _insert(con, [
            (D(2026, 4, 3), 100.0, OLD, T0),
            (D(2026, 4, 10), 101.0, OLD, T0),
            (D(2026, 4, 2), 99.0, NEW, T1),
        ])
        build_canonical(con, D(2026, 4, 10))
        wk = _weekly(con)
    # NEW spans 04-02..04-02 only: OLD's 04-03 and 04-10 rows are outside it
    assert wk[D(2026, 4, 3)] == (100.0, OLD, D(2026, 4, 3))
    assert wk[D(2026, 4, 10)] == (101.0, OLD, D(2026, 4, 10))
