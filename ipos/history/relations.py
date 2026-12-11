"""Machine A relative development (MA-23): which areas moved together, and which moved first.

Pure functions over the history CSVs written by ``ipos.history.build`` (default ``data/exports/machine-a/history``)
and, for the shadow variant, ``history_real`` (MA-19: placeholders replaced by real FRED data, 156 weeks).
Nothing here forecasts, scores or changes a number; it describes the past of the stored module scores.

* ``rolling_corr``       correlation of weekly changes (1-week differences) of module scores between module pairs,
                         over a trailing window of 26 or 52 weekly changes.
* ``lead_lag``           correlation of each module's weekly change at week t with the reference's weekly change at
                         week t+k, k = -12..+12. A peak at k > 0 reads: the module moved k weeks before the
                         reference in this sample. References: the base risk budget and the SPX score.
* ``input_divergence``   score of each input minus the score of its module, per week.

Placeholder-only modules (``n_live == 0`` in the latest week, RM-11: Credit, Fundamentals, Liquidity) are left out by
default because their inputs are stand-in data. The shadow variant (``history_real``) includes all modules and is
labelled "(shadow, not used)" everywhere.

Caveat built into the numbers: the base budget is the mean of the module scores, so a module's weekly change moves the
budget in the same week (lag 0 is partly mechanical), and EquityRisk contains the SPX score itself.

Holiday-Friday artefact weeks (MA-26): ``detect_artefact_weeks`` finds, read-only on the warehouse, Fridays on which at
least 3 enabled series carry a stale vintage. ``exclude_weeks`` (default ``None`` = unchanged behaviour) drops the weekly
changes into and out of those weeks (the week itself and the week after) from the correlations and lead/lag.

CLI: ``python -I -m ipos.history.relations [--history DIR] [--real DIR] [--out DIR] [--db FILE]`` writes
``relations_corr.csv``, ``relations_leadlag.csv``, ``relations_divergence.csv`` and the ``_shadow`` variants (default folder:
the history folder), plus the ``_clean`` twins (artefact weeks excluded) when the warehouse check finds such weeks.
"""

from __future__ import annotations

