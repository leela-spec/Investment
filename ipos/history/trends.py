"""Machine A trend panel (P0 of the dashboard): what is favorable, what is not, which way is it moving.

``load_section()`` reads, read-only, the warehouse (``backfill_*`` history with the live-run weeks laid over it, sector and
cluster tables) or, without backfill tables, the history CSVs of ``ipos.history.build``, plus the research markers file, and
returns the panel's HTML (inline SVG, no network) and scoped CSS. ``ipos.history.dashboard`` embeds it as panel P0; there
is no separate page.  Code computes every number; the panel only draws them.

Rules (all shown in the page legend, all constants below):
- State of a 0-100 score (higher = more supportive): >= FAVORABLE favorable, <= UNFAVORABLE unfavorable, else neutral.
  These are the D3 default cut points (40 / 60); D3 is NOT decided, the page says so.  The combined risk budget is
  judged against its own history instead (upper quarter / middle half / lower quarter), as the D3 sheet recommends.
- A module whose inputs are all stale seed data has no state ("no live data"); its score is shown grey.
- Direction over 4 and 13 weeks = score now minus score then; beyond +/- the threshold it is improving / worsening.
- Stale input: seed data (data_basis placeholder), stale flag of the build, or last observation older than the limit
  for its frequency.  Stale page: newest week older than PAGE_STALE_DAYS.
- Weeks that exist in the warehouse (agg_regime) are live weekly rows; the other history weeks are backfilled
  (recomputed).  A marker column in the history CSVs overrides this when present.

Research markers (``ipos.history.markers``) sit on the same rows: small coloured dots on the history line at the date
the research said it, a consensus chip per row, and a highlighted row when 2 or more sources agree.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import re
from pathlib import Path

import pandas as pd

from ipos.history import markers as mkr

DEFAULT_HISTORY = Path("data") / "exports" / "machine-a" / "history"
DEFAULT_DB = Path("data") / "warehouse.duckdb"

FAVORABLE = 60.0
UNFAVORABLE = 40.0
DIR_THRESH = {4: 6.0, 13: 12.0}  # score points; about the median absolute 4/13-week move of the module scores
BUDGET_THRESH = {4: 3.0, 13: 6.0}  # budget points; the budget is an average, it moves less
HORIZONS = (4, 13)
PAGE_STALE_DAYS = 9
OBS_LIMIT_DAYS = {"D": 10, "W": 21, "M": 62}  # last observation older than this = stale, by frequency
MARKER_COLS = ("origin", "row_origin", "data_origin", "history_kind", "is_backfilled", "backfilled")
STATE_LABEL = {"favorable": "Favorable", "neutral": "Neutral", "unfavorable": "Unfavorable", "nodata": "No live data"}
DIR_LABEL = {"improving": "improving", "stable": "stable", "worsening": "worsening", "na": "n/a"}
DIR_ARROW = {"improving": "↗", "stable": "→", "worsening": "↘", "na": "·"}
MODULE_LABELS = {"Commodities": "Commodities", "Credit": "Credit spreads", "EquityRisk": "Equity risk appetite", "FX": "US dollar and FX",
                 "Fundamentals": "Economy and sentiment", "GrowthRisk": "Growth outlook (yield curve)", "Liquidity": "Central bank liquidity",
                 "RatesLiquidity": "Rates and liquidity conditions"}
REGIME_CSS = {"TRENDY": "r-trendy", "CHOPPY": "r-choppy", "UNCERTAIN": "r-uncertain"}


# ---------------------------------------------------------------- rules

def isnan(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (not isinstance(v, (int, float, str)) and pd.isna(v))


def state_of(score, live: bool = True) -> str:
    if isnan(score):
        return "nodata"
    if not live:
        return "nodata"
    s = float(score)
    if s >= FAVORABLE:
        return "favorable"
    if s <= UNFAVORABLE:
        return "unfavorable"
    return "neutral"


def direction_of(delta, thresh: float) -> str:
    if isnan(delta):
        return "na"
    if delta >= thresh:
        return "improving"
    if delta <= -thresh:
        return "worsening"
    return "stable"


def value_at(ts: pd.Series, when: pd.Timestamp, max_gap_days: int = 6):
    """Last value at or before ``when`` (index = Timestamp), NaN when none within ``max_gap_days``."""
    s = ts.dropna()
    s = s[s.index <= when]
    if s.empty or (when - s.index[-1]).days > max_gap_days:
        return float("nan")
    return float(s.iloc[-1])


def obs_stale(last_obs, as_of: pd.Timestamp, freq: str | None) -> bool:
    if last_obs is None or isnan(last_obs):
        return False
    limit = OBS_LIMIT_DAYS.get((freq or "D").upper(), 10)
    return (as_of - pd.Timestamp(last_obs)).days > limit


def budget_state(value, history: pd.Series) -> tuple[str, float, float]:
    """State of the budget against its own history: upper quarter favorable, lower quarter unfavorable."""
    q1, q3 = float(history.quantile(0.25)), float(history.quantile(0.75))
    if isnan(value):
        return "nodata", q1, q3
    if value >= q3:
        return "favorable", q1, q3
    if value <= q1:
        return "unfavorable", q1, q3
    return "neutral", q1, q3


def week_origins(weeks: list[pd.Timestamp], marker_frame: pd.DataFrame | None, stored: set[str] | None) -> dict[str, str]:
    """week -> 'live' (stored weekly row), 'backfill' (recomputed) or 'unknown'. A marker column wins."""
    out = {}
    if marker_frame is not None:
        col = next((c for c in MARKER_COLS if c in marker_frame.columns), None)
        if col is not None:
            for _, r in marker_frame.iterrows():
                v = str(r[col]).strip().lower()
                bf = v in ("true", "1", "backfill", "backfilled", "recomputed", "history", "seed_replay")
                out[_wk(r["as_of_date"])] = "backfill" if bf else "live"
            return {_wk(w): out.get(_wk(w), "unknown") for w in weeks}
    if stored is None:
        return {_wk(w): "unknown" for w in weeks}
    return {_wk(w): ("live" if _wk(w) in stored else "backfill") for w in weeks}


def _wk(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


def run_length(labels: list[str]) -> tuple[str, int]:
    """Current label and how many trailing weeks it has held."""
    if not labels:
        return "", 0
    n = 1
    while n < len(labels) and labels[-1 - n] == labels[-1]:
        n += 1
    return labels[-1], n


# ---------------------------------------------------------------- loading

def _read(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if "as_of_date" in df.columns:
        df["as_of_date"] = pd.to_datetime(df["as_of_date"])
        df = df.sort_values("as_of_date").reset_index(drop=True)
    return df


def load_frames(history_dir: Path) -> dict:
    h = Path(history_dir)
    f = {k: _read(h / f"{k}_history.csv") for k in ("budget", "module", "series", "regime")}
    missing = [k for k, v in f.items() if v is None]
    if missing:
        raise FileNotFoundError(f"history CSVs missing in {h}: {missing}; run python -I -m ipos.history.build")
    return f


def _connect(db_path, tries: int = 12, wait: float = 5.0):
    """Read-only DuckDB connection. Another session may hold the write lock during a pipeline run: retry for about a minute."""
    import time

    import duckdb
    for i in range(tries):
        try:
            return duckdb.connect(str(db_path), read_only=True)
        except duckdb.IOException as exc:
            if i == tries - 1:
                raise RuntimeError(f"warehouse {db_path} is locked by another process (a pipeline run?); try again when it finishes: {exc}") from exc
            time.sleep(wait)


def _table_set(con) -> set[str]:
    return {r[0] for r in con.execute("select table_name from information_schema.tables").fetchall()}


def load_frames_warehouse(db_path: Path | None) -> dict | None:
    """History straight from the warehouse (read-only): ``backfill_*`` tables (ipos.history.backfill, revised data,
    one row per week since 2010) with the live-run weeks of ``agg_module`` / ``agg_regime`` laid over them.

    Returns the same frame dict as ``load_frames`` (budget, module, series, regime) plus ``stored`` (live weeks) and
    ``source`` text, or None when the backfill tables are absent. Placeholder lineage comes from
    ``ipos.history.build.detect_placeholder_history`` (seed data is flagged, never hidden)."""
    if db_path is None or not Path(db_path).exists():
        return None
    import duckdb
    con = _connect(db_path)
    try:
        tabs = _table_set(con)
        if not {"backfill_budget", "backfill_module", "backfill_series"} <= tabs:
            return None
        bud = con.execute("select * from backfill_budget order by as_of_date").fetchdf()
        mod = con.execute("select * from backfill_module order by as_of_date, module_id").fetchdf()
        ser = con.execute("select * from backfill_series order by as_of_date, series_id").fetchdf()
        agg_m = con.execute("select as_of_date,module_id,module_score from agg_module").fetchdf() if "agg_module" in tabs else None
        agg_r = con.execute("select as_of_date,risk_budget_0_100,regime_label,risk_scaler,regime_confidence,params_json from agg_regime").fetchdf() \
            if "agg_regime" in tabs else None
        try:
            from ipos.history import build as _build
            ph, ph_method = _build.detect_placeholder_history(con)
        except Exception:  # placeholder lineage unknown: say so, flag nothing
            ph, ph_method = {}, "unavailable"
    finally:
        con.close()
    for df in (bud, mod, ser):
        df["as_of_date"] = pd.to_datetime(df["as_of_date"])
    if "obs_date" in ser.columns:
        ser["obs_date"] = pd.to_datetime(ser["obs_date"])
    live_from = {k: (pd.Timestamp(v) if v is not None else None) for k, v in ph.items()}
    ser["data_basis"] = ["placeholder" if (s in live_from and (live_from[s] is None or w < live_from[s])) else "real"
                         for s, w in zip(ser["series_id"], ser["as_of_date"])]
    ser["weight_in_module"] = 0.0
    n = ser.assign(ph=(ser["data_basis"] == "placeholder")).groupby(["as_of_date", "module_id"]).agg(
        n_series=("series_id", "size"), n_ph=("ph", "sum")).reset_index()
    n["n_live"] = n["n_series"] - n["n_ph"]
    n["placeholder_weight_share"] = n["n_ph"] / n["n_series"]
    mod = mod.drop(columns=[c for c in ("n_series",) if c in mod.columns]).merge(
        n[["as_of_date", "module_id", "n_series", "n_live", "placeholder_weight_share"]], on=["as_of_date", "module_id"], how="left")
    mod["live_only_score"] = float("nan")
    stored: set[str] = set()
    if agg_m is not None and len(agg_m):  # live run values replace the recomputed ones in their weeks
        agg_m["as_of_date"] = pd.to_datetime(agg_m["as_of_date"])
        key = mod.set_index(["as_of_date", "module_id"])
        for r in agg_m.itertuples(index=False):
            if (r.as_of_date, r.module_id) in key.index:
                mod.loc[(mod["as_of_date"] == r.as_of_date) & (mod["module_id"] == r.module_id), "module_score"] = r.module_score
    reg = bud[["as_of_date", "regime_label", "regime_confidence", "risk_scaler", "base_risk_budget", "scaled_risk_budget"]].copy()
    if agg_r is not None and len(agg_r):
        agg_r["as_of_date"] = pd.to_datetime(agg_r["as_of_date"])
        for r in agg_r.itertuples(index=False):
            stored.add(_wk(r.as_of_date))
            hit = reg["as_of_date"] == r.as_of_date
            if not hit.any():
                continue
            try:
                base = json.loads(r.params_json).get("base_risk_budget")
            except (TypeError, ValueError):
                base = None
            reg.loc[hit, ["regime_label", "risk_scaler", "scaled_risk_budget"]] = [r.regime_label, r.risk_scaler, r.risk_budget_0_100]
            if r.regime_confidence is not None and not isnan(r.regime_confidence):
                reg.loc[hit, "regime_confidence"] = r.regime_confidence
            if base is not None:
                reg.loc[hit, "base_risk_budget"] = base
                bud.loc[bud["as_of_date"] == r.as_of_date, "base_risk_budget"] = base
    return dict(budget=bud, module=mod, series=ser, regime=reg, stored=stored,
                source=f"warehouse backfill tables (revised data) with live-run weeks laid over; placeholder lineage {ph_method}")


def load_warehouse(db_path: Path | None, as_of: pd.Timestamp | None = None) -> dict:
    """Read-only: stored weeks, series info, last observation per series at the newest week. Empty dict when absent."""
    out = {"stored": None, "info": {}, "raw": {}, "note": ""}
    if db_path is None or not Path(db_path).exists():
        out["note"] = "warehouse not found: last observation dates, sources and raw values are not shown"
        return out
    import duckdb  # local import: the pure rules above need no database
    con = _connect(db_path)
    try:
        tables = {r[0] for r in con.execute("select table_name from information_schema.tables").fetchall()}
        if "agg_regime" in tables:
            out["stored"] = {_wk(r[0]) for r in con.execute("select as_of_date from agg_regime").fetchall()}
        if "dim_series" in tables:
            for r in con.execute("select series_id,name,unit,source_type,source_locator,higher_is_better,frequency "
                                 "from dim_series").fetchall():
                out["info"][r[0]] = dict(name=r[1], unit=r[2], source=f"{r[3]} {r[4]}", higher=r[5], freq=r[6],
                                         last_obs=None, ingested=None)
        if "fact_weekly" in tables:
            raw_last = con.execute("select max(as_of_date) from fact_weekly").fetchone()[0]
            out["raw_last"] = _wk(raw_last) if raw_last is not None else None
            last = as_of.date() if as_of is not None else raw_last  # observations as known at the history's newest week
            if last is not None:
                for sid, obs, ing in con.execute(
                        "select series_id, max(obs_date), max(ingested_at) from fact_weekly where as_of_date = ? group by 1",
                        [last]).fetchall():
                    if sid in out["info"]:
                        out["info"][sid]["last_obs"] = pd.Timestamp(obs) if obs is not None else None
                        out["info"][sid]["ingested"] = _wk(ing) if ing is not None else None
    finally:
        con.close()
    return out


def raw_from_frames(frames: dict) -> dict[str, pd.Series]:
    s = frames["series"]
    if "value" not in s.columns:
        return {}
    return {sid: pd.Series(g["value"].to_numpy(), index=pd.DatetimeIndex(g["as_of_date"])) for sid, g in s.groupby("series_id")}


def load_raw_values(db_path: Path | None, since: pd.Timestamp) -> dict[str, pd.Series]:
    """Weekly raw value per series since ``since`` (read-only); {} when unavailable."""
    if db_path is None or not Path(db_path).exists():
        return {}
    import duckdb
    con = _connect(db_path)
    try:
        if "fact_weekly" not in {r[0] for r in con.execute("select table_name from information_schema.tables").fetchall()}:
            return {}
        df = con.execute("select series_id, as_of_date, value from fact_weekly where as_of_date >= ? order by 1,2",
                         [since.date()]).fetchdf()
    finally:
        con.close()
    out = {}
    for sid, g in df.groupby("series_id"):
        out[sid] = pd.Series(g["value"].to_numpy(), index=pd.to_datetime(g["as_of_date"]))
    return out


# ---------------------------------------------------------------- entities

def make_entity(eid: str, label: str, kind: str, dates: list[pd.Timestamp], scores: list[float], classes: list[str],
                *, live: bool = True, parent: str | None = None, note: str = "", flags: list[str] | None = None,
                last_obs: str | None = None, source: str = "", extra: dict | None = None) -> dict:
    """One row of the page: score history plus the computed state and direction."""
    ts = pd.Series(scores, index=pd.DatetimeIndex(dates), dtype="float64")
    now_date = ts.index[-1]
    now = float(ts.iloc[-1]) if len(ts) else float("nan")
    e = dict(id=eid, label=label, kind=kind, parent=parent, score=now, as_of=_wk(now_date), live=live, note=note,
             flags=list(flags or []), last_obs=last_obs, source=source, dates=[_wk(d) for d in dates],
             scores=[None if isnan(x) else float(x) for x in scores], classes=classes, extra=extra or {})
    e["state"] = state_of(now, live)
    for h in HORIZONS:
        then = value_at(ts, now_date - pd.Timedelta(days=7 * h))
        delta = now - then if not isnan(then) else float("nan")
        e[f"d{h}"] = None if isnan(delta) else float(delta)
        e[f"dir{h}"] = direction_of(delta, DIR_THRESH[h])
    prev = value_at(ts, now_date - pd.Timedelta(days=7))
    e["d1"] = None if isnan(prev) else float(now - prev)
    e["state_prev"] = state_of(prev, live)
    st4 = value_at(ts, now_date - pd.Timedelta(days=28))
    e["state_4w"] = state_of(st4, live)
    e["v1"], e["v4"], e["v13"] = (None if isnan(v) else float(v) for v in (prev, st4, value_at(ts, now_date - pd.Timedelta(days=7 * 13))))
    e["disp"] = label
    return e


def build_entities(frames: dict, wh: dict, origins: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """(module entities, series entities). Series carry ``parent`` = module id."""
    m, s = frames["module"], frames["series"]
    last = m["as_of_date"].max()
    info = wh.get("info", {})
    series_ents = []
    for sid, g in s.groupby("series_id", sort=True):
        g = g.sort_values("as_of_date")
        cls = []
        for _, r in g.iterrows():
            if str(r.get("data_basis", "real")) == "placeholder":
                cls.append("ph")
            else:
                cls.append("bf" if origins.get(_wk(r["as_of_date"])) == "backfill" else "live")
        lastrow = g.iloc[-1]
        inf = info.get(sid, {})
        placeholder = str(lastrow.get("data_basis", "real")) == "placeholder"
        lo = inf.get("last_obs")
        if "obs_date" in g.columns and not isnan(lastrow["obs_date"]):  # warehouse frames carry the observation date per week
            lo = pd.Timestamp(lastrow["obs_date"])
        stale = bool(lastrow.get("stale", False)) or placeholder or obs_stale(lo, pd.Timestamp(lastrow["as_of_date"]), inf.get("freq"))
        flags = []
        if placeholder:
            flags.append("seed data, not live")
        elif stale:
            flags.append("stale")
        if lo is not None and not isnan(lo) and obs_stale(lo, pd.Timestamp(lastrow["as_of_date"]), inf.get("freq")):
            flags.append(f"last observation {_wk(lo)}")
        if pd.Timestamp(lastrow["as_of_date"]) < last:
            flags.append(f"no row for {_wk(last)}")
        ent = make_entity(f"t-s-{sid}", sid, "series", list(g["as_of_date"]), list(g["score"]), cls, live=not stale,
                          parent=str(lastrow["module_id"]), flags=flags, last_obs=_wk(lo) if lo is not None and not isnan(lo) else None,
                          source=inf.get("source", ""), note=inf.get("name", ""),
                          extra=dict(unit=inf.get("unit"), freq=inf.get("freq"), ingested=inf.get("ingested"),
                                     higher=inf.get("higher"), weight=float(lastrow.get("weight_in_module", 0) or 0),
                                     placeholder=placeholder, stale=stale, sid=sid))
        series_ents.append(ent)
    by_mod: dict[str, list[dict]] = {}
    for e in series_ents:
        by_mod.setdefault(e["parent"], []).append(e)
    mods = []
    for mid, g in m.groupby("module_id", sort=True):
        g = g.sort_values("as_of_date")
        cls = []
        for _, r in g.iterrows():
            if float(r.get("placeholder_weight_share", 0) or 0) >= 0.999:
                cls.append("ph")
            else:
                cls.append("bf" if origins.get(_wk(r["as_of_date"])) == "backfill" else "live")
        lr = g.iloc[-1]
        kids = by_mod.get(mid, [])
        n_live = int(lr.get("n_live", 0) or 0)
        share = float(lr.get("placeholder_weight_share", 0) or 0)
        live = n_live > 0 and share < 0.999
        flags = []
        if not live:
            flags.append("all inputs are seed data")
        elif share > 0:
            flags.append(f"{share * 100:.0f}% of weight is seed data")
        olds = [k["last_obs"] for k in kids if k["last_obs"]]
        liv = [k for k in kids if k["live"] and k["score"] is not None and not isnan(k["score"])]
        weakest = min(liv, key=lambda k: k["score"]) if liv else None
        strongest = max(liv, key=lambda k: k["score"]) if liv else None
        ent = make_entity(f"t-m-{mid}", mid, "module", list(g["as_of_date"]), list(g["module_score"]), cls, live=live,
                          flags=flags, last_obs=min(olds) if olds else None,
                          extra=dict(n_series=int(lr.get("n_series", 0) or 0), n_live=n_live, share=share,
                                     live_only=None if isnan(lr.get("live_only_score")) else float(lr["live_only_score"]),
                                     newest_obs=max(olds) if olds else None,
                                     weakest=(weakest["note"] or weakest["label"], weakest["score"]) if weakest else None,
                                     strongest=(strongest["note"] or strongest["label"], strongest["score"]) if strongest else None,
                                     mid=mid))
        mods.append(ent)
    return mods, series_ents


# ---------------------------------------------------------------- headline

def _contrib_reason(b: pd.DataFrame, h: int) -> str:
    """Plain sentence: how the base budget moved over h weeks and which modules explain it."""
    last = b.iloc[-1]
    when = last["as_of_date"] - pd.Timedelta(days=7 * h)
    prior = b[b["as_of_date"] <= when]
    if prior.empty or (when - prior.iloc[-1]["as_of_date"]).days > 6:
        return f"No week {h} weeks back in the stored history."
    p = prior.iloc[-1]
    cols = [c for c in b.columns if c.startswith("contrib_")]
    deltas = {c[len("contrib_"):]: float(last[c] - p[c]) for c in cols if not isnan(last[c]) and not isnan(p[c])}
    total = float(last["base_risk_budget"] - p["base_risk_budget"])
    top = sorted(deltas.items(), key=lambda kv: -abs(kv[1]))[:2]
    parts = ", ".join(f"{k} {v:+.1f}" for k, v in top if abs(v) >= 0.05)
    verb = "rose" if total > 0.05 else "fell" if total < -0.05 else "was flat"
    base = f"Base budget {verb} {abs(total):.1f} points over {h} weeks ({p['base_risk_budget']:.1f} to {last['base_risk_budget']:.1f})"
    return base + (f"; most of it from {parts}." if parts and verb != "was flat" else ".")


def finalize_labels(ents: list[dict], cluster_names: dict[str, str] | None = None) -> None:
    """Plain names for the operator; the internal id stays in the tooltip (``label``)."""
    for e in ents:
        if e["kind"] == "module":
            e["disp"] = MODULE_LABELS.get(e["label"], e["label"])
        elif e["kind"] == "series":
            e["disp"] = e["note"] or e["label"]
        elif e["kind"] == "cluster":
            e["disp"] = (cluster_names or {}).get(e["label"]) or e["label"].replace("_", " ").title()
        else:
            e["disp"] = short_name(e["note"]) if e.get("note") else e["label"]


def build_headline(frames: dict, mods: list[dict], series: list[dict], origins: dict[str, str]) -> dict:
    b, r = frames["budget"], frames["regime"]
    last = b.iloc[-1]
    base_ts = pd.Series(b["base_risk_budget"].to_numpy(), index=pd.DatetimeIndex(b["as_of_date"]))
    sc_ts = pd.Series(r["scaled_risk_budget"].to_numpy(), index=pd.DatetimeIndex(r["as_of_date"]))
    bstate, q1, q3 = budget_state(float(last["base_risk_budget"]), b["base_risk_budget"])
    pct = float((b["base_risk_budget"] <= last["base_risk_budget"]).mean() * 100)
    now = pd.Timestamp(last["as_of_date"])
    rl = r["regime_label"].astype(str).tolist()
    label, n = run_length(rl)
    since = _wk(r["as_of_date"].iloc[len(r) - n])
    lr = r.iloc[-1]
    prev_labels = {h: (rl[-1 - h] if len(rl) > h else None) for h in HORIZONS}
    chg = {}
    for h in HORIZONS:
        row = dict(base=None, scaled=None, dir=None)
        t_b = value_at(base_ts, now - pd.Timedelta(days=7 * h))
        t_s = value_at(sc_ts, now - pd.Timedelta(days=7 * h))
        if not isnan(t_b):
            row["base"] = float(last["base_risk_budget"] - t_b)
        if not isnan(t_s):
            row["scaled"] = float(lr["scaled_risk_budget"] - t_s)
        row["dir"] = direction_of(row["base"] if row["base"] is not None else float("nan"), BUDGET_THRESH[h])
        row["reason"] = _contrib_reason(b, h)
        chg[h] = row
    counts = {"favorable": 0, "neutral": 0, "unfavorable": 0, "nodata": 0}
    for e in mods:
        counts[e["state"]] += 1
    n_ph = sum(1 for e in series if e["extra"]["placeholder"])
    n_stale = sum(1 for e in series if e["extra"]["stale"] and not e["extra"]["placeholder"])
    return dict(
        as_of=_wk(now), base=float(last["base_risk_budget"]), scaled=float(lr["scaled_risk_budget"]),
        scaler=float(lr["risk_scaler"]), confidence=float(last["overall_confidence"]), regime=label, regime_conf=float(lr["regime_confidence"]),
        regime_since=since, regime_weeks=n, regime_prev=prev_labels, budget_state=bstate, q1=q1, q3=q3, pct=pct, chg=chg,
        counts=counts, n_series=len(series), n_live=len(series) - n_ph - n_stale, n_placeholder=n_ph, n_stale=n_stale,
        base_dates=[_wk(d) for d in b["as_of_date"]], base_vals=[float(v) for v in b["base_risk_budget"]],
        scaled_vals=[float(v) for v in r["scaled_risk_budget"]], regime_labels=rl, regime_dates=[_wk(d) for d in r["as_of_date"]],
        base_cls=[("bf" if origins.get(_wk(d)) == "backfill" else "live") for d in b["as_of_date"]])


# ---------------------------------------------------------------- what changed

def verdict_text(hd: dict, n_changes: int) -> str:
    """One plain sentence computed from the data (the strip above the tiles)."""
    c = hd["counts"]
    own = {"favorable": "upper quarter of its own history", "unfavorable": "lower quarter of its own history", "neutral": "middle half of its own history",
           "nodata": "no value"}[hd["budget_state"]]
    d4 = hd["chg"][4]["base"]
    move = "" if d4 is None else (f", {'up' if d4 > 0 else 'down'} {abs(d4):.1f} over 4 weeks" if abs(d4) >= 0.05 else ", flat over 4 weeks")
    nod = f" ({c['nodata']} without live data)" if c["nodata"] else ""
    return (f"{c['favorable']} favorable, {c['neutral']} neutral and {c['unfavorable']} unfavorable macro areas{nod}. "
            f"Usable risk budget {hd['scaled']:.0f} of 100 (base {hd['base']:.0f}, {own}){move}. Regime {hd['regime']} for {hd['regime_weeks']} weeks. "
            f"{n_changes} state change{'' if n_changes == 1 else 's'} this week. Data as of {hd['as_of']}.")


KIND_WORD = {"module": "macro area", "series": "input", "sector": "sector", "industry": "industry", "market": "market line", "cluster": "cluster"}


def _transition(e: dict, then: str, now: str, when: str, v_then, v_now) -> dict:
    up = STATE_RANK.get(now, 1) > STATE_RANK.get(then, 1)
    nums = "" if v_then is None or v_now is None else f" ({v_then:.0f} → {v_now:.0f})"
    return dict(kind="flip", up=up, link=e["id"], text=f"{e.get('disp') or e['label']} ({KIND_WORD.get(e['kind'], e['kind'])}): "
                                                      f"{STATE_LABEL[then]} → {STATE_LABEL[now]}{nums}, week of {when}")


def what_changed(headline: dict, ents: list[dict]) -> list[dict]:
    """State transitions first (regime, macro areas, inputs, sectors, clusters), then crossings within 4 weeks, then the biggest one-week moves."""
    items = []
    rl, dates = headline["regime_labels"], headline["regime_dates"]
    if len(rl) > 1 and rl[-1] != rl[-2]:
        items.append(dict(kind="flip", up=True, link="t-d-regime", text=f"Regime: {rl[-2]} → {rl[-1]}, week of {dates[-1]}"))
    order = {"module": 0, "series": 1, "cluster": 2, "sector": 3, "industry": 3, "market": 4}
    flips = [e for e in ents if e["state_prev"] != e["state"] and "nodata" not in (e["state"], e["state_prev"]) and not (e["kind"] == "series" and not e["live"])]
    for e in sorted(flips, key=lambda e: (order.get(e["kind"], 9), e["label"])):
        items.append(_transition(e, e["state_prev"], e["state"], e["as_of"], e.get("v1"), e["score"] if e["kind"] in ("module", "series") else None))
    seen = {i["link"] for i in items}
    for e in ents:
        if e["id"] in seen or (e["kind"] == "series" and not e["live"]):
            continue
        if e["state_4w"] and e["state_4w"] != e["state"] and "nodata" not in (e["state"], e["state_4w"]):
            d = _transition(e, e["state_4w"], e["state"], "4 weeks ago", e.get("v4"), e["score"] if e["kind"] in ("module", "series") else None)
            d["kind"] = "flip4"
            d["text"] = d["text"].replace("week of 4 weeks ago", "within the last 4 weeks")
            items.append(d)
    moves = sorted([e for e in ents if e.get("d1") is not None and e["live"]], key=lambda e: -abs(e["d1"]))
    seen = {i["link"] for i in items}
    for e in [m for m in moves if m["id"] not in seen and abs(m["d1"]) >= 5][:4]:
        items.append(dict(kind="move", up=e["d1"] > 0, link=e["id"], text=f"{e.get('disp') or e['label']} ({KIND_WORD.get(e['kind'], e['kind'])}): "
                                                                         f"{e['d1']:+.1f} in one week, now {e['score']:.0f} ({STATE_LABEL[e['state']].lower()})"))
    b1 = headline["base_vals"]
    if len(b1) > 1 and abs(b1[-1] - b1[-2]) >= 0.05:
        d = b1[-1] - b1[-2]
        items.append(dict(kind="move", up=d > 0, link="t-d-budget", text=f"Base risk budget: {d:+.1f} in one week, now {b1[-1]:.1f}"))
    return items


def changes_html(items: list[dict]) -> str:
    if not items:
        return '<div class="empty">No state changes and no move of 5 points or more in the latest week.</div>'
    titles = [("flip", "State changes this week"), ("flip4", "Crossed a line within the last 4 weeks"), ("research", "Research"), ("move", "Biggest moves")]
    out = []
    for k, title in titles:
        rows = [i for i in items if i["kind"] == k]
        if rows:
            out.append(f'<h4>{title}</h4><ul class="changes">' + "".join(
                f'<li class="{"rs" if k == "research" else ""}"><a href="#{esc(i["link"])}"><span class="gl {"up" if i.get("up") else "dn"}">{"▲" if i.get("up") else "▼"}</span> {esc(i["text"])}</a></li>'
                for i in rows) + "</ul>")
    return "".join(out)


# ---------------------------------------------------------------- SVG

def esc(s) -> str:
    return html.escape(str(s), quote=True)


def thin(cls: list[str], maxn: int) -> list[int]:
    """Indices to draw: every k-th point so that at most ``maxn`` remain, plus the last point and every class change."""
    n = len(cls)
    if n <= maxn:
        return list(range(n))
    k = -(-n // maxn)
    keep = {i for i in range(0, n, k)} | {n - 1}
    keep |= {i for i in range(1, n) if cls[i] != cls[i - 1]} | {i - 1 for i in range(1, n) if cls[i] != cls[i - 1]}
    return sorted(keep)


def _runs(xs: list[float], ys: list[float | None], cls: list[str]) -> list[tuple[str, list[tuple[float, float]]]]:
    """Contiguous runs of equal class as point lists; each run starts at the previous run's last point (no gap)."""
    runs: list[tuple[str, list[tuple[float, float]]]] = []
    prev = None
    for x, y, c in zip(xs, ys, cls):
        if y is None:
            prev = None
            continue
        if not runs or runs[-1][0] != c or prev is None:
            start = [prev] if (prev is not None and (not runs or runs[-1][0] != c)) else []
            runs.append((c, start))
        runs[-1][1].append((x, y))
        prev = (x, y)
    return runs


