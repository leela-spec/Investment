"""Machine A trend page: what is favorable, what is not, which way is it moving (one self-contained HTML file).

Reads the history CSVs written by ``ipos.history.build`` (budget, module, series, regime) and, read-only, the
warehouse (stored weeks, source and last observation of each input). Writes ``data/exports/machine-a/trends.html``:
inline SVG only, no JavaScript, no network.  Code computes every number; the page only draws them.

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

CLI: ``python -I -m ipos.history.trends [--history DIR] [--db FILE] [--out FILE] [--records DIR] [--today YYYY-MM-DD]``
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

DEFAULT_HISTORY = Path("data") / "exports" / "machine-a" / "history"
DEFAULT_DB = Path("data") / "warehouse.duckdb"
DEFAULT_OUT = Path("data") / "exports" / "machine-a" / "trends.html"
DEFAULT_RECORDS = Path("data") / "private" / "machine-c" / "records"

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
        ent = make_entity(f"s-{sid}", sid, "series", list(g["as_of_date"]), list(g["score"]), cls, live=not stale,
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
        ent = make_entity(f"m-{mid}", mid, "module", list(g["as_of_date"]), list(g["module_score"]), cls, live=live,
                          flags=flags, last_obs=min(olds) if olds else None,
                          extra=dict(n_series=int(lr.get("n_series", 0) or 0), n_live=n_live, share=share,
                                     live_only=None if isnan(lr.get("live_only_score")) else float(lr["live_only_score"]),
                                     newest_obs=max(olds) if olds else None,
                                     weakest=(weakest["label"], weakest["score"]) if weakest else None,
                                     strongest=(strongest["label"], strongest["score"]) if strongest else None,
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

def what_changed(headline: dict, ents: list[dict]) -> list[dict]:
    """Items for the 'what changed' list, most important first: regime, state flips, biggest 1-week moves."""
    items = []
    rl, dates = headline["regime_labels"], headline["regime_dates"]
    if len(rl) > 1 and rl[-1] != rl[-2]:
        items.append(dict(kind="flip", link="d-regime", text=f"Regime changed from {rl[-2]} to {rl[-1]} (week of {dates[-1]})."))
    b1 = headline["base_vals"]
    for e in ents:
        if e["kind"] == "series" and not e["live"]:
            continue
        if e["state_prev"] != e["state"] and "nodata" not in (e["state"], e["state_prev"]):
            items.append(dict(kind="flip", link=e["id"], text=f"{e['label']} ({e['kind']}) moved from {STATE_LABEL[e['state_prev']].lower()} "
                                                              f"to {STATE_LABEL[e['state']].lower()} (score {e['score_txt'] if e.get('score_txt') else format(e['score'], '.0f')}"
                                                              + (f", {e['d1']:+.1f} in a week" if e["d1"] is not None else "") + ")."))
    moves = [e for e in ents if e["d1"] is not None and e["live"] and e["kind"] != "series"] \
        + [e for e in ents if e["d1"] is not None and e["live"] and e["kind"] == "series"]
    moves = sorted(moves, key=lambda e: -abs(e["d1"]))[:5]
    flipped = {i["link"] for i in items}
    for e in moves:
        if abs(e["d1"]) < 3 or e["id"] in flipped:
            continue
        items.append(dict(kind="move", link=e["id"], text=f"{e['label']} ({e['kind']}) {e['d1']:+.1f} in one week, now {e['score']:.0f} ({STATE_LABEL[e['state']].lower()})."))
    if len(b1) > 1:
        d = b1[-1] - b1[-2]
        items.append(dict(kind="move", link="d-budget", text=f"Base risk budget {d:+.1f} in one week, now {b1[-1]:.1f}."))
    # state flips over 4 weeks that did not flip last week
    seen = {i["link"] for i in items}
    for e in ents:
        if e["kind"] == "series" and not e["live"]:
            continue
        if e["id"] not in seen and e["state_4w"] != e["state"] and "nodata" not in (e["state"], e["state_4w"]):
            items.append(dict(kind="flip4", link=e["id"], text=f"{e['label']} ({e['kind']}) was {STATE_LABEL[e['state_4w']].lower()} 4 weeks ago, now {STATE_LABEL[e['state']].lower()}."))
    return items


# ---------------------------------------------------------------- research pressure

def load_research_pressure(records_root: Path | None, today: dt.date) -> dict | None:
    """Per sector or index: current records by direction. Expired records (expires_at before today) are left out."""
    if records_root is None or not Path(records_root).exists():
        return None
    groups: dict[str, dict] = {}
    n_files = 0
    for rj in sorted(Path(records_root).glob("*/resolved.json")):
        hl = rj.parent / "highlights.json"
        if not hl.exists():
            continue
        try:
            resolved = json.loads(rj.read_text(encoding="utf-8"))
            recs = {r["id"]: r for r in json.loads(hl.read_text(encoding="utf-8"))}
        except (OSError, ValueError, KeyError):
            continue
        n_files += 1
        for rr in resolved.get("records", []):
            rec = recs.get(rr.get("record_id"))
            if rec is None:
                continue
            exp = rec.get("expires_at")
            if exp and str(exp)[:10] < today.isoformat():
                continue
            matched = rr.get("matched") or {}
            cls = rr.get("class")
            if cls in ("HELD", "CANDIDATE", "UNIVERSE") and matched.get("sector"):
                key = f"sector {matched['sector']}"
            elif cls == "INDEX":
                key = f"index {rr.get('entity')}"
            elif cls == "SECTOR":
                key = f"sector {rr.get('entity')}"
            else:
                continue
            g = groups.setdefault(key, dict(up=0, down=0, neutral=0, relative=0, undated=0, total=0, ids=[]))
            d = rec.get("direction") if rec.get("direction") in ("up", "down", "neutral", "relative") else "neutral"
            g[d] += 1
            g["total"] += 1
            g["undated"] += 0 if exp else 1
            g["ids"].append(rec["id"])
    if not n_files:
        return None
    return dict(groups=groups, files=n_files)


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


def spark_svg(ent: dict, t0: pd.Timestamp, t1: pd.Timestamp, w: int = 150, h: int = 34, label: str = "") -> str:
    span = max((t1 - t0).days, 1)
    xs = [2 + (w - 4) * (pd.Timestamp(d) - t0).days / span for d in ent["dates"]]
    ys = [None if v is None else 2 + (h - 4) * (1 - v / 100.0) for v in ent.get("spark_vals", ent["scores"])]
    parts = [f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(label or ent["label"])} score history, 0 to 100">']
    for lvl in (() if ent.get("spark_vals") else (FAVORABLE, UNFAVORABLE)):
        y = 2 + (h - 4) * (1 - lvl / 100.0)
        parts.append(f'<line class="band" x1="2" x2="{w - 2}" y1="{y:.1f}" y2="{y:.1f}"/>')
    ix = thin(ent["classes"], 220)
    for cls, pts in _runs([xs[i] for i in ix], [ys[i] for i in ix], [ent["classes"][i] for i in ix]):
        if len(pts) > 1:
            parts.append(f'<polyline class="ln-{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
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
                   w: int = 760, h: int = 220, unit: str = "", title: str = "") -> str:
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
        ix = thin(s["cls"], 520)
        for cls, pts in _runs([xs[i] for i in ix], [ys[i] for i in ix], [s["cls"][i] for i in ix]):
            if len(pts) > 1:
                o.append(f'<polyline class="ln-{cls} {s.get("css", "")}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
    main = series[0]
    every = max(1, len(dates) // 300)  # at most about 300 hover points per chart
    for i, (d, v_) in enumerate(zip(dates, main["vals"])):
        if v_ is not None and not isnan(v_) and (i % every == 0 or i == len(dates) - 1):
            o.append(f'<circle class="hov" cx="{X(d):.1f}" cy="{Y(min(max(v_, lo), hi)):.1f}" r="4"><title>{d}: {v_:.1f}{esc(unit)}</title></circle>')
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
    obs = f'<span class="obs">{"oldest input " if e["kind"] == "module" else ""}{esc(lo)}</span>' if lo else '<span class="obs na">n/a</span>'
    nm = f'<a href="#{esc(e["id"])}">{esc(e["label"])}</a>'
    score_note = ""
    if e["state"] == "nodata" and e["score"] is not None and not isnan(e["score"]):
        score_note = f'<span class="sc ghost" title="seed value, not live">seed {e["score"]:.0f}</span>'
    cells = (f'<div class="c-name">{nm}{sub}</div><div class="c-state">{pill(e["state"], e["score"] if e["state"] != "nodata" else None, e.get("score_txt") if e["state"] != "nodata" else None)}{score_note}</div>'
             f'<div class="c-d4" data-l="4 weeks">{dir_cell(e, 4)}</div><div class="c-d13" data-l="13 weeks">{dir_cell(e, 13)}</div>'
             f'<div class="c-spark">{spark_svg(e, t0, t1)}</div><div class="c-obs" data-l="Last obs">{obs}</div><div class="c-flags">{flags}{hist}</div>')
    cls = "row row-" + e["kind"] + (" summ" if summary else "")
    return f'<div class="{cls}" id="r-{esc(e["id"])}">{cells}</div>'


def headline_html(hd: dict, t0, t1) -> str:
    c = hd["counts"]
    ch = hd["chg"]
    sc = hd.get("sector_counts")
    sector_line = (f'<div class="sub"><a href="#sectors"><b>Sectors and industries</b></a> ({sc["n"]}): '
                   f'{sc["favorable"]} favorable, {sc["neutral"]} neutral, {sc["unfavorable"]} unfavorable.</div>') if sc else \
        '<div class="sub"><a href="#sectors"><b>Sectors and industries</b></a>: not built yet.</div>'

    def chg_line(h):
        r = ch[h]
        return (f'<tr><th>vs {h} weeks</th><td class="dir dir-{r["dir"]}"><b>{DIR_ARROW[r["dir"]]} {fnum(r["base"], 1, True)}</b> base</td>'
                f'<td>{fnum(r["scaled"], 1, True)} usable</td></tr><tr class="why"><td colspan="3">{esc(r["reason"])}</td></tr>')
    rp = hd["regime_prev"]
    same = "; ".join(f"{h} weeks ago: {rp[h] or 'n/a'}" for h in HORIZONS)
    scaler_txt = f'Regime scaler {hd["scaler"]:.2f}: the usable budget is the base budget times {hd["scaler"]:.2f}.'
    bs = hd["budget_state"]
    own = {"favorable": "upper quarter of its own history", "unfavorable": "lower quarter of its own history", "neutral": "middle half of its own history", "nodata": "no value"}[bs]
    t_reg = (f'<article class="tile" id="t-regime"><h3><a href="#d-regime">Regime</a></h3><div class="big {REGIME_CSS.get(hd["regime"], "")}-t">{esc(hd["regime"])}</div>'
             f'<div class="sub">since {esc(hd["regime_since"])} ({hd["regime_weeks"]} weeks) · regime confidence {hd["regime_conf"]:.0f}/100</div>'
             f'<div class="sub">{esc(same)}</div>{regime_strip_svg(hd["regime_dates"], hd["regime_labels"], 220, 12)}'
             f'<div class="why">{esc(scaler_txt)}</div></article>')
    t_bud = (f'<article class="tile" id="t-budget"><h3><a href="#d-budget">Risk budget (usable)</a></h3><div class="big">{hd["scaled"]:.1f}<small> of 100</small></div>'
             f'<div class="sub">base {hd["base"]:.1f} × scaler {hd["scaler"]:.2f} · base is in the {own} (percentile {hd["pct"]:.0f})</div>'
             f'<table class="chg">{chg_line(4)}{chg_line(13)}</table></article>')
    t_bal = (f'<article class="tile" id="t-balance"><h3><a href="#macro">Macro forces today</a></h3>'
             f'<div class="bal"><span class="pill st-favorable">{c["favorable"]} favorable</span><span class="pill st-neutral">{c["neutral"]} neutral</span>'
             f'<span class="pill st-unfavorable">{c["unfavorable"]} unfavorable</span><span class="pill st-nodata">{c["nodata"]} no live data</span></div>'
             f'<div class="sub">of 8 modules (score rule in the legend)</div>'
             f'<div class="sub"><b>Inputs:</b> {hd["n_live"]} of {hd["n_series"]} live; {hd["n_placeholder"]} seed data, {hd["n_stale"]} stale.</div>'
             + sector_line + '</article>')
    return f'<section class="head">{t_reg}{t_bud}{t_bal}</section>'


def detail_entity(e: dict, children: list[dict], raw: pd.Series | None, origins_note: str) -> str:
    dates = e["dates"]
    ch = line_chart_svg(dates, [dict(vals=e["scores"], cls=e["classes"])], (0, 100), bands=True, title=f"{e['label']} score history", unit=" (score)")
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
            f'{ch}<p class="legend-line">{origins_note}</p>{raw_html}{kids}<p class="back"><a href="#top">↑ top</a></p></section>')


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1f2933;--mut:#5f6b7a;--line:#dde2e8;--fav:#1f5a96;--fav-bg:#dfeaf5;--unf:#9a4a0a;--unf-bg:#f6e4d2;--neu:#5f6b7a;--neu-bg:#e8ebef;--nod:#7a828d;--nod-bg:#f0f1f3;--warn:#8a5a00;--warn-bg:#fdf1d3;--band:#c9d0d8;--ink2:#7e8a98}
@media (prefers-color-scheme: dark){:root{--bg:#0f141a;--card:#171e26;--ink:#e6edf3;--mut:#9aa6b3;--line:#2b3440;--fav:#7ab4ea;--fav-bg:#14304a;--unf:#f0a35e;--unf-bg:#3a2612;--neu:#aab3bd;--neu-bg:#252d37;--nod:#8a94a0;--nod-bg:#1f262e;--warn:#e3b341;--warn-bg:#2b2208;--band:#3a4552;--ink2:#7e8a98}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1180px;margin:0 auto;padding:0 16px 48px}
header.top{padding:18px 0 6px}h1{font-size:1.45rem;margin:0 0 2px}h2{font-size:1.15rem;margin:28px 0 8px}h3{font-size:1rem;margin:0 0 6px}h4{font-size:.9rem;margin:14px 0 4px}
a{color:var(--fav)}nav.jump a{margin-right:14px;font-size:.9rem}
.banner{background:var(--warn-bg);color:var(--warn);border:1px solid var(--warn);border-radius:6px;padding:8px 12px;margin:10px 0;font-size:.92rem}
.lead,.sub,.why,.legend-line{color:var(--mut);font-size:.88rem}
.head{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px;margin:10px 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px}
.tile .big{font-size:2.1rem;font-weight:700;line-height:1.15}.tile .big small{font-size:.9rem;font-weight:400;color:var(--mut)}
.big.r-trendy-t{color:var(--fav)}.big.r-choppy-t{color:var(--neu)}.big.r-uncertain-t{color:var(--unf)}
table.chg{border-collapse:collapse;margin-top:8px;width:100%;font-size:.88rem}.chg th{text-align:left;font-weight:600;padding:3px 8px 0 0;white-space:nowrap}.chg td{padding:3px 8px 0 0}.chg tr.why td{color:var(--mut);font-size:.82rem;padding-bottom:6px}
.bal{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 6px}
.pill{display:inline-block;border-radius:999px;padding:2px 10px;font-size:.82rem;font-weight:600;border:1px solid transparent;white-space:nowrap}
.pill .sc{font-weight:700;margin-left:4px}
.st-favorable{background:var(--fav-bg);color:var(--fav);border-color:var(--fav)}.st-unfavorable{background:var(--unf-bg);color:var(--unf);border-color:var(--unf)}
.st-neutral{background:var(--neu-bg);color:var(--neu);border-color:var(--line)}.st-nodata{background:var(--nod-bg);color:var(--nod);border:1px dashed var(--nod)}
.grid-rows,.table{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.row{display:grid;grid-template-columns:minmax(170px,1.6fr) 150px 96px 96px 160px 130px minmax(110px,1fr);gap:8px;align-items:center;padding:8px 12px;border-top:1px solid var(--line)}
.row.hd{border-top:0;background:var(--nod-bg);font-size:.78rem;color:var(--mut);text-transform:uppercase;letter-spacing:.03em}
.row-series{padding-left:28px;background:transparent}.row .sub{font-size:.78rem}.c-name a{font-weight:600;text-decoration:none}.c-name a:hover{text-decoration:underline}
.dir{display:flex;flex-direction:column;line-height:1.15}.dir small{color:var(--mut);font-size:.72rem}.dir-improving b{color:var(--fav)}.dir-worsening b{color:var(--unf)}.dir-stable b{color:var(--neu)}
.obs{font-size:.82rem}.na{color:var(--mut)}.flag,.hflag{display:inline-block;font-size:.72rem;border-radius:4px;padding:1px 6px;margin:1px 3px 1px 0;background:var(--warn-bg);color:var(--warn)}
.sc.ghost{color:var(--nod);font-size:.78rem;margin-left:6px}
details.mod>summary{list-style:none;cursor:pointer}details.mod>summary::-webkit-details-marker{display:none}
details.mod>summary .c-name a:before{content:"▸ ";color:var(--mut)}details.mod[open]>summary .c-name a:before{content:"▾ "}
.spark,.chart{display:block;max-width:100%}.spark .band{stroke:var(--band);stroke-width:.6;stroke-dasharray:2 2}
.ln-live{fill:none;stroke:var(--ink);stroke-width:1.9}.ln-bf{fill:none;stroke:var(--ink2);stroke-width:1.3}.ln-ph{fill:none;stroke:var(--nod);stroke-width:1.3;stroke-dasharray:2 3}
.dot.st-favorable{fill:var(--fav)}.dot.st-unfavorable{fill:var(--unf)}.dot.st-neutral{fill:var(--neu)}.dot.st-nodata{fill:var(--card);stroke:var(--nod);stroke-width:1.2}
.chart{width:100%;height:auto;background:var(--card);border:1px solid var(--line);border-radius:6px}.chart .grid{stroke:var(--line);stroke-width:.7}.chart .hl{stroke:var(--ink2);stroke-width:.8;stroke-dasharray:4 3}
.chart .band-fav{fill:var(--fav-bg);opacity:.55}.chart .band-unf{fill:var(--unf-bg);opacity:.7}.chart .axl{fill:var(--mut);font-size:10px}.chart .hov{fill:transparent}.chart .hov:hover{fill:var(--ink)}
.chart .ln-live,.chart .ln-bf{stroke-width:1.6}.chart .ln-ph{stroke-width:1.4}
.strip{display:block;margin-top:6px;max-width:100%;border-radius:3px}.r-trendy{fill:#7aa9d2}.r-choppy{fill:#b6bdc7}.r-uncertain{fill:#d9a066}
.detail{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:12px 0}.detail:target{outline:2px solid var(--fav)}
.detail dl{display:grid;grid-template-columns:150px 1fr;gap:3px 12px;font-size:.88rem;margin:6px 0 10px}.detail dt{color:var(--mut)}.detail dd{margin:0}
.detail small{color:var(--mut);font-weight:400}.back{margin:8px 0 0;font-size:.85rem}
.grp>summary .grp-head{padding:10px 12px;border-top:1px solid var(--line)}.grp-head b{margin-right:10px}.grp-head .pill{margin-right:6px}.grp>summary .grp-head:before{content:"▸ ";color:var(--mut)}.grp[open]>summary .grp-head:before{content:"▾ "}
.empty{background:var(--card);border:1px dashed var(--nod);border-radius:8px;padding:14px;color:var(--mut)}
ul.changes{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:0;padding:6px 14px 6px 32px}ul.changes li{margin:5px 0}
table.rp{border-collapse:collapse;width:100%;background:var(--card);border:1px solid var(--line);border-radius:8px;font-size:.88rem}.rp th,.rp td{padding:6px 10px;border-top:1px solid var(--line);text-align:left}.rp th{background:var(--nod-bg);color:var(--mut);font-size:.78rem;text-transform:uppercase}
.legend{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;font-size:.88rem}.legend li{margin:4px 0}
@media (max-width:820px){
 .row{grid-template-columns:1.4fr 1fr 1fr;gap:6px 10px}.row.hd{display:none}.row .c-name{grid-column:1/-1}.row .c-spark{grid-column:1/3}.row .c-obs{grid-column:3}.row .c-flags{grid-column:1/-1}
 .row-series{padding-left:14px}.c-d4:before,.c-d13:before,.c-obs:before{content:attr(data-l);display:block;font-size:.7rem;color:var(--mut);text-transform:uppercase}
 .detail dl{grid-template-columns:1fr}.detail dt{margin-top:4px}.tile .big{font-size:1.8rem}}
"""


