"""Machine A history layer: series, module, budget and regime history per week.

Every public function takes a (read-only) DuckDB connection and the loaded
``Registry`` and returns a pandas DataFrame. Nothing writes to the database.

Arithmetic mirrors ``ipos/aggregate/modules.py::aggregate`` (that function
writes to DuckDB, so it is re-implemented here as pure code; equality is proven
by tests/test_machine_a_history.py and by ``parity()`` below):

* module score / confidence : modules.py:48-61 (weighted mean over module
  members, weights from ``registry.weights.module_indicator_weights``,
  equal-weight fallback when the member weight total is <= 0)
* tilt                      : ``ipos.aggregate.modules._tilt`` (imported)
* base risk budget / overall confidence : modules.py:78-89 (weights over the
  modules that are present, renormalised by their sum)
* scaled risk budget        : modules.py:96 (base * risk_scaler)
* regime                    : ``ipos.aggregate.regime.classify_history`` and
  ``_weekly_ohlc`` (imported), driven exactly like ``classify_from_db``.

CLI: ``python -I -m ipos.history.build [--out data/exports/machine-a/history]``
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd

from ipos.aggregate.modules import _tilt
from ipos.aggregate.regime import _weekly_ohlc, classify_history
from ipos.config.load import REPO_ROOT, load_registry
from ipos.config.models import Registry

WAREHOUSE = REPO_ROOT / "data" / "warehouse.duckdb"
DEFAULT_OUT = Path("data") / "exports" / "machine-a" / "history"
REGIME_BENCHMARK = "SPX"  # same benchmark as ipos/run.py:42
PARITY_TOL = 1e-6

# Documented fallback list (docs/machine-a/findings.md E1 / DD-05 and
# docs/machine-a/analysis/build_research_pack_data.py:7 FROZEN): these 9 series
# hold fixture-like placeholder data. Used ONLY when the warehouse has no
# ``synthetic@`` vintages to derive the list from (see detect_placeholder_series).
# Empty since 2026-12-11: the nine formerly frozen FRED series (DFF, DTWEXBGS,
# HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL) are fetched live and their
# seed vintages are relabelled ``synthetic@`` (scripts/relabel_seed_vintages.py).
DOCUMENTED_PLACEHOLDERS: frozenset[str] = frozenset()


# --------------------------------------------------------------------------
# placeholder detection
# --------------------------------------------------------------------------
def detect_placeholder_history(
    con: duckdb.DuckDBPyConnection,
) -> tuple[dict[str, dt.date | None], str]:
    """Placeholder lineage per series, derived from ``fact_observation``.

    A series has placeholder lineage when the warehouse holds a ``synthetic@``
    fixture vintage for it AND every non-synthetic observation on or before the
    last fixture date carries the same value the fixture carries for that date
    (its "real" vintages are copies of the fixture). The value is the date of
    the first real observation AFTER the fixture end, or ``None`` when there is
    none: the series is a placeholder for every week before that date and
    ``live`` from then on. Series with a fixture and a real observation that
    differs from it (or exists where the fixture has none) before the fixture
    end are live and not listed. Returns (mapping, method), method being
    ``"derived"`` or ``"documented_fallback"``.
    """
    try:
        rows = con.execute(
            """
            WITH syn AS (
              SELECT series_id, obs_date, any_value(value) AS v
              FROM fact_observation WHERE vintage_id LIKE 'synthetic@%'
              GROUP BY 1, 2),
            syn_end AS (SELECT series_id, max(obs_date) AS d FROM syn GROUP BY 1),
            real AS (
              SELECT DISTINCT series_id, obs_date, value AS v
              FROM fact_observation WHERE vintage_id NOT LIKE 'synthetic@%')
            SELECT e.series_id,
                   min(r.obs_date) FILTER (WHERE r.obs_date > e.d) AS first_new,
                   count(*) FILTER (
                     WHERE r.obs_date <= e.d
                       AND (s.v IS NULL OR abs(r.v - s.v) > 1e-9 * abs(s.v) + 1e-12)) AS n_mismatch
            FROM syn_end e
            LEFT JOIN real r ON r.series_id = e.series_id
            LEFT JOIN syn s ON s.series_id = r.series_id AND s.obs_date = r.obs_date
            GROUP BY 1
            """
        ).fetchall()
    except duckdb.Error:
        rows = []
    if not rows:
        return {sid: None for sid in DOCUMENTED_PLACEHOLDERS}, "documented_fallback"
    return {sid: first_new for sid, first_new, n_mis in rows if n_mis == 0}, "derived"


def detect_placeholder_series(con: duckdb.DuckDBPyConnection) -> tuple[set[str], str]:
    """Series that are placeholders NOW (no real observation after the fixture end).

    Returns (ids, method); see ``detect_placeholder_history`` for the per-week rule.
    """
    hist, method = detect_placeholder_history(con)
    return {sid for sid, first_new in hist.items() if first_new is None}, method


def _live_from(placeholders) -> dict[str, dt.date | None]:
    """Normalise a placeholder argument: a set means "placeholder in every week"."""
    if placeholders is None:
        return {}
    if isinstance(placeholders, dict):
        return dict(placeholders)
    return {sid: None for sid in placeholders}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _enabled_scores(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """fact_score for enabled series, restricted to weeks where ALL enabled
    series have a score (the weeks every aggregate can be computed for)."""
    df = con.execute(
        """
        SELECT s.as_of_date, s.series_id, s.score_0_100 AS score,
               s.confidence_0_100 AS confidence, s.stale, d.module_id
        FROM fact_score s JOIN dim_series d USING (series_id)
        WHERE d.enabled
        ORDER BY s.as_of_date, s.series_id
        """
    ).df()
    if df.empty:
        return df
    n_enabled = con.execute("SELECT count(*) FROM dim_series WHERE enabled").fetchone()[0]
    counts = df.groupby("as_of_date")["series_id"].transform("count")
    out = df[counts == n_enabled].copy()
    out["as_of_date"] = pd.to_datetime(out["as_of_date"]).dt.date
    return out.reset_index(drop=True)


def _effective_weights(registry: Registry, module_id: str, series_ids: list[str]) -> dict[str, float]:
    """Normalised member weights, mirroring modules.py:48-52."""
    iw = registry.weights.module_indicator_weights.get(module_id, {})
    total_w = sum(iw.get(s, 0.0) for s in series_ids)
    if total_w <= 0:  # equal-weight fallback (modules.py:50-52)
        return {s: 1.0 / len(series_ids) for s in series_ids}
    return {s: iw.get(s, 0.0) / total_w for s in series_ids}


def _wmean(weights: dict[str, float], values: dict[str, float]) -> float:
    """modules.py:53-54 on already-normalised weights."""
    return sum(weights[s] * values[s] for s in weights)


def _delta(df: pd.DataFrame, col: str, weeks: int, by: str | None = None) -> pd.Series:
    """col(t) - col(t - weeks*7 days), matched on the date (NaN when absent)."""
    key = ["as_of_date"] + ([by] if by else [])
    cur = df[key + [col]].copy()
    prev = cur.copy()
    prev["as_of_date"] = prev["as_of_date"].map(lambda d: d + dt.timedelta(days=7 * weeks))
    prev = prev.rename(columns={col: "_prev"})
    merged = cur.merge(prev, on=key, how="left")
    return (merged[col] - merged["_prev"]).set_axis(df.index)


# --------------------------------------------------------------------------
# a. series_history
# --------------------------------------------------------------------------
def series_history(
    con: duckdb.DuckDBPyConnection,
    registry: Registry,
    placeholder_ids: set[str] | dict[str, dt.date | None] | None = None,
) -> pd.DataFrame:
    """One row per (as_of_date, series_id) for every complete week.

    ``placeholder_ids``: a set (placeholder in every week) or the mapping from
    ``detect_placeholder_history`` (placeholder until the first real observation
    after the fixture end, ``live`` from the week that contains it).
    """
    sc = _enabled_scores(con)
    if placeholder_ids is None:
        placeholder_ids, _ = detect_placeholder_history(con)
    live_from = _live_from(placeholder_ids)
    if sc.empty:
        return pd.DataFrame(columns=[
            "as_of_date", "series_id", "score", "confidence", "stale", "module_id",
            "weight_in_module", "data_state", "data_basis"])
    wmap: dict[tuple[str, str], float] = {}
    for module_id, g in sc.groupby("module_id"):
        ids = sorted(g["series_id"].unique())
        for sid, w in _effective_weights(registry, module_id, ids).items():
            wmap[(module_id, sid)] = w
    sc["weight_in_module"] = [wmap[(m, s)] for m, s in zip(sc["module_id"], sc["series_id"])]
    # A placeholder series is fixture-like (every non-synthetic observation equals
    # the synthetic fixture value) up to the fixture end. It stays "placeholder"
    # in every week before its first real observation after the fixture end and is
    # "live" from the first week on or after that date (m1).
    def _is_placeholder(sid: str, wk: dt.date) -> bool:
        if sid not in live_from:
            return False
        first_real = live_from[sid]
        return first_real is None or wk < first_real

    ph_flag = [_is_placeholder(s, w) for s, w in zip(sc["series_id"], sc["as_of_date"])]
    sc["data_state"] = ["placeholder" if f else "live" for f in ph_flag]
    sc["data_basis"] = ["placeholder" if f else "real" for f in ph_flag]
    sc["stale"] = sc["stale"].astype(bool)
    cols = ["as_of_date", "series_id", "score", "confidence", "stale", "module_id",
            "weight_in_module", "data_state", "data_basis"]
    return sc[cols].sort_values(["as_of_date", "module_id", "series_id"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# b. module_history
# --------------------------------------------------------------------------
def module_history(
    con: duckdb.DuckDBPyConnection,
    registry: Registry,
    placeholder_ids: set[str] | None = None,
    _series: pd.DataFrame | None = None,
) -> pd.DataFrame:
    sh = _series if _series is not None else series_history(con, registry, placeholder_ids)
    rows = []
    for (wk, module_id), g in sh.groupby(["as_of_date", "module_id"], sort=True):
        ids = list(g["series_id"])
        score = dict(zip(g["series_id"], g["score"]))
        conf = dict(zip(g["series_id"], g["confidence"]))
        w = _effective_weights(registry, module_id, ids)
        mscore, mconf = _wmean(w, score), _wmean(w, conf)
        # live member = live data AND weight > 0 (a zero-weight member never moves the score, m2)
        live = [s for s, st in zip(g["series_id"], g["data_state"]) if st == "live" and w[s] > 0]
        ph_share = sum(w[s] for s in ids if s not in live)
        if live:
            wl = _effective_weights(registry, module_id, live)
            live_score = _wmean(wl, score)
        else:
            live_score = math.nan
        stance = registry.modules[module_id].stance_dim if module_id in registry.modules else module_id
        rows.append(dict(
            as_of_date=wk, module_id=module_id, stance_dim=stance,
            module_score=mscore, module_confidence=mconf, tilt=_tilt(mscore),
            n_series=len(ids), n_live=len(live),
            placeholder_weight_share=ph_share, live_only_score=live_score))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["module_id", "as_of_date"]).reset_index(drop=True)
    df["change_4w"] = _delta(df, "module_score", 4, by="module_id")
    df["change_12w"] = _delta(df, "module_score", 12, by="module_id")
    cols = ["as_of_date", "module_id", "stance_dim", "module_score", "module_confidence", "tilt",
            "change_4w", "change_12w", "n_series", "n_live", "placeholder_weight_share",
            "live_only_score"]
    return df[cols].sort_values(["as_of_date", "module_id"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# c. budget_history
# --------------------------------------------------------------------------
def budget_history(
    con: duckdb.DuckDBPyConnection,
    registry: Registry,
    placeholder_ids: set[str] | None = None,
    _modules: pd.DataFrame | None = None,
) -> pd.DataFrame:
    mh = _modules if _modules is not None else module_history(con, registry, placeholder_ids)
    rb_w = registry.weights.risk_budget_weights
    all_modules = sorted(rb_w)
    rows = []
    for wk, g in mh.groupby("as_of_date", sort=True):
        m_score = dict(zip(g["module_id"], g["module_score"]))
        m_conf = dict(zip(g["module_id"], g["module_confidence"]))
        m_live = dict(zip(g["module_id"], g["live_only_score"]))
        covered = {m: w for m, w in rb_w.items() if m in m_score}  # modules.py:78
        tot = sum(covered.values())
        if tot > 0:
            base = sum(w * m_score[m] for m, w in covered.items()) / tot
            conf = sum(w * m_conf[m] for m, w in covered.items()) / tot
            disp = math.sqrt(sum(w / tot * (m_score[m] - base) ** 2 for m, w in covered.items()))
        else:
            base = conf = 0.0
            disp = math.nan
        row = dict(as_of_date=wk, base_risk_budget=base, overall_confidence=conf, dispersion=disp)
        for m in all_modules:
            row[f"contrib_{m}"] = (covered[m] / tot * (m_score[m] - 50.0)) if m in covered and tot > 0 else math.nan
        live_cov = {m: w for m, w in covered.items() if not math.isnan(m_live[m])}
        lt = sum(live_cov.values())
        row["live_only_budget"] = (
            sum(w * m_live[m] for m, w in live_cov.items()) / lt if lt > 0 else math.nan)
        row["n_live_modules"] = len(live_cov)
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values("as_of_date").reset_index(drop=True)
    df["change_1w"] = _delta(df, "base_risk_budget", 1)
    df["change_4w"] = _delta(df, "base_risk_budget", 4)
    return df


# --------------------------------------------------------------------------
# d. regime_history
# --------------------------------------------------------------------------
def classify_week(con: duckdb.DuckDBPyConnection, benchmark: str, as_of: dt.date):
    """Same decision path as ``classify_from_db`` (regime.py:262-273)."""
    ohlc = _weekly_ohlc(con, benchmark, as_of)
    if ohlc is not None:
        highs, lows, closes = ohlc
        return classify_history(closes, highs, lows)
    rows = con.execute(
        "SELECT value FROM fact_weekly WHERE series_id = ? AND as_of_date <= ? "
        "ORDER BY as_of_date",
        [benchmark, as_of],
    ).fetchall()
    return classify_history([float(r[0]) for r in rows])


def regime_history(
    con: duckdb.DuckDBPyConnection,
    registry: Registry,
    placeholder_ids: set[str] | None = None,
    benchmark: str = REGIME_BENCHMARK,
    _budget: pd.DataFrame | None = None,
) -> pd.DataFrame:
    bh = _budget if _budget is not None else budget_history(con, registry, placeholder_ids)
    rows = []
    for wk, base in zip(bh["as_of_date"], bh["base_risk_budget"]):
        r = classify_week(con, benchmark, wk)
        rows.append(dict(
            as_of_date=wk, regime_label=r.label, regime_confidence=r.confidence,
            risk_scaler=r.risk_scaler, base_risk_budget=base,
            scaled_risk_budget=base * r.risk_scaler,  # modules.py:96
            atr_source=(r.features or {}).get("atr_source")))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# parity against the stored agg_module / agg_regime rows
# --------------------------------------------------------------------------
def parity(con, mh: pd.DataFrame, bh: pd.DataFrame, rh: pd.DataFrame) -> dict:
    """Compare every stored week with the recomputation. Returns
    {checked_weeks, matched_weeks, mismatches:[{week,column,stored,computed,...}], weeks:[...]}"""
    am = con.execute(
        "SELECT as_of_date, module_id, module_score, module_confidence, stance_value "
        "FROM agg_module ORDER BY 1, 2").df()
    ar = con.execute(
        "SELECT as_of_date, risk_budget_0_100, confidence_0_100, regime_label, risk_scaler, "
        "regime_confidence FROM agg_regime ORDER BY 1").df()
    for d in (am, ar):
        d["as_of_date"] = pd.to_datetime(d["as_of_date"]).dt.date
    weeks = sorted(set(ar["as_of_date"]) | set(am["as_of_date"]))
    mism: list[dict] = []
    per_week: dict[dt.date, int] = {wk: 0 for wk in weeks}
    n_cols = 0

    def num(wk, col, stored, computed, key=""):
        nonlocal n_cols
        n_cols += 1
        ok = (stored is not None and computed is not None
              and not (isinstance(computed, float) and math.isnan(computed))
              and abs(float(stored) - float(computed)) <= PARITY_TOL)
        if not ok:
            per_week[wk] += 1
            mism.append(dict(week=str(wk), column=f"{key}{col}", stored=stored, computed=computed))

    mh_i = mh.set_index(["as_of_date", "module_id"])
    for r in am.itertuples():
        if (r.as_of_date, r.module_id) not in mh_i.index:
            per_week[r.as_of_date] += 1
            mism.append(dict(week=str(r.as_of_date), column=f"{r.module_id}", stored="row", computed="missing"))
            continue
        c = mh_i.loc[(r.as_of_date, r.module_id)]
        num(r.as_of_date, "module_score", r.module_score, c.module_score, f"{r.module_id}.")
        num(r.as_of_date, "module_confidence", r.module_confidence, c.module_confidence, f"{r.module_id}.")
        num(r.as_of_date, "stance_value", r.stance_value, c.tilt, f"{r.module_id}.")
    bh_i = bh.set_index("as_of_date")
    rh_i = rh.set_index("as_of_date")
    for r in ar.itertuples():
        if r.as_of_date not in rh_i.index:
            per_week[r.as_of_date] += 1
            mism.append(dict(week=str(r.as_of_date), column="agg_regime", stored="row", computed="missing"))
            continue
        c, b = rh_i.loc[r.as_of_date], bh_i.loc[r.as_of_date]
        num(r.as_of_date, "risk_budget_0_100", r.risk_budget_0_100, c.scaled_risk_budget)
        num(r.as_of_date, "confidence_0_100", r.confidence_0_100, b.overall_confidence)
        num(r.as_of_date, "risk_scaler", r.risk_scaler, c.risk_scaler)
        num(r.as_of_date, "regime_confidence", r.regime_confidence, c.regime_confidence)
        n_cols += 1
        if r.regime_label != c.regime_label:
            per_week[r.as_of_date] += 1
            mism.append(dict(week=str(r.as_of_date), column="regime_label",
                             stored=r.regime_label, computed=c.regime_label))
    matched = sum(1 for wk in weeks if per_week[wk] == 0)
    return dict(checked_weeks=len(weeks), matched_weeks=matched, checked_columns=n_cols,
                mismatches=mism, tolerance=PARITY_TOL,
                weeks=[str(w) for w in weeks])


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _git_sha() -> str:
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=20)
        return out.stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def build_all(con, registry: Registry) -> dict[str, pd.DataFrame | dict]:
    hist, method = detect_placeholder_history(con)
    ph = {sid for sid, first_new in hist.items() if first_new is None}  # placeholder now
    sh = series_history(con, registry, hist)
    mh = module_history(con, registry, ph, _series=sh)
    bh = budget_history(con, registry, ph, _modules=mh)
    rh = regime_history(con, registry, ph, _budget=bh)
    return dict(series=sh, module=mh, budget=bh, regime=rh,
                placeholders=sorted(ph), placeholder_method=method)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Machine A history layer (read-only).")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--db", default=str(WAREHOUSE))
    ap.add_argument("--strict", action="store_true",
                    help="exit 2 when any stored week fails parity (default: report only)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if not out.is_absolute():
        out = REPO_ROOT / out
    out.mkdir(parents=True, exist_ok=True)

    registry = load_registry()
    con = duckdb.connect(args.db, read_only=True)
    try:
        res = build_all(con, registry)
        par = parity(con, res["module"], res["budget"], res["regime"])
    finally:
        con.close()

    files = {"series_history.csv": res["series"], "module_history.csv": res["module"],
             "budget_history.csv": res["budget"], "regime_history.csv": res["regime"]}
    for name, df in files.items():
        df.to_csv(out / name, index=False, lineterminator="\n")

    weeks = sorted(res["budget"]["as_of_date"])
    manifest = {
        "as_of": str(weeks[-1]) if weeks else None,
        "git_commit": _git_sha(),
        "row_counts": {n: int(len(d)) for n, d in files.items()},
        "first_week": str(weeks[0]) if weeks else None,
        "last_week": str(weeks[-1]) if weeks else None,
        "weeks": len(weeks),
        "parity": {k: par[k] for k in ("checked_weeks", "matched_weeks", "checked_columns",
                                       "tolerance", "mismatches", "weeks")},
        "placeholder_series": res["placeholders"],
        "placeholder_method": res["placeholder_method"],
        "regime_benchmark": REGIME_BENCHMARK,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8", newline="\n")
    print(f"weeks={len(weeks)} parity={par['matched_weeks']}/{par['checked_weeks']} "
          f"placeholders={len(res['placeholders'])} out={out}")
    if args.strict and par["matched_weeks"] != par["checked_weeks"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