def spark_svg(ent: dict, t0: pd.Timestamp, t1: pd.Timestamp, w: int = 150, h: int = 34, label: str = "", maxpts: int = 130) -> str:
    span = max((t1 - t0).days, 1)
    xs = [2 + (w - 4) * (pd.Timestamp(d) - t0).days / span for d in ent["dates"]]
    ys = [None if v is None else 2 + (h - 4) * (1 - v / 100.0) for v in ent.get("spark_vals", ent["scores"])]
    parts = [f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(label or ent["label"])} score history, 0 to 100">']
    for lvl in (() if ent.get("spark_vals") else (FAVORABLE, UNFAVORABLE)):
        y = 2 + (h - 4) * (1 - lvl / 100.0)
        parts.append(f'<line class="band" x1="2" x2="{w - 2}" y1="{y:.1f}" y2="{y:.1f}"/>')
    ix = thin(ent["classes"], maxpts)
    for cls, pts in _runs([xs[i] for i in ix], [ys[i] for i in ix], [ent["classes"][i] for i in ix]):
        if len(pts) > 1:
            parts.append(f'<polyline class="ln-{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
    for m in ent.get("markers", []):  # research markers: small dots at the date said (own lane at the bottom for relative-strength rows)
        d = pd.Timestamp(m["date"])
        if d < t0 or d > t1:
            continue
        mx = 2 + (w - 4) * (d - t0).days / span
        my = (h - 3.5) if ent.get("spark_vals") else 2 + (h - 4) * (1 - m["value"] / 100.0)
        parts.append(f'<circle class="mkdot" cx="{mx:.1f}" cy="{my:.1f}" r="2.3" fill="{mkr.color(m["value"])}"'
                     + (' opacity=".35"' if m["status"] == "expired" else "") + f'><title>{esc(mkr.tooltip(m))}</title></circle>')
    last = next(((x, y) for x, y in zip(reversed(xs), reversed(ys)) if y is not None), None)
    if last:
        parts.append(f'<circle class="dot st-{ent["state"]}" cx="{last[0]:.1f}" cy="{last[1]:.1f}" r="3"/>')
    parts.append("</svg>")
    return "".join(parts)


def nice_step(span: float) -> float:
    """Grid step giving about 4 to 6 lines (1, 2 or 5 times a power of ten)."""
    if not span or span <= 0 or isnan(span):
        return 1.0
    raw = span / 5
    mag = 10 ** math.floor(math.log10(raw))
    for k in (1, 2, 5, 10):
        if raw <= k * mag:
            return k * mag
    return 10 * mag


def line_chart_svg(dates: list[str], series: list[dict], ylim: tuple[float, float], *, bands: bool, hlines: list[tuple[float, str]] | None = None,
                   w: int = 760, h: int = 220, unit: str = "", title: str = "", markers: list[dict] | None = None) -> str:
    """Larger chart. ``series`` = [{vals, cls, name, cssclass}]; the first is the main line, hover title per week."""
    ml, mr, mt, mb = 44, 12, 10, 24
    pw, ph = w - ml - mr, h - mt - mb
    t0, t1 = pd.Timestamp(dates[0]), pd.Timestamp(dates[-1])
    span = max((t1 - t0).days, 1)
    lo, hi = ylim

    def X(d):
        return ml + pw * (pd.Timestamp(d) - t0).days / span

    def Y(v):
        return mt + ph * (1 - (v - lo) / (hi - lo))
    o = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">']
    if bands:
        o.append(f'<rect class="band-fav" x="{ml}" y="{Y(100):.1f}" width="{pw}" height="{Y(FAVORABLE) - Y(100):.1f}"/>')
        o.append(f'<rect class="band-unf" x="{ml}" y="{Y(UNFAVORABLE):.1f}" width="{pw}" height="{Y(0) - Y(UNFAVORABLE):.1f}"/>')
        o.append(f'<text class="axl" x="{ml + 4}" y="{Y(FAVORABLE) - 4:.1f}">favorable from {FAVORABLE:.0f}</text>')
        o.append(f'<text class="axl" x="{ml + 4}" y="{Y(UNFAVORABLE) + 12:.1f}">unfavorable up to {UNFAVORABLE:.0f}</text>')
    step = nice_step(hi - lo)
    v = math.ceil(lo / step) * step
    while v <= hi + 1e-9:
        lab = f"{v:.0f}" if step >= 1 else f"{v:.2f}"
        if abs(v) >= 1e6:
            lab = f"{v / 1e6:.1f}M"
        elif abs(v) >= 1e4:
            lab = f"{v / 1e3:.0f}k"
        o.append(f'<line class="grid" x1="{ml}" x2="{w - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text class="axl" x="{ml - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{lab}</text>')
        v += step
    for y_, lab in hlines or []:
        o.append(f'<line class="hl" x1="{ml}" x2="{w - mr}" y1="{Y(y_):.1f}" y2="{Y(y_):.1f}"/><text class="axl" x="{w - mr - 2}" y="{Y(y_) - 3:.1f}" text-anchor="end">{esc(lab)}</text>')
    for yr in range(t0.year, t1.year + 1):
        d = pd.Timestamp(yr, 1, 1)
        if t0 <= d <= t1:
            o.append(f'<line class="grid" x1="{X(d):.1f}" x2="{X(d):.1f}" y1="{mt}" y2="{mt + ph}"/><text class="axl" x="{X(d) + 3:.1f}" y="{h - 8}">{yr}</text>')
    for s in series:
        xs = [X(d) for d in dates]
        ys = [None if v_ is None or isnan(v_) else Y(min(max(v_, lo), hi)) for v_ in s["vals"]]
        ix = thin(s["cls"], 300)
        for cls, pts in _runs([xs[i] for i in ix], [ys[i] for i in ix], [s["cls"][i] for i in ix]):
            if len(pts) > 1:
                o.append(f'<polyline class="ln-{cls} {s.get("css", "")}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
    main = series[0] if series else dict(vals=[])
    every = max(1, len(dates) // 60)  # at most about 60 hover points per chart: the page size is dominated by them otherwise
    for i, (d, v_) in enumerate(zip(dates, main["vals"])):
        if v_ is not None and not isnan(v_) and (i % every == 0 or i == len(dates) - 1):
            o.append(f'<circle class="hov" cx="{X(d):.0f}" cy="{Y(min(max(v_, lo), hi)):.0f}"><title>{d}: {v_:.1f}{esc(unit)}</title></circle>')
    # research markers at the date said and on the 0-100 scale; markers of one date are spread sideways so none hides another
    by_date: dict[str, list[dict]] = {}
    for m in markers or []:
        if t0 <= pd.Timestamp(m["date"]) <= t1:
            by_date.setdefault(m["date"], []).append(m)
    for d, ms in sorted(by_date.items()):
        ms.sort(key=lambda m: m["value"])
        for j, m in enumerate(ms):
            dx = (j - (len(ms) - 1) / 2) * 15
            x = min(max(X(d) + dx, ml + 8), w - mr - 8)
            o.append(mkr.svg_marker(m, x, Y(min(max(m["value"], lo), hi)), 7.0))
    o.append("</svg>")
    return "".join(o)


def regime_strip_svg(dates: list[str], labels: list[str], w: int = 150, h: int = 12) -> str:
    t0, t1 = pd.Timestamp(dates[0]), pd.Timestamp(dates[-1])
    span = max((t1 - t0).days, 1)
    o = [f'<svg class="strip" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="regime by week">']
    for i, (d, lab) in enumerate(zip(dates, labels)):
        x = w * (pd.Timestamp(d) - t0).days / span
        nxt = w * (pd.Timestamp(dates[i + 1]) - t0).days / span if i + 1 < len(dates) else w
        o.append(f'<rect class="{REGIME_CSS.get(lab, "r-uncertain")}" x="{x:.1f}" y="0" width="{max(nxt - x, 0.8):.2f}" height="{h}"/>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- HTML pieces

def fnum(v, d: int = 1, signed: bool = False) -> str:
    if v is None or isnan(v):
        return "n/a"
    return f"{v:+.{d}f}" if signed else f"{v:.{d}f}"


def pill(state: str, score=None, txt: str | None = None) -> str:
    t = STATE_LABEL[state]
    sc = f' <span class="sc">{esc(txt)}</span>' if txt else ("" if score is None or isnan(score) else f' <span class="sc">{score:.0f}</span>')
    return f'<span class="pill st-{state}">{t}{sc}</span>'


def dir_cell(e: dict, h: int) -> str:
    if e.get(f"cell{h}"):
        return e[f"cell{h}"]
    d, dr = e[f"d{h}"], e[f"dir{h}"]
    if dr == "na":
        return '<span class="dir dir-na">n/a</span>'
    return f'<span class="dir dir-{dr}"><b>{DIR_ARROW[dr]} {fnum(d, 1, True)}</b><small>{DIR_LABEL[dr]}</small></span>'


def bullet_svg(e: dict, w: int = 132, h: int = 16) -> str:
    """Bullet bar on the shared 0-100 scale: bar = score now, tick = 4 weeks ago, small square = 13 weeks ago; background in
    three steps of one hue (darkest 0-40, lightest 60-100). Not drawn for rows without a 0-100 score (sectors)."""
    if e["kind"] not in ("module", "series") or isnan(e["score"]):
        return ""
    x = lambda v: 1 + (w - 2) * min(max(v, 0.0), 100.0) / 100.0
    o = [f'<svg class="bullet" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="score {e["score"]:.0f} on 0 to 100, '
         f'4 weeks ago {fnum(e["v4"], 0)}, 13 weeks ago {fnum(e["v13"], 0)}">',
         f'<rect x="{x(0):.1f}" y="2" width="{x(UNFAVORABLE) - x(0):.1f}" height="{h - 4}" fill="#b3c0cf"/>',
         f'<rect x="{x(UNFAVORABLE):.1f}" y="2" width="{x(FAVORABLE) - x(UNFAVORABLE):.1f}" height="{h - 4}" fill="#d0d9e3"/>',
         f'<rect x="{x(FAVORABLE):.1f}" y="2" width="{x(100) - x(FAVORABLE):.1f}" height="{h - 4}" fill="#e7ecf2"/>',
         f'<rect x="{x(0):.1f}" y="{h / 2 - 2.5:.1f}" width="{x(e["score"]) - x(0):.1f}" height="5" fill="{"#1f2933" if e["live"] else "#9aa4b0"}"/>']
    if e.get("v4") is not None:
        o.append(f'<line x1="{x(e["v4"]):.1f}" x2="{x(e["v4"]):.1f}" y1="1" y2="{h - 1}" stroke="#7a3d08" stroke-width="2"><title>4 weeks ago: {e["v4"]:.0f}</title></line>')
    if e.get("v13") is not None:
        o.append(f'<rect x="{x(e["v13"]) - 2.5:.1f}" y="{h / 2 - 2.5:.1f}" width="5" height="5" fill="#fff" stroke="#7a3d08" stroke-width="1.3"><title>13 weeks ago: {e["v13"]:.0f}</title></rect>')
    o.append("</svg>")
    return "".join(o)


def entity_row(e: dict, t0, t1, *, summary: bool = False) -> str:
    flags = "".join(f'<span class="flag">{esc(f)}</span>' for f in e["flags"])
    hist = "".join(f'<span class="hflag">{esc(x)}</span>' for x in e["extra"].get("hist_flags", []))
    sub = ""
    ex = e["extra"]
    if e["kind"] == "module":
        bits = []
        if ex.get("weakest"):
            bits.append(f"weakest live input {esc(ex['weakest'][0])} {ex['weakest'][1]:.0f}")
        if ex.get("strongest") and ex["strongest"] != ex.get("weakest"):
            bits.append(f"strongest {esc(ex['strongest'][0])} {ex['strongest'][1]:.0f}")
        sub = f'<div class="sub">{" · ".join(bits)} · {ex["n_live"]} of {ex["n_series"]} inputs live</div>' if bits else \
            f'<div class="sub">{ex["n_live"]} of {ex["n_series"]} inputs live</div>'
    elif e.get("sub"):
        sub = f'<div class="sub">{e["sub"]}</div>'
    elif e["note"]:
        sub = f'<div class="sub">{esc(e["note"])}</div>'
    lo = e["last_obs"]
    obs = f'<span class="obs" title="{"date of the oldest input observation" if e["kind"] == "module" else "date of the last observation"}">{"oldest " if e["kind"] == "module" else ""}{esc(lo)}</span>' if lo else '<span class="obs na">n/a</span>'
    nm = f'<a href="#{esc(e["id"])}" title="{esc(e["label"])}">{esc(e.get("disp") or e["label"])}</a>'
    score_note = ""
    if e["state"] == "nodata" and e["score"] is not None and not isnan(e["score"]):
        score_note = f'<span class="sc ghost" title="seed value, not live">seed {e["score"]:.0f}</span>'
    chip = mkr.chip_html(e.get("cons"))
    cells = (f'<div class="c-name">{nm}{sub}{chip}</div><div class="c-state">{pill(e["state"], e["score"] if e["state"] != "nodata" else None, e.get("score_txt") if e["state"] != "nodata" else None)}{score_note}{bullet_svg(e)}</div>'
             f'<div class="c-d4" data-l="4 weeks">{dir_cell(e, 4)}</div><div class="c-d13" data-l="13 weeks">{dir_cell(e, 13)}</div>'
             f'<div class="c-spark">{spark_svg(e, t0, t1)}</div><div class="c-obs" data-l="Last obs">{obs}</div><div class="c-flags">{flags}{hist}</div>')
    cls = "row row-" + e["kind"] + (" summ" if summary else "") + (f' alert al-{e["cons"]["aligned"]}' if mkr.is_alert(e.get("cons")) else "")
    return f'<div class="{cls}" id="r-{esc(e["id"])}">{cells}</div>'


def headline_html(hd: dict, t0, t1) -> str:
    c = hd["counts"]
    ch = hd["chg"]
    sc = hd.get("sector_counts")
    sector_line = (f'<div class="sub"><a href="#t-sectors"><b>Sectors and industries</b></a> ({sc["n"]}): '
                   f'{sc["favorable"]} favorable, {sc["neutral"]} neutral, {sc["unfavorable"]} unfavorable.</div>') if sc else \
        '<div class="sub"><a href="#t-sectors"><b>Sectors and industries</b></a>: not built yet.</div>'

    def chg_line(h):
        r = ch[h]
        return (f'<tr><th>vs {h} weeks</th><td class="dir dir-{r["dir"]}"><b>{DIR_ARROW[r["dir"]]} {fnum(r["base"], 1, True)}</b> base</td>'
                f'<td>{fnum(r["scaled"], 1, True)} usable</td></tr><tr class="why"><td colspan="3">{esc(r["reason"])}</td></tr>')
    rp = hd["regime_prev"]
    same = "; ".join(f"{h} weeks ago: {rp[h] or 'n/a'}" for h in HORIZONS)
    scaler_txt = f'Regime scaler {hd["scaler"]:.2f}: the usable budget is the base budget times {hd["scaler"]:.2f}.'
    bs = hd["budget_state"]
    own = {"favorable": "upper quarter of its own history", "unfavorable": "lower quarter of its own history", "neutral": "middle half of its own history", "nodata": "no value"}[bs]
    t_reg = (f'<article class="tile" id="t-regime"><h3><a href="#t-d-regime">Regime</a></h3><div class="big {REGIME_CSS.get(hd["regime"], "")}-t">{esc(hd["regime"])}</div>'
             f'<div class="sub">since {esc(hd["regime_since"])} ({hd["regime_weeks"]} weeks) · regime confidence {hd["regime_conf"]:.0f}/100</div>'
             f'<div class="sub">{esc(same)}</div>{regime_strip_svg(hd["regime_dates"], hd["regime_labels"], 220, 12)}'
             f'<div class="why">{esc(scaler_txt)}</div></article>')
    t_bud = (f'<article class="tile b-{bs}" id="t-budget"><h3><a href="#t-d-budget">Risk budget (usable)</a></h3><div class="big">{hd["scaled"]:.1f}<small> of 100</small></div>'
             f'<div class="sub">base {hd["base"]:.1f} × scaler {hd["scaler"]:.2f} · base is in the {own} (percentile {hd["pct"]:.0f})</div>'
             f'<table class="chg">{chg_line(4)}{chg_line(13)}</table></article>')
    t_bal = (f'<article class="tile" id="t-balance"><h3><a href="#t-macro">Macro forces today</a></h3>'
             f'<div class="bal"><span class="pill st-favorable">{c["favorable"]} favorable</span><span class="pill st-neutral">{c["neutral"]} neutral</span>'
             f'<span class="pill st-unfavorable">{c["unfavorable"]} unfavorable</span><span class="pill st-nodata">{c["nodata"]} no live data</span></div>'
             f'<div class="sub">of 8 modules (score rule in the legend)</div>'
             f'<div class="sub"><b>Inputs:</b> {hd["n_live"]} of {hd["n_series"]} live; {hd["n_placeholder"]} seed data, {hd["n_stale"]} stale.</div>'
             + sector_line + '</article>')
    return f'<section class="head">{t_reg}{t_bud}{t_bal}</section>'


def markers_table(e: dict) -> str:
    """Research markers of one row, written out (the chart only has the tooltip). Newest first."""
    ms = sorted(e.get("markers") or [], key=lambda m: m["date"], reverse=True)
    if not ms:
        return ""
    rows = "".join(
        f'<tr class="{"exp" if m["status"] == "expired" else ""}"><td>{esc(m["date"])}{" (ingest date)" if m["hollow"] else ""}</td>'
        f'<td><span class="mkv" style="background:{mkr.color(m["value"])}">{m["value"]:.0f}</span></td><td>{esc(m["claim"])}'
        f'<div class="sub">"{esc(m["quote"][:200])}"</div></td><td>{esc(m["source"])}</td>'
        f'<td>{esc(m["expires"] or "no date")}{" · expired" if m["status"] == "expired" else ""}</td>'
        f'<td>{esc(mkr.OUTCOME_TEXT.get(m["outcome"], m["outcome"]))}</td>'
        f'<td>{f"""<a href="{esc(m["url"])}" target="_blank" rel="noopener">record</a>""" if m["url"] else ""}</td></tr>' for m in ms)
    return ('<h4>Research on this row</h4><table class="rp"><thead><tr><th>Said</th><th>Value</th><th>Claim and quote</th><th>Source</th>'
            f'<th>Expiry</th><th>Outcome</th><th>Link</th></tr></thead><tbody>{rows}</tbody></table>')


def detail_entity(e: dict, children: list[dict], raw: pd.Series | None, origins_note: str) -> str:
    dates = e["dates"]
    ch = line_chart_svg(dates, [dict(vals=e["scores"], cls=e["classes"])], (0, 100), bands=True, title=f"{e['label']} score history", unit=" (score)",
                        markers=e.get("markers"))
    if e.get("markers"):  # markers sit in the last weeks of a 16-year line: show the last 52 weeks larger
        ch += (f'<h4>Last 52 weeks with research markers (value at the date said; hover for the claim, click for the record)</h4>'
               + line_chart_svg(dates[-52:], [dict(vals=e["scores"][-52:], cls=e["classes"][-52:])], (0, 100), bands=True, h=210,
                                title=f"{e['label']} last 52 weeks", unit=" (score)", markers=e["markers"]))
    ex = e["extra"]
    facts = [("Score now", f'{fnum(e["score"], 1)} on {esc(e["as_of"])} (0 to 100, higher is more supportive)'),
             ("State", f'{STATE_LABEL[e["state"]]} by the {FAVORABLE:.0f}/{UNFAVORABLE:.0f} rule'),
             ("Change", f'4 weeks {fnum(e["d4"], 1, True)} ({e["dir4"]}), 13 weeks {fnum(e["d13"], 1, True)} ({e["dir13"]})')]
    if e["source"]:
        facts.append(("Source", f'{esc(e["source"])}' + (f' (ingested {esc(ex["ingested"])})' if ex.get("ingested") else "")))
    if e["last_obs"]:
        facts.append(("Last observation", esc(e["last_obs"])))
    if e["flags"]:
        facts.append(("Flags", esc("; ".join(e["flags"]))))
    if ex.get("live_only") is not None:
        facts.append(("Live-input score", f'{ex["live_only"]:.1f} (seed inputs left out)'))
    if ex.get("unit"):
        facts.append(("Unit / frequency", f'{esc(ex["unit"])} / {esc(ex.get("freq") or "n/a")}; higher raw value is {"better" if ex.get("higher") else "worse"}'))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts)
    raw_html = ""
    if raw is not None and len(raw) > 1:
        rd = [_wk(d) for d in raw.index]
        v = [float(x) for x in raw.to_numpy()]
        lo, hi = min(v), max(v)
        pad = (hi - lo) * 0.05 or 1.0
        raw_html = (f'<h4>Raw value ({esc(ex.get("unit") or "")}), weekly, as stored</h4>'
                    + line_chart_svg(rd, [dict(vals=v, cls=["live"] * len(v))], (lo - pad, hi + pad), bands=False, h=150,
                                     title=f"{e['label']} raw value", unit=f" {ex.get('unit') or ''}"))
    kids = ""
    if children:
        t0, t1 = pd.Timestamp(dates[0]), pd.Timestamp(dates[-1])
        kids = '<h4>Inputs of this module</h4><div class="grid-rows">' + "".join(entity_row(k, t0, t1) for k in sorted(children, key=lambda k: k["label"])) + "</div>"
    return (f'<section class="detail" id="{esc(e["id"])}"><h3>{esc(e["label"])} <small>{esc(e["kind"])}</small></h3><dl>{dl}</dl>'
            f'{ch}<p class="legend-line">{origins_note}</p>{markers_table(e)}{raw_html}{kids}<p class="back"><a href="#p0">↑ top</a></p></section>')


def _origin_note(ent: dict, origins: dict[str, str]) -> str:
    n_bf = sum(1 for c in ent["classes"] if c == "bf")
    n_live = sum(1 for c in ent["classes"] if c == "live")
    n_ph = sum(1 for c in ent["classes"] if c == "ph")
    return (f"History {esc(ent['dates'][0])} to {esc(ent['dates'][-1])}: {n_live} live weekly rows (dark solid line), "
            f"{n_bf} backfilled weeks recomputed from stored data (grey line), {n_ph} weeks on seed data (dotted grey). Hover a point for its value.")


LEGEND = f"""<ul>
<li><b>State of a score</b> (0 to 100, higher is more supportive): Favorable at {FAVORABLE:.0f} or above, Unfavorable at {UNFAVORABLE:.0f} or below, Neutral between. These are the D3 default cut points, <b>proposed, not decided by the owner</b> (see docs/machine-a/decision-d3-bands.html).</li>
<li><b>Risk budget</b> is judged against its own history: upper quarter favorable, lower quarter unfavorable. Usable budget = base budget times the regime scaler.</li>
<li><b>Direction</b> = score now minus score 4 or 13 weeks ago. Improving at {DIR_THRESH[4]:.0f} points or more over 4 weeks ({DIR_THRESH[13]:.0f} over 13), worsening at the same size downward, else stable. For the budget: {BUDGET_THRESH[4]:.0f} and {BUDGET_THRESH[13]:.0f} points. Improving always means more supportive, whatever the raw unit.</li>
<li><b>No live data</b>: every input of the module is seed data; its score is shown as "seed" and has no state. <b>Seed data</b> = placeholder series, not refreshed live (last observation date shown).</li>
<li><b>Stale</b>: the build flagged it, or the last observation is older than {OBS_LIMIT_DAYS['D']} days (daily), {OBS_LIMIT_DAYS['W']} (weekly) or {OBS_LIMIT_DAYS['M']} (monthly series).</li>
<li><b>Lines</b>: dark solid = live weekly rows; grey = backfilled weeks recomputed from stored data; dotted = seed data. Dashed horizontal lines in a spark mark {FAVORABLE:.0f} and {UNFAVORABLE:.0f}. Dot = today, filled by state.</li>
<li>Colour is never the only signal: every state has a word. Colour never stands alone (decision DD-02): blue, grey and brown always come with a word.</li></ul>"""


STATE_RANK = {"unfavorable": 0, "neutral": 1, "favorable": 2}
SECTOR_RANK = {"unfavorable": 0, "neutral": 1, "favorable": 2}
SECTOR_GROUPS = [("cluster", "Portfolio clusters (mean score of their sectors)"), ("market_index", "Market indices (not in any cluster)"), ("market_commodity", "Market commodities (not in any cluster)"), ("us_sector", "US sectors (relative to the S&P 500)"), ("us_industry", "US industries (relative to the S&P 500)"),
                 ("eu_sector", "European sectors (relative to the STOXX Europe 600)"), ("crypto_asset", "Crypto assets (relative to the S&P 500)")]
SECTOR_NOT_BUILT = ("Sector and industry data is not built yet (no sector_weekly table in the warehouse). This section fills when "
                    "python -I -m ipos.sectors has run; no placeholder rows are drawn.")


def short_name(name: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", name).strip() or name


def _ok_state(s) -> str:
    return str(s) if s in SECTOR_RANK else "nodata"


def _state_move(now: str, then: str | None, h: int) -> str:
    if now not in SECTOR_RANK or then is None or isnan(then) or then not in SECTOR_RANK:
        return '<span class="dir dir-na">n/a</span>'
    d = SECTOR_RANK[now] - SECTOR_RANK[then]
    dr = "improving" if d > 0 else "worsening" if d < 0 else "stable"
    txt = f"was {then}, now {now}" if d else f"{now} then too"
    return f'<span class="dir dir-{dr}"><b>{DIR_ARROW[dr]} {DIR_LABEL[dr]}</b><small>{esc(txt)}</small></span>'


def load_sector_entities(db_path: Path | None) -> tuple[list[dict], str]:
    """Sector and industry rows from the warehouse tables written by ``ipos.sectors`` (read-only).
    State, direction and score are the stored ones (the sector rule has its own scale: score -4..+4, favorable from +2);
    this page does not re-derive them. Returns ([], reason) when the tables are absent."""
    if db_path is None or not Path(db_path).exists():
        return [], SECTOR_NOT_BUILT
    import duckdb
    con = _connect(db_path)
    try:
        tabs = _table_set(con)
        if not {"sector_weekly", "sector_dim", "v_sector_latest"} <= tabs:
            return [], SECTOR_NOT_BUILT
        latest = con.execute("select * from v_sector_latest").fetchdf()
        if latest.empty:
            return [], SECTOR_NOT_BUILT
        dim = con.execute("select sector_id,source_type,ticker,benchmark_id,status,stale,error,weeks,last_week from sector_dim").fetchdf().set_index("sector_id")
        hist = con.execute("select sector_id, week_end, rs, close, score, state from sector_weekly order by 1,2").fetchdf()
        clusters_hist = pd.DataFrame()
        if "cluster_weekly" in tabs:
            clusters_hist = con.execute("select cluster_id, week_end, n_sectors, score_mean, n_favorable, n_unfavorable, state, direction "
                                        "from cluster_weekly order by 1,2").fetchdf()
        obs = {}
        if "sector_price_weekly" in tabs:
            obs = dict(con.execute("select sector_id, max(last_obs_date) from sector_price_weekly group by 1").fetchall())
    finally:
        con.close()
    hist["week_end"] = pd.to_datetime(hist["week_end"])
    out = []
    groups = {sid: g for sid, g in hist.groupby("sector_id")}
    newest = pd.Timestamp(latest["week_end"].max())
    for r in latest.itertuples(index=False):
        g = groups.get(r.sector_id)
        if g is None or g.empty:
            continue
        line = g["rs"] if g["rs"].notna().any() else g["close"]  # market lines have no benchmark: their own price line
        rs = [None if isnan(v) else float(v) for v in line]
        vals = [v for v in rs if v is not None]
        lo, hi = (min(vals), max(vals)) if vals else (0.0, 1.0)
        d = dim.loc[r.sector_id] if r.sector_id in dim.index else None
        flags = []
        if d is not None:
            if bool(d["stale"]):
                flags.append("stale price data")
            if str(d["status"]) != "ok":
                flags.append(f"source status {d['status']}")
            if d["error"]:
                flags.append(str(d["error"])[:80])
        if pd.Timestamp(r.week_end) < newest:
            flags.append(f"newest row {_wk(r.week_end)}")
        lo_obs = obs.get(r.sector_id)
        e = dict(id=f"t-x-{r.sector_id}", label=r.sector_id, kind="market" if str(r.grp).startswith("market") else "sector" if str(r.grp).endswith("sector") else "industry",
                 parent=str(r.grp), score=float(r.score), score_txt=f"{float(r.score):+.0f}", as_of=_wk(r.week_end), live=not flags,
                 note=str(r.name), flags=flags, last_obs=_wk(lo_obs) if lo_obs is not None and not isnan(lo_obs) else _wk(r.week_end),
                 source=f"{d['source_type']} {d['ticker']} vs {d['benchmark_id']}" if d is not None else "", dates=[_wk(x) for x in g["week_end"]],
                 scores=rs, classes=["live"] * len(rs),
                 spark_vals=[None if v is None else (50.0 if hi == lo else 100.0 * (v - lo) / (hi - lo)) for v in rs],
                 state=_ok_state(r.state), state_prev=_ok_state(r.state_prev), state_4w=str(r.state_4w_ago) if r.state_4w_ago is not None else None,
                 d1=None, d4=None, d13=None, dir4="na", dir13="na", dir8=str(r.direction),
                 extra=dict(group=str(r.grp), region=str(r.region), clusters=str(r.clusters) if r.clusters else "", weeks_in_state=0 if isnan(r.weeks_in_state) else int(r.weeks_in_state),
                            rs=float(r.rs), mom13=float(r.mom13), mom26=float(r.mom26), z13=float(r.z13), z26=float(r.z26),
                            pct_vs_ma40=float(r.pct_vs_ma40), rs_pctl=float(r.rs_pctl), direction=str(r.direction),
                            state_13w=str(r.state_13w_ago) if r.state_13w_ago is not None else None,
                            hist_score=[None if isnan(v) else float(v) for v in g["score"]],
                            benchmark=str(d["benchmark_id"]) if d is not None and d["benchmark_id"] not in (None, "None") and not isnan(d["benchmark_id"]) else "none (own price line)"))
        e["cell4"] = _state_move(e["state"], e["state_4w"], 4)
        e["cell13"] = _state_move(e["state"], e["extra"]["state_13w"], 13)
        e["sub"] = (f'{esc(r.name)} · relative strength vs {esc(e["extra"]["benchmark"])}: {esc(r.direction)} (8 weeks) · '
                    f'{r.weeks_in_state} weeks in this state')
        out.append(e)
    out.extend(_cluster_entities(clusters_hist))
    return out, ""


def _cluster_entities(ch: pd.DataFrame) -> list[dict]:
    """Portfolio clusters (cluster_weekly): same row format; state and direction are the stored ones, line = mean sector score."""
    out = []
    if ch is None or ch.empty:
        return out
    ch = ch.copy()
    ch["week_end"] = pd.to_datetime(ch["week_end"])
    for cid, g in ch.groupby("cluster_id"):
        g = g.sort_values("week_end")
        g = g[g["state"].notna()]
        if g.empty:
            continue
        last = g.iloc[-1]

        def state_ago(h):
            s = g[g["week_end"] <= last["week_end"] - pd.Timedelta(days=7 * h)]
            return str(s.iloc[-1]["state"]) if len(s) else None
        sc = [None if isnan(v) else float(v) for v in g["score_mean"]]
        e = dict(id=f"t-c-{cid}", label=str(cid), kind="cluster", parent="cluster", score=float(last["score_mean"]), score_txt=f"{float(last['score_mean']):+.1f}",
                 as_of=_wk(last["week_end"]), live=True, note=f"{int(last['n_sectors'])} sectors: {int(last['n_favorable'])} favorable, {int(last['n_unfavorable'])} unfavorable",
                 flags=[], last_obs=_wk(last["week_end"]), source="cluster_weekly (mean score of its sectors)", dates=[_wk(x) for x in g["week_end"]],
                 scores=sc, classes=["live"] * len(sc), spark_vals=[None if v is None else 100.0 * (v + 4) / 8 for v in sc],
                 state=str(last["state"]), state_prev=str(g.iloc[-2]["state"]) if len(g) > 1 else str(last["state"]), state_4w=state_ago(4),
                 d1=None, d4=None, d13=None, dir4="na", dir13="na", dir8=str(last["direction"]),
                 extra=dict(group="cluster", region="", clusters=str(cid), weeks_in_state=0, direction=str(last["direction"]), state_13w=state_ago(13),
                            hist_score=sc, benchmark="", rs=float("nan"), mom13=float("nan"), mom26=float("nan"), z13=0.0, z26=0.0, pct_vs_ma40=float("nan"),
                            rs_pctl=float("nan")))
        e["cell4"] = _state_move(e["state"], e["state_4w"], 4)
        e["cell13"] = _state_move(e["state"], e["extra"]["state_13w"], 13)
        e["sub"] = f'{esc(e["note"])} · direction {esc(last["direction"])}'
        out.append(e)
    return out


def cluster_names() -> dict[str, str]:
    try:
        from ipos.sectors.config import load_holdings
        return {k: v["display_name"] for k, v in load_holdings().items()}
    except Exception:  # noqa: BLE001 - the mapping is optional; ids are then title-cased
        return {}


def tint(score: float | None, alpha: str = "55") -> str:
    """Cell background on one shared diverging scale (sector score -4..+4 -> the dashboard's brown/slate/blue)."""
    return "" if score is None or isnan(score) else f"background:{mkr.color(50 + 12.5 * max(-4.0, min(4.0, float(score))))}{alpha}"


def pctl_bar(v) -> str:
    if v is None or isnan(v):
        return '<span class="na">n/a</span>'
    return (f'<span class="pb" title="relative-strength percentile over 3 years"><svg width="54" height="8" viewBox="0 0 54 8"><rect width="54" height="8" fill="#e7ecf2"/>'
            f'<rect width="{54 * v / 100:.1f}" height="8" fill="#5b6674"/></svg> {v:.0f}</span>')


def heat_row(e: dict, t0, t1, *, head: bool = False) -> str:
    chip = mkr.chip_html(e.get("cons"))
    alert = f' alert al-{e["cons"]["aligned"]}' if mkr.is_alert(e.get("cons")) else ""
    pct = e["extra"].get("rs_pctl")
    nm = f'<a href="#{esc(e["id"])}" title="{esc(e["label"])}">{esc(e.get("disp") or e["label"])}</a>'
    sub = "" if head else f'<div class="sub">{esc(e["label"])} · relative strength vs {esc(e["extra"].get("benchmark", ""))}: {esc(e["extra"].get("direction", ""))} (8 weeks)</div>'
    return (f'<div class="hrow{" hcl" if head else ""}{alert}"><div class="c-name">{nm}{sub}{chip}</div>'
            f'<div class="c-state" style="{tint(e["score"])}">{pill(e["state"], None, e.get("score_txt") if e["state"] != "nodata" else None)}</div>'
            f'<div class="c-d4" data-l="vs 4 weeks ago">{dir_cell(e, 4)}</div><div class="c-d13" data-l="vs 13 weeks ago">{dir_cell(e, 13)}</div>'
            f'<div class="c-pct" data-l="RS percentile">{"" if head else pctl_bar(pct)}</div>'
            f'<div class="c-spark">{spark_svg(e, t0, t1, w=96, h=22, maxpts=70) if not head else ""}</div></div>')


def sector_heat_html(ents: list[dict], note: str, t0, t1) -> str:
    """Heat table: rows = sectors and industries grouped under the portfolio clusters (a sector in two clusters appears under both),
    columns = state (tinted on one diverging scale), 4 and 13 week direction, relative-strength percentile and line."""
    if not ents:
        return f'<div class="empty">{esc(note or SECTOR_NOT_BUILT)}</div>'
    clusters = [e for e in ents if e["kind"] == "cluster"]
    lines = [e for e in ents if e["kind"] in ("sector", "industry")]
    markets = [e for e in ents if e["kind"] == "market"]
    hdr = ('<div class="hrow hd"><div>Group, sector or industry</div><div>State today (score)</div><div>vs 4 weeks ago</div><div>vs 13 weeks ago</div>'
           '<div>RS percentile</div><div>Relative strength, full history</div></div>')
    blocks = []
    used = set()
    key = lambda e: (-STATE_RANK.get(e["state"], 1), -(e["score"] if not isnan(e["score"]) else 0), e["label"])
    for c in sorted(clusters, key=lambda e: e["label"]):
        rows = sorted([e for e in lines if c["label"] in [x.strip() for x in e["extra"]["clusters"].split(",")]], key=key)
        used.update(e["id"] for e in rows)
        n = {s: sum(1 for e in rows if e["state"] == s) for s in STATE_RANK}
        blocks.append(f'<details class="mod grp" open><summary>{heat_row(c, t0, t1, head=True)}</summary>'
                      f'<div class="sub gsum">{n["favorable"]} of {len(rows)} sectors favorable, {n["unfavorable"]} unfavorable</div>'
                      + "".join(heat_row(e, t0, t1) for e in rows) + "</details>")
    rest = sorted([e for e in lines if e["id"] not in used], key=key)
    if rest:
        blocks.append('<details class="mod grp"><summary><div class="grp-head"><b>Not in a portfolio cluster</b> '
                      f'<span class="sub">{len(rest)} sectors and industries</span></div></summary>' + "".join(heat_row(e, t0, t1) for e in rest) + "</details>")
    if markets:
        blocks.append('<details class="mod grp"><summary><div class="grp-head"><b>Market lines</b> <span class="sub">price lines outside any cluster</span></div></summary>'
                      + "".join(heat_row(e, t0, t1) for e in sorted(markets, key=key)) + "</details>")
    newest = max(e["as_of"] for e in ents)
    return (f'<p class="lead">Weekly rule of the sector layer on price data: each line is scored against its benchmark (S&P 500 for US lines, STOXX Europe 600 for European lines) '
            f'from -4 to +4; favorable from +2, unfavorable from -2; a cluster is favorable from +1 and unfavorable from -1 (mean of its sectors). Data as of {esc(newest)}. '
            f'Information only; it never enters the macro scores or the risk budget. Cell colour: one diverging scale, always with the word.</p>'
            f'{rotation_html(clusters)}<div class="table">{hdr}{"".join(blocks)}</div>')


QUADRANT = {(True, True): "Leading", (True, False): "Weakening", (False, False): "Lagging", (False, True): "Improving"}


def rotation_points(e: dict, trail: int = 6, lag: int = 4) -> list[tuple[float, float]]:
    """(level, change over ``lag`` weeks) for the last ``trail`` weeks of one cluster; level = mean sector score."""
    s = [v for v in e["scores"] if v is not None]
    pts = []
    for i in range(max(lag, len(s) - trail), len(s)):
        pts.append((s[i], s[i] - s[i - lag]))
    return pts


def rotation_html(clusters: list[dict], trail: int = 6) -> str:
    """Rotation plot of the portfolio clusters: level (x) against 4-week change (y), short trail, quadrant words, ranking table."""
    pts = {c["label"]: rotation_points(c, trail) for c in clusters}
    pts = {k: v for k, v in pts.items() if v}
    if not pts:
        return ""
    w, h, ml, mr, mt, mb = 520, 340, 46, 14, 14, 36
    xs = [x for v in pts.values() for x, _ in v] + [0.0]
    ys = [y for v in pts.values() for _, y in v] + [0.0]
    xm = max(1.5, max(abs(v) for v in xs) + 0.3)
    ym = max(1.0, max(abs(v) for v in ys) + 0.3)
    X = lambda v: ml + (w - ml - mr) * (v + xm) / (2 * xm)
    Y = lambda v: mt + (h - mt - mb) * (1 - (v + ym) / (2 * ym))
    o = [f'<svg class="chart rot" viewBox="0 0 {w} {h}" role="img" aria-label="cluster rotation: level against 4-week change">',
         f'<line class="hl" x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{mt}" y2="{h - mb}"/><line class="hl" x1="{ml}" x2="{w - mr}" y1="{Y(0):.1f}" y2="{Y(0):.1f}"/>']
    for (right, up), word in QUADRANT.items():
        o.append(f'<text class="axl q" x="{(X(0) + 8) if right else (ml + 4):.1f}" y="{(mt + 12) if up else (h - mb - 6):.1f}">{word}</text>')
    o.append(f'<text class="axl" x="{(ml + w - mr) / 2:.1f}" y="{h - 8}" text-anchor="middle">level: mean sector score of the cluster (centre 0 = neutral; each sector vs its benchmark)</text>')
    o.append(f'<text class="axl" transform="translate(11 {(mt + h - mb) / 2:.1f}) rotate(-90)" text-anchor="middle">change over 4 weeks</text>')
    rank = []
    for c in clusters:
        p = pts.get(c["label"])
        if not p:
            continue
        col = {"favorable": "#1f5a96", "unfavorable": "#9a4a0a"}.get(c["state"], "#5b6674")
        o.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.4" opacity=".55" points="{" ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in p)}"/>')
        for a, b in p[:-1]:
            o.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="2.2" fill="{col}" opacity=".45"/>')
        a, b = p[-1]
        o.append(f'<a href="#{esc(c["id"])}"><circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="6" fill="{col}" stroke="#fff" stroke-width="1.4"><title>{esc(c.get("disp") or c["label"])}: '
                 f'level {a:+.1f}, 4-week change {b:+.1f}, {STATE_LABEL[c["state"]]}</title></circle>'
                 f'<text class="axl" x="{X(a) + 8:.1f}" y="{Y(b) + 3:.1f}">{esc((c.get("disp") or c["label"]).split(",")[0].split(" &")[0])}</text></a>')
        rank.append((a, b, c))
    o.append("</svg>")
    rows = "".join(f'<tr><td><a href="#{esc(c["id"])}">{esc(c.get("disp") or c["label"])}</a></td><td>{QUADRANT[(a > 0, b > 0)]}</td><td>{a:+.1f}</td><td>{b:+.1f}</td>'
                   f'<td>{pill(c["state"])}</td></tr>' for a, b, c in sorted(rank, key=lambda r: -r[0]))
    return (f'<div class="rotwrap"><div>{"".join(o)}<p class="legend-line">Dot = now, small dots = the previous {trail - 1} weeks. Benchmark: each sector is scored against the S&P 500 '
            f'(US lines) or the STOXX Europe 600 (European lines); the chart centre is 0, a neutral cluster with no change. Quadrant words describe position only; they are not trade signals.</p></div>'
            f'<table class="rp rank"><thead><tr><th>Cluster</th><th>Quadrant</th><th>Level</th><th>4-week change</th><th>State</th></tr></thead><tbody>{rows}</tbody></table></div>')


def _name_tokens(s: str) -> set[str]:
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", s.lower()).split() if len(w) >= 4}


def holdings_html(mk: dict | None, clusters: list[dict], today: dt.date) -> str:
    """Held instruments (the portfolio mapping) joined to the price-trend state of their cluster and to the research on that name."""
    try:
        from ipos.sectors.config import load_holdings
        hold = load_holdings()
    except Exception as exc:  # noqa: BLE001
        return f'<div class="empty">Holdings mapping not readable: {esc(exc)}</div>'
    by_cluster = {c["label"]: c for c in clusters}
    as_of = ((mk or {}).get("holdings") or {}).get("as_of")
    age = (today - dt.date.fromisoformat(as_of)).days if as_of else None
    banner = ("" if age is None else
              f'<p class="{"warn" if age > 14 else "note"}">Holdings: broker export of {esc(as_of)}, {age} days old'
              + ("; positions may have changed since." if age > 14 else ".") + "</p>")
    stocks = [m for m in (mk["markers"] if mk else []) if m["kind"] == "stock" and not m.get("derived")]
    rows = []
    for cid, h in sorted(hold.items()):
        c = by_cluster.get(cid)
        cs = (f'{pill(c["state"])} <span class="dir dir-{c["extra"]["direction"]}">{esc(c["extra"]["direction"])}</span>' if c else '<span class="na">cluster not in the sector table</span>')
        rows.append(f'<div class="hrow hcl hold"><div class="c-name"><b>{esc(c.get("disp") if c else h["display_name"])}</b></div><div class="c-state">{cs}</div></div>')
        for name in h["names"]:
            tok = _name_tokens(name)
            ms = [m for m in stocks if _name_tokens(m["label"]) & tok]
            cons = mkr.consensus(ms) if ms else None
            chip = mkr.chip_html(cons) if cons else '<span class="na">no research on this name</span>'
            rows.append(f'<div class="hrow hold"><div class="c-name">{esc(name)}</div>'
                        f'<div class="c-spark">{chip}</div></div>')
    return (f'{banner}<p class="lead">Each held name sits in one portfolio cluster; the pill is the price trend of that cluster (same rule as the sector table). '
            f'Research chips match on the name; one document is one voice. Information only: no order wording, the owner trades by hand.</p>'
            f'<div class="table">{"".join(rows)}</div>')


def sectors_html(ents: list[dict], note: str, t0, t1) -> str:
    if not ents:
        return f'<div class="empty">{esc(note or SECTOR_NOT_BUILT)}</div>'
    hdr = ('<div class="row hd"><div>Sector or industry</div><div>State today (score)</div><div>vs 4 weeks ago</div><div>vs 13 weeks ago</div>'
           '<div>Relative strength, full history</div><div>Last obs</div><div>Flags</div></div>')
    blocks = []
    newest = max(e["as_of"] for e in ents)
    known = {g for g, _ in SECTOR_GROUPS}
    for gid, title in SECTOR_GROUPS + [(g, g) for g in sorted({e["extra"]["group"] for e in ents} - known)]:
        rows = [e for e in ents if e["extra"]["group"] == gid]
        if not rows:
            continue
        rows.sort(key=lambda e: (-SECTOR_RANK.get(e["state"], 1), -e["score"], e["label"]))
        c = {s: sum(1 for e in rows if e["state"] == s) for s in SECTOR_RANK}

        def names(s):
            return ", ".join(e["label"] if e["kind"] == "cluster" else f'{e["label"]} ({short_name(e["note"])})' for e in rows if e["state"] == s) or "none"
        body = "".join(entity_row(e, t0, t1) for e in rows)
        blocks.append(f'<details class="mod grp"><summary><div class="grp-head"><b>{esc(title)}</b>'
                      f'<span class="pill st-favorable">{c["favorable"]} favorable</span><span class="pill st-neutral">{c["neutral"]} neutral</span>'
                      f'<span class="pill st-unfavorable">{c["unfavorable"]} unfavorable</span>'
                      f'<div class="sub">favorable: {esc(names("favorable"))}<br>unfavorable: {esc(names("unfavorable"))}</div></div></summary>{hdr}{body}</details>')
    return (f'<p class="lead">Weekly rule of ipos.sectors on price data (relative strength against the benchmark, trend, momentum); score -4 to +4, '
            f'favorable from +2, unfavorable from -2. Data as of {esc(newest)}. Information only; it never enters the macro scores or the risk budget. '
            f'The direction columns show how the stored state changed.</p><div class="table">{"".join(blocks)}</div>')


def research_lane(e: dict) -> str:
    if not e.get("markers"):
        return ""
    chart = line_chart_svg(e["dates"][-52:], [], (0, 100), bands=True, h=190, title=f"{e['label']} research markers", markers=e["markers"])
    return f'<h4>Research markers (0 to 100 favorable scale, at the date said)</h4>{chart}{markers_table(e)}'


def detail_cluster(e: dict) -> str:
    ex = e["extra"]
    facts = [("State now", f'{STATE_LABEL[e["state"]]}, mean sector score {e["score_txt"]} on {esc(e["as_of"])}; direction {esc(ex["direction"])}'),
             ("Made of", esc(e["note"])), ("Source", esc(e["source"])), ("Earlier states", f'4 weeks ago {esc(e["state_4w"] or "n/a")}, 13 weeks ago {esc(ex["state_13w"] or "n/a")}')]
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts)
    sc = line_chart_svg(e["dates"], [dict(vals=e["scores"], cls=e["classes"])], (-4.5, 4.5), bands=False, h=170,
                        hlines=[(1, "favorable from +1"), (-1, "unfavorable up to -1")], title=f"{e['label']} cluster score", unit=" (mean score)")
    return (f'<section class="detail" id="{esc(e["id"])}"><h3>{esc(e["label"])} <small>cluster</small></h3><dl>{dl}</dl><h4>Mean sector score</h4>{sc}'
            f'{research_lane(e)}<p class="back"><a href="#p0">↑ top</a></p></section>')


def detail_sector(e: dict) -> str:
    if e["kind"] == "cluster":
        return detail_cluster(e)
    ex = e["extra"]
    facts = [("Name", esc(e["note"]) + f' ({esc(ex["group"])}, {esc(ex["region"])})'),
             ("State now", f'{STATE_LABEL[e["state"]]}, score {e["score_txt"]} on {esc(e["as_of"])}; {ex["weeks_in_state"]} weeks in this state'),
             ("Earlier states", f'4 weeks ago {esc(e["state_4w"] or "n/a")}, 13 weeks ago {esc(ex["state_13w"] or "n/a")}'),
             ("Direction", f'relative strength {esc(ex["direction"])} over 8 weeks'),
             ("Relative strength", f'{ex["rs"]:.1f} (rebased line); {ex["pct_vs_ma40"] * 100:+.1f}% vs its 40-week average; 13-week excess return '
                                   f'{ex["mom13"] * 100:+.1f}%, 26-week {ex["mom26"] * 100:+.1f}% vs {esc(ex["benchmark"])}; 3-year percentile {ex["rs_pctl"]:.0f}'),
             ("Source", esc(e["source"]) + " (weekly close, adjusted)"),
             ("Last observation", esc(e["last_obs"]))]
    if ex["clusters"]:
        facts.append(("Portfolio cluster", esc(ex["clusters"])))
    if e["flags"]:
        facts.append(("Flags", esc("; ".join(e["flags"]))))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts)
    v = [x for x in e["scores"] if x is not None]
    lo, hi = min(v), max(v)
    pad = (hi - lo) * 0.05 or 1.0
    rsc = line_chart_svg(e["dates"], [dict(vals=e["scores"], cls=e["classes"])], (lo - pad, hi + pad), bands=False, h=170,
                         title=f"{e['label']} relative strength", unit=" (relative strength)")
    sc = line_chart_svg(e["dates"], [dict(vals=ex["hist_score"], cls=e["classes"])], (-4.5, 4.5), bands=False, h=140,
                        hlines=[(2, "favorable from +2"), (-2, "unfavorable up to -2")], title=f"{e['label']} sector score", unit=" (score)")
    return (f'<section class="detail" id="{esc(e["id"])}"><h3>{esc(e["label"])} <small>{esc(e["kind"])}</small></h3><dl>{dl}</dl>'
            f'<h4>Relative strength against the benchmark</h4>{rsc}<h4>Sector score (-4 to +4)</h4>{sc}{research_lane(e)}'
            f'<p class="legend-line">All weeks are recomputed from the stored price history each run. Hover a point for its value.</p>'
            f'<p class="back"><a href="#p0">↑ top</a></p></section>')


CSS_SECTION = """
.tr{font-size:13px;color:#1f2933;--fav:#1f5a96;--fav-bg:#dfeaf5;--unf:#9a4a0a;--unf-bg:#f6e4d2;--neu:#5b6674;--neu-bg:#e8ebef;--nod:#7a8594;--nod-bg:#f0f1f3;--warn:#7a4a12;--warn-bg:#fbf3e6;--line:#d9dee4;--card:#fff;--ink:#1f2933;--mut:#5b6674;--band:#c8cfd8;--ink2:#7e8a98;--mk-ring:#1f2933}
.tr a{color:#1f5a96}.tr h3{font-size:14px;margin:16px 0 4px}.tr h4{font-size:12.5px;margin:12px 0 4px}.tr .lead,.tr .sub,.tr .why,.tr .legend-line{color:#5b6674;font-size:12px}
.tr .head{display:flex;flex-wrap:wrap;gap:10px;margin:6px 0}
.tr .tile{flex:1 1 280px;border:1px solid var(--line);border-left:6px solid var(--band);border-radius:4px;padding:8px 12px}
.tr .tile.b-favorable{border-left-color:var(--fav)}.tr .tile.b-unfavorable{border-left-color:var(--unf)}
.tr .tile h3{margin:0 0 2px;font-size:11px;text-transform:uppercase;letter-spacing:.04em;font-weight:400}.tr .tile h3 a{color:#5b6674;text-decoration:none}
.tr .big{font-size:24px;font-weight:600;line-height:1.2}.tr .big small{font-size:12px;font-weight:400;color:var(--mut)}
.tr .big.r-trendy-t{color:var(--fav)}.tr .big.r-choppy-t{color:var(--neu)}.tr .big.r-uncertain-t{color:var(--unf)}
.tr table.chg{border-collapse:collapse;margin-top:6px;width:100%;font-size:12px}.tr .chg th{text-align:left;font-weight:600;padding:2px 8px 0 0;white-space:nowrap}.tr .chg td{padding:2px 8px 0 0}.tr .chg tr.why td{color:var(--mut);font-size:11.5px;padding-bottom:4px}
.tr .bal{display:flex;flex-wrap:wrap;gap:5px;margin:3px 0 5px}
.tr .pill{display:inline-block;border-radius:999px;padding:1px 9px;font-size:12px;font-weight:600;border:1px solid transparent;white-space:nowrap}.tr .pill .sc{font-weight:700;margin-left:3px}
.tr .st-favorable{background:var(--fav-bg);color:var(--fav);border-color:var(--fav)}.tr .st-unfavorable{background:var(--unf-bg);color:var(--unf);border-color:var(--unf)}
.tr .st-neutral{background:var(--neu-bg);color:var(--neu);border-color:var(--line)}.tr .st-nodata{background:var(--nod-bg);color:var(--nod);border:1px dashed var(--nod)}
.tr .table{border:1px solid var(--line);border-radius:4px;overflow:hidden}
.tr .row{display:grid;grid-template-columns:minmax(170px,1.7fr) 130px 92px 92px 160px 120px minmax(90px,1fr);gap:8px;align-items:center;padding:6px 10px;border-top:1px solid var(--line)}
.tr .row.hd{border-top:0;background:var(--nod-bg);font-size:11px;color:var(--mut);text-transform:uppercase;letter-spacing:.03em}
.tr .row-series,.tr .row-industry{background:transparent}.tr .row-series{padding-left:26px}.tr .row .sub{font-size:11.5px}
.tr .c-name a{font-weight:600;text-decoration:none}.tr .c-name a:hover{text-decoration:underline}
.tr .dir{display:flex;flex-direction:column;line-height:1.15}.tr .dir small{color:var(--mut);font-size:11px}.tr .dir-improving b{color:var(--fav)}.tr .dir-worsening b{color:var(--unf)}.tr .dir-stable b{color:var(--neu)}
.tr .obs{font-size:12px;white-space:nowrap}.tr .na{color:var(--mut)}.tr .flag{display:inline-block;font-size:11px;border-radius:3px;padding:1px 6px;margin:1px 3px 1px 0;background:var(--warn-bg);color:var(--warn)}
.tr .sc.ghost{color:var(--nod);font-size:12px;margin-left:6px}
.tr details.mod>summary{list-style:none;cursor:pointer}.tr details.mod>summary::-webkit-details-marker{display:none}
.tr details.mod>summary .c-name a:before{content:"\\25B8  ";color:var(--mut)}.tr details.mod[open]>summary .c-name a:before{content:"\\25BE  "}
.tr .grp>summary .grp-head{padding:8px 10px;border-top:1px solid var(--line)}.tr .grp-head b{margin-right:10px}.tr .grp-head .pill{margin-right:5px}
.tr .grp>summary .grp-head:before{content:"\\25B8  ";color:var(--mut)}.tr .grp[open]>summary .grp-head:before{content:"\\25BE  "}
.tr .spark,.tr .chart{display:block;max-width:100%}.tr .spark .band{stroke:var(--band);stroke-width:.6;stroke-dasharray:2 2}
.tr .ln-live{fill:none;stroke:var(--ink);stroke-width:1.9}.tr .ln-bf{fill:none;stroke:var(--ink2);stroke-width:1.3}.tr .ln-ph{fill:none;stroke:var(--nod);stroke-width:1.3;stroke-dasharray:2 3}
.tr .dot.st-favorable{fill:var(--fav)}.tr .dot.st-unfavorable{fill:var(--unf)}.tr .dot.st-neutral{fill:var(--neu)}.tr .dot.st-nodata{fill:#fff;stroke:var(--nod);stroke-width:1.2}
.tr .mkdot{stroke:#1f2933;stroke-width:.6}
.tr .chart{width:100%;height:auto;background:#fff;border:1px solid var(--line);border-radius:4px}.tr .chart .grid{stroke:var(--line);stroke-width:.7}.tr .chart .hl{stroke:var(--ink2);stroke-width:.8;stroke-dasharray:4 3}
.tr .chart .band-fav{fill:var(--fav-bg);opacity:.55}.tr .chart .band-unf{fill:var(--unf-bg);opacity:.7}.tr .chart .axl{fill:var(--mut);font-size:10px}.tr .chart .hov{fill:transparent;r:4}.tr .chart .hov:hover{fill:var(--ink)}
.tr .chart .ln-live,.tr .chart .ln-bf{stroke-width:1.6}
.tr .mk{stroke-width:1}.tr .mkn{font-size:8.5px;font-weight:700;fill:#fff;paint-order:stroke;stroke:#1f2933;stroke-width:1.6px;pointer-events:none}.tr .mko{font-size:10px;fill:var(--ink);pointer-events:none}
.tr .mkg:hover .mk{stroke-width:3}.tr .mkv{display:inline-block;min-width:26px;text-align:center;border-radius:9px;color:#fff;font-weight:700;padding:0 5px;text-shadow:0 0 2px #1f2933}
.tr .chip{display:inline-block;margin:2px 4px 0 0;font-size:11px;border-radius:9px;padding:0 8px;border:1px solid var(--line);color:var(--mut);background:#fff}
.tr .chip.al-favorable{background:var(--fav-bg);color:var(--fav);border-color:var(--fav);font-weight:600}.tr .chip.al-unfavorable{background:var(--unf-bg);color:var(--unf);border-color:var(--unf);font-weight:600}
.tr .row.alert{box-shadow:inset 4px 0 0 var(--band)}.tr .row.alert.al-unfavorable{box-shadow:inset 4px 0 0 var(--unf);background:#fdf8f3}.tr .row.alert.al-favorable{box-shadow:inset 4px 0 0 var(--fav);background:#f5f9fd}
.tr .strip{display:block;margin-top:5px;max-width:100%;border-radius:3px}.tr .r-trendy{fill:#7aa9d2}.tr .r-choppy{fill:#b6bdc7}.tr .r-uncertain{fill:#d9a066}
.tr .detail{border:1px solid var(--line);border-radius:4px;padding:8px 12px;margin:10px 0;background:#fff}.tr .detail:target{outline:2px solid var(--fav)}
.tr .detail dl{display:grid;grid-template-columns:140px 1fr;gap:2px 12px;font-size:12.5px;margin:4px 0 8px}.tr .detail dt{color:var(--mut)}.tr .detail dd{margin:0}.tr .detail small{color:var(--mut);font-weight:400}.tr .back{margin:6px 0 0;font-size:12px}
.tr .verdict{margin:6px 0;padding:8px 12px;border:1px solid var(--line);border-left:6px solid var(--neu);border-radius:4px;font-size:14px;background:#fff}
.tr .bullet{display:block;margin-top:4px}.tr .gl.up{color:var(--fav)}.tr .gl.dn{color:var(--unf)}.tr ul.changes{margin:2px 0 6px}
.tr .hrow{display:grid;grid-template-columns:minmax(190px,2fr) 130px 100px 100px 90px 110px;gap:8px;align-items:center;padding:5px 10px;border-top:1px solid var(--line)}
.tr .hrow.hd{border-top:0;background:var(--nod-bg);font-size:11px;color:var(--mut);text-transform:uppercase;letter-spacing:.03em}
.tr .hrow.hcl{background:#f6f8fa;font-weight:600}.tr .hrow.hcl .c-name{font-weight:600}.tr .hrow.alert.al-unfavorable{box-shadow:inset 4px 0 0 var(--unf)}.tr .hrow.alert.al-favorable{box-shadow:inset 4px 0 0 var(--fav)}
.tr .hold .c-spark{grid-column:2/-1}.tr .gsum{padding:2px 10px}.tr .pb svg{vertical-align:middle}
.tr .rotwrap{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-start;margin:8px 0}.tr .rotwrap>div{flex:1 1 440px}.tr .rotwrap table{flex:1 1 320px;width:auto}
.tr .chart.rot .q{font-size:11px;fill:#8a94a0;font-weight:600}.tr .cstrip{vertical-align:middle;margin-right:3px}
.tr .empty{border:1px dashed var(--nod);border-radius:4px;padding:10px 12px;color:var(--mut)}
.tr ul.changes{border:1px solid var(--line);border-radius:4px;margin:0;padding:4px 12px 4px 28px}.tr ul.changes li{margin:4px 0}.tr li.rs a{font-weight:600}
.tr table.rp{border-collapse:collapse;width:100%;border:1px solid var(--line);font-size:12px}.tr .rp th,.tr .rp td{padding:4px 8px;border-top:1px solid var(--line);text-align:left;vertical-align:top}.tr .rp th{background:var(--nod-bg);color:var(--mut);font-size:11px;text-transform:uppercase}
.tr .rp tr.exp td{opacity:.55}.tr .rp tr.al-row.al-unfavorable td{background:#fdf8f3}.tr .rp tr.al-row.al-favorable td{background:#f5f9fd}
.tr .legend ul{margin:4px 0;padding-left:20px}.tr .legend li{margin:3px 0}
.tr details.fold>summary{cursor:pointer;font-weight:600;margin:12px 0 4px}
@media (max-width:820px){
 .tr .hrow{grid-template-columns:1.2fr 1fr 1fr;gap:4px 8px}.tr .hrow.hd{display:none}.tr .hrow .c-name{grid-column:1/-1}.tr .hrow .c-spark{grid-column:1/-1}
 .tr .row{grid-template-columns:1.4fr 1fr 1fr;gap:5px 10px}.tr .row.hd{display:none}.tr .row .c-name{grid-column:1/-1}.tr .row .c-spark{grid-column:1/3}.tr .row .c-obs{grid-column:3}.tr .row .c-flags{grid-column:1/-1}
 .tr .row-series{padding-left:12px}.tr .c-d4:before,.tr .c-d13:before,.tr .c-obs:before{content:attr(data-l);display:block;font-size:10px;color:var(--mut);text-transform:uppercase}
 .tr .detail dl{grid-template-columns:1fr}.tr .detail dt{margin-top:3px}}
"""

JS_SECTION = """(function(){function o(){var h=location.hash;if(!h||h.indexOf('#t-')!==0)return;var el=document.getElementById(h.slice(1));
while(el){if(el.tagName==='DETAILS')el.open=true;el=el.parentElement;}var t=document.getElementById(h.slice(1));if(t)t.scrollIntoView();}
window.addEventListener('hashchange',o);o();})();"""

MARKER_KINDS = {"module": {"module"}, "series": {"series", "index"}, "sector": {"sector"}, "industry": {"sector"}, "market": {"market"}, "cluster": {"cluster"}}


def entity_target(e: dict) -> tuple[str, set[str]]:
    if e["kind"] == "module":
        return e["extra"]["mid"], MARKER_KINDS["module"]
    if e["kind"] == "series":
        return e["extra"]["sid"], MARKER_KINDS["series"]
    return e["label"], MARKER_KINDS.get(e["kind"], set())


def attach_markers(ents: list[dict], mk: dict | None) -> None:
    """Put each row's research markers and its consensus chip data on the row (nothing when there is no markers file)."""
    for e in ents:
        e["markers"], e["cons"] = [], None
        if not mk:
            continue
        tid, kinds = entity_target(e)
        ms = mkr.for_target(mk, {tid}, kinds)
        e["markers"] = ms
        kinds_found = {m["kind"] for m in ms}
        e["cons"] = mkr.consensus(ms, mk["consensus"].get((next(iter(kinds_found)), tid)) if len(kinds_found) == 1 else None)


def build_section(frames: dict, wh: dict, raw: dict[str, pd.Series], mk: dict | None, sector_note: str, sector_ents: list[dict],
                  today: dt.date) -> dict:
    """The trend panel for the dashboard: {"css", "how", "data_date", "body", "js"}; ``body`` goes inside a dashboard panel."""
    stored = wh.get("stored")
    origins = week_origins(list(frames["budget"]["as_of_date"]), frames["budget"], stored)
    mods, series = build_entities(frames, wh, origins)
    hd = build_headline(frames, mods, series, origins)
    ents = mods + series + sector_ents
    finalize_labels(ents, cluster_names())
    attach_markers(ents, mk)
    hd["sector_counts"] = (dict(n=len([e for e in sector_ents if e["kind"] != "cluster"]),
                                **{s: sum(1 for e in sector_ents if e["kind"] != "cluster" and e["state"] == s) for s in SECTOR_RANK})
                           if any(e["kind"] != "cluster" for e in sector_ents) else None)
    t0 = min([frames["budget"]["as_of_date"].min()] + [pd.Timestamp(e["dates"][0]) for e in sector_ents])
    t1 = frames["budget"]["as_of_date"].max()
    age = (pd.Timestamp(today) - pd.Timestamp(hd["as_of"])).days
    banners = []
    if age > PAGE_STALE_DAYS:
        banners.append(f"Stale data: the newest week is {hd['as_of']}, {age} days before {today.isoformat()}. Run the weekly pipeline.")
    if stored is None:
        banners.append("Warehouse not available: live versus backfilled weeks, sources and last observation dates cannot be shown.")
    if wh.get("raw_last") and wh["raw_last"] > hd["as_of"]:
        banners.append(f"The warehouse holds raw data up to {wh['raw_last']}, newer than the newest scored week {hd['as_of']}: rebuild the history (python -I -m ipos.history.build).")
    if hd["n_placeholder"]:
        banners.append(f"{hd['n_placeholder']} of {hd['n_series']} inputs are seed data (not live); modules built only on them show no state.")
    banner_html = "".join(f'<p class="warn">{esc(b)}</p>' for b in banners)

    by_mod: dict[str, list[dict]] = {}
    for s_ in series:
        by_mod.setdefault(s_["parent"], []).append(s_)
    hdr = ('<div class="row hd"><div>Force</div><div>State today</div><div>4 weeks</div><div>13 weeks</div><div>History (full)</div>'
           '<div>Last obs</div><div>Flags</div></div>')
    macro_rows = []
    for mo in mods:
        kids = sorted(by_mod.get(mo["extra"]["mid"], []), key=lambda k: k["label"])
        macro_rows.append(f'<details class="mod"><summary>{entity_row(mo, t0, t1, summary=True)}</summary>'
                          + "".join(entity_row(k, t0, t1) for k in kids) + "</details>")
    macro = f'<div class="table">{hdr}{"".join(macro_rows)}</div>'

    chg = what_changed(hd, ents)
    alerts = [dict(kind="research", up=e["cons"]["aligned"] == "favorable", link=e["id"],
                   text=f"{e['cons']['sources']} research sources aligned {e['cons']['aligned']} on {e.get('disp') or e['label']} "
                        f"(median {e['cons']['median']:.0f}, spread {e['cons']['spread']:.0f})") for e in ents if mkr.is_alert(e.get("cons"))]
    chg = chg + alerts
    chg_html = changes_html(chg)
    verdict = verdict_text(hd, sum(1 for i in chg if i["kind"] == "flip"))
    clusters = [e for e in sector_ents if e["kind"] == "cluster"]

    ids = {}
    for e in ents:
        tid, kinds = entity_target(e)
        for k in kinds:
            ids[(k, tid)] = e["id"]
    where = mkr.where_html(mk, lambda k, tid: ids.get((k, tid)))

    dets = [f'<section class="detail" id="t-d-budget"><h3>Risk budget <small>base and usable</small></h3>'
            f'<dl><dt>Base budget now</dt><dd>{hd["base"]:.1f} on {esc(hd["as_of"])}; own history quarters {hd["q1"]:.1f} / {hd["q3"]:.1f} (state: {STATE_LABEL[hd["budget_state"]]})</dd>'
            f'<dt>Usable budget</dt><dd>{hd["scaled"]:.1f} = base × regime scaler {hd["scaler"]:.2f}</dd>'
            f'<dt>Source</dt><dd>{esc(frames.get("source", "history"))}; as of {esc(hd["as_of"])}</dd>'
            f'<dt>Why it moved</dt><dd>{esc(hd["chg"][4]["reason"])}<br>{esc(hd["chg"][13]["reason"])}</dd></dl>'
            + line_chart_svg(hd["base_dates"], [dict(vals=hd["base_vals"], cls=hd["base_cls"]), dict(vals=hd["scaled_vals"], cls=["ph"] * len(hd["scaled_vals"]), css="scaled")],
                             (0, 100), bands=False, hlines=[(hd["q1"], f'own lower quarter {hd["q1"]:.1f}'), (hd["q3"], f'own upper quarter {hd["q3"]:.1f}')],
                             title="Risk budget history, base (solid) and usable (dotted)")
            + '<p class="legend-line">Solid = base budget; dotted = usable budget (after the regime scaler). Dashed lines = quarters of the base budget\'s own history.</p>'
            '<p class="back"><a href="#p0">↑ top</a></p></section>',
            f'<section class="detail" id="t-d-regime"><h3>Regime <small>by week</small></h3>'
            f'<dl><dt>Now</dt><dd>{esc(hd["regime"])} since {esc(hd["regime_since"])} ({hd["regime_weeks"]} weeks), confidence {hd["regime_conf"]:.0f}/100</dd>'
            f'<dt>Source</dt><dd>{esc(frames.get("source", "history"))}; the live run replaces the recomputed regime in its weeks</dd></dl>'
            + regime_strip_svg(hd["regime_dates"], hd["regime_labels"], 760, 22)
            + '<p class="legend-line">TRENDY blue · CHOPPY grey · UNCERTAIN orange</p><p class="back"><a href="#p0">↑ top</a></p></section>']
    for mo in mods:
        dets.append(detail_entity(mo, by_mod.get(mo["extra"]["mid"], []), None, _origin_note(mo, origins)))
    for s_ in series:
        dets.append(detail_entity(s_, [], raw.get(s_["extra"]["sid"]), _origin_note(s_, origins)))
    for se in sector_ents:
        dets.append(detail_sector(se))

    n_live_weeks = sum(1 for v in origins.values() if v == "live")
    n_bf = sum(1 for v in origins.values() if v == "backfill")
    foot = (f'<p class="lead">History {esc(_wk(t0))} to {esc(_wk(t1))}: {n_live_weeks} live weekly rows, {n_bf} backfilled weeks. '
            f'Source: {esc(frames.get("source", "history"))}. Code computes every number; this panel only draws them.</p>')
    body = (f'{banner_html}<div class="tr"><p class="verdict" id="t-summary"><b>Verdict.</b> {esc(verdict)}</p>{headline_html(hd, t0, t1)}'
            f'<h3 id="t-changed">What changed this week</h3>{chg_html}'
            f'<h3 id="t-macro">Macro areas</h3><p class="lead">One row per macro area; the bar shows the score now on 0 to 100 with a tick for 4 weeks ago and a square for 13 weeks ago '
            f'(darker background = weaker range). Click a row for its inputs, a name for its chart, source and date.</p>{macro}'
            f'<h3 id="t-sectors">Sectors, industries and portfolio clusters</h3>{sector_heat_html(sector_ents, sector_note, t0, t1)}'
            f'<h3 id="t-research">Where research is</h3>{where}{mkr.scorecard_html(mk)}'
            f'<h3 id="t-holdings">Holdings, their cluster and the research on them</h3>{holdings_html(mk, clusters, today)}'
            f'<details class="fold"><summary>Rules and legend</summary><div class="legend">{LEGEND}</div></details>'
            f'<details class="fold" id="t-details"><summary>Details: chart, source and date for every row</summary>{"".join(dets)}</details>{foot}</div>')
    return dict(css=CSS_SECTION, js=JS_SECTION, body=body, data_date=hd["as_of"], how=HOW_SECTION, as_of=hd["as_of"], source=frames.get("source", "history"))


HOW_SECTION = ("Each row is one force (macro module, sector, industry, portfolio cluster) with its state in words (Favorable / Neutral / Unfavorable), "
               "the direction over 4 and 13 weeks, a line of its full history and the date of its last observation. Dark line = live weekly rows, "
               "grey = backfilled weeks, dotted = seed data; dot = today, coloured by state. Small coloured dots/circles with a number = research "
               "markers on the same 0 to 100 scale at the date said; a highlighted row means 2 or more sources agree. Rules are in the legend.")


def load_section(history_dir=DEFAULT_HISTORY, db_path=DEFAULT_DB, markers_path=mkr.DEFAULT_PATH, base_dir: Path | None = None,
                 today: dt.date | None = None) -> dict:
    """Load everything the trend panel needs and build it. ``db_path`` is read-only; missing markers file -> "no research markers yet"."""
    today = today or dt.date.today()
    dbp = Path(db_path) if db_path else None
    frames = load_frames_warehouse(dbp)
    if frames is None:  # no backfill tables: the history CSVs written by ipos.history.build
        frames = load_frames(Path(history_dir))
        frames["source"] = "history CSVs written by ipos.history.build"  # no path: the page must not depend on where the CSVs sit
    wh = load_warehouse(dbp, frames["budget"]["as_of_date"].max())
    if frames.get("stored") is not None:
        wh["stored"] = frames["stored"]
    raw = raw_from_frames(frames) or load_raw_values(dbp, frames["budget"]["as_of_date"].min())
    mk = mkr.load(Path(markers_path) if markers_path else None, base_dir, Path.cwd())
    sector_ents, sector_note = load_sector_entities(dbp)
    return build_section(frames, wh, raw, mk, sector_note, sector_ents, today)
