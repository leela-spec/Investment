"""Warehouse tables for the sector layer and the pull/compute orchestration.

Own tables only (never touches fact_observation or the Machine A scores):
  sector_dim, sector_cluster, sector_price_weekly, sector_weekly, cluster_weekly
  and views v_sector_latest, v_sector_changes.
Re-runs are idempotent: prices upsert on (sector_id, week_end); derived tables
are deleted and rewritten per sector.
"""

from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass, field

import duckdb
import pandas as pd

from ipos.config.models import RegistryEntry, Source
from ipos.etl import yahoo
from ipos.etl.base import PullResult, run_fallback
from ipos.sectors import calc
from ipos.sectors.config import SectorsConfig

SCHEMA = """
CREATE TABLE IF NOT EXISTS sector_dim (
  sector_id VARCHAR PRIMARY KEY, name VARCHAR, grp VARCHAR, region VARCHAR, ticker VARCHAR,
  benchmark_id VARCHAR, clusters VARCHAR, note VARCHAR,
  source_type VARCHAR, status VARCHAR, stale BOOLEAN, error VARCHAR,
  first_week DATE, last_week DATE, weeks INTEGER, updated_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS sector_cluster (sector_id VARCHAR, cluster_id VARCHAR, PRIMARY KEY (sector_id, cluster_id));
CREATE TABLE IF NOT EXISTS sector_price_weekly (
  sector_id VARCHAR, week_end DATE, close DOUBLE, last_obs_date DATE, source_type VARCHAR, ingested_at TIMESTAMP,
  PRIMARY KEY (sector_id, week_end));
CREATE TABLE IF NOT EXISTS sector_weekly (
  sector_id VARCHAR, week_end DATE, close DOUBLE, bench_close DOUBLE, rs DOUBLE,
  mom13 DOUBLE, mom26 DOUBLE, rel13 DOUBLE, rel26 DOUBLE, te_week DOUBLE, z13 DOUBLE, z26 DOUBLE, z_dir DOUBLE,
  ma40 DOUBLE, pct_vs_ma40 DOUBLE, ma40_slope DOUBLE, rs_pctl DOUBLE,
  score DOUBLE, state VARCHAR, direction VARCHAR, state_prev VARCHAR, direction_prev VARCHAR, weeks_in_state INTEGER,
  PRIMARY KEY (sector_id, week_end));
CREATE TABLE IF NOT EXISTS cluster_weekly (
  cluster_id VARCHAR, week_end DATE, n_sectors INTEGER, score_mean DOUBLE, z_dir_mean DOUBLE,
  n_favorable INTEGER, n_unfavorable INTEGER, state VARCHAR, direction VARCHAR,
  PRIMARY KEY (cluster_id, week_end));
CREATE OR REPLACE VIEW v_sector_latest AS
  SELECT w.*, d.name, d.grp, d.region, d.clusters,
         (SELECT p.state FROM sector_weekly p WHERE p.sector_id = w.sector_id
            AND p.week_end = w.week_end - INTERVAL 28 DAY) AS state_4w_ago,
         (SELECT p.state FROM sector_weekly p WHERE p.sector_id = w.sector_id
            AND p.week_end = w.week_end - INTERVAL 91 DAY) AS state_13w_ago
  FROM sector_weekly w JOIN sector_dim d USING (sector_id)
  WHERE w.week_end = (SELECT max(week_end) FROM sector_weekly x WHERE x.sector_id = w.sector_id)
    AND w.state IS NOT NULL;
CREATE OR REPLACE VIEW v_sector_changes AS
  SELECT sector_id, week_end, state_prev, state, direction_prev, direction, score
  FROM sector_weekly
  WHERE state IS NOT NULL AND (state IS DISTINCT FROM state_prev OR direction IS DISTINCT FROM direction_prev)
    AND state_prev IS NOT NULL;
"""


