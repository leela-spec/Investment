#!/usr/bin/env python
"""Relabel stored seed vintages so no seed value can feed a weekly value.

A "seed vintage" is a non-``synthetic@`` vintage in ``fact_observation`` whose
every row equals the deterministic fixture value for the same (series, date)
(``ipos.etl.fixtures.generate_series``). They were written when the archive
replay served the seed file as real data (MA-27, ``docs/machine-a/
archive-replay-fix.md`` "Consequence for the 9 series"). Real vintages never
equal the fixture on every row, so the test is exact.

``--apply`` (after a copy of the warehouse):
  1. copies each seed vintage to ``synthetic@<vintage_id>`` (the canonical SQL
     ignores ``synthetic@`` on a real run; rows are kept as evidence) and
     deletes the original rows;
  2. deletes every ``fact_weekly`` row that carries a synthetic or relabelled
     vintage (``build_canonical`` only does INSERT OR REPLACE, it never deletes);
  3. prints the MA-27 detection query result (must be 0 rows).
It does not rebuild; the next weekly run (or ``build_canonical`` + ``compute``)
does that. Dry run is the default.

    .venv\\Scripts\\python.exe -I scripts/relabel_seed_vintages.py [--apply] [--db PATH]
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import pandas as pd

from ipos.config.load import load_registry
from ipos.etl.fixtures import generate_series
from ipos.warehouse.db import DEFAULT_DB_PATH, connect

DETECTION_SQL = """
SELECT vintage_id FROM fact_observation
WHERE vintage_id NOT LIKE 'synthetic@%'
GROUP BY vintage_id
HAVING max(obs_date) <= DATE '2026-07-17'
   AND try_cast(right(vintage_id,10) AS DATE) > DATE '2026-07-24'
"""


def seed_table(con, registry) -> None:
    frames = []
    for e in registry.active():
        df = generate_series(e)
        df.insert(0, "series_id", e.series_id)
        frames.append(df)
    con.register("seed_df", pd.concat(frames, ignore_index=True))
    con.execute("CREATE OR REPLACE TEMP TABLE seed AS "
                "SELECT series_id, obs_date::DATE AS obs_date, value FROM seed_df")
    con.unregister("seed_df")


def find_seed_vintages(con) -> list[tuple[str, int]]:
    return con.execute(
        """
        SELECT o.vintage_id, count(*) AS n
        FROM fact_observation o
        LEFT JOIN seed s ON s.series_id = o.series_id AND s.obs_date = o.obs_date
         AND abs(o.value - s.value) <= 1e-9 * abs(s.value) + 1e-12
        WHERE o.vintage_id NOT LIKE 'synthetic@%'
        GROUP BY o.vintage_id
        HAVING count(*) = count(s.value)
        ORDER BY 1
        """
    ).fetchall()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db")
    ap.add_argument("--no-backup", action="store_true")
    args = ap.parse_args(argv)
    db = Path(args.db) if args.db else DEFAULT_DB_PATH
    reg = load_registry()

    if args.apply and not args.no_backup:
        bk = db.with_name(f"{db.stem}.pre-relabel{db.suffix}")
        shutil.copy2(db, bk)
        print(f"backup: {bk}")

    with connect(db, read_only=not args.apply) as con:
        seed_table(con, reg)
        found = find_seed_vintages(con)
        print(f"seed vintages found: {len(found)}, rows {sum(n for _, n in found)}")
        for v, n in found:
            print(f"  {v}  {n} rows")
        if not args.apply:
            print("DRY RUN: nothing changed. Re-run with --apply.")
            print("detection query rows now:", len(con.execute(DETECTION_SQL).fetchall()))
            return 0
        ids = [v for v, _ in found]
        if ids:
            con.execute("CREATE TEMP TABLE seed_vint(vintage_id VARCHAR)")
            con.executemany("INSERT INTO seed_vint VALUES (?)", [(v,) for v in ids])
            con.execute("BEGIN")
            con.execute(
                """
                INSERT OR IGNORE INTO fact_observation
                SELECT series_id, obs_date, value, 'synthetic@' || vintage_id, ingested_at, source_hash
                FROM fact_observation WHERE vintage_id IN (SELECT vintage_id FROM seed_vint)
                """)
            n_del = con.execute(
                "SELECT count(*) FROM fact_observation WHERE vintage_id IN (SELECT vintage_id FROM seed_vint)"
            ).fetchone()[0]
            con.execute("DELETE FROM fact_observation WHERE vintage_id IN (SELECT vintage_id FROM seed_vint)")
            n_new = con.execute(
                "SELECT count(*) FROM fact_observation WHERE vintage_id IN "
                "(SELECT 'synthetic@' || vintage_id FROM seed_vint)").fetchone()[0]
            con.execute("COMMIT")
            print(f"relabelled {n_del} rows; synthetic@ copies now hold {n_new} rows")
            n_w = con.execute(
                "SELECT count(*) FROM fact_weekly WHERE vintage_id LIKE 'synthetic@%' "
                "OR vintage_id IN (SELECT vintage_id FROM seed_vint)").fetchone()[0]
            con.execute("DELETE FROM fact_weekly WHERE vintage_id LIKE 'synthetic@%' "
                        "OR vintage_id IN (SELECT vintage_id FROM seed_vint)")
        else:
            n_w = con.execute("SELECT count(*) FROM fact_weekly WHERE vintage_id LIKE 'synthetic@%'").fetchone()[0]
            con.execute("DELETE FROM fact_weekly WHERE vintage_id LIKE 'synthetic@%'")
        print(f"deleted {n_w} fact_weekly rows on seed vintages")
        left = con.execute(DETECTION_SQL).fetchall()
        print(f"detection query rows: {len(left)}")
        rest = find_seed_vintages(con)
        print(f"seed vintages still under a real id: {len(rest)}")
        return 0 if not left and not rest else 1


if __name__ == "__main__":
    sys.exit(main())