def _origin_note(ent: dict, origins: dict[str, str]) -> str:
    n_bf = sum(1 for c in ent["classes"] if c == "bf")
    n_live = sum(1 for c in ent["classes"] if c == "live")
    n_ph = sum(1 for c in ent["classes"] if c == "ph")
    return (f"History {esc(ent['dates'][0])} to {esc(ent['dates'][-1])}: {n_live} live weekly rows (dark solid line), "
            f"{n_bf} backfilled weeks recomputed from stored data (grey line), {n_ph} weeks on seed data (dotted grey). Hover a point for its value.")


def _research_html(rp: dict | None, today: dt.date) -> str:
    if rp is None:
        return '<div class="empty">No research records found (Machine C records folder missing or without resolved.json).</div>'
    rows = sorted(rp["groups"].items(), key=lambda kv: -kv[1]["total"])
    if not rows:
        return '<div class="empty">No current research records map to a sector or index (expired records are left out).</div>'
    def trend(k):
        cs = CLUSTER_STATES.get(k.split(" ", 1)[1]) if k.startswith("sector ") else None
        return f'{STATE_LABEL.get(cs["state"], cs["state"])}, {esc(cs["direction"])}' if cs else "n/a"
    body = "".join(f'<tr><td>{esc(k)}</td><td>{g["up"]}</td><td>{g["down"]}</td><td>{g["neutral"] + g["relative"]}</td><td>{g["total"]}</td><td>{trend(k)}</td>'
                   f'<td>{g["undated"]} of {g["total"]} without an expiry date</td></tr>' for k, g in rows)
    return ('<table class="rp"><thead><tr><th>Sector or index</th><th>Up</th><th>Down</th><th>Neutral / relative</th><th>Total</th><th>Price trend of the cluster</th><th>Expiry</th></tr></thead>'
            f"<tbody>{body}</tbody></table>"
            f'<p class="lead">Counts of research highlight records per sector or index as of {today.isoformat()}; records whose expiry date has passed are left out. '
            f'Source: Machine C records (resolved.json joined to highlights.json), {rp["files"]} folder(s). Research is a pressure signal, not a score: it never enters the numbers above.</p>')


