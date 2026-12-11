"""Machine A backfilled weekly history (series, module, regime, risk budget).

``fact_weekly`` / ``fact_score`` already hold every week back to each series'
first observation (the weekly run recomputes them in full from
``fact_observation``). The aggregate layer (``agg_module`` / ``agg_regime``) is
written only for the weeks a run executed. This command derives the missing
aggregate history with the SAME code as the live run:

* scores           : ``fact_score`` (``ipos.transforms.run.compute``)
* module / budget  : ``ipos.history.build`` (re-implementation of
  ``ipos.aggregate.modules.aggregate``, parity-tested)
* regime / scaler  : ``ipos.aggregate.regime`` via ``build.regime_history``

BASIS. Every row is computed today from the CURRENT (revised) observations,
not from the vintages that existed in the week itself. Rows therefore differ
from what a live run published at the time (revisions, later fixes) and carry
``basis = 'backfill_revised_data'``. They live in their own tables
(``backfill_series``, ``backfill_module``, ``backfill_budget``) and never in
``agg_module`` / ``agg_regime``, which stay live-run-only.

COVERAGE. A series counts in a week only once it has ``--min-weeks`` weekly
values (default 52, so its rolling percentile / z-score has a year of data).
Weeks before a series starts (HY_OAS / IG_OAS: FRED serves a rolling 3-year
window) aggregate over the remaining series; ``n_series`` / ``n_modules`` per
week say how many members and modules the number rests on. A module with no
member is dropped and the budget is re-normalised, exactly as the live run does.

Re-runnable: each run replaces the three tables completely (other sessions may
add data later). Writes the warehouse, so run it when no pipeline is running.

    .venv\\Scripts\\python.exe -I -m ipos.history.backfill [--since 2010-01-01]
        [--min-weeks 52] [--db PATH] [--out data/exports/machine-a/history_backfill]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

import duckdb
import pandas as pd

from ipos.config.load import REPO_ROOT, load_registry
from ipos.config.models import Registry
from ipos.history.build import (
    WAREHOUSE,
    _effective_weights,
    _git_sha,
    budget_history,
    module_history,
    regime_history,
)

BASIS = "backfill_revised_data"
DEFAULT_SINCE = dt.date(2010, 1, 1)
DEFAULT_MIN_WEEKS = 52
DEFAULT_OUT = Path("data") / "exports" / "machine-a" / "history_backfill"
TABLES = ("backfill_series", "backfill_module", "backfill_budget", "backfill_run")


def scored_series(con, since: dt.date, min_weeks: int) -> pd.DataFrame:
    """Weekly value + score per enabled series and week, with the number of
    weekly values the series had up to that week (``hist_weeks``)."""
    df = con.execute(
        """
        WITH w AS (
          SELECT series_id, as_of_date, value, obs_date,
                 row_number() OVER (PARTITION BY series_id ORDER BY as_of_date) AS hist_weeks
          FROM fact_weekly)
        SELECT s.as_of_date, s.series_id, d.module_id, w.value, w.obs_date,
               s.score_0_100 AS score, s.confidence_0_100 AS confidence,
               s.stale, w.hist_weeks
        FROM fact_score s
        JOIN dim_series d USING (series_id)
        JOIN w ON w.series_id = s.series_id AND w.as_of_date = s.as_of_date
        WHERE d.enabled AND s.as_of_date >= ? AND w.hist_weeks >= ?
        ORDER BY s.as_of_date, d.module_id, s.series_id
        """,
        [since, min_weeks],
    ).df()
    for c in ("as_of_date", "obs_date"):
        df[c] = pd.to_datetime(df[c]).dt.date
    df["stale"] = df["stale"].astype(bool)
    return df


def _with_member_weights(df: pd.DataFrame, registry: Registry) -> pd.DataFrame:
    wt = pd.Series(index=df.index, dtype=float)
    for (_, module_id), g in df.groupby(["as_of_date", "module_id"]):
        ids = list(g["series_id"])
        w = _effective_weights(registry, module_id, ids)
        wt.loc[g.index] = [w[s] for s in ids]
    out = df.copy()
    out["weight_in_module"] = wt
    return out


def build_backfill(con, registry: Registry, since: dt.date = DEFAULT_SINCE,
                   min_weeks: int = DEFAULT_MIN_WEEKS) -> dict[str, pd.DataFrame]:
    """Pure function of the read-only connection: returns the three frames."""
    sh = scored_series(con, since, min_weeks)
    if sh.empty:
        empty = pd.DataFrame()
        return dict(series=empty, module=empty, budget=empty)
    series_cols = sh.copy()
    sh = _with_member_weights(sh, registry)
    sh["data_state"] = "live"          # build.module_history counts these as live members
    sh["data_basis"] = "revised"
    mh = module_history(con, registry, _series=sh)
    bh = budget_history(con, registry, _modules=mh)
    rh = regime_history(con, registry, _budget=bh)

    contrib = [c for c in bh.columns if c.startswith("contrib_")]
    bh = bh.drop(columns=["live_only_budget", "n_live_modules"], errors="ignore")
    bh["n_modules"] = bh[contrib].notna().sum(axis=1)
    n_series = series_cols.groupby("as_of_date")["series_id"].nunique()
    n_full = (series_cols.assign(full=series_cols["hist_weeks"] >= 156)
              .groupby("as_of_date")["full"].sum())
    bh["n_series"] = bh["as_of_date"].map(n_series).astype(int)
    bh["n_series_full_window"] = bh["as_of_date"].map(n_full).astype(int)
    budget = bh.merge(
        rh[["as_of_date", "regime_label", "regime_confidence", "risk_scaler",
            "scaled_risk_budget", "atr_source"]], on="as_of_date", how="left")
    module = mh.drop(columns=["n_live", "placeholder_weight_share", "live_only_score"],
                     errors="ignore")
    return dict(series=series_cols, module=module, budget=budget)


def _stamp(df: pd.DataFrame, computed_at: dt.datetime, code: str) -> pd.DataFrame:
    out = df.copy()
    out.insert(0, "basis", BASIS)
    out["computed_at"] = computed_at
    out["code_version"] = code
    return out


def spans(frames: dict[str, pd.DataFrame]) -> dict:
    s, m = frames["series"], frames["module"]
    return dict(
        series={sid: [str(g["as_of_date"].min()), str(g["as_of_date"].max()), int(len(g))]
                for sid, g in s.groupby("series_id")},
        module={mid: [str(g["as_of_date"].min()), str(g["as_of_date"].max()), int(len(g))]
                for mid, g in m.groupby("module_id")},
    )


def store(con, frames: dict[str, pd.DataFrame], meta: dict, computed_at: dt.datetime) -> None:
    code = meta["code_version"]
    con.execute("BEGIN")
    try:
        for name, key in (("backfill_series", "series"), ("backfill_module", "module"),
                          ("backfill_budget", "budget")):
            df = _stamp(frames[key], computed_at, code)
            con.register("bf_df", df)
            con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM bf_df")
            con.unregister("bf_df")
        con.execute("CREATE OR REPLACE TABLE backfill_run AS SELECT ? AS basis, ? AS computed_at, "
                    "? AS code_version, ? AS meta_json", [BASIS, computed_at, code, json.dumps(meta)])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def write_csv(frames: dict[str, pd.DataFrame], meta: dict, out: Path, computed_at: dt.datetime) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, key in (("series.csv", "series"), ("module.csv", "module"), ("budget.csv", "budget")):
        _stamp(frames[key], computed_at, meta["code_version"]).to_csv(
            out / name, index=False, lineterminator="\n")
    (out / "manifest.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Machine A backfilled weekly history (replaces backfill_* tables).")
    ap.add_argument("--db", default=str(WAREHOUSE))
    ap.add_argument("--since", default=DEFAULT_SINCE.isoformat())
    ap.add_argument("--min-weeks", type=int, default=DEFAULT_MIN_WEEKS)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--no-store", action="store_true", help="compute and write CSV only")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if not out.is_absolute():
        out = REPO_ROOT / out

    registry = load_registry()
    since = dt.date.fromisoformat(args.since)
    computed_at = dt.datetime.now().replace(microsecond=0)
    con = duckdb.connect(args.db, read_only=args.no_store)
    try:
        frames = build_backfill(con, registry, since, args.min_weeks)
        if frames["budget"].empty:
            print("no scored weeks: nothing written", file=sys.stderr)
            return 1
        b = frames["budget"]
        meta = dict(
            basis=BASIS, computed_at=computed_at.isoformat(), code_version=_git_sha(),
            since=since.isoformat(), min_weeks=args.min_weeks,
            first_week=str(b["as_of_date"].min()), last_week=str(b["as_of_date"].max()),
            weeks=int(len(b)), spans=spans(frames),
            note="computed today from revised observations, not as-of vintages; "
                 "live weeks are agg_module / agg_regime",
        )
        if not args.no_store:
            store(con, frames, meta, computed_at)
    finally:
        con.close()
    write_csv(frames, meta, out, computed_at)
    full = int((b["n_modules"] == 8).sum())
    print(f"backfill weeks={len(b)} {meta['first_week']}..{meta['last_week']} "
          f"all_8_modules={full} stored={'no' if args.no_store else 'yes'} out={out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