import argparse
import itertools
import math
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_HISTORY = Path("data") / "exports" / "machine-a" / "history"
DEFAULT_REAL = Path("data") / "exports" / "machine-a" / "history_real"
WINDOWS = (26, 52)
MAX_LAG = 12
SPX_ID = "SPX"
REFERENCES = ("live_only_budget", "base_budget", "SPX_score")  # first = default P12 reference (MA-26)
REF_NOUN = {"live_only_budget": "budget", "base_budget": "budget", "SPX_score": "SPX score"}
ARTEFACT_MIN_SERIES = 3
DEFAULT_DB = Path("data") / "warehouse.duckdb"
TOP_N = 4
SHADOW_LABEL = "(shadow, not used)"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _dates(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["as_of_date"] = pd.to_datetime(out["as_of_date"])
    return out


def placeholder_only_modules(module_history: pd.DataFrame) -> list[str]:
    """Modules with ``n_live == 0`` (and at least one series) in the latest week (RM-11), sorted."""
    m = _dates(module_history)
    last = m[m["as_of_date"] == m["as_of_date"].max()]
    return sorted(last.loc[(last["n_live"] == 0) & (last["n_series"] > 0), "module_id"])


def select_modules(module_history: pd.DataFrame, include=None) -> list[str]:
    """Modules used: ``None`` = live modules only (placeholder-only left out), ``"all"`` = every module, or a list."""
    every = sorted(module_history["module_id"].unique())
    if include is None:
        skip = set(placeholder_only_modules(module_history))
        return [k for k in every if k not in skip]
    if isinstance(include, str):
        if include != "all":
            raise ValueError(f"include must be None, 'all' or a list of module ids, got {include!r}")
        return every
    inc = set(include)
    unknown = inc - set(every)
    if unknown:
        raise ValueError(f"unknown modules: {sorted(unknown)}")
    return [k for k in every if k in inc]


def detect_artefact_weeks(db_path, min_series: int = ARTEFACT_MIN_SERIES) -> tuple[list[str], str]:
    """Holiday-Friday artefact weeks from ``fact_weekly`` (read-only): ``(weeks, note)``.

    A week counts when at least ``min_series`` enabled series hold, on that Friday (``obs_date`` = week), a vintage that is
    not the newest vintage of the series (newest = largest ``vintage_id``; ids end in the vintage date). ``db_path`` None or
    unreadable -> ``([], note)`` and the caller skips the exclusion.
    """
    if db_path is None:
        return [], "No warehouse path given: holiday-vintage check skipped."
    p = Path(db_path)
    if not p.exists():
        return [], f"Warehouse not found ({p.name}): holiday-vintage check skipped."
    base = ("WITH nv AS (SELECT series_id, max(vintage_id) AS mv FROM fact_weekly GROUP BY 1) "
            "SELECT CAST(f.as_of_date AS VARCHAR), count(DISTINCT f.series_id) FROM fact_weekly f "
            "JOIN nv USING (series_id) {join} WHERE f.vintage_id <> nv.mv AND f.obs_date = f.as_of_date {flt} "
            "GROUP BY 1 HAVING count(DISTINCT f.series_id) >= ? ORDER BY 1")
    try:
        import duckdb
        con = duckdb.connect(str(p), read_only=True)
        try:
            try:
                rows = con.execute(base.format(join="JOIN dim_series s USING (series_id)", flt="AND s.enabled"),
                                   [int(min_series)]).fetchall()
            except duckdb.CatalogException:  # no dim_series: every series counts as enabled
                rows = con.execute(base.format(join="", flt=""), [int(min_series)]).fetchall()
        finally:
            con.close()
    except Exception as exc:  # pragma: no cover - environment dependent
        return [], f"fact_weekly unreadable ({type(exc).__name__}): holiday-vintage check skipped."
    weeks = [r[0] for r in rows]
    return weeks, f"holiday-vintage check: {len(weeks)} weeks with stale-vintage data in at least {min_series} enabled series"


def _excluded_rows(index, exclude_weeks) -> list:
    """Weeks whose weekly change is dropped: each excluded week (change into it) and the week after (change out of it)."""
    if not exclude_weeks:
        return []
    ex = {pd.Timestamp(w) for w in exclude_weeks}
    idx = list(index)
    out = []
    for i, t in enumerate(idx):
        if t in ex:
            out.append(t)
            if i + 1 < len(idx):
                out.append(idx[i + 1])
    return sorted(set(out))


def module_changes(module_history: pd.DataFrame, include=None, exclude_weeks=None) -> pd.DataFrame:
    """Weekly changes (1-week differences) of module scores: index = week, columns = modules.

    ``exclude_weeks`` (artefact weeks): the changes into and out of those weeks become NaN."""
    mods = select_modules(module_history, include)
    m = _dates(module_history)
    piv = m.pivot(index="as_of_date", columns="module_id", values="module_score").sort_index()
    ch = piv[mods].diff(1)
    rows = _excluded_rows(ch.index, exclude_weeks)
    if rows:
        ch.loc[rows] = np.nan
    return ch


def _clip(v: pd.Series | float):
    return np.clip(v, -1.0, 1.0)


def _round(v: float, nd: int = 6):
    return float("nan") if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), nd)