LEGEND = f"""<ul>
<li><b>State of a score</b> (0 to 100, higher is more supportive): Favorable at {FAVORABLE:.0f} or above, Unfavorable at {UNFAVORABLE:.0f} or below, Neutral between. These are the D3 default cut points, <b>proposed, not decided by the owner</b> (see docs/machine-a/decision-d3-bands.html).</li>
<li><b>Risk budget</b> is judged against its own history: upper quarter favorable, lower quarter unfavorable. Usable budget = base budget times the regime scaler.</li>
<li><b>Direction</b> = score now minus score 4 or 13 weeks ago. Improving at {DIR_THRESH[4]:.0f} points or more over 4 weeks ({DIR_THRESH[13]:.0f} over 13), worsening at the same size downward, else stable. For the budget: {BUDGET_THRESH[4]:.0f} and {BUDGET_THRESH[13]:.0f} points. Improving always means more supportive, whatever the raw unit.</li>
<li><b>No live data</b>: every input of the module is seed data; its score is shown as "seed" and has no state. <b>Seed data</b> = placeholder series, not refreshed live (last observation date shown).</li>
<li><b>Stale</b>: the build flagged it, or the last observation is older than {OBS_LIMIT_DAYS['D']} days (daily), {OBS_LIMIT_DAYS['W']} (weekly) or {OBS_LIMIT_DAYS['M']} (monthly series).</li>
<li><b>Lines</b>: dark solid = live weekly rows; grey = backfilled weeks recomputed from stored data; dotted = seed data. Dashed horizontal lines in a spark mark {FAVORABLE:.0f} and {UNFAVORABLE:.0f}. Dot = today, filled by state.</li>
<li>Colour is never the only signal: every state has a word. No red-amber-green lights (decision DD-02).</li></ul>"""


