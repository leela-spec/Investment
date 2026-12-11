"""ipos-sectors: pull weekly sector prices, compute trend states, show the table.

  python -m ipos.sectors run      # pull (network) + compute + store   (weekly run calls this)
  python -m ipos.sectors pull     # pull + store prices only
  python -m ipos.sectors compute  # recompute from stored prices (no network)
  python -m ipos.sectors show [--md] [--all]
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys

import pandas as pd

from ipos.sectors import store
from ipos.sectors.config import load_config, load_holdings

_STATE_ORDER = {"favorable": 0, "neutral": 1, "unfavorable": 2}


def _run(args) -> int:
    cfg = load_config()
    as_of = dt.date.fromisoformat(args.as_of) if args.as_of else dt.date.today()
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    series = None
    con = store.connect_writable(args.db)
    try:
        store.ensure_schema(con)
        if args.cmd in ("run", "pull"):
            series = store.pull_series(cfg, as_of=as_of)
            n = store.store_prices(con, series, now)
            bad = {k: v.error for k, v in series.items() if v.status in ("failed", "stale")}
            print(f"pull: {len(series)} series, {n} weekly rows stored, {len(bad)} failed or stale")
            for k, e in bad.items():
                print(f"  ! {k}: {series[k].status} {e or ''}")
        if args.cmd in ("run", "compute"):
            rep = store.compute_and_store(con, cfg, series, now)
            print(f"compute: {rep['classified']} classified sector-weeks; skipped (no data): {rep['skipped'] or 'none'}")
    finally:
        con.close()
    return 0


def latest_table(con, cfg, *, only_mapped: bool = True) -> pd.DataFrame:
    df = con.execute("""SELECT sector_id, name, grp, region, clusters, week_end, state, direction, score,
                               rel13, rel26, rs_pctl, weeks_in_state, state_4w_ago, state_13w_ago
                        FROM v_sector_latest""").df()
    if only_mapped:
        df = df[df["clusters"].astype(str) != ""]
    df["_o"] = df["state"].map(_STATE_ORDER)
    return df.sort_values(["clusters", "_o", "score"], ascending=[True, True, False]).drop(columns="_o")


def _md(con, cfg, only_mapped: bool) -> str:
    hold = load_holdings()
    t = latest_table(con, cfg, only_mapped=only_mapped)
    wk = t["week_end"].max()
    cl = con.execute("SELECT * FROM cluster_weekly WHERE week_end = (SELECT max(week_end) FROM cluster_weekly)").df()
    lines = [f"Week ending {str(wk)[:10]}.", "", "| Cluster | State | Direction | Sectors | Held names |", "|---|---|---|---|---|"]
    for _, r in cl.sort_values("score_mean", ascending=False).iterrows():
        h = hold.get(r.cluster_id, {})
        names = ", ".join(h.get("names", [])) or "-"
        lines.append(f"| {r.cluster_id} | {r.state} | {r.direction} | {r.n_favorable} fav / {r.n_unfavorable} unfav of {r.n_sectors} | {names} |")
    lines += ["", "| Sector | State | Direction | 26w vs bench | RS pctl | Weeks in state | Cluster |", "|---|---|---|---|---|---|---|"]
    for _, r in t.iterrows():
        lines.append(f"| {r.sector_id} {r['name']} | {r.state} | {r.direction} | {r.rel26 * 100:+.1f}% | {r.rs_pctl:.0f} | "
                     f"{int(r.weeks_in_state)} | {r.clusters.replace(',', ', ')} |")
    return "\n".join(lines)


def _show(args) -> int:
    from ipos.warehouse.db import connect
    cfg = load_config()
    con = connect(args.db, read_only=True)
    try:
        if args.md:
            print(_md(con, cfg, not args.all))
        else:
            t = latest_table(con, cfg, only_mapped=not args.all)
            with pd.option_context("display.width", 200, "display.max_rows", 200, "display.max_colwidth", 38):
                print(t.drop(columns=["grp", "region"]).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    finally:
        con.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ipos-sectors", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default=None, help="warehouse path (default data/warehouse.duckdb)")
    sub = p.add_subparsers(dest="cmd")
    for name in ("run", "pull", "compute"):
        sp = sub.add_parser(name)
        sp.add_argument("--as-of", default=None, help="YYYY-MM-DD, default today")
    sh = sub.add_parser("show")
    sh.add_argument("--md", action="store_true", help="markdown tables (for docs)")
    sh.add_argument("--all", action="store_true", help="include sectors without a portfolio cluster")
    args = p.parse_args(argv if argv is not None else sys.argv[1:])
    if args.cmd is None:
        args = p.parse_args(["run"])
    return _show(args) if args.cmd == "show" else _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