# --------------------------------------------------------------------------
# a. rolling correlation between modules
# --------------------------------------------------------------------------
def rolling_corr(module_history: pd.DataFrame, window: int, include=None, exclude_weeks=None) -> pd.DataFrame:
    """Rolling correlation of weekly module-score changes, one row per week and module pair (module_a < module_b).

    Columns: ``as_of_date, window_weeks, module_a, module_b, corr, n_weeks``. ``corr`` at week t uses the ``window``
    weekly changes ending at t (NaN until a full window exists, or when a module did not change in the window).
    With ``exclude_weeks`` the window stays ``window`` calendar weeks; the excluded changes drop out pairwise and
    ``n_weeks`` is the number of changes actually used (at least half the window is required).
    """
    ch = module_changes(module_history, include, exclude_weeks)
    clean = bool(exclude_weeks)
    full = np.arange(len(ch)) >= window  # a window of ``window`` weekly changes exists from this row on
    rows = []
    for a, b in itertools.combinations(ch.columns, 2):
        if clean:
            c = _clip(ch[a].rolling(window, min_periods=max(3, window // 2)).corr(ch[b])).where(full)
            nw = (ch[a].notna() & ch[b].notna()).rolling(window).sum().fillna(0).astype(int).to_numpy()
        else:
            c, nw = _clip(ch[a].rolling(window).corr(ch[b])), window
        part = pd.DataFrame({"as_of_date": ch.index, "window_weeks": window, "module_a": a, "module_b": b,
                             "corr": c.to_numpy(), "n_weeks": nw})
        rows.append(part)
    cols = ["as_of_date", "window_weeks", "module_a", "module_b", "corr", "n_weeks"]
    if not rows:
        return pd.DataFrame(columns=cols)
    out = pd.concat(rows, ignore_index=True)
    out["corr"] = out["corr"].round(6)
    return out.sort_values(["as_of_date", "module_a", "module_b"], kind="mergesort").reset_index(drop=True)[cols]


# --------------------------------------------------------------------------
# b. lead / lag
# --------------------------------------------------------------------------
def reference_changes(budget_history: pd.DataFrame, series_history: pd.DataFrame | None = None,
                      exclude_weeks=None) -> dict[str, pd.Series]:
    """Weekly changes of the references: the budget from live modules only (when ``live_only_budget`` is stored), the base
    budget and (when ``series_history`` is given) the SPX score. ``exclude_weeks``: changes into/out of those weeks -> NaN."""
    bh = _dates(budget_history).sort_values("as_of_date").set_index("as_of_date")
    refs = {}
    if "live_only_budget" in bh.columns and bh["live_only_budget"].notna().sum() >= 3:
        refs["live_only_budget"] = bh["live_only_budget"].diff(1)
    refs["base_budget"] = bh["base_risk_budget"].diff(1)
    if series_history is not None:
        s = _dates(series_history)
        spx = s[s["series_id"] == SPX_ID].sort_values("as_of_date").set_index("as_of_date")["score"]
        if len(spx):
            refs["SPX_score"] = spx.diff(1)
    for k, r in refs.items():
        rows = _excluded_rows(r.index, exclude_weeks)
        if rows:
            r = r.copy()
            r.loc[rows] = np.nan
            refs[k] = r
    return refs


def lead_lag(module_history: pd.DataFrame, budget_history: pd.DataFrame, max_lag: int = MAX_LAG,
             series_history: pd.DataFrame | None = None, include=None, exclude_weeks=None) -> pd.DataFrame:
    """Lagged correlation of each module's weekly change with the reference's weekly change, over the full window.

    ``corr`` at lag k = correlation of module change at week t with reference change at week t+k (pairwise complete).
    A peak at k > 0: the module moved k weeks before the reference in this sample.
    Columns: ``module_id, reference, lag, corr, n_weeks`` (n_weeks = weeks entering that correlation).
    """
    ch = module_changes(module_history, include, exclude_weeks)
    refs = reference_changes(budget_history, series_history, exclude_weeks)
    rows = []
    for ref, r in refs.items():
        r = r.reindex(ch.index)
        for k in ch.columns:
            for lag in range(-max_lag, max_lag + 1):
                x, y = ch[k], r.shift(-lag)
                ok = x.notna() & y.notna()
                n = int(ok.sum())
                c = float("nan")
                if n >= 3 and x[ok].std() > 0 and y[ok].std() > 0:
                    c = float(np.clip(x[ok].corr(y[ok]), -1.0, 1.0))
                rows.append((k, ref, lag, _round(c), n))
    out = pd.DataFrame(rows, columns=["module_id", "reference", "lag", "corr", "n_weeks"])
    return out.sort_values(["reference", "module_id", "lag"], kind="mergesort").reset_index(drop=True)


def peak_lags(ll: pd.DataFrame, exclude_zero: bool = False) -> pd.DataFrame:
    """Per (reference, module): the lag with the largest absolute correlation (ties: smaller |lag|, then smaller lag)."""
    d = ll.dropna(subset=["corr"]).copy()
    if exclude_zero:
        d = d[d["lag"] != 0]
    if d.empty:
        return pd.DataFrame(columns=["module_id", "reference", "lag", "corr", "n_weeks"])
    d["_a"], d["_l"] = d["corr"].abs(), d["lag"].abs()
    d = d.sort_values(["reference", "module_id", "_a", "_l", "lag"], ascending=[True, True, False, True, True], kind="mergesort")
    return d.groupby(["reference", "module_id"], sort=True).head(1).drop(columns=["_a", "_l"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# c. input divergence from the module
# --------------------------------------------------------------------------
def input_divergence(series_history: pd.DataFrame, module_history: pd.DataFrame) -> pd.DataFrame:
    """Score of each input minus the score of its module, per week.

    Columns: ``as_of_date, series_id, module_id, divergence, placeholder_input, module_placeholder_only,
    weight_in_module`` (NaN when the history has no weights).
    """
    s = _dates(series_history)
    m = _dates(module_history)[["as_of_date", "module_id", "module_score"]]
    j = s.merge(m, on=["as_of_date", "module_id"], how="left")
    po = set(placeholder_only_modules(module_history))
    out = pd.DataFrame({
        "as_of_date": j["as_of_date"], "series_id": j["series_id"], "module_id": j["module_id"],
        "divergence": (j["score"] - j["module_score"]).round(6),
        "placeholder_input": (j["data_state"] != "live") if "data_state" in j.columns else False,
        "module_placeholder_only": j["module_id"].isin(po),
        "weight_in_module": j["weight_in_module"] if "weight_in_module" in j.columns else float("nan")})
    return out.sort_values(["as_of_date", "module_id", "series_id"], kind="mergesort").reset_index(drop=True)


def top_divergence(div: pd.DataFrame, week, n: int = TOP_N, include_placeholder: bool = False) -> pd.DataFrame:
    """The ``n`` inputs with the largest absolute divergence in one week (default: live inputs of live modules only).

    Inputs with zero weight in their module (cross-checks that carry no weight) never take a slot."""
    d = div[div["as_of_date"] == pd.Timestamp(week)].dropna(subset=["divergence"]).copy()
    if "weight_in_module" in d.columns:
        d = d[d["weight_in_module"].fillna(1.0) != 0]
    if not include_placeholder:
        d = d[~d["placeholder_input"] & ~d["module_placeholder_only"]]
    d["_a"] = d["divergence"].abs()
    return d.sort_values(["_a", "series_id"], ascending=[False, True], kind="mergesort").head(n).drop(columns="_a").reset_index(drop=True)


# --------------------------------------------------------------------------
# panel payload (P12)
# --------------------------------------------------------------------------
def _clean(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v


def lag_verdict(z: list, mods: list[str], lags: list[int], n_changes: int, noun: str) -> str:
    """One plain sentence on whether any area moved before the reference (positive lags only), built from the numbers."""
    if n_changes <= 0:
        return ""
    band = 2 / math.sqrt(n_changes)
    best = None  # (|r|, lag, module, r): largest |r| at a positive lag, ties -> smaller lag
    for k, row in zip(mods, z):
        for g, c in zip(lags, row):
            if g > 0 and c is not None and (best is None or (abs(c), -g) > (best[0], -best[1])):
                best = (abs(c), g, k, c)
    if best is None:
        return ""
    _, g, k, c = best
    if abs(c) <= band:
        return (f"No area moved clearly before the {noun} in this sample (largest |r| at a lag above 0: "
                f"{_signed(c)} for {k} at lag {g:+d}; chance band \u00b1{band:.2f}).")
    return (f"Beyond the chance band: {k} moved {g} week{'s' if g != 1 else ''} before the {noun} (r {_signed(c)} at lag {g:+d}; chance band "
            f"\u00b1{band:.2f}); isolated peaks of this size can still arise by chance among {len(mods) * max(lags)} "
            f"area-lag cells tested.")


def _signed(v: float, d: int = 2) -> str:
    return f"{v:+.{d}f}"


def variant_payload(module_history: pd.DataFrame, budget_history: pd.DataFrame, series_history: pd.DataFrame,
                    include=None, include_placeholder_inputs: bool = False, exclude_weeks=None) -> dict:
    """All numbers P12 shows for one variant, JSON-ready (NaN -> None).

    ``exclude_weeks`` (artefact weeks): correlations and lead/lag skip the weekly changes into and out of them;
    ``n_excluded`` counts those weeks inside this variant and ``n_used`` gives, per window and week, the changes used."""
    mods = select_modules(module_history, include)
    ch = module_changes(module_history, include, exclude_weeks)
    weeks = [t.strftime("%Y-%m-%d") for t in ch.index]
    n = len(mods)
    corr: dict[str, list] = {}
    n_used: dict[str, list] = {}
    for w in WINDOWS:
        rc = rolling_corr(module_history, w, include, exclude_weeks)
        used = ch.notna().all(axis=1).rolling(w).sum() if n else pd.Series(np.nan, index=ch.index)
        n_used[str(w)] = [int(u) if i >= w and not math.isnan(u) else None for i, u in enumerate(used)]
        mat = np.full((len(weeks), n, n), np.nan)
        for i in range(n):
            mat[:, i, i] = 1.0
        wi = {t: i for i, t in enumerate(ch.index)}
        mi = {k: i for i, k in enumerate(mods)}
        for r in rc.itertuples(index=False):
            a, b = mi[r.module_a], mi[r.module_b]
            mat[wi[r.as_of_date], a, b] = mat[wi[r.as_of_date], b, a] = r.corr
        has = ~np.isnan(mat).any(axis=(1, 2))
        corr[str(w)] = [[_clean(round(float(v), 3)) for v in mat[i].ravel()] if has[i] else None for i in range(len(weeks))]
    ll = lead_lag(module_history, budget_history, MAX_LAG, series_history, include, exclude_weeks)
    lags = list(range(-MAX_LAG, MAX_LAG + 1))
    n_changes = int(ch.iloc[:, 0].notna().sum()) if n else 0
    leadlag, peaks, verdict = {}, {}, {}
    for ref in [r for r in REFERENCES if r in set(ll["reference"])]:
        d = ll[ll["reference"] == ref]
        z, nn = [], []
        for k in mods:
            dk = d[d["module_id"] == k].set_index("lag")
            z.append([_clean(round(float(dk.at[g, "corr"]), 3)) for g in lags])
            nn.append([int(dk.at[g, "n_weeks"]) for g in lags])
        leadlag[ref] = {"z": z, "n": nn}
        verdict[ref] = lag_verdict(z, mods, lags, n_changes, REF_NOUN[ref])
        pk = peak_lags(d)
        pk_nz = peak_lags(d, exclude_zero=True).set_index("module_id")
        peaks[ref] = [{"module": r.module_id, "lag": int(r.lag), "corr": round(float(r.corr), 3), "n": int(r.n_weeks),
                       "lag_nonzero": int(pk_nz.at[r.module_id, "lag"]) if r.module_id in pk_nz.index else None,
                       "corr_nonzero": round(float(pk_nz.at[r.module_id, "corr"]), 3) if r.module_id in pk_nz.index else None}
                      for r in pk.itertuples(index=False)]
    div = input_divergence(series_history, module_history)
    top = []
    for t in ch.index:
        tp = top_divergence(div, t, TOP_N, include_placeholder_inputs)
        top.append([[r.series_id, round(float(r.divergence), 1), r.module_id] for r in tp.itertuples(index=False)])
    last = div[div["as_of_date"] == div["as_of_date"].max()].dropna(subset=["divergence"])
    if not include_placeholder_inputs:
        last = last[~last["placeholder_input"] & ~last["module_placeholder_only"]]
    n_excl = len({t for t in (pd.Timestamp(w) for w in (exclude_weeks or ())) if t in set(ch.index)})
    return {"modules": mods, "weeks": weeks, "n_weeks": len(weeks), "n_inputs": int(len(last)), "n_changes": n_changes,
            "n_excluded": n_excl, "n_used": n_used, "verdict": verdict,
            "windows": list(WINDOWS), "corr": corr, "lags": lags, "leadlag": leadlag, "peaks": peaks, "top": top,
            "first_week": weeks[0] if weeks else None, "last_week": weeks[-1] if weeks else None}


def panel_payload(history: dict, real: dict | None, exclude_weeks=None) -> dict:
    """``history``/``real`` = dicts with ``module``, ``budget``, ``series`` frames. ``real`` None = no shadow variant.

    ``exclude_weeks``: artefact weeks left out of the correlations and lead/lag (default None = none)."""
    out = {"default": variant_payload(history["module"], history["budget"], history["series"],
                                      exclude_weeks=exclude_weeks),
           "excluded": placeholder_only_modules(history["module"]), "shadow": None,
           "artefact_weeks": sorted(exclude_weeks or ()), "default_ref": REFERENCES[0]}
    if real is not None:
        out["shadow"] = variant_payload(real["module"], real["budget"], real["series"], include="all",
                                        include_placeholder_inputs=True, exclude_weeks=exclude_weeks)
    return out


# --------------------------------------------------------------------------
# io + CLI
# --------------------------------------------------------------------------
def load_frames(history_dir) -> dict | None:
    """Read module, budget and series history from a folder; ``None`` when one of the three files is missing."""
    h = Path(history_dir)
    paths = {"module": h / "module_history.csv", "budget": h / "budget_history.csv", "series": h / "series_history.csv"}
    if not all(p.exists() for p in paths.values()):
        return None
    return {k: _dates(pd.read_csv(p)).sort_values("as_of_date", kind="mergesort").reset_index(drop=True)
            for k, p in paths.items()}


def compute_all(frames: dict, include=None, exclude_weeks=None) -> dict[str, pd.DataFrame]:
    """The three long frames for one variant (``include="all"`` for the shadow variant).

    The divergence frame keeps every input with its ``placeholder_input`` / ``module_placeholder_only`` flags.
    ``exclude_weeks``: correlations and lead/lag skip those weeks' changes; the divergence frame drops those weeks."""
    m, b, s = frames["module"], frames["budget"], frames["series"]
    corr = pd.concat([rolling_corr(m, w, include, exclude_weeks) for w in WINDOWS], ignore_index=True)
    ll = lead_lag(m, b, MAX_LAG, s, include, exclude_weeks)
    div = input_divergence(s, m)
    if exclude_weeks:
        div = div[~div["as_of_date"].isin({pd.Timestamp(w) for w in exclude_weeks})].reset_index(drop=True)
    return {"corr": corr, "leadlag": ll, "divergence": div}


def write_outputs(frames: dict, out_dir: Path, shadow: bool, exclude_weeks=None) -> list[Path]:
    """Write the three CSVs of one variant; with ``exclude_weeks`` they get the ``_clean`` suffix (the old files stay)."""
    res = compute_all(frames, include="all" if shadow else None, exclude_weeks=exclude_weeks)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    suffix = "_clean" if exclude_weeks else ""
    for name, df in res.items():
        p = out_dir / (f"relations_{name}_shadow{suffix}.csv" if shadow else f"relations_{name}{suffix}.csv")
        df = df.copy()
        if "as_of_date" in df.columns:
            df["as_of_date"] = df["as_of_date"].dt.strftime("%Y-%m-%d")
        df.to_csv(p, index=False, lineterminator="\n")
        paths.append(p)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Machine A relative development: correlation, lead/lag, input divergence.")
    ap.add_argument("--history", default=str(DEFAULT_HISTORY))
    ap.add_argument("--real", default=str(DEFAULT_REAL), help="history_real folder for the shadow variant; optional")
    ap.add_argument("--out", default=None, help="output folder (default: the history folder)")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="warehouse (read-only) for the holiday-vintage check; 'none' to skip")
    a = ap.parse_args(argv)
    out_dir = Path(a.out) if a.out else Path(a.history)
    frames = load_frames(a.history)
    if frames is None:
        raise SystemExit(f"history CSVs missing in {a.history}: run python -I -m ipos.history.build")
    for p in write_outputs(frames, out_dir, shadow=False):
        print(f"wrote {p}")
    real = load_frames(a.real) if a.real and a.real.lower() != "none" else None
    if real is None:
        print(f"no shadow history in {a.real}: shadow files skipped")
    else:
        for p in write_outputs(real, out_dir, shadow=True):
            print(f"wrote {p} {SHADOW_LABEL}")
    weeks, note = detect_artefact_weeks(None if a.db.lower() == "none" else Path(a.db))
    print(note + (": " + ", ".join(weeks) if weeks else ""))
    if weeks:
        for p in write_outputs(frames, out_dir, shadow=False, exclude_weeks=weeks):
            print(f"wrote {p} (artefact weeks excluded)")
        if real is not None:
            for p in write_outputs(real, out_dir, shadow=True, exclude_weeks=weeks):
                print(f"wrote {p} {SHADOW_LABEL} (artefact weeks excluded)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