def build_page(frames: dict, wh: dict, raw: dict[str, pd.Series], research: dict | None, sector_note: str, sector_ents: list[dict],
               today: dt.date, generated: str) -> str:
    stored = wh.get("stored")
    origins = week_origins(list(frames["budget"]["as_of_date"]), frames["budget"], stored)
    mods, series = build_entities(frames, wh, origins)
    hd = build_headline(frames, mods, series, origins)
    if sector_ents:
        hd["sector_counts"] = dict(n=len(sector_ents), **{s: sum(1 for e in sector_ents if e["state"] == s) for s in SECTOR_RANK})
    all_ents = mods + series + sector_ents
    t0, t1 = frames["budget"]["as_of_date"].min(), frames["budget"]["as_of_date"].max()
    as_of = pd.Timestamp(hd["as_of"])
    age = (pd.Timestamp(today) - as_of).days
    banners = []
    if age > PAGE_STALE_DAYS:
        banners.append(f"Stale page: the newest week is {hd['as_of']}, {age} days before {today.isoformat()}. Run the weekly pipeline.")
    if stored is None:
        banners.append("Warehouse not available: live versus backfilled weeks, sources and last observation dates cannot be shown.")
    if wh.get("raw_last") and wh["raw_last"] > hd["as_of"]:
        banners.append(f"The warehouse holds raw data up to {wh['raw_last']}, newer than this page's newest scored week {hd['as_of']}: rebuild the history (python -I -m ipos.history.build).")
    if hd["n_placeholder"]:
        banners.append(f"{hd['n_placeholder']} of {hd['n_series']} inputs are seed data (not live); modules built only on them show no state.")
    n_live_weeks = sum(1 for v in origins.values() if v == "live")
    n_bf = sum(1 for v in origins.values() if v == "backfill")
    banner_html = "".join(f'<div class="banner">{esc(b)}</div>' for b in banners)

    by_mod: dict[str, list[dict]] = {}
    for sdt in series:
        by_mod.setdefault(sdt["parent"], []).append(sdt)
    hdr = ('<div class="row hd"><div>Force</div><div>State today</div><div>4 weeks</div><div>13 weeks</div><div>History (full)</div>'
           '<div>Last obs</div><div>Flags</div></div>')
    macro_rows = []
    for mo in mods:
        kids = sorted(by_mod.get(mo["extra"]["mid"], []), key=lambda k: k["label"])
        macro_rows.append(f'<details class="mod"><summary>{entity_row(mo, t0, t1, summary=True)}</summary>'
                          + "".join(entity_row(k, t0, t1) for k in kids) + "</details>")
    macro = f'<div class="table">{hdr}{"".join(macro_rows)}</div>'

    chg = what_changed(hd, mods + series + sector_ents)
    chg_html = ('<ul class="changes">' + "".join(f'<li><a href="#{esc(i["link"])}">{esc(i["text"])}</a></li>' for i in chg) + "</ul>") if chg else \
        '<div class="empty">No state flips and no move of 3 points or more in the latest week.</div>'

    dets = [f'<section class="detail" id="d-budget"><h3>Risk budget <small>base and usable</small></h3>'
            f'<dl><dt>Base budget now</dt><dd>{hd["base"]:.1f} on {esc(hd["as_of"])}; own history quarters {hd["q1"]:.1f} / {hd["q3"]:.1f} (state: {STATE_LABEL[hd["budget_state"]]})</dd>'
            f'<dt>Usable budget</dt><dd>{hd["scaled"]:.1f} = base × regime scaler {hd["scaler"]:.2f}</dd>'
            f'<dt>Source</dt><dd>history/budget_history.csv and regime_history.csv (built by ipos.history.build from the warehouse), as of {esc(hd["as_of"])}</dd>'
            f'<dt>Why it moved</dt><dd>{esc(hd["chg"][4]["reason"])}<br>{esc(hd["chg"][13]["reason"])}</dd></dl>'
            + line_chart_svg(hd["base_dates"], [dict(vals=hd["base_vals"], cls=hd["base_cls"]), dict(vals=hd["scaled_vals"], cls=["ph"] * len(hd["scaled_vals"]), css="scaled")],
                             (0, 100), bands=False, hlines=[(hd["q1"], f'own lower quarter {hd["q1"]:.1f}'), (hd["q3"], f'own upper quarter {hd["q3"]:.1f}')],
                             title="Risk budget history, base (solid) and usable (dotted)")
            + '<p class="legend-line">Solid = base budget; dotted = usable budget (after the regime scaler). Dashed lines = quarters of the base budget\'s own history.</p>'
            '<p class="back"><a href="#top">↑ top</a></p></section>',
            f'<section class="detail" id="d-regime"><h3>Regime <small>by week</small></h3>'
            f'<dl><dt>Now</dt><dd>{esc(hd["regime"])} since {esc(hd["regime_since"])} ({hd["regime_weeks"]} weeks), confidence {hd["regime_conf"]:.0f}/100</dd>'
            f'<dt>Source</dt><dd>history/regime_history.csv (stored regime of each week)</dd></dl>'
            + regime_strip_svg(hd["regime_dates"], hd["regime_labels"], 760, 22)
            + '<p class="legend-line"><span class="pill st-favorable">TRENDY</span> blue · <span class="pill st-neutral">CHOPPY</span> grey · <span class="pill st-unfavorable">UNCERTAIN</span> orange</p>'
            '<p class="back"><a href="#top">↑ top</a></p></section>']
    for mo in mods:
        dets.append(detail_entity(mo, by_mod.get(mo["extra"]["mid"], []), None, _origin_note(mo, origins)))
    for sdt in series:
        dets.append(detail_entity(sdt, [], raw.get(sdt["extra"]["sid"]), _origin_note(sdt, origins)))
    for se in sector_ents:
        dets.append(detail_sector(se))

    foot = (f"Generated {esc(generated)} · data as of {esc(hd['as_of'])} · history {esc(_wk(t0))} to {esc(_wk(t1))}: "
            f"{n_live_weeks} live weekly rows, {n_bf} backfilled weeks" + (" (origin unknown without warehouse)" if stored is None and not n_bf else "") +
            ". Code computes every number; this page only draws them. IPOS never trades.")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Machine A trends</title><style>{CSS}</style></head><body><main id="top">'
            f'<header class="top"><h1>Machine A trends: what is favorable, what is not, which way is it moving</h1>'
            f'<div class="lead">Data as of <b>{esc(hd["as_of"])}</b> · weekly · history from {esc(_wk(t0))} · <a href="dashboard.html">full dashboard</a></div>'
            f'<nav class="jump"><a href="#macro">Macro forces</a><a href="#sectors">Sectors</a><a href="#research">Research pressure</a><a href="#changed">What changed</a><a href="#legend">Rules</a></nav></header>'
            f'{banner_html}{headline_html(hd, t0, t1)}'
            f'<h2 id="macro">Macro forces</h2><p class="lead">One row per module; click the row to see its inputs, click a name for its chart and source.</p>{macro}'
            f'<h2 id="sectors">Sectors and industries</h2>{sectors_html(sector_ents, sector_note, t0, t1)}'
            f'<h2 id="research">Research pressure</h2>{_research_html(research, today)}'
            f'<h2 id="changed">What changed this week</h2>{chg_html}'
            f'<h2 id="legend">Rules and legend</h2><div class="legend">{LEGEND}</div>'
            f'<h2>Details</h2>{"".join(dets)}'
            f'<p class="lead">{foot}</p></main></body></html>')