def ensure_schema(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(SCHEMA)


def connect_writable(db_path=None, *, retries: int = 6, wait: float = 10.0) -> duckdb.DuckDBPyConnection:
    """DuckDB is single-writer: another IPOS session may hold the file for a
    short time, so retry before giving up."""
    from ipos.warehouse.db import connect

    last: Exception | None = None
    for _ in range(retries):
        try:
            return connect(db_path)
        except duckdb.IOException as exc:     # lock held by another process
            last = exc
            time.sleep(wait)
    raise RuntimeError(f"warehouse is locked by another process: {last}")


# --- pull ---------------------------------------------------------------

def yahoo_total_return(entry, source: Source, start, end) -> pd.DataFrame:
    """Yahoo daily ADJUSTED close (dividends included) so a high-yield sector
    is not penalised against its benchmark; falls back to the plain close for
    symbols without adjclose (indices, crypto)."""
    result = yahoo._fetch(source.locator, start, end)
    ts = result.get("timestamp") or []
    adj = (((result.get("indicators") or {}).get("adjclose")) or [{}])[0].get("adjclose")
    closes = adj or yahoo._quote(result).get("close") or []
    rows = [{"obs_date": dt.datetime.fromtimestamp(t, dt.timezone.utc).date(), "value": float(c)}
            for t, c in zip(ts, closes) if c is not None]
    if not rows:
        raise RuntimeError(f"yahoo returned no usable data for {source.locator}")
    return pd.DataFrame(rows)


CONNECTORS = {"yahoo": yahoo_total_return}


def _entry(series_id: str, name: str, ticker: str, chain: list[str]) -> RegistryEntry:
    return RegistryEntry(
        series_id=f"SECTOR_{series_id}", name=name, asset_class="sector",
        sources=[Source(type=t, locator=ticker) for t in chain],
        higher_is_better=True, scoring_method="percentile", module_id="sectors")


@dataclass
class SeriesStatus:
    sector_id: str
    status: str = "ok"             # ok | stale | failed | short_history
    source_type: str | None = None
    stale: bool = False
    error: str | None = None
    weekly: pd.DataFrame = field(default_factory=pd.DataFrame)


def pull_series(cfg: SectorsConfig, *, as_of: dt.date, connectors: dict | None = None) -> dict[str, SeriesStatus]:
    """Pull every benchmark and universe ticker through the existing fallback
    executor (archive + stale replay) and resample to weekly. Never raises."""
    conns = connectors if connectors is not None else CONNECTORS
    start = dt.date.fromisoformat(cfg.rule.history_start)
    items = [(k, b.name, b.ticker) for k, b in cfg.benchmarks.items()] + [(s.id, s.name, s.ticker) for s in cfg.universe]
    out: dict[str, SeriesStatus] = {}
    for sid, name, ticker in items:
        try:
            res: PullResult = run_fallback(_entry(sid, name, ticker, cfg.source_chain), conns,
                                           start=start, end=as_of, pull_date=as_of)
        except Exception as exc:     # e.g. archive write problem: degrade, never abort the run
            out[sid] = SeriesStatus(sid, "failed", error=f"{type(exc).__name__}: {exc}")
            continue
        st = SeriesStatus(sid, source_type=res.source_type, stale=res.stale, error=res.error)
        if not res.ok:
            st.status = "failed"
        else:
            st.weekly = calc.to_weekly(res.df, as_of)
            st.status = "stale" if res.stale else "ok"
            if len(st.weekly) < cfg.rule.min_weeks + cfg.rule.ma_weeks:
                st.status = "short_history" if not res.stale else "stale"
        out[sid] = st
    return out


# --- persist + compute --------------------------------------------------

def store_prices(con: duckdb.DuckDBPyConnection, series: dict[str, SeriesStatus], now: dt.datetime) -> int:
    n = 0
    for sid, st in series.items():
        if st.weekly.empty:
            continue
        df = st.weekly.copy()
        df["sector_id"], df["source_type"], df["ingested_at"] = sid, st.source_type, now
        con.register("px", df)
        con.execute("""INSERT OR REPLACE INTO sector_price_weekly
                       SELECT sector_id, week_end::DATE, close, last_obs_date::DATE, source_type, ingested_at FROM px""")
        con.unregister("px")
        n += len(df)
    return n


def _weekly_from_db(con, sector_id: str) -> pd.Series:
    d = con.execute("SELECT week_end, close FROM sector_price_weekly WHERE sector_id = ? ORDER BY week_end",
                    [sector_id]).df()
    return pd.Series(d["close"].values, index=pd.to_datetime(d["week_end"]).dt.date, dtype="float64")


def compute_and_store(con: duckdb.DuckDBPyConnection, cfg: SectorsConfig,
                      series: dict[str, SeriesStatus] | None, now: dt.datetime) -> dict:
    """Recompute metrics from the stored weekly prices for every sector, plus
    cluster rollups, and rewrite the derived tables. ``series`` (from a pull)
    only supplies status/source; with None (compute-only) status comes from
    what is in the database."""
    rule = cfg.rule
    prev = {r[0]: r for r in con.execute(
        "SELECT sector_id, source_type, status, stale, error FROM sector_dim").fetchall()}
    frames: list[pd.DataFrame] = []
    con.execute("DELETE FROM sector_cluster")
    report = {"classified": 0, "skipped": []}
    metas = [(b_id, b.name, "benchmark", b.region, b.ticker, None, [], None) for b_id, b in cfg.benchmarks.items()]
    metas += [(s.id, s.name, s.group, s.region, s.ticker, s.benchmark, s.clusters, s.note) for s in cfg.universe]
    for sid, name, grp, region, ticker, bench_id, clusters, note in metas:
        px = _weekly_from_db(con, sid)
        st = (series or {}).get(sid)
        if st is not None:
            status, src, stale, err = st.status, st.source_type, st.stale, st.error
        else:
            p = prev.get(sid)
            status, src, stale, err = (p[2], p[1], bool(p[3]), p[4]) if p else ("failed", None, False, "never pulled")
        if px.empty and status == "ok":
            status = "failed"
        if bench_id is not None:
            bpx = _weekly_from_db(con, bench_id)
            m = calc.compute_metrics(px, bpx, rule) if len(px) and len(bpx) else pd.DataFrame()
            if m.empty:
                report["skipped"].append(sid)
            else:
                m = m.reset_index()
                m["sector_id"] = sid
                frames.append(m)
                if status in ("ok", "short_history") and m["state"].notna().sum() == 0:
                    status = "short_history"
        con.execute("DELETE FROM sector_weekly WHERE sector_id = ?", [sid])
        for c in clusters:
            con.execute("INSERT OR REPLACE INTO sector_cluster VALUES (?, ?)", [sid, c])
        con.execute("""INSERT OR REPLACE INTO sector_dim VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    [sid, name, grp, region, ticker, bench_id, ",".join(clusters), note, src, status, stale, err,
                     px.index.min() if len(px) else None, px.index.max() if len(px) else None, len(px), now])
    if frames:
        allm = pd.concat(frames, ignore_index=True)
        cols = ["sector_id", "week_end", "close", "bench_close", "rs", "mom13", "mom26", "rel13", "rel26", "te_week",
                "z13", "z26", "z_dir", "ma40", "pct_vs_ma40", "ma40_slope", "rs_pctl", "score", "state",
                "direction", "state_prev", "direction_prev", "weeks_in_state"]
        allm = allm[cols].copy()
        allm["week_end"] = pd.to_datetime(allm["week_end"]).dt.date
        allm["weeks_in_state"] = allm["weeks_in_state"].astype("Int64")
        con.register("sw", allm)
        con.execute("INSERT OR REPLACE INTO sector_weekly SELECT * FROM sw")
        con.unregister("sw")
        report["classified"] = int(allm["state"].notna().sum())
        # cluster rollup over mapped, classified sectors
        con.execute("DELETE FROM cluster_weekly")
        members = {s.id: s.clusters for s in cfg.universe}
        rows = []
        for cid in {c for cl in members.values() for c in cl}:
            ids = [k for k, v in members.items() if cid in v]
            ws = allm[allm["sector_id"].isin(ids)][["week_end", "sector_id", "score", "z_dir"]]
            r = calc.cluster_rollup(ws, rule) if not ws.empty else pd.DataFrame()
            if not r.empty:
                r.insert(0, "cluster_id", cid)
                rows.append(r)
        if rows:
            cw = pd.concat(rows, ignore_index=True)
            cw = cw[["cluster_id", "week_end", "n_sectors", "score_mean", "z_dir_mean", "n_favorable",
                     "n_unfavorable", "state", "direction"]]
            con.register("cw", cw)
            con.execute("INSERT OR REPLACE INTO cluster_weekly SELECT * FROM cw")
            con.unregister("cw")
    return report