CLUSTER_STATES: dict[str, dict] = {}  # portfolio cluster id -> latest state of ipos.sectors, filled by load_sector_entities
SECTOR_RANK = {"unfavorable": 0, "neutral": 1, "favorable": 2}
SECTOR_GROUPS = [("us_sector", "US sectors (relative to the S&P 500)"), ("us_industry", "US industries (relative to the S&P 500)"),
                 ("eu_sector", "European sectors (relative to the STOXX Europe 600)"), ("crypto_asset", "Crypto assets (relative to the S&P 500)")]
SECTOR_NOT_BUILT = ("Sector and industry data is not built yet (no sector_weekly table in the warehouse). This section fills when "
                    "python -I -m ipos.sectors has run; no placeholder rows are drawn.")


def short_name(name: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", name).strip() or name


def _state_move(now: str, then: str | None, h: int) -> str:
    if then is None or isnan(then) or then not in SECTOR_RANK:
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
        hist = con.execute("select sector_id, week_end, rs, score, state from sector_weekly order by 1,2").fetchdf()
        clusters = {}
        if "cluster_weekly" in tabs:
            cw = con.execute("select cluster_id, state, direction, week_end from cluster_weekly "
                             "qualify row_number() over (partition by cluster_id order by week_end desc) = 1").fetchall()
            clusters = {r[0]: dict(state=r[1], direction=r[2], week=_wk(r[3])) for r in cw}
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
        rs = [None if isnan(v) else float(v) for v in g["rs"]]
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
        e = dict(id=f"x-{r.sector_id}", label=r.sector_id, kind="sector" if str(r.grp).endswith("sector") else "industry",
                 parent=str(r.grp), score=float(r.score), score_txt=f"{float(r.score):+.0f}", as_of=_wk(r.week_end), live=not flags,
                 note=str(r.name), flags=flags, last_obs=_wk(lo_obs) if lo_obs is not None and not isnan(lo_obs) else _wk(r.week_end),
                 source=f"{d['source_type']} {d['ticker']} vs {d['benchmark_id']}" if d is not None else "", dates=[_wk(x) for x in g["week_end"]],
                 scores=rs, classes=["live"] * len(rs),
                 spark_vals=[None if v is None else (50.0 if hi == lo else 100.0 * (v - lo) / (hi - lo)) for v in rs],
                 state=str(r.state), state_prev=str(r.state_prev), state_4w=str(r.state_4w_ago) if r.state_4w_ago is not None else None,
                 d1=None, d4=None, d13=None, dir4="na", dir13="na", dir8=str(r.direction),
                 extra=dict(group=str(r.grp), region=str(r.region), clusters=str(r.clusters) if r.clusters else "", weeks_in_state=int(r.weeks_in_state),
                            rs=float(r.rs), mom13=float(r.mom13), mom26=float(r.mom26), z13=float(r.z13), z26=float(r.z26),
                            pct_vs_ma40=float(r.pct_vs_ma40), rs_pctl=float(r.rs_pctl), direction=str(r.direction),
                            state_13w=str(r.state_13w_ago) if r.state_13w_ago is not None else None,
                            hist_score=[None if isnan(v) else float(v) for v in g["score"]],
                            benchmark=str(d["benchmark_id"]) if d is not None else ""))
        e["cell4"] = _state_move(e["state"], e["state_4w"], 4)
        e["cell13"] = _state_move(e["state"], e["extra"]["state_13w"], 13)
        e["sub"] = (f'{esc(r.name)} · relative strength vs {esc(e["extra"]["benchmark"])}: {esc(r.direction)} (8 weeks) · '
                    f'{r.weeks_in_state} weeks in this state')
        out.append(e)
    CLUSTER_STATES.clear()
    CLUSTER_STATES.update(clusters)
    return out, ""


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
            return ", ".join(f'{e["label"]} ({short_name(e["note"])})' for e in rows if e["state"] == s) or "none"
        body = "".join(entity_row(e, t0, t1) for e in rows)
        blocks.append(f'<details class="mod grp"><summary><div class="grp-head"><b>{esc(title)}</b>'
                      f'<span class="pill st-favorable">{c["favorable"]} favorable</span><span class="pill st-neutral">{c["neutral"]} neutral</span>'
                      f'<span class="pill st-unfavorable">{c["unfavorable"]} unfavorable</span>'
                      f'<div class="sub">favorable: {esc(names("favorable"))}<br>unfavorable: {esc(names("unfavorable"))}</div></div></summary>{hdr}{body}</details>')
    return (f'<p class="lead">Weekly rule of ipos.sectors on price data (relative strength against the benchmark, trend, momentum); score -4 to +4, '
            f'favorable from +2, unfavorable from -2. Data as of {esc(newest)}. Information only; it never enters the macro scores or the risk budget. '
            f'The direction columns show how the stored state changed.</p><div class="table">{"".join(blocks)}</div>')


def detail_sector(e: dict) -> str:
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
            f'<h4>Relative strength against the benchmark</h4>{rsc}<h4>Sector score (-4 to +4)</h4>{sc}'
            f'<p class="legend-line">All weeks are recomputed from the stored price history each run. Hover a point for its value.</p>'
            f'<p class="back"><a href="#top">↑ top</a></p></section>')


def build_trends(history_dir=DEFAULT_HISTORY, db_path=DEFAULT_DB, out_path=DEFAULT_OUT, records_dir=DEFAULT_RECORDS,
                 today: dt.date | None = None) -> Path:
    today = today or dt.date.today()
    dbp = Path(db_path) if db_path else None
    frames = load_frames_warehouse(dbp)
    if frames is None:  # no backfill tables: the history CSVs written by ipos.history.build
        frames = load_frames(Path(history_dir))
        frames["source"] = f"history CSVs in {history_dir}"
    wh = load_warehouse(dbp, frames["budget"]["as_of_date"].max())
    if frames.get("stored") is not None:
        wh["stored"] = frames["stored"]
    raw = raw_from_frames(frames) or load_raw_values(dbp, frames["budget"]["as_of_date"].min())
    research = load_research_pressure(Path(records_dir) if records_dir else None, today)
    sector_ents, sector_note = load_sector_entities(dbp)
    page = build_page(frames, wh, raw, research, sector_note, sector_ents, today, dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the Machine A trend page (one HTML file, no JavaScript).")
    ap.add_argument("--history", default=str(DEFAULT_HISTORY))
    ap.add_argument("--db", default=str(DEFAULT_DB), help="warehouse (read-only); 'none' to skip")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--records", default=str(DEFAULT_RECORDS), help="Machine C records folder; 'none' to skip")
    ap.add_argument("--today", default=None, help="override today's date (YYYY-MM-DD), for the stale-page check")
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.today) if a.today else None
    out = build_trends(a.history, None if a.db.lower() == "none" else a.db, a.out,
                       None if a.records.lower() == "none" else a.records, today)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
