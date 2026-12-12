"""Machine A operator dashboard prototype over time (MA-05, Slice 1).

Standalone generator: reads the history CSVs written by ``ipos.history.build``
(and, optionally, ``ipos.history.research``) and writes ONE self-contained HTML
page (plotly.js embedded inline once, no CDN, works offline).

Panels (each = the operator question, a "How to read" line, the data date):
P1 header strip, P2 budget over time, P3 eight module small multiples,
P4 divergence and dispersion, P5 22-series heat strip, P6 research and watch
lane, P7 data trust, P8 week replay (vanilla JS, numbers only), P9 playbook
rules fired week by week (shadow only; from rules_weekly.csv and rule_hits_history.csv),
P10 how much the placeholders bend the numbers (MA-20 real-data shadow; changes nothing),
P11 index explorer (MA-22: weekly raw value and score of one index, 52/156/260 weeks; read-only on both warehouses),
P12 relative development (MA-23: module correlation, lead/lag against the base budget, inputs furthest from their module;
numbers from ``ipos.history.relations``; placeholder-only modules only in the labelled real-FRED shadow variant).

Rulings honoured: RM-06 (placeholder series marked in every panel), RM-09
(history CSVs, not ``agg_*``; the manifest parity block carries the stored-vs-
recomputed values), RM-10 (4 weeks where stored differs get a hollow marker),
RM-11 (placeholder-only modules marked).  Owner decisions D3 (bands) and D5
(axes) are NOT made: time is horizontal, score vertical (D5 default) and the
40/60 band is only a light ribbon labelled "D3 default, not decided".
Read-only on the warehouse (``read_only=True``, only ``run_log``). No e-mail or
document text is read: research items show as ids, class, status and dates.

Real-data shadow (MA-20, RM-16): when ``history_real/compare.csv`` exists, P1, P2, P3 and P10 show the
budget and module scores recomputed with real FRED data for the placeholder series. It never replaces a stored
or recomputed number; every shadow element says "real FRED data (shadow, not used)"; weeks before
``SHORT_WINDOW_END`` (HY/IG window under 52 weeks) are drawn lighter ("Credit on short window").

Holiday-Friday artefact weeks (MA-26): weeks where at least 3 enabled series hold a stale vintage (found read-only in
``fact_weekly`` by ``relations.detect_artefact_weeks``) are hatched on P2, P3 and P11, flagged on P1, and left out (with the
week after each) of the P12 correlations and lead/lag, until the upstream fix lands.

CLI: ``python -I -m ipos.history.dashboard [--history DIR] [--out FILE] [--db FILE] [--real DIR]``
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import subprocess
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from ipos.history import markers as mkr
from ipos.history import relations as rel
from ipos.history import trends

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HISTORY = Path("data") / "exports" / "machine-a" / "history"
DEFAULT_OUT = Path("data") / "exports" / "machine-a" / "dashboard.html"
DEFAULT_DB = Path("data") / "warehouse.duckdb"
DEFAULT_REAL = Path("data") / "exports" / "machine-a" / "history_real"
DEFAULT_SHADOW_DB = Path("data") / "exports" / "machine-a" / "shadow" / "warehouse_shadow.duckdb"
P11_ALL_MAX_BYTES = 2_000_000  # P11 embeds all weeks only while its JSON stays under this size
SHORT_WINDOW_END = "2024-12-06"  # RM-16: earlier weeks have < 52 weeks of HY/IG window; build_dashboard recomputes it from data
SCORING_LOOKBACK_WEEKS = 156  # configs/scoring_defaults.yaml percentile_lookback_weeks
ARTEFACT_HOVER = "stale-vintage data in this week (holiday Friday); fix drafted, see docs/machine-a/holiday-vintage-fix.md"
ARTEFACT_NAME = "Stale-vintage week (holiday Friday)"
ARTEFACT_P1 = ("This week holds stale-vintage data (holiday Friday): its numbers are not reliable; "
               "fix drafted, see docs/machine-a/holiday-vintage-fix.md.")
SHADOW_TAG = "real FRED data (shadow, not used)"
SHADOW_LEG = "real FRED shadow, not used"
SHADOW_VALUE_TAG = "real FRED value (shadow, not used)"
SHADOW_SHORT = "Credit on short window"
SHADOW_NONE = "No real-data shadow found"
SHADOW_COLORS = {"base": "#5e3c99", "scaled": "#8e6bb8"}

# One continuous diverging scale centred at 50: high = supportive (blue),
# 50 = neutral (slate), low = adverse (brown). Colorblind-safe blue/orange.
SCALE = [(0.0, "#9a4a0a"), (0.25, "#d9a066"), (0.5, "#c8cfd8"), (0.75, "#7aa9d2"), (1.0, "#1f5a96")]
MODULE_COLORS = ["#E69F00", "#56B4E9", "#009E73", "#CC79A7", "#0072B2", "#D55E00", "#8C8C3A", "#7F7F7F"]
REGIME_COLORS = {"TRENDY": "#e2d9f0", "CHOPPY": "#e3e6ea", "UNCERTAIN": "#e8e2d6"}
RIBBON = "rgba(120,132,148,0.16)"
INK = "#1f2933"
WEEK_MS = 7 * 86400 * 1000
FIG_CONFIG = {"displaylogo": False, "responsive": True}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _scale_color(v: float) -> str:
    """Colour of ``v`` (0-100) on SCALE; neutral slate for missing values."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return SCALE[2][1]
    t = min(max(v / 100.0, 0.0), 1.0)
    for (t0, c0), (t1, c1) in zip(SCALE, SCALE[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            a = [int(c0[i:i + 2], 16) for i in (1, 3, 5)]
            b = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
            return "#%02x%02x%02x" % tuple(round(x + (y - x) * f) for x, y in zip(a, b))
    return SCALE[-1][1]


def _isnan(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def _num(v, d: int = 1, signed: bool = False) -> str:
    if _isnan(v):
        return "n/a"
    s = f"{float(v):+.{d}f}" if signed else f"{float(v):.{d}f}"
    return s


def _arrow(v) -> str:
    if _isnan(v):
        return "n/a"
    if abs(v) < 0.05:
        return f"► {_num(v, 1, True)}"
    return f"{'▲' if v > 0 else '▼'} {_num(v, 1, True)}"


def _jsonable(v):
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def _week_str(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


def _range(first: pd.Timestamp, last: pd.Timestamp, weeks: int | None):
    start = first if weeks is None else max(first, last - pd.Timedelta(weeks=weeks))
    pad = pd.Timedelta(days=4)
    return [_week_str(start - pad), _week_str(last + pad)]


def _range_buttons(first, last, axes: list[str], active: int = 0, with_all_default: bool = False):
    """updatemenus with 52w / 156w / all; ``axes`` are layout axis names ('xaxis', 'xaxis2'...)."""
    def args(weeks):
        r = _range(first, last, weeks)
        return [{f"{a}.range": r for a in axes}]
    return [dict(type="buttons", direction="right", x=0.0, y=1.12, xanchor="left", yanchor="bottom",
                 active=active, pad=dict(t=0, r=4),
                 buttons=[dict(label="52w", method="relayout", args=args(52)),
                          dict(label="156w", method="relayout", args=args(156)),
                          dict(label="all", method="relayout", args=args(None))])]


def _fig_html(fig: go.Figure, div_id: str) -> str:
    return fig.to_html(full_html=False, include_plotlyjs=False, div_id=div_id, config=FIG_CONFIG)


def _git_head() -> str:
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _history_dirty() -> bool:
    """True when ``git status --porcelain`` lists changes (or untracked files) under ipos/history."""
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "status", "--porcelain", "--", "ipos/history"],
                             capture_output=True, text=True, timeout=20)
        return bool(out.stdout.strip())
    except Exception:
        return False


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------
def _read(path: Path, date_cols: list[str]) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    for c in date_cols:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c])
    return df


def load_history(history_dir: Path) -> dict:
    h = Path(history_dir)
    d = {
        "budget": _read(h / "budget_history.csv", ["as_of_date"]),
        "module": _read(h / "module_history.csv", ["as_of_date"]),
        "series": _read(h / "series_history.csv", ["as_of_date"]),
        "regime": _read(h / "regime_history.csv", ["as_of_date"]),
        "research": _read(h / "research_items.csv", ["received_week"]),
        "watch": _read(h / "watch_items.csv", ["created_week"]),
        "weekly": _read(h / "research_weekly.csv", ["week_end"]),
        "rules": _read(h / "rules_weekly.csv", ["as_of_date"]),
        "hits": _read(h / "rule_hits_history.csv", ["as_of_date"]),
        "manifest": {},
    }
    mf = h / "manifest.json"
    if mf.exists():
        d["manifest"] = json.loads(mf.read_text(encoding="utf-8"))
    missing = [k for k in ("budget", "module", "series", "regime") if d[k] is None]
    if missing:
        raise FileNotFoundError(
            f"history CSVs missing in {h}: {missing}; run python -I -m ipos.history.build")
    for k in ("budget", "module", "series", "regime"):
        d[k] = d[k].sort_values("as_of_date").reset_index(drop=True)
    for k in ("rules", "hits"):
        if d[k] is not None:
            d[k] = d[k].sort_values("as_of_date", kind="mergesort").reset_index(drop=True)
    return d


_SHADOW_COLS = ("as_of_date", "base_placeholder", "base_real", "scaled_placeholder", "scaled_real", "scaled_diff")


def load_real_shadow(real_dir) -> dict | None:
    """Load the real-data shadow written by MA-19 (``compare.csv`` + ``manifest.json``), else ``None``.

    Returns ``{"compare": frame sorted by week, "modules": all module ids, "affected": modules whose mean absolute
    score difference is > 0, "manifest": dict, "weeks": {week string: row index}}``.
    """
    if real_dir is None:
        return None
    h = Path(real_dir)
    cmp_ = _read(h / "compare.csv", ["as_of_date"]) if h.is_dir() else None
    if cmp_ is None or cmp_.empty or any(c not in cmp_.columns for c in _SHADOW_COLS):
        return None
    cmp_ = cmp_.sort_values("as_of_date").reset_index(drop=True)
    mods = sorted(c[: -len("_score_diff")] for c in cmp_.columns if c.endswith("_score_diff"))
    affected = [k for k in mods if float(cmp_[f"{k}_score_diff"].abs().mean()) > 1e-9]
    for k in mods:
        if f"{k}_tilt_sign_differs" in cmp_.columns:
            cmp_[f"{k}_tilt_sign_differs"] = cmp_[f"{k}_tilt_sign_differs"].astype(str).str.lower().eq("true")
    man = {}
    if (h / "manifest.json").exists():
        man = json.loads((h / "manifest.json").read_text(encoding="utf-8"))
    weeks = {_week_str(t): i for i, t in enumerate(cmp_["as_of_date"])}
    return {"compare": cmp_, "modules": mods, "affected": affected, "manifest": man, "weeks": weeks}


def short_window_end(series: pd.DataFrame | None, min_obs: int = 52, series_id: str = "HY_OAS") -> str | None:
    """First week with at least ``min_obs`` weekly ``series_id`` observations in the real-data history, else ``None``.

    Weeks before it have fewer than ``min_obs`` weeks of HY/IG window (RM-16)."""
    if series is None or "series_id" not in series.columns:
        return None
    g = series[(series["series_id"] == series_id) & series["score"].notna()].sort_values("as_of_date")
    return _week_str(g["as_of_date"].iloc[min_obs - 1]) if len(g) >= min_obs else None


def _artefact_bar(weeks: list[str], top: float = 100.0, **kw) -> go.Bar:
    """Thin vertical hatch over the artefact weeks (full height 0..``top``) with the hover note."""
    return go.Bar(x=list(weeks), y=[top] * len(weeks), base=0, width=WEEK_MS * 0.4, name=ARTEFACT_NAME,
                  marker=dict(color="rgba(0,0,0,0)", line=dict(width=0),
                              pattern=dict(shape="/", fgcolor="rgba(60,60,60,0.6)", bgcolor="rgba(255,255,255,0)",
                                           size=5, solidity=0.4)),
                  hovertemplate=ARTEFACT_HOVER + "<extra></extra>", **kw)


def _artefact_warn(weeks: list[str]) -> str:
    """Page note above a figure that carries the artefact hatch; empty when no week was found."""
    if not weeks:
        return ""
    return (f'<p class="warn">{len(weeks)} holiday-Friday weeks hold stale-vintage data (thin hatch): dips and jumps in those '
            f'weeks are data artefacts. Fix drafted, see docs/machine-a/holiday-vintage-fix.md.</p>')


def _shadow_segments(weeks: list[str], ys: list) -> tuple[tuple[list, list], tuple[list, list]]:
    """Split a shadow line at ``SHORT_WINDOW_END``: (early, late). The first late point joins both so the line is continuous."""
    k = next((i for i, w in enumerate(weeks) if w >= SHORT_WINDOW_END), len(weeks))
    return (weeks[: k + 1], ys[: k + 1]), (weeks[k:], ys[k:])


def _shadow_week(sh: dict, wk: str) -> dict | None:
    """Numbers of one shadow week: base, scaled and the three biggest module changes (placeholder -> real)."""
    i = sh["weeks"].get(wk)
    if i is None:
        return None
    row = sh["compare"].iloc[i]
    ch = []
    for k in sh["affected"]:
        a, b = float(row[f"{k}_score_placeholder"]), float(row[f"{k}_score_real"])
        if not (math.isnan(a) or math.isnan(b)):
            ch.append((abs(b - a), k, a, b))
    ch.sort(key=lambda t: (-t[0], t[1]))
    return {"base": float(row["base_real"]), "scaled": float(row["scaled_real"]),
            "changes": [(k, a, b) for _, k, a, b in ch[:3]]}


def _shadow_line(e: dict | None, wk: str, n_ph: int) -> str:
    if e is None:
        return "no shadow for this week"
    ph = f"the {n_ph} placeholders" if n_ph else "the placeholders"
    txt = (f"With real FRED data for {ph} (shadow, not used): scaled {_num(e['scaled'], 1)}, base {_num(e['base'], 1)}; "
           f"biggest module changes (placeholder -> real): " + ", ".join(f"{k} {_num(a, 1)} -> {_num(b, 1)}" for k, a, b in e["changes"]))
    if wk < SHORT_WINDOW_END:
        txt += f" ({SHADOW_SHORT})"
    return txt


PH_TAG = " [placeholder-only]"


def placeholder_only_modules(m: pd.DataFrame) -> list[str]:
    """Modules with ``n_live == 0`` (and at least one series) in the latest week (RM-11), sorted."""
    last = m[m["as_of_date"] == m["as_of_date"].max()]
    return sorted(last.loc[(last["n_live"] == 0) & (last["n_series"] > 0), "module_id"])


def _signed(v: float, d: int = 1) -> str:
    return f"{v:+.{d}f}"


def _drivers_text(contribs: dict[str, float], ph: set[str], live_budget, n_live) -> str:
    """Top 2 up and top 2 down contributions (placeholder-only modules marked) + live-only budget."""
    def tag(k):
        return k + (PH_TAG if k in ph else "")
    items = [(k, v) for k, v in contribs.items() if not _isnan(v)]
    up = sorted([x for x in items if x[1] > 0], key=lambda x: (-x[1], x[0]))[:2]
    dn = sorted([x for x in items if x[1] < 0], key=lambda x: (x[1], x[0]))[:2]
    fmt = lambda lst: ", ".join(f"{tag(k)} {_signed(v)}" for k, v in lst) or "none"
    lo = "n/a" if _isnan(live_budget) else _num(live_budget, 1)
    nl = "n/a" if _isnan(n_live) else str(int(n_live))
    return f"Up: {fmt(up)} · Down: {fmt(dn)} · live-only budget {lo} ({nl} modules)"


def rules_view(d: dict) -> dict | None:
    """Per-week rule counts and the fired-rule matrix; ``None`` when either rules file is absent.

    market hits = ``n_fired - n_data_gap`` (never raw ``n_fired``; RM-13); of those ``n_fired_live_only``
    read live inputs only and the rest read placeholder data.
    """
    rw, hh = d.get("rules"), d.get("hits")
    if rw is None or hh is None or not len(rw):
        return None
    w = rw.copy()
    w["n_market"] = w["n_fired"] - w["n_data_gap"]
    w["n_placeholder"] = (w["n_market"] - w["n_fired_live_only"]).clip(lower=0)
    fired = hh[hh["result"] == "fired"]
    ever = fired.groupby("rule_id").agg(bucket=("bucket", "first"), rulebook=("rulebook", "first"),
                                        severity=("severity", "first"), ph=("reads_placeholder", "max"),
                                        gap=("is_data_gap", "max")).reset_index()
    ever["b_ord"] = ever["bucket"].map({"A": 0, "B": 1, "C": 2, "D": 3, "U": 4}).fillna(9)
    ever = ever.sort_values(["b_ord", "rule_id"]).reset_index(drop=True)
    return {"weekly": w, "fired": fired, "ever": ever, "n_rules": int(hh["rule_id"].nunique()),
            "n_not_eval": int(w["n_not_evaluable"].iloc[-1])}


def stored_differs(manifest: dict, budget: pd.DataFrame, regime: pd.DataFrame) -> dict[str, dict]:
    """Weeks where the stored agg_* row differs from the recomputed history (RM-10).

    Source: ``manifest.json`` parity block (built by ipos.history.build from agg_*).
    Returns {week: {stored_scaled, computed_scaled, stored_conf, computed_conf, stored_regime_conf?}}.
    """
    out: dict[str, dict] = {}
    mm = (manifest.get("parity") or {}).get("mismatches") or []
    rb = dict(zip(regime["as_of_date"].map(_week_str), regime["scaled_risk_budget"]))
    cf = dict(zip(budget["as_of_date"].map(_week_str), budget["overall_confidence"]))
    for m in mm:
        wk = m["week"]
        e = out.setdefault(wk, {"stored_scaled": rb.get(wk), "computed_scaled": rb.get(wk),
                                "stored_conf": cf.get(wk), "computed_conf": cf.get(wk),
                                "stored_regime_conf": None, "computed_regime_conf": None})
        col = m["column"]
        if col == "risk_budget_0_100":
            e["stored_scaled"], e["computed_scaled"] = m["stored"], m["computed"]
        elif col == "confidence_0_100":
            e["stored_conf"], e["computed_conf"] = m["stored"], m["computed"]
        elif col == "regime_confidence":
            e["stored_regime_conf"], e["computed_regime_conf"] = m["stored"], m["computed"]
    return out


def load_run_status(db_path: Path | None) -> tuple[dict[str, dict] | None, str]:
    """Per-week run status from warehouse ``run_log`` (read-only). Returns (status, note)."""
    if db_path is None:
        return None, "No warehouse path given: run-status strip skipped."
    p = Path(db_path)
    if not p.exists():
        return None, f"Warehouse not found ({p.name}): run-status strip skipped."
    try:
        import duckdb
        con = duckdb.connect(str(p), read_only=True)
        try:
            rows = con.execute(
                "SELECT CAST(as_of_date AS VARCHAR), stage, status, started_at, run_id "
                "FROM run_log ORDER BY as_of_date, started_at").fetchall()
        finally:
            con.close()
    except Exception as exc:  # pragma: no cover - environment dependent
        return None, f"run_log unreadable ({type(exc).__name__}): run-status strip skipped."
    weeks: dict[str, dict[str, tuple]] = {}
    for wk, stage, status, started, _rid in rows:
        weeks.setdefault(wk, {})
        weeks[wk][stage] = weeks[wk].get(stage, []) + [(started, status)]
    out: dict[str, dict] = {}
    for wk, stages in weeks.items():
        latest_bad = [s for s, lst in stages.items() if sorted(lst)[-1][1] != "OK"]
        n_failed = sum(1 for lst in stages.values() for _, st in lst if st != "OK")
        out[wk] = {"status": "DEGRADED" if latest_bad else "OK", "stages": len(stages),
                   "failed_attempts": n_failed}
    return out, f"run_log holds {len(out)} weeks"


# --------------------------------------------------------------------------
# derived per-week numbers (shared by P1, P8 and the JSON)
# --------------------------------------------------------------------------
def build_weekly(d: dict, diff: dict[str, dict], shadow: dict | None = None, artefact_weeks=None) -> dict:
    b, m, s, r = d["budget"], d["module"], d["series"], d["regime"]
    weeks = [_week_str(x) for x in b["as_of_date"]]
    reg = dict(zip(r["as_of_date"].map(_week_str), zip(r["regime_label"], r["scaled_risk_budget"])))
    scl = dict(zip(r["as_of_date"].map(_week_str), r["risk_scaler"])) if "risk_scaler" in r.columns else {}
    ns = s.groupby("as_of_date")["data_state"].apply(lambda x: int((x == "live").sum()))
    nt = s.groupby("as_of_date")["series_id"].count()
    ns = {_week_str(k): v for k, v in ns.items()}
    nt = {_week_str(k): v for k, v in nt.items()}
    phm = m[(m["n_live"] == 0) & (m["n_series"] > 0)].groupby("as_of_date")["module_id"].count()
    phm = {_week_str(k): int(v) for k, v in phm.items()}
    phn = {_week_str(k): sorted(g["module_id"]) for k, g in m[(m["n_live"] == 0) & (m["n_series"] > 0)].groupby("as_of_date")}
    ph_set = set(placeholder_only_modules(m))
    nm = {_week_str(k): int(v) for k, v in m.groupby("as_of_date")["module_id"].count().items()}
    open_dates = []
    if d["watch"] is not None:
        w = d["watch"]
        open_dates = list(w.loc[w["status"] == "OPEN", "created_week"].map(_week_str))
    mods = sorted(m["module_id"].unique())
    mpiv = m.pivot(index="as_of_date", columns="module_id", values="module_score")
    mpiv.index = [_week_str(x) for x in mpiv.index]
    livep = m.pivot(index="as_of_date", columns="module_id", values="n_live")
    livep.index = [_week_str(x) for x in livep.index]
    c4piv = m.pivot(index="as_of_date", columns="module_id", values="change_4w")
    c12piv = m.pivot(index="as_of_date", columns="module_id", values="change_12w")
    c4piv.index = [_week_str(x) for x in c4piv.index]
    c12piv.index = [_week_str(x) for x in c12piv.index]
    disp = b["dispersion"].to_numpy(dtype=float)
    rv = rules_view(d)
    rw = rv["weekly"].assign(_w=rv["weekly"]["as_of_date"].map(_week_str)).set_index("_w") if rv else None
    out = {"weeks": weeks, "base": [], "scaled": [], "conf": [], "regime": [], "c1": [], "c4": [],
           "live": [], "total": [], "phmod": [], "nmod": [], "open": [], "stored": [],
           "modules": mods, "mods": {k: [] for k in mods},
           "scalesub": [], "drivers": [], "phnames": [], "rules_line": [], "disp_title": [],
           "c4m": {k: [] for k in mods}, "c12m": {k: [] for k in mods}, "phonly": sorted(ph_set),
           "p3head": {k: _p3_head(m, k) for k in mods}, "p3state": {k: [] for k in mods}, "artefact": []}
    art = set(artefact_weeks or ())
    for i, wk in enumerate(weeks):
        row = b.iloc[i]
        out["artefact"].append(ARTEFACT_P1 if wk in art else "")
        out["base"].append(_jsonable(float(row["base_risk_budget"])))
        out["scaled"].append(_jsonable(float(reg[wk][1])) if wk in reg else None)
        out["conf"].append(_jsonable(float(row["overall_confidence"])))
        out["regime"].append(reg[wk][0] if wk in reg else None)
        out["c1"].append(_jsonable(float(row["change_1w"])))
        out["c4"].append(_jsonable(float(row["change_4w"])))
        out["live"].append(int(ns.get(wk, 0)))
        out["total"].append(int(nt.get(wk, 0)))
        out["phmod"].append(phm.get(wk, 0))
        out["nmod"].append(nm.get(wk, 0))
        out["open"].append(sum(1 for x in open_dates if x <= wk))
        sc_v = scl.get(wk)
        out["scalesub"].append(
            f"{_num(row['base_risk_budget'], 1)} x {_num(sc_v, 2)} ({reg[wk][0]})" if wk in reg and sc_v is not None
            else "n/a")
        out["drivers"].append(_drivers_text(
            {k: float(row[f"contrib_{k}"]) for k in mods if f"contrib_{k}" in b.columns}, ph_set,
            row.get("live_only_budget", float("nan")), row.get("n_live_modules", float("nan"))))
        out["phnames"].append(phn.get(wk, []))
        out["disp_title"].append(_disp_title(disp, i))
        if rw is not None and wk in rw.index:
            e = rw.loc[wk]
            out["rules_line"].append(
                f"Rules fired (rules view, not in the budget): {int(e['n_market'])} market hits "
                f"({int(e['n_fired_live_only'])} on live inputs, {int(e['n_placeholder'])} read placeholder data)"
                f" · {int(e['n_data_gap'])} data gap (not a market signal)")
        else:
            out["rules_line"].append("")
        out["stored"].append(diff.get(wk))
        for k in mods:
            v = mpiv.at[wk, k] if k in mpiv.columns and wk in mpiv.index else float("nan")
            out["mods"][k].append(_jsonable(float(v)))
            lv = livep.at[wk, k] if k in livep.columns and wk in livep.index else float("nan")
            out["p3state"][k].append(_p3_state(v, lv))
            for key, piv in (("c4m", c4piv), ("c12m", c12piv)):
                cv = piv.at[wk, k] if k in piv.columns and wk in piv.index else float("nan")
                out[key][k].append(_jsonable(float(cv)))
    if shadow is not None:
        n_ph = int(((s["as_of_date"] == s["as_of_date"].max()) & (s["data_basis"] != "real")).sum())
        sw = {"base": [], "scaled": [], "line": [], "mods": {k: [] for k in shadow["affected"]},
              "title": {k: [] for k in shadow["affected"]}, "affected": shadow["affected"]}
        cmp_ = shadow["compare"]
        for wk in weeks:
            e = _shadow_week(shadow, wk)
            sw["base"].append(_jsonable(e["base"]) if e else None)
            sw["scaled"].append(_jsonable(e["scaled"]) if e else None)
            sw["line"].append(_shadow_line(e, wk, n_ph))
            for k in shadow["affected"]:
                v = float(cmp_.at[shadow["weeks"][wk], f"{k}_score_real"]) if e else None
                sw["mods"][k].append(_jsonable(v) if v is not None else None)
                sw["title"][k].append(_shadow_title(v))
        out["shadow"] = sw
    return out


def _shadow_title(v) -> str:
    """P3 title line for the shadow score of one module and week."""
    return f"real-data shadow: {_num(v, 1)} (not used)" if v is not None and not _isnan(v) else "real-data shadow: none this week"


def _p3_state(score, n_live) -> str:
    """P3 title word: the module state in plain words (trends rule: 60 and above favorable, 40 and below unfavorable)."""
    live = not _isnan(n_live) and n_live > 0
    st = trends.state_of(score, live)
    return trends.STATE_LABEL[st] + ("" if st == "nodata" else f" {score:.0f}")


def _p3_head(m: pd.DataFrame, k: str) -> str:
    """P3 panel title head: module name and its placeholder tag (as of the latest week)."""
    lr = m[m["module_id"] == k].sort_values("as_of_date").iloc[-1]
    ph_only = bool(lr["n_live"] == 0 and lr["n_series"] > 0)
    return f'<b title="{k}">{trends.MODULE_LABELS.get(k, k)}</b>' + (" [placeholder-only]" if ph_only else
                           (" [partly placeholder]" if lr["placeholder_weight_share"] > 0 else ""))


def _disp_title(disp, i: int) -> str:
    """P4 right title: dispersion of week ``i`` with the whole-history median and percentile."""
    cur = float(disp[i])
    med = float(pd.Series(disp).median())
    pct = 100.0 * float((disp > cur).sum()) / len(disp)
    return (f"Dispersion {cur:.1f} (median of {len(disp)} weeks {med:.1f}, lower than {pct:.0f}% of weeks) "
            f"and overall confidence")


# --------------------------------------------------------------------------
# figures
# --------------------------------------------------------------------------
def _module_color(mods: list[str]) -> dict[str, str]:
    return {k: MODULE_COLORS[i % len(MODULE_COLORS)] for i, k in enumerate(mods)}


def _replay_shape(xref: str, yref: str, x: str, y0=0, y1=1) -> dict:
    return dict(type="line", xref=xref, yref=yref, x0=x, x1=x, y0=y0, y1=y1, layer="above",
                line=dict(color=INK, width=2, dash="solid"), name="replay")


def fig_p2(d: dict, diff: dict, targets: dict, shadow: dict | None = None, artefact=None) -> go.Figure:
    b, r, m = d["budget"], d["regime"], d["module"]
    mods = sorted(m["module_id"].unique())
    colors = _module_color(mods)
    ph_set = set(placeholder_only_modules(m))
    first, last = b["as_of_date"].iloc[0], b["as_of_date"].iloc[-1]
    x = b["as_of_date"].map(_week_str)
    fig = go.Figure()
    shapes = []
    shapes.append(dict(type="rect", xref="x", yref="y", x0=_week_str(first - pd.Timedelta(days=4)),
                       x1=_week_str(last + pd.Timedelta(days=4)), y0=40, y1=60, layer="below",
                       fillcolor=RIBBON, line=dict(width=0)))
    # regime shading: one rect per contiguous run
    reg = r[["as_of_date", "regime_label"]].reset_index(drop=True)
    start = 0
    for i in range(1, len(reg) + 1):
        if i == len(reg) or reg.at[i, "regime_label"] != reg.at[start, "regime_label"]:
            lab = reg.at[start, "regime_label"]
            shapes.append(dict(type="rect", xref="x", yref="paper",
                               x0=_week_str(reg.at[start, "as_of_date"] - pd.Timedelta(days=3.5)),
                               x1=_week_str(reg.at[i - 1, "as_of_date"] + pd.Timedelta(days=3.5)),
                               y0=0, y1=1, layer="below", line=dict(width=0),
                               fillcolor=REGIME_COLORS.get(lab, "#eeeeee")))
            start = i
    shapes.append(dict(type="line", xref="paper", yref="y", x0=0, x1=1, y0=50, y1=50, layer="below",
                       line=dict(color="#8a94a0", width=1, dash="dot")))
    for lab, col in REGIME_COLORS.items():
        if lab in set(r["regime_label"]):
            fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=f"Regime {lab}",
                                     marker=dict(symbol="square", size=12, color=col,
                                                 line=dict(color="#999", width=1)),
                                     legendgroup="regime", hoverinfo="skip"))
    # stacked contributions around 50 (sum = base - 50)
    cm = {k: b[f"contrib_{k}"].fillna(0.0).to_numpy() for k in mods if f"contrib_{k}" in b.columns}
    pos = [0.0] * len(b)
    neg = [0.0] * len(b)
    for k in mods:
        if k not in cm:
            continue
        base_y = []
        for i, c in enumerate(cm[k]):
            if c >= 0:
                base_y.append(50.0 + pos[i])
                pos[i] += c
            else:
                base_y.append(50.0 + neg[i])
                neg[i] += c
        fig.add_trace(go.Bar(x=x, y=cm[k], base=base_y, name=f"{k}{PH_TAG if k in ph_set else ''} contribution",
                             marker=dict(color=colors[k], opacity=0.75, line=dict(width=0)),
                             width=WEEK_MS * 0.85, legendgroup="contrib",
                             hovertemplate=f"{k}{PH_TAG if k in ph_set else ''}: %{{y:+.2f}} pts<extra></extra>"))
    art = [w for w in (artefact or ()) if w in set(x)]
    if art:
        fig.add_trace(_artefact_bar(art, 100.0, legendgroup="artefact"))
    conf = b["overall_confidence"].to_numpy()
    reg_lab = dict(zip(r["as_of_date"], r["regime_label"]))
    cd = [[reg_lab.get(t, "n/a"), c] for t, c in zip(b["as_of_date"], conf)]
    fig.add_trace(go.Scatter(
        x=x, y=b["base_risk_budget"], mode="lines+markers", name="Base budget",
        line=dict(color=INK, width=2.4), customdata=cd,
        marker=dict(size=4, color=INK, opacity=[0.35 + 0.65 * min(max(c, 0), 100) / 100 for c in conf]),
        hovertemplate="Base budget: %{y:.1f}<br>Regime %{customdata[0]}, confidence %{customdata[1]:.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=conf, mode="lines", name="Overall confidence (right axis, 0-100)", yaxis="y2",
                             line=dict(color="#1f5a96", width=1.2, dash="dot"),
                             hovertemplate="Confidence: %{y:.0f}<extra></extra>"))
    rs = r.set_index("as_of_date")["scaled_risk_budget"].reindex(b["as_of_date"])
    fig.add_trace(go.Scatter(x=x, y=rs.to_numpy(), mode="lines", name="Scaled budget (base x regime scaler)",
                             line=dict(color="#6b7785", width=2, dash="dash"),
                             hovertemplate="Scaled budget: %{y:.1f}<extra></extra>"))
    if shadow is not None:
        _add_p2_shadow(fig, shadow, set(x))
    if diff:
        wk = sorted(diff)
        txt = []
        for w in wk:
            e = diff[w]
            t = (f"Stored differs from recomputed ({w})<br>scaled budget: stored {_num(e['stored_scaled'], 2)}"
                 f" | recomputed {_num(e['computed_scaled'], 2)}<br>confidence: stored {_num(e['stored_conf'], 1)}"
                 f" | recomputed {_num(e['computed_conf'], 1)}")
            if e.get("stored_regime_conf") is not None:
                t += (f"<br>regime confidence: stored {_num(e['stored_regime_conf'], 0)}"
                      f" | recomputed {_num(e['computed_regime_conf'], 0)}")
            txt.append(t)
        fig.add_trace(go.Scatter(
            x=wk, y=[diff[w]["computed_scaled"] for w in wk], mode="markers", text=txt,
            name="Stored differs from recomputed (hollow)",
            marker=dict(symbol="circle-open", size=14, color=INK, line=dict(width=2.5)),
            hovertemplate="%{text}<extra></extra>"))
    targets["fig-p2"] = [len(shapes)]
    shapes.append(_replay_shape("x", "paper", _week_str(last)))
    fig.update_layout(
        shapes=shapes, barmode="overlay", hovermode="x unified", height=540,
        margin=dict(l=50, r=55, t=70, b=40), template="plotly_white",
        yaxis=dict(range=[0, 100], title="budget / score (0-100)", fixedrange=True),
        yaxis2=dict(range=[0, 100], overlaying="y", side="right", title=dict(text="confidence", font=dict(size=10, color="#1f5a96")),
                    tickfont=dict(size=9, color="#1f5a96"), showgrid=False, fixedrange=True),
        xaxis=dict(range=_range(first, last, 52), type="date"),
        legend=dict(orientation="h", y=-0.12, font=dict(size=10)),
        updatemenus=_range_buttons(first, last, ["xaxis"]),
        annotations=[dict(text="Light grey ribbon (y 40-60): D3 default, not decided", xref="paper", yref="paper",
                          x=1.0, y=1.02, xanchor="right", yanchor="bottom", showarrow=False,
                          font=dict(size=11, color="#5b6674"))])
    return fig


def _add_p2_shadow(fig: go.Figure, shadow: dict, weeks: set[str]) -> None:
    """Two dotted lines (base, scaled) recomputed with real data; the segment before SHORT_WINDOW_END is lighter."""
    cmp_ = shadow["compare"]
    wk = [_week_str(t) for t in cmp_["as_of_date"]]
    first_early = True
    for key, col, label in (("base", "base_real", "Base budget"), ("scaled", "scaled_real", "Scaled budget")):
        ys = [_jsonable(float(v)) for v in cmp_[col]]
        early, late = _shadow_segments(wk, ys)
        name = f"{label}, real data ({SHADOW_LEG})"
        line = dict(color=SHADOW_COLORS[key], width=2.2, dash="dot")
        hov = f"{label}, real FRED data (shadow, not used): %{{y:.1f}}<extra></extra>"
        if len(early[0]) > 1:
            fig.add_trace(go.Scatter(
                x=early[0], y=early[1], mode="lines", opacity=0.35, line=line, legendgroup=f"shadow-{key}",
                name=f"Lighter: {SHADOW_SHORT} ({SHADOW_LEG})",
                showlegend=first_early, hovertemplate=hov))
            first_early = False
        fig.add_trace(go.Scatter(x=late[0], y=late[1], mode="lines", line=line, name=name,
                                 legendgroup=f"shadow-{key}", hovertemplate=hov))


def _wrap(s: str, n: int = 70) -> str:
    out, line = [], ""
    for w in str(s).split():
        if len(line) + len(w) + 1 > n:
            out.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    return "<br>".join(out + ([line] if line else []))


def marker_trace(ms: list[dict]) -> go.Scatter:
    """Research markers of one chart: coloured circle with the 0-100 value at the date said; hollow = date from ingest; faint = expired."""
    xs = [m["date"] for m in ms]
    hov = ["<br>".join(filter(None, [f"<b>{m['date']} · value {m['value']:.0f} ({mkr.state_of_value(m['value'])})</b>", _wrap(m["claim"]),
                                     _esc(f"source: {m['source']}") if m["source"] else "",
                                     f"expires: {m['expires'] or 'no date'}" + (" · EXPIRED" if m["status"] == "expired" else ""),
                                     _wrap(f'quote: "{m["quote"]}"') if m["quote"] else "",
                                     f"outcome: {mkr.OUTCOME_TEXT.get(m['outcome'], m['outcome'])}", "click: open the record" if m["url"] else ""]))
           for m in ms]
    return go.Scatter(
        x=xs, y=[m["value"] for m in ms], mode="markers+text", showlegend=False, name="research",
        text=[f"{m['value']:.0f}" for m in ms], textfont=dict(size=9, color="#ffffff"), textposition="middle center",
        marker=dict(size=19, symbol="circle", color=["#ffffff" if m["hollow"] else mkr.color(m["value"]) for m in ms],
                    opacity=[0.35 if m["status"] == "expired" else 1.0 for m in ms],
                    line=dict(width=[2.4 if m["outcome"] == "right" else 1.2 for m in ms], color=[mkr.color(m["value"]) if m["hollow"] else INK for m in ms])),
        customdata=[m["url"] or "" for m in ms], hovertext=hov, hoverinfo="text")


def fig_p3(d: dict, targets: dict, shadow: dict | None = None, artefact=None, markers: dict | None = None) -> go.Figure:
    m = d["module"]
    mods = sorted(m["module_id"].unique())
    colors = _module_color(mods)
    first, last = m["as_of_date"].min(), m["as_of_date"].max()
    cols = min(4, len(mods))
    rows = math.ceil(len(mods) / cols)
    titles = []
    for k in mods:
        g = m[m["module_id"] == k].sort_values("as_of_date")
        lr = g.iloc[-1]
        t = _p3_head(m, k) + " · " + _p3_state(lr["module_score"], lr["n_live"])
        t += f"<br>4w {_arrow(lr['change_4w'])} · 12w {_arrow(lr['change_12w'])}"
        if shadow is not None and k in shadow["affected"]:
            lw = _week_str(last)
            j = shadow["weeks"].get(lw)
            t += "<br>" + _shadow_title(float(shadow["compare"].at[j, f"{k}_score_real"]) if j is not None else None)
        titles.append(t)
    fig = make_subplots(rows=rows, cols=cols, subplot_titles=titles, shared_xaxes=True, shared_yaxes=True,
                        horizontal_spacing=0.03, vertical_spacing=0.2)
    shapes_idx = []
    xaxes = []
    for i, k in enumerate(mods):
        rr, cc = i // cols + 1, i % cols + 1
        n = i + 1
        g = m[m["module_id"] == k].sort_values("as_of_date")
        lr = g.iloc[-1]
        ph_only = bool(lr["n_live"] == 0 and lr["n_series"] > 0)
        xs = g["as_of_date"].map(_week_str)
        fig.add_trace(go.Scatter(
            x=xs, y=g["module_score"], mode="lines", name=k, showlegend=False,
            line=dict(color=colors[k], width=2, dash="dash" if ph_only else "solid"),
            customdata=g[["module_confidence", "placeholder_weight_share"]].to_numpy(),
            hovertemplate=(f"{k}" + (" [placeholder-only]" if ph_only else "") +
                           "<br>%{x|%Y-%m-%d} score %{y:.1f}<br>confidence %{customdata[0]:.0f}, "
                           "placeholder weight %{customdata[1]:.0%}<extra></extra>")), row=rr, col=cc)
        art = [w for w in (artefact or ()) if w in set(xs)]
        if art:
            fig.add_trace(_artefact_bar(art, 100.0, showlegend=False), row=rr, col=cc)
        mk_k = mkr.for_target(markers, {k}, {"module"})
        if mk_k:
            fig.add_trace(marker_trace(mk_k), row=rr, col=cc)
        differs = g["live_only_score"].notna() & ((g["live_only_score"] - g["module_score"]).abs() > 1e-9)
        if differs.any():
            gl = g.copy()
            gl.loc[~differs, "live_only_score"] = float("nan")
            fig.add_trace(go.Scatter(
                x=gl["as_of_date"].map(_week_str), y=gl["live_only_score"], mode="lines", showlegend=False,
                name=f"{k} live-only", line=dict(color=INK, width=1.4, dash="dot"),
                hovertemplate=f"{k} live-only score %{{y:.1f}}<extra></extra>"), row=rr, col=cc)
        if shadow is not None and k in shadow["affected"]:
            cmp_ = shadow["compare"]
            sx = [_week_str(t) for t in cmp_["as_of_date"]]
            sy = [_jsonable(float(v)) for v in cmp_[f"{k}_score_real"]]
            early, late = _shadow_segments(sx, sy)
            for seg, op, tag in ((early, 0.35, f" ({SHADOW_SHORT})"), (late, 1.0, "")):
                if len(seg[0]) > 1:
                    fig.add_trace(go.Scatter(
                        x=seg[0], y=seg[1], mode="lines", showlegend=False, opacity=op,
                        name=f"{k} {SHADOW_TAG}", line=dict(color=SHADOW_COLORS["base"], width=1.8, dash="dot"),
                        hovertemplate=f"{k} {SHADOW_TAG}{tag}: %{{y:.1f}}<extra></extra>"), row=rr, col=cc)
        fig.add_hrect(y0=40, y1=60, row=rr, col=cc, fillcolor=RIBBON, line_width=0, layer="below")
        xa = "x" if n == 1 else f"x{n}"
        ya = "y" if n == 1 else f"y{n}"
        xaxes.append("xaxis" if n == 1 else f"xaxis{n}")
        shapes_idx.append(len(fig.layout.shapes))
        fig.add_shape(**_replay_shape(xa, f"{ya} domain", _week_str(last)))
    targets["fig-p3"] = shapes_idx
    rng = _range(first, last, 52)
    fig.update_xaxes(type="date", range=rng)
    fig.update_yaxes(range=[0, 100], fixedrange=True)
    fig.update_layout(barmode="overlay", height=250 * rows + 110 + (30 if shadow is not None else 0),
                      margin=dict(l=40, r=15, t=90 + (20 if shadow is not None else 0), b=30), template="plotly_white",
                      updatemenus=_range_buttons(first, last, xaxes))
    for a in fig.layout.annotations:
        a.font.size = 11
    return fig


def shadow_flip_stats(shadow: dict) -> dict:
    """Numbers behind P10: weeks with a tilt-sign flip per module (early/late split) and weeks with any flip."""
    cmp_ = shadow["compare"]
    early = cmp_["as_of_date"].map(_week_str) < SHORT_WINDOW_END
    per = {}
    any_flip = pd.Series(False, index=cmp_.index)
    for k in shadow["modules"]:
        col = f"{k}_tilt_sign_differs"
        f = cmp_[col] if col in cmp_.columns else pd.Series(False, index=cmp_.index)
        per[k] = (int((f & early).sum()), int((f & ~early).sum()))
        any_flip |= f
    return {"per": per, "n_weeks": len(cmp_), "n_any": int(any_flip.sum()),
            "n_early": int(early.sum()), "mean_abs": float(cmp_["scaled_diff"].abs().mean()),
            "max_abs": float(cmp_["scaled_diff"].abs().max())}


def fig_p10(shadow: dict) -> go.Figure:
    cmp_ = shadow["compare"]
    st = shadow_flip_stats(shadow)
    wk = cmp_["as_of_date"].map(_week_str)
    early = wk < SHORT_WINDOW_END
    fig = make_subplots(rows=1, cols=2, column_widths=[0.6, 0.4], horizontal_spacing=0.1, subplot_titles=(
        f"Scaled budget: real data minus placeholders, per week ({SHADOW_LEG})",
        f"Weeks with a tilt-sign flip, per module ({SHADOW_LEG})"))
    for mask, name, op in ((early, f"{SHADOW_SHORT} (lighter), {SHADOW_LEG}", 0.35),
                           (~early, f"Real data minus placeholders, {SHADOW_LEG}", 1.0)):
        if mask.any():
            fig.add_trace(go.Bar(
                x=list(wk[mask]), y=[float(v) for v in cmp_.loc[mask, "scaled_diff"]], name=name,
                marker=dict(color=SHADOW_COLORS["base"], opacity=op, line=dict(width=0)), width=WEEK_MS * 0.85,
                hovertemplate=f"%{{x}}: %{{y:+.1f}} points ({SHADOW_LEG})<extra></extra>"), row=1, col=1)
    mods = sorted(st["per"], key=lambda k: (-sum(st["per"][k]), k))
    for idx, (name, op) in enumerate(((f"Flip weeks before {SHORT_WINDOW_END} ({SHADOW_SHORT}, lighter)", 0.35),
                                      (f"Flip weeks from {SHORT_WINDOW_END} ({SHADOW_LEG})", 1.0))):
        fig.add_trace(go.Bar(
            orientation="h", y=mods, x=[st["per"][k][idx] for k in mods], name=name,
            marker=dict(color=SHADOW_COLORS["scaled"], opacity=op, line=dict(width=0)),
            hovertemplate="%{y}: %{x} weeks with a flip (" + SHADOW_LEG + ")<extra></extra>"), row=1, col=2)
    fig.add_hline(y=0, line=dict(color="#8a94a0", width=1), row=1, col=1)
    fig.update_yaxes(title_text="points (real minus placeholder)", row=1, col=1)
    fig.update_xaxes(type="date", row=1, col=1)
    fig.update_yaxes(autorange="reversed", row=1, col=2)
    fig.update_xaxes(title_text=f"weeks of {st['n_weeks']}", row=1, col=2)
    fig.update_layout(height=380, barmode="stack", template="plotly_white", margin=dict(l=60, r=20, t=60, b=40),
                      legend=dict(orientation="h", y=-0.2, font=dict(size=10)))
    for a in fig.layout.annotations:
        a.font.size = 12
    return fig


def fig_p4(d: dict) -> go.Figure:
    m, b = d["module"], d["budget"]
    mods = sorted(m["module_id"].unique())
    colors = _module_color(mods)
    weeks = list(b["as_of_date"])
    ph_set = set(placeholder_only_modules(m))
    lab = lambda k: k + (PH_TAG if k in ph_set else "")
    now_s = _week_str(weeks[-1])
    prev_s = _week_str(weeks[-5]) if len(weeks) >= 5 else "n/a"
    fig = make_subplots(rows=1, cols=2, column_widths=[0.42, 0.58], horizontal_spacing=0.1,
                        subplot_titles=(f"Module score minus base budget: {now_s} vs 4 weeks before ({prev_s})",
                                        _disp_title(b["dispersion"].to_numpy(dtype=float), len(b) - 1)))
    mp = m.pivot(index="as_of_date", columns="module_id", values="module_score")
    bb = b.set_index("as_of_date")["base_risk_budget"]
    now_w = weeks[-1]
    prev_w = weeks[-5] if len(weeks) >= 5 else None
    for k in mods:
        now = mp.at[now_w, k] - bb[now_w]
        prev = (mp.at[prev_w, k] - bb[prev_w]) if prev_w is not None else float("nan")
        xs = [prev, now] if prev_w is not None else [now]
        fig.add_trace(go.Scatter(
            x=xs, y=[lab(k)] * len(xs), mode="lines+markers", name=k, showlegend=False,
            line=dict(color=colors[k], width=3),
            marker=dict(size=11, color=colors[k], symbol=(["circle-open", "circle"] if prev_w is not None else ["circle"]),
                        line=dict(width=2, color=colors[k])),
            hovertemplate=(f"{lab(k)}<br>" + (f"4 weeks ago ({_week_str(prev_w)}): {_num(prev, 1, True)}<br>"
                                         if prev_w is not None else "") +
                           f"now ({_week_str(now_w)}): {_num(now, 1, True)}<extra></extra>")), row=1, col=1)
    fig.add_vline(x=0, line=dict(color="#8a94a0", width=1, dash="dot"), row=1, col=1)
    xs = b["as_of_date"].map(_week_str)
    fig.add_trace(go.Scatter(x=xs, y=b["dispersion"], mode="lines", name="Dispersion (weighted std of module scores)",
                             line=dict(color="#6b7785", width=2),
                             hovertemplate="Dispersion %{y:.1f}<extra></extra>"), row=1, col=2)
    fig.add_trace(go.Scatter(x=xs, y=b["overall_confidence"], mode="lines", name="Overall confidence (0-100)",
                             line=dict(color="#1f5a96", width=2, dash="dot"),
                             hovertemplate="Confidence %{y:.0f}<extra></extra>"), row=1, col=2)
    first, last = b["as_of_date"].iloc[0], b["as_of_date"].iloc[-1]
    fig.update_xaxes(title_text="module score minus base budget (points)", row=1, col=1, zeroline=False)
    fig.update_yaxes(autorange="reversed", row=1, col=1)
    fig.update_xaxes(type="date", range=_range(first, last, 156), row=1, col=2)
    fig.update_yaxes(range=[0, 100], row=1, col=2)
    fig.update_layout(height=380, margin=dict(l=90, r=15, t=60, b=70), template="plotly_white",
                      hovermode="closest", legend=dict(orientation="h", x=0.45, y=-0.18, font=dict(size=10)))
    for a in fig.layout.annotations:
        a.font.size = 12
    return fig


# --------------------------------------------------------------------------
# P12 (MA-23): which areas move together, and which moved first (description of the past; numbers from ipos.history.relations)
# --------------------------------------------------------------------------
P12_REFS = {"live_only_budget": "base budget (live modules only)", "base_budget": "base budget (includes the placeholder-only modules)",
            "SPX_score": "SPX score"}  # first = default reference (MA-26 F5)
P12_UP, P12_DOWN = "#1f5a96", "#9a4a0a"


def _p12_lab(k: str, excluded: list[str], shadow: bool) -> str:
    return k + (f" {rel.SHADOW_LABEL}" if shadow and k in excluded else "")


def _p12_signed(v: float, d: int = 2) -> str:
    return f"{v:+.{d}f}"


def p12_corr_text(v: dict, win: str, wk: str | None, excluded: list[str], shadow: bool) -> str:
    """One-line state of the correlation heatmap: window, number of weeks used, which modules."""
    wk = wk or v["last_week"]
    idx = v["weeks"].index(wk) if wk in v["weeks"] else -1
    flat = v["corr"][win][idx] if idx >= 0 else None
    tag = "latest week" if wk == v["last_week"] else "replay week"
    used = v["n_used"][win][idx] if idx >= 0 and v.get("n_used") and v["n_used"][win][idx] is not None else win
    if flat is not None:
        t = f"{win}-week window ending {wk} ({tag}): correlation of the last {win} weekly changes of module scores ({used} weeks used). "
    elif idx < 0:
        t = (f"No data for the replay week {wk} in this variant (it covers {v['first_week']} to {v['last_week']}, "
             f"{v['n_weeks']} weeks). ")
    else:
        t = (f"Not enough weeks yet before {wk}: a {win}-week window needs {win} weekly changes "
             f"(data starts {v['first_week']}). ")
    n = len(v["modules"])
    t += (f"Shadow, not used: all {n} modules from real FRED data, {v['n_weeks']} weeks in all." if shadow else
          f"Live modules only ({n}; left out as placeholder-only: {', '.join(excluded) or 'none'}).")
    return t + p12_artefact_text(v)


def p12_artefact_text(v: dict) -> str:
    """P12 note on the artefact weeks left out of the correlations (empty when none were found)."""
    k = v.get("n_excluded", 0)
    if not k:
        return ""
    return (f" {k} artefact weeks excluded (holiday Fridays with stale-vintage data, and the week after each; "
            "their weekly changes are left out).")


def p12_budget_note(ref: str) -> str:
    """Why lag 0 is partly built in, per reference."""
    if ref == "SPX_score":
        return "Lag 0 is partly built in: the base budget is the mean of the module scores; EquityRisk contains the SPX score."
    if ref == "live_only_budget":
        return "Lag 0 is partly built in: the live-modules budget is built from the same module scores."
    return "Lag 0 is partly built in: the base budget is the mean of the module scores."


def p12_peaks_text(v: dict, ref: str) -> str:
    """Strongest relation per module (largest absolute correlation) for one reference, with weeks used."""
    pk = v["peaks"].get(ref, [])
    n = v["n_changes"]
    bits = []
    for r in pk:
        s = f"{r['module']} lag {r['lag']:+d} (r {_p12_signed(r['corr'])}, {r['n']} weeks)"
        if r["lag"] == 0 and r["lag_nonzero"] is not None:
            s += f", away from lag 0: lag {r['lag_nonzero']:+d} (r {_p12_signed(r['corr_nonzero'])})"
        bits.append(s)
    chance = f"{2 / math.sqrt(n):.2f}" if n > 0 else "n/a"
    return (f"Strongest relation per area, full window {v['first_week']} to {v['last_week']} ({n} weekly changes): "
            + "; ".join(bits) + f". At this n, correlations between -{chance} and +{chance} are within what chance produces. "
            + p12_budget_note(ref))


def p12_div_text(v: dict, wk: str | None, shadow: bool) -> str:
    wk = wk or v["last_week"]
    idx = v["weeks"].index(wk) if wk in v["weeks"] else -1
    if idx < 0:
        return f"No data for the replay week {wk} in this variant."
    what = (f"all {v['n_inputs']} inputs, real FRED shadow, not used" if shadow
            else f"{v['n_inputs']} live inputs of live modules; placeholder inputs left out")
    return (f"Week {wk}: the {len(v['top'][idx])} inputs furthest from their own module score "
            f"(input score minus module score, points); considered: {what}.")


def _p12_empty_z(n: int) -> list:
    return [[None] * n for _ in range(n)]


def fig_p12_corr(p12: dict) -> go.Figure:
    v = p12["default"]
    n = len(v["modules"])
    flat = v["corr"]["26"][-1] if v["corr"]["26"] else None
    z = [flat[i * n:(i + 1) * n] for i in range(n)] if flat else _p12_empty_z(n)
    labs = [_p12_lab(k, p12["excluded"], False) for k in v["modules"]]
    fig = go.Figure(go.Heatmap(
        z=z, x=labs, y=labs, zmin=-1, zmax=1, colorscale=[list(c) for c in SCALE], texttemplate="%{z:.2f}",
        hovertemplate="%{y} vs %{x}: correlation %{z:.2f}<extra></extra>",
        colorbar=dict(title="correlation", thickness=12, len=0.9)))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(height=400, margin=dict(l=110, r=10, t=10, b=80), template="plotly_white")
    return fig


def fig_p12_lag(p12: dict) -> go.Figure:
    v = p12["default"]
    L = v["leadlag"].get(p12["default_ref"]) or {"z": [[None] * len(v["lags"]) for _ in v["modules"]], "n": [[0] * len(v["lags"])] * len(v["modules"])}
    fig = go.Figure(go.Heatmap(
        z=L["z"], x=v["lags"], y=list(v["modules"]), text=[[f"{c} weeks used" for c in row] for row in L["n"]],
        zmin=-1, zmax=1, colorscale=[list(c) for c in SCALE], texttemplate="%{z:.2f}", textfont=dict(size=9),
        hovertemplate="%{y}, lag %{x}: correlation %{z:.2f}<br>%{text}<extra></extra>",
        colorbar=dict(title="correlation", thickness=12, len=0.9)))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text="lag k in weeks (+k: the area moved k weeks before the reference)", dtick=2)
    fig.update_layout(height=400, margin=dict(l=110, r=10, t=10, b=60), template="plotly_white")
    return fig


def fig_p12_div(p12: dict) -> go.Figure:
    v = p12["default"]
    tp = v["top"][-1] if v["top"] else []
    fig = go.Figure(go.Bar(
        x=[r[1] for r in tp], y=[f"{r[0]} ({r[2]})" for r in tp], orientation="h",
        marker=dict(color=[P12_UP if r[1] >= 0 else P12_DOWN for r in tp]),
        hovertemplate="%{y}: %{x:+.1f} points vs its module<extra></extra>"))
    fig.add_vline(x=0, line=dict(color="#8a94a0", width=1, dash="dot"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text="input score minus module score (points)", zeroline=False)
    fig.update_layout(height=230, margin=dict(l=170, r=15, t=10, b=50), template="plotly_white", showlegend=False)
    return fig


def _series_order(s: pd.DataFrame) -> list[tuple[str, str, bool]]:
    last = s[s["as_of_date"] == s["as_of_date"].max()]
    rows = sorted(zip(last["module_id"], last["series_id"], last["data_state"] != "live"))
    return [(mod, sid, ph) for mod, sid, ph in rows]


def fig_p5(d: dict, targets: dict) -> go.Figure:
    s = d["series"]
    order = _series_order(s)
    weeks = sorted(s["as_of_date"].unique())
    wk_s = [_week_str(w) for w in weeks]
    first, last = weeks[0], weeks[-1]
    by = {sid: g.set_index("as_of_date") for sid, g in s.groupby("series_id")}
    z_live, z_ph, txt = [], [], []
    for mod, sid, ph in order:
        g = by[sid].reindex(weeks)
        zs = [None if _isnan(v) else float(v) for v in g["score"]]
        ts = []
        for w, sc, cf, basis in zip(wk_s, g["score"], g["confidence"], g["data_basis"]):
            ts.append("" if _isnan(sc) else
                      f"{sid} [{mod}]{' [PLACEHOLDER]' if ph else ''}<br>week {w}<br>score {sc:.1f}"
                      f"<br>confidence {cf:.0f}<br>data_basis {basis}")
        txt.append(ts)
        z_live.append([None] * len(zs) if ph else zs)
        z_ph.append(zs if ph else [None] * len(zs))
    ylabels = [f"{mod} · {sid}" + (" [PLACEHOLDER]" if ph else "") for mod, sid, ph in order]
    n = len(order)
    fig = go.Figure()
    cs = [[t, c] for t, c in SCALE]
    fig.add_trace(go.Heatmap(x=wk_s, y=list(range(n)), z=z_live, text=txt, hoverinfo="text", zmin=0, zmax=100,
                             colorscale=cs, name="live", xgap=0, ygap=1,
                             colorbar=dict(title=dict(text="score 0-100", side="right"),
                                           thickness=12, len=0.7, y=0.55)))
    fig.add_trace(go.Heatmap(x=wk_s, y=list(range(n)), z=z_ph, text=txt, hoverinfo="text", zmin=0, zmax=100,
                             colorscale=cs, opacity=0.4, showscale=False, name="placeholder", xgap=0, ygap=1))
    # 45-degree hatch over the placeholder rows
    hx, hy = [], []
    x0 = _week_str(first - pd.Timedelta(days=3.5))
    x1 = _week_str(last + pd.Timedelta(days=3.5))
    for i, (_, _, ph) in enumerate(order):
        if ph:
            hx += [x0, x1, x1, x0, x0, None]
            hy += [i - 0.5, i - 0.5, i + 0.5, i + 0.5, i - 0.5, None]
    if hx:
        fig.add_trace(go.Scatter(x=hx, y=hy, mode="lines", fill="toself", name="[PLACEHOLDER] hatch",
                                 line=dict(width=0), hoverinfo="skip", showlegend=False,
                                 fillpattern=dict(shape="/", fgcolor="rgba(40,40,40,0.55)", bgcolor="rgba(255,255,255,0)",
                                                  size=7, solidity=0.25)))
    shapes = []
    for i in range(1, n):
        if order[i][0] != order[i - 1][0]:
            shapes.append(dict(type="line", xref="paper", yref="y", x0=0, x1=1, y0=i - 0.5, y1=i - 0.5,
                               line=dict(color="#ffffff", width=3), layer="above"))
    targets["fig-p5"] = [len(shapes)]
    shapes.append(_replay_shape("x", "paper", _week_str(last)))
    fig.update_layout(
        shapes=shapes, height=max(460, 22 * n + 170), margin=dict(l=210, r=20, t=30, b=40),
        template="plotly_white",
        yaxis=dict(tickmode="array", tickvals=list(range(n)), ticktext=ylabels, range=[n - 0.5, -0.5],
                   fixedrange=True, tickfont=dict(size=10)),
        xaxis=dict(type="date", range=_range(first, last, 52),
                   rangeslider=dict(visible=True, thickness=0.06, range=[_week_str(first), _week_str(last)])))
    return fig


# --------------------------------------------------------------------------
# P11 index explorer (MA-22): raw weekly value and 0-100 score of one watched index
# --------------------------------------------------------------------------
def _sig(v, n: int = 4):
    """Round to ``n`` significant digits (JSON-friendly int or float); ``None`` for missing or non-finite."""
    if v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    x = float(f"{x:.{n - 1}e}")
    return int(x) if x == int(x) else x


def _sig_txt(v, signed: bool = False) -> str:
    if v is None:
        return "n/a"
    x = _sig(v)
    t = str(x)
    return ("+" + t) if signed and x > 0 else t


def _fetch_weekly(db_path, since: str | None) -> tuple[dict[str, dict[str, float]], str | None]:
    """``{series_id: {week: value}}`` from ``fact_weekly`` (read-only) at or after ``since``; also returns the max week."""
    import duckdb
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        mx = con.execute("SELECT CAST(max(as_of_date) AS VARCHAR) FROM fact_weekly").fetchone()[0]
        if since is None:
            rows = con.execute("SELECT series_id, CAST(as_of_date AS VARCHAR), value FROM fact_weekly "
                               "ORDER BY 1, 2").fetchall()
        else:
            rows = con.execute("SELECT series_id, CAST(as_of_date AS VARCHAR), value FROM fact_weekly "
                               "WHERE as_of_date >= CAST(? AS DATE) ORDER BY 1, 2", [since]).fetchall()
    finally:
        con.close()
    out: dict[str, dict[str, float]] = {}
    for sid, wk, v in rows:
        out.setdefault(sid, {})[wk] = v
    return out, mx


def load_index_values(db_path, shadow_db_path=None, weeks: int | None = 260, placeholders=None) -> dict:
    """Weekly raw values per series from ``fact_weekly`` (Friday grid), read-only; MA-22.

    Returns ``{"weeks": [...], "series": {sid: {"values": {week: v}, "shadow": {week: v} | None}}, "has_shadow": bool,
    "note": str}``. Values are rounded to 4 significant digits; at most ``weeks`` weeks (``None`` = all). ``shadow`` holds
    the real FRED values from the shadow warehouse for the placeholder series only (``placeholders`` = series ids; when
    ``None``, the series whose shadow values differ from the main ones). Absent or unreadable warehouse -> empty result
    with a ``note``.
    """
    out = {"weeks": [], "series": {}, "has_shadow": False, "note": ""}
    if db_path is None or not Path(db_path).exists():
        out["note"] = "No warehouse found: raw values unavailable, scores only."
        return out
    try:
        main, mx = _fetch_weekly(db_path, None)
        since = None
        if weeks is not None and mx is not None:
            since = (dt.date.fromisoformat(mx) - dt.timedelta(days=7 * (weeks - 1))).isoformat()
            main = {sid: {w: v for w, v in m.items() if w >= since} for sid, m in main.items()}
    except Exception as exc:  # pragma: no cover - environment dependent
        out["note"] = f"fact_weekly unreadable ({type(exc).__name__}): raw values unavailable, scores only."
        return out
    grid = sorted({w for m in main.values() for w in m})
    gset = set(grid)
    shadow: dict[str, dict[str, float]] = {}
    if shadow_db_path is not None and Path(shadow_db_path).exists():
        try:
            shadow, _ = _fetch_weekly(shadow_db_path, since)
            out["has_shadow"] = True
        except Exception as exc:  # pragma: no cover - environment dependent
            out["note"] = f"shadow fact_weekly unreadable ({type(exc).__name__}): no real FRED shadow line."
    for sid, m in main.items():
        sh = None
        if out["has_shadow"] and sid in shadow:
            cand = {w: v for w, v in shadow[sid].items() if w in gset}
            if placeholders is not None:
                use = sid in placeholders
            else:
                use = any(w in m and abs(v - m[w]) > 1e-9 * max(1.0, abs(v)) for w, v in cand.items())
            if use and cand:
                sh = {w: _sig(v) for w, v in cand.items()}
        out["series"][sid] = {"values": {w: _sig(v) for w, v in m.items()}, "shadow": sh}
    out["weeks"] = grid
    return out


def p11_data(d: dict, idx: dict | None, weeks: int | None = 260) -> dict:
    """Embedded P11 payload: shared week grid plus, per series, name, unit, module, method, raw, shadow and score arrays."""
    s = d["series"]
    try:
        from ipos.config.load import load_registry
        meta = {e.series_id: e for e in load_registry().entries}
    except Exception:  # pragma: no cover - registry unreadable
        meta = {}
    idx = idx or {"weeks": [], "series": {}, "has_shadow": False, "note": "No warehouse given: raw values unavailable, scores only."}
    score_by = {sid: {_week_str(w): float(v) for w, v in zip(g["as_of_date"], g["score"]) if not _isnan(v)}
                for sid, g in s.groupby("series_id")}
    grid = sorted(set(idx["weeks"]) | {_week_str(w) for w in s["as_of_date"].unique()})
    if weeks is not None:
        grid = grid[-weeks:]
    out_series = []
    for mod, sid, ph in _series_order(s):
        e = meta.get(sid)
        raw = idx["series"].get(sid, {})
        rv, rs, sc = raw.get("values", {}), raw.get("shadow"), score_by.get(sid, {})
        v = [rv.get(w) for w in grid]
        sh = [rs.get(w) for w in grid] if rs else None
        sco = [round(sc[w], 1) if w in sc else None for w in grid]
        firsts = [next((i for i, x in enumerate(a) if x is not None), None) for a in (v, sh or [], sco)]
        firsts = [f for f in firsts if f is not None]
        i0 = min(firsts) if firsts else 0
        out_series.append({
            "id": sid, "name": e.name if e else sid, "unit": e.unit if e else "", "module": mod, "ph": bool(ph),
            "method": e.scoring_method if e else "n/a", "hib": bool(e.higher_is_better) if e else None,
            "i0": i0, "v": v[i0:], "s": sco[i0:], "sh": sh[i0:] if sh else None})
    return {"weeks": grid, "series": out_series, "default": out_series[0]["id"] if out_series else None,
            "latest": grid[-1] if grid else None, "has_raw": any(any(x is not None for x in r["v"]) for r in out_series),
            "has_shadow": bool(idx.get("has_shadow")) and any(r["sh"] for r in out_series),
            "note": idx.get("note", ""), "shadow_label": SHADOW_TAG if idx.get("has_shadow") else "",
            "shadow_value_label": SHADOW_VALUE_TAG if idx.get("has_shadow") else "", "ranges": [52, 156, 260] + ([0] if len(grid) > 260 else [])}


def _p11_chg(v1, v0, unit: str) -> str:
    if v1 is None or v0 is None:
        return "n/a"
    t = _sig_txt(v1 - v0, True)
    if unit != "pct" and v0 > 0:
        t += f" ({(v1 / v0 - 1) * 100:+.1f}%)"
    return t


def p11_title(p11: dict, r: dict) -> str:
    """Title text of one series, as of the latest week with a value (the page JS builds the same text on a switch)."""
    wk = p11["weeks"]
    n = len(wk)
    i0 = r["i0"]

    def at(arr, i):
        j = i - i0
        return arr[j] if 0 <= j < len(arr) else None
    li = next((i for i in range(n - 1, -1, -1) if at(r["v"], i) is not None or at(r["s"], i) is not None), n - 1)
    val, sco = at(r["v"], li), at(r["s"], li)
    t = (f'{r["id"]} · {r["name"]} | unit: {r["unit"]} | module: {r["module"]} | scoring: {r["method"]} | higher is better: '
         f'{"yes" if r["hib"] else "no" if r["hib"] is not None else "n/a"}\n'
         f'Latest ({wk[li] if wk else "n/a"}): {"stand-in " if r["ph"] else ""}value {_sig_txt(val)} · score {_num(sco, 1)} · 4-week change '
         f'{_p11_chg(val, at(r["v"], li - 4), r["unit"])} · 52-week change {_p11_chg(val, at(r["v"], li - 52), r["unit"])}')
    if r["ph"]:
        sj = next((i for i in range(li, -1, -1) if r["sh"] and at(r["sh"], i) is not None), None)
        t += '\n[PLACEHOLDER] stand-in value above is frozen' + (
            f'; {SHADOW_VALUE_TAG}: {_sig_txt(at(r["sh"], sj))} on {wk[sj]}' if sj is not None else "")
    return t


def fig_p11(p11: dict, targets: dict, artefact=None) -> go.Figure:
    wk = p11["weeks"]
    r = next((x for x in p11["series"] if x["id"] == p11["default"]), None)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.07, row_heights=[0.62, 0.38])
    xs = wk[r["i0"]:] if r else []
    ph = bool(r and r["ph"])
    fig.add_trace(go.Scatter(x=[wk[0], wk[-1], wk[-1], wk[0], wk[0]] if wk else [], y=[0, 0, 1, 1, 0], mode="lines",
                             fill="toself", line=dict(width=0), hoverinfo="skip", showlegend=False, yaxis="y3",
                             visible=ph, name="[PLACEHOLDER] hatch",
                             fillpattern=dict(shape="/", fgcolor="rgba(40,40,40,0.35)", bgcolor="rgba(255,255,255,0)",
                                              size=7, solidity=0.2)))
    hov = "%{x|%Y-%m-%d}: %{y}<extra>%{fullData.name}</extra>"
    fig.add_trace(go.Scatter(x=xs, y=r["v"] if r else [], mode="lines", connectgaps=False, hovertemplate=hov,
                             name="[PLACEHOLDER] stand-in data" if ph else f"raw value ({r['unit'] if r else ''})",
                             line=dict(color="#7f8793" if ph else INK, width=1.8, dash="dash" if ph else "solid")),
                  row=1, col=1)
    fig.add_trace(go.Scatter(x=xs, y=(r["sh"] if r and r["sh"] else []), mode="lines", connectgaps=False, hovertemplate=hov,
                             name=SHADOW_TAG if p11["has_shadow"] else "no shadow", visible=bool(r and r["sh"]),
                             line=dict(color=SHADOW_COLORS["base"], width=1.8, dash="dot")), row=1, col=1)
    sc = r["s"] if r else []
    fig.add_trace(go.Scatter(x=xs, y=sc, mode="lines+markers", connectgaps=False, name="score 0-100",
                             hovertemplate="%{x|%Y-%m-%d}: score %{y}<extra></extra>",
                             line=dict(color="#9aa3af", width=1), opacity=0.45 if ph else 1.0,
                             marker=dict(size=5, color=[_scale_color(v) for v in sc], line=dict(width=0.5, color="#5b6674"))),
                  row=2, col=1)
    art = [w for w in (artefact or ()) if w in set(wk)]
    if art:  # last trace: the page JS restyles traces 0-3 by index
        fig.add_trace(_artefact_bar(art, 1.0, yaxis="y3"))
    first = pd.Timestamp(wk[0]) if wk else pd.Timestamp("2000-01-07")
    last = pd.Timestamp(wk[-1]) if wk else first
    rng = _range(first, last, 260)
    shapes = [dict(type="rect", xref="paper", yref="y2", x0=0, x1=1, y0=40, y1=60, fillcolor=RIBBON, line=dict(width=0),
                   layer="below")]
    targets["fig-p11"] = [len(shapes)]
    shapes.append(_replay_shape("x", "paper", _week_str(last)))
    fig.update_layout(
        shapes=shapes, barmode="overlay", height=620, template="plotly_white", margin=dict(l=70, r=20, t=40, b=40),
        legend=dict(orientation="h", y=1.07, x=0, font=dict(size=11)),
        annotations=[dict(text="D3 default, not decided", xref="paper", yref="y2", x=0.005, y=58, xanchor="left",
                          yanchor="top", showarrow=False, font=dict(size=10, color="#5b6674"))],
        xaxis=dict(type="date", range=rng), xaxis2=dict(type="date", range=rng),
        yaxis=dict(title=dict(text=r["unit"] if r else "", font=dict(size=11))),
        yaxis2=dict(title=dict(text="score 0-100", font=dict(size=11)), range=[0, 100], fixedrange=True),
        yaxis3=dict(overlaying="y", domain=[0, 1], range=[0, 1], visible=False, fixedrange=True))
    return fig


def fig_p9(d: dict, targets: dict) -> go.Figure | None:
    """Rules over time (shadow only): stacked weekly counts on top, heat strip of every rule that fired below."""
    rv = rules_view(d)
    if rv is None:
        return None
    w, fired, ever = rv["weekly"], rv["fired"], rv["ever"]
    wk = w["as_of_date"].map(_week_str).tolist()
    first, last = w["as_of_date"].iloc[0], w["as_of_date"].iloc[-1]
    n = len(ever)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.07,
                        row_heights=[240.0 / (240 + 16 * n + 40), (16 * n + 40) / (240 + 16 * n + 40)],
                        subplot_titles=("Rules fired per week (market hits split by input; data gap apart)",
                                        "Each rule that fired at least once (row), by bucket A / C / D / U"))
    cd = [[int(a), int(b_), int(c), int(e)] for a, b_, c, e in
          zip(w["n_market"], w["n_fired_live_only"], w["n_placeholder"], w["n_data_gap"])]
    hov = ("%{x|%Y-%m-%d}<br>market hits %{customdata[0]} (live inputs only %{customdata[1]}, "
           "read placeholder data %{customdata[2]})<br>data gap %{customdata[3]}")
    fig.add_trace(go.Bar(x=wk, y=w["n_fired_live_only"], name="fired, live inputs only", customdata=cd,
                         marker=dict(color="#3b4a5a"), width=WEEK_MS * 0.85, hovertemplate=hov + "<extra></extra>"),
                  row=1, col=1)
    fig.add_trace(go.Bar(x=wk, y=w["n_placeholder"], name="fired, reads placeholder data [reads placeholder]",
                         customdata=cd, width=WEEK_MS * 0.85,
                         marker=dict(color="#ffffff", line=dict(color="#6b7785", width=0.6),
                                     pattern=dict(shape="/", fgcolor="#6b7785", bgcolor="#ffffff", size=6)),
                         hovertemplate=hov + "<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Bar(x=wk, y=w["n_data_gap"], name="data gap, not a market signal", customdata=cd,
                         marker=dict(color="#c9ced4"), width=WEEK_MS * 0.85, hovertemplate=hov + "<extra></extra>"),
                  row=1, col=1)
    # heat strip: 1 = fired on live inputs, 2 = fired, reads placeholder, 3 = data gap
    idx = {rid: i for i, rid in enumerate(ever["rule_id"])}
    wpos = {x: j for j, x in enumerate(wk)}
    z = [[None] * len(wk) for _ in range(n)]
    txt = [[""] * len(wk) for _ in range(n)]
    meta = ever.set_index("rule_id")
    for rid, awk, ph, gap in zip(fired["rule_id"], fired["as_of_date"].map(_week_str), fired["reads_placeholder"],
                                 fired["is_data_gap"]):
        if awk not in wpos or rid not in idx:
            continue
        z[idx[rid]][wpos[awk]] = 3 if gap else (2 if ph else 1)
        mt = meta.loc[rid]
        txt[idx[rid]][wpos[awk]] = (f"{rid} · bucket {mt['bucket']} · {mt['rulebook']} · severity {mt['severity']}<br>"
                                    f"week {awk}<br>" + ("data gap, not a market signal" if gap else
                                                         ("fired; reads placeholder data" if ph else "fired; live inputs only")))
    ylab = [f"{b_} · {rid}" + (" [reads placeholder]" if ph else "") + (" [data gap]" if gap else "")
            for b_, rid, ph, gap in zip(ever["bucket"], ever["rule_id"], ever["ph"], ever["gap"])]
    fig.add_trace(go.Heatmap(x=wk, y=list(range(n)), z=z, text=txt, hoverinfo="text", zmin=0.5, zmax=3.5,
                             colorscale=[[0.0, "#3b4a5a"], [1 / 3, "#3b4a5a"], [1 / 3, "#aab3bd"], [2 / 3, "#aab3bd"],
                                         [2 / 3, "#c9ced4"], [1.0, "#c9ced4"]],
                             showscale=False, xgap=0, ygap=1, name="fired"), row=2, col=1)
    # bucket separators
    shapes_extra = []
    for i in range(1, n):
        if ever["bucket"].iloc[i] != ever["bucket"].iloc[i - 1]:
            shapes_extra.append(dict(type="line", xref="paper", yref="y2", x0=0, x1=1, y0=i - 0.5, y1=i - 0.5,
                                     line=dict(color="#1f2933", width=1.2), layer="above"))
    for sh in shapes_extra:
        fig.add_shape(**sh)
    i0 = len(fig.layout.shapes)
    fig.add_shape(**_replay_shape("x", "y domain", _week_str(last)))
    i1 = len(fig.layout.shapes)
    fig.add_shape(**_replay_shape("x2", "y2 domain", _week_str(last)))
    targets["fig-p9"] = [i0, i1]
    fig.update_xaxes(type="date", range=_range(first, last, 52))
    fig.update_yaxes(title_text="rules fired", row=1, col=1, rangemode="tozero", fixedrange=True)
    fig.update_yaxes(tickmode="array", tickvals=list(range(n)), ticktext=ylab, range=[n - 0.5, -0.5],
                     fixedrange=True, tickfont=dict(size=10), row=2, col=1)
    fig.update_layout(barmode="stack", height=240 + 16 * n + 130, template="plotly_white", hovermode="closest",
                      margin=dict(l=210, r=20, t=80, b=100),
                      legend=dict(orientation="h", y=-0.08, yanchor="top", x=0.0, font=dict(size=10),
                                  traceorder="normal"),
                      updatemenus=_range_buttons(first, last, ["xaxis", "xaxis2"]))
    for a in fig.layout.annotations:
        a.font.size = 12
    return fig


def fig_p6(d: dict, targets: dict) -> go.Figure | None:
    ri, wi = d["research"], d["watch"]
    if ri is None and wi is None:
        return None
    last = d["budget"]["as_of_date"].iloc[-1]
    first = d["budget"]["as_of_date"].iloc[0]
    lanes = ["E-mail", "Document", "Watch item", "Action item"]
    fig = go.Figure()
    symbols = {"E-mail": "square", "Document": "diamond", "Watch item": "circle", "Action item": "triangle-up"}
    pts = {ln: [] for ln in lanes}  # (week, hover, open?)
    age = lambda w: int(round((last - w).days / 7))
    if ri is not None:
        for _, r in ri.iterrows():
            ln = "E-mail" if r["item_kind"] == "email" else "Document"
            pts[ln].append((r["received_week"],
                            f"{r['item_kind']} {r['source_id']}<br>received week {_week_str(r['received_week'])}"
                            f"<br>linked items: {r['linked_item_ids'] if not _isnan(r['linked_item_ids']) else 'none'}"
                            f"<br>age {age(r['received_week'])} weeks", None, str(r["source_id"])))
    if wi is not None:
        for _, r in wi.iterrows():
            ln = "Action item" if r["item_class"] == "ACTION" else "Watch item"
            pts[ln].append((r["created_week"],
                            f"{r['item_id']}<br>class {r['item_class']}, status {r['status']}"
                            f"<br>created week {_week_str(r['created_week'])}<br>age {age(r['created_week'])} weeks",
                            r["status"] == "OPEN", str(r["item_id"])))
    bx, by_ = [], []
    for ln in ("Watch item", "Action item"):
        for w, _, op, _i in pts[ln]:
            bx += [_week_str(w), _week_str(last), None]
            by_ += [ln, ln, None]
    fig.add_trace(go.Scatter(x=bx, y=by_, mode="lines", line=dict(color="#c3cad3", width=3),
                             hoverinfo="skip", name="age (week created to last data week)"))
    for ln in lanes:
        for filled in (True, False):
            sel = [p for p in pts[ln] if (p[2] is not False if filled else p[2] is False)]
            if ln in ("E-mail", "Document") and not filled:
                continue
            if not sel:
                continue
            name = ln + (" (OPEN)" if (filled and ln.endswith("item")) else (" (not open)" if not filled else ""))
            groups: dict = {}
            for p_ in sel:  # one marker per lane, week and state; count label when more than one item
                groups.setdefault(p_[0], []).append(p_)
            gw = sorted(groups)
            gtext = [groups[w][0][1] if len(groups[w]) == 1 else
                     f"x{len(groups[w])} in week {_week_str(w)}<br>ids:<br>" + "<br>".join(sorted(q[3] for q in groups[w]))
                     for w in gw]
            fig.add_trace(go.Scatter(
                x=[_week_str(w) for w in gw], y=[ln] * len(gw), mode="markers+text", name=name,
                text=[f"x{len(groups[w])}" if len(groups[w]) > 1 else "" for w in gw], textposition="top center",
                textfont=dict(size=11, color="#3b4a5a"),
                hovertext=gtext, hovertemplate="%{hovertext}<extra></extra>",
                marker=dict(symbol=symbols[ln] if filled else symbols[ln] + "-open", size=13, color="#3b4a5a",
                            line=dict(width=2, color="#3b4a5a"))))
    targets["fig-p6"] = [0]
    fig.update_layout(
        shapes=[_replay_shape("x", "paper", _week_str(last))], height=330, template="plotly_white",
        margin=dict(l=100, r=20, t=70, b=40), hovermode="closest",
        yaxis=dict(categoryorder="array", categoryarray=lanes[::-1], fixedrange=True),
        xaxis=dict(type="date", range=_range(first, last, None)),
        legend=dict(orientation="h", y=-0.2, font=dict(size=10)),
        updatemenus=_range_buttons(first, last, ["xaxis"], active=2))
    return fig


def fig_p7(d: dict, run: dict[str, dict] | None) -> go.Figure:
    s = d["series"]
    order = _series_order(s)
    weeks = sorted(s["as_of_date"].unique())
    nweeks = len(weeks)
    by = {sid: g.set_index("as_of_date").reindex(weeks) for sid, g in s.groupby("series_id")}
    labels, vals, hover, ph_flags, stale_flags = [], [], [], [], []
    for mod, sid, ph in order:
        g = by[sid]
        since, seen = 0, False
        for real, stale in zip(g["data_basis"] == "real", g["stale"].astype(bool)):
            if real and not stale:
                since, seen = 0, True
            else:
                since += 1
        latest_stale = bool(g["stale"].astype(bool).iloc[-1])
        labels.append(f"{mod} · {sid}" + (" [PLACEHOLDER]" if ph else ""))
        if ph and not seen:
            vals.append(nweeks)
            hover.append(f"{sid} [PLACEHOLDER]<br>no real observation in {nweeks} weeks")
        else:
            vals.append(since)
            hover.append(f"{sid} [{mod}]<br>{since} weeks since last real, fresh observation"
                         + ("<br>latest week flagged stale" if latest_stale else ""))
        ph_flags.append(ph)
        stale_flags.append(latest_stale)
    two = run is not None
    fig = make_subplots(rows=2 if two else 1, cols=1, row_heights=[0.78, 0.22] if two else [1.0],
                        vertical_spacing=0.16,
                        subplot_titles=("Weeks since last real, fresh observation (per series)",
                                        "Run status per week (warehouse run_log)") if two
                        else ("Weeks since last real, fresh observation (per series)",))
    for is_ph in (False, True):
        idx = [i for i, p in enumerate(ph_flags) if p == is_ph]
        if not idx:
            continue
        fig.add_trace(go.Bar(
            orientation="h", y=[labels[i] for i in idx], x=[vals[i] for i in idx],
            text=[("never" if (is_ph and vals[i] == nweeks) else ("fresh" if vals[i] == 0 else str(vals[i]))) for i in idx],
            textposition="outside",
            hovertext=[hover[i] for i in idx], hoverinfo="text",
            name="placeholder (hatched)" if is_ph else "live",
            marker=dict(color="#7aa9d2" if not is_ph else "#9aa5b1",
                        pattern=dict(shape="/" if is_ph else "", fgcolor="#3b4a5a", bgcolor="#ffffff", size=7),
                        line=dict(width=[2 if (stale_flags[i] and not is_ph) else 0 for i in idx], color=INK))), row=1, col=1)
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=10), row=1, col=1)
    fig.update_xaxes(title_text="weeks", range=[0, nweeks * 1.1], row=1, col=1)
    if two:
        wk_s = [_week_str(w) for w in weeks]
        run_start = min(run) if run else None
        if run_start is not None:  # only weeks since run_log starts; one label instead of 200 empty cells
            wk_s = [w for w in wk_s if w >= run_start]
        buckets = {"OK": [], "DEGRADED": [], "none": []}
        for w in wk_s:
            buckets[run[w]["status"] if w in run else "none"].append(w)
        spec = {"OK": ("Run OK (solid)", dict(color="#3b4a5a")),
                "DEGRADED": ("Run degraded: a stage not OK (hatched)",
                             dict(color="#ffffff", line=dict(color="#3b4a5a", width=1),
                                  pattern=dict(shape="/", fgcolor="#3b4a5a", bgcolor="#ffffff", size=6))),
                "none": ("No run recorded (empty)", dict(color="rgba(0,0,0,0)", line=dict(color="#c3cad3", width=0.6)))}
        for key, ws in buckets.items():
            if not ws:
                continue
            ht = [(f"{w}: {run[w]['stages']} stages, {run[w]['failed_attempts']} failed attempt(s)" if w in run
                   else f"{w}: no run recorded") for w in ws]
            fig.add_trace(go.Bar(x=ws, y=[1] * len(ws), width=WEEK_MS * 0.9, name=spec[key][0], marker=spec[key][1],
                                 hovertext=ht, hoverinfo="text"), row=2, col=1)
        first, last = weeks[0], weeks[-1]
        lo = pd.Timestamp(wk_s[0]) if wk_s else first
        fig.update_xaxes(type="date", range=_range(lo, last, None), row=2, col=1)
        fig.update_yaxes(visible=False, range=[0, 1], row=2, col=1)
        if run_start is not None:
            fig.add_annotation(text=f"run_log starts {run_start}", xref="x2", yref="y2 domain", x=_week_str(lo),
                               y=1.0, xanchor="left", yanchor="bottom", showarrow=False, font=dict(size=11, color="#5b6674"))
    fig.update_layout(height=max(520, 20 * len(order) + 260), template="plotly_white", barmode="overlay",
                      margin=dict(l=210, r=60, t=50, b=30), legend=dict(orientation="h", y=-0.08, font=dict(size=10)))
    for a in fig.layout.annotations:
        a.font.size = 12
    return fig


# --------------------------------------------------------------------------
# page
# --------------------------------------------------------------------------
CSS = """
body{font-family:Segoe UI,Helvetica,Arial,sans-serif;color:#1f2933;background:#f6f7f9;margin:0;padding:0 18px 40px}
h1{font-size:22px;margin:16px 0 2px} .sub{color:#5b6674;font-size:13px;margin-bottom:12px}
.panel{background:#fff;border:1px solid #d9dee4;border-radius:6px;padding:12px 16px;margin:14px 0}
.panel h2{font-size:17px;margin:0 0 2px} .how{color:#4a5563;font-size:13px;margin:0 0 4px}
.date{color:#7a8594;font-size:12px;margin:0 0 8px}
.cells{display:flex;flex-wrap:wrap;gap:10px}
.cell{border:1px solid #d9dee4;border-left:6px solid #c8cfd8;border-radius:4px;padding:6px 12px;min-width:150px}
.cell .l{font-size:11px;color:#5b6674;text-transform:uppercase;letter-spacing:.04em}
.cell .v{font-size:22px;font-weight:600} .cell .s{font-size:12px;color:#5b6674}
.note{font-size:12px;color:#5b6674;margin:4px 0} .warn{font-size:13px;color:#7a4a12;background:#fbf3e6;padding:6px 10px;border-radius:4px}
.ctl{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:6px 0}
select,button{font-size:14px;padding:3px 8px} input[type=range]{width:420px}
table.m{border-collapse:collapse;font-size:12px;margin-top:6px} table.m td,table.m th{border:1px solid #d9dee4;padding:2px 8px;text-align:right}
.p12row{display:flex;flex-wrap:wrap;gap:12px}.p12row>div{flex:1 1 420px;min-width:380px}.p12row>div:nth-child(2){flex:2.4 1 640px}
.shadowtag{color:#5e3c99;font-size:12px}
footer{font-size:12px;color:#4a5563;margin-top:18px;line-height:1.5} footer b{color:#1f2933}
"""

JS = r"""
(function(){
var D=JSON.parse(document.getElementById('replay-data').textContent);
var T=JSON.parse(document.getElementById('replay-targets').textContent);
var SC=JSON.parse(document.getElementById('replay-scale').textContent);
function f(v,d,s){if(v===null||v===undefined)return 'n/a';var t=Number(v).toFixed(d);return (s&&v>0?'+':'')+t;}
function ar(v){if(v===null||v===undefined)return 'n/a';if(Math.abs(v)<0.05)return '\u25BA '+f(v,1,true);return (v>0?'\u25B2 ':'\u25BC ')+f(v,1,true);}
function col(v){if(v===null||v===undefined)return SC[2][1];var t=Math.min(Math.max(v/100,0),1);
 for(var i=0;i<SC.length-1;i++){var a=SC[i],b=SC[i+1];if(t<=b[0]){var u=(t-a[0])/(b[0]-a[0]),o='#';
  for(var k=1;k<7;k+=2){var x=parseInt(a[1].substr(k,2),16),y=parseInt(b[1].substr(k,2),16);var h=Math.round(x+(y-x)*u).toString(16);o+=(h.length<2?'0':'')+h;}return o;}}
 return SC[SC.length-1][1];}
function set(id,t){var e=document.getElementById(id);if(e)e.textContent=t;}
function p3t(i){var el=document.getElementById('fig-p3'); if(!el||!window.Plotly||!el.data)return; var u={};
 D.modules.forEach(function(k,j){u['annotations['+j+'].text']=D.p3head[k]+' \u00B7 '+D.p3state[k][i]+'<br>4w '+ar(D.c4m[k][i])+' \u00B7 12w '+ar(D.c12m[k][i])+(D.shadow&&D.shadow.title[k]?'<br>'+D.shadow.title[k][i]:'');}); Plotly.relayout(el,u);}
function p4t(i){var el=document.getElementById('fig-p4'); if(!el||!window.Plotly||!el.data)return; var w=D.weeks[i], ok=i>=4;
 D.modules.forEach(function(k,j){var lab=k+(D.phonly.indexOf(k)>=0?' [placeholder-only]':'');
  var now=(D.mods[k][i]===null)?null:D.mods[k][i]-D.base[i];
  var prev=(ok&&D.mods[k][i-4]!==null)?D.mods[k][i-4]-D.base[i-4]:null;
  var ht=lab+'<br>'+(ok?'4 weeks ago ('+D.weeks[i-4]+'): '+f(prev,1,true)+'<br>':'')+'now ('+w+'): '+f(now,1,true)+'<extra></extra>';
  Plotly.restyle(el,{x:[[prev,now]],y:[[lab,lab]],hovertemplate:[ht],'marker.symbol':[['circle-open','circle']]},[j]);});
 var u={}; u['annotations[0].text']='Module score minus base budget: '+w+' vs 4 weeks before ('+(ok?D.weeks[i-4]:'n/a')+')';
 u['annotations[1].text']=D.disp_title[i]; Plotly.relayout(el,u);}
function show(i){
 var w=D.weeks[i], last=(i===D.weeks.length-1);
 set('p1-base',f(D.base[i],1)); set('p1-scaled',f(D.scaled[i],1)); set('p1-regime',D.regime[i]===null?'n/a':D.regime[i]);
 set('p1-conf',f(D.conf[i],0)); set('p1-c1',ar(D.c1[i])); set('p1-c4',ar(D.c4[i]));
 set('p1-base-ago1',i>=1?f(D.base[i-1],1):'n/a'); set('p1-base-ago4',i>=4?f(D.base[i-4],1):'n/a');
 set('p1-livecount','Live '+D.live[i]+'/'+D.total[i]+' \u00B7 Placeholder '+(D.total[i]-D.live[i])+'/'+D.total[i]);
 set('p1-phmod',D.phmod[i]+' of '+D.nmod[i]+' modules placeholder-only'+(D.phnames[i].length?' ('+D.phnames[i].join(', ')+')':''));
 set('p1-scaledsub',D.scalesub[i]); set('p1-drivers',D.drivers[i]); set('p1-rules',D.rules_line[i]);
 set('p1-open',String(D.open[i])); set('p1-week',w);
 if(D.shadow)set('p1-shadow',D.shadow.line[i]);
 var ae=document.getElementById('p1-artefact'); if(ae&&D.artefact){ae.textContent=D.artefact[i]; ae.style.display=D.artefact[i]?'':'none';}
 var bc=document.getElementById('p1-basecell'); if(bc)bc.style.borderLeftColor=col(D.base[i]);
 var sc=document.getElementById('p1-scaledcell'); if(sc)sc.style.borderLeftColor=col(D.scaled[i]);
 var st=D.stored[i]; var msg=last?'Latest week.':'Replaying a past week.';
 if(st){msg+=' Stored value differs from recomputed for this week: scaled budget stored '+f(st.stored_scaled,2)+' | recomputed '+f(st.computed_scaled,2)+'; confidence stored '+f(st.stored_conf,1)+' | recomputed '+f(st.computed_conf,1)+'. Panels show the recomputed value.';}
 set('p8-status','Week '+w+'. '+msg);
 var tb=document.getElementById('p8-mods'); if(tb){var h='<tr><th>Module</th><th>Score</th></tr>';
  D.modules.forEach(function(k){h+='<tr><td style="text-align:left">'+k+(D.phonly.indexOf(k)>=0?' [placeholder-only]':'')+'</td><td>'+f(D.mods[k][i],1)+'</td></tr>';});tb.innerHTML=h;}
 p3t(i); p4t(i); if(window.ipos_p11_week)window.ipos_p11_week(w); if(window.ipos_p12_week)window.ipos_p12_week(w);
 document.getElementById('p8-select').value=String(i); document.getElementById('p8-slider').value=String(i);
 Object.keys(T).forEach(function(id){var el=document.getElementById(id); if(!el||!window.Plotly||!el.data)return;
  var u={}; T[id].forEach(function(ix){u['shapes['+ix+'].x0']=w;u['shapes['+ix+'].x1']=w;}); Plotly.relayout(el,u);});
}
var sel=document.getElementById('p8-select'), sl=document.getElementById('p8-slider');
D.weeks.forEach(function(w,i){var o=document.createElement('option');o.value=String(i);o.textContent=w;sel.appendChild(o);});
sl.max=String(D.weeks.length-1);
sel.addEventListener('change',function(){show(parseInt(sel.value,10));});
sl.addEventListener('input',function(){show(parseInt(sl.value,10));});
document.getElementById('p8-prev').addEventListener('click',function(){var i=parseInt(sel.value,10);if(i>0)show(i-1);});
document.getElementById('p8-next').addEventListener('click',function(){var i=parseInt(sel.value,10);if(i<D.weeks.length-1)show(i+1);});
document.getElementById('p8-latest').addEventListener('click',function(){show(D.weeks.length-1);});
window.ipos_show_week=function(w){var i=D.weeks.indexOf(w);if(i>=0)show(i);};
sel.value=String(D.weeks.length-1); sl.value=String(D.weeks.length-1);
})();
"""

JS_P11 = r"""
(function(){
var el=document.getElementById('fig-p11'), raw=document.getElementById('p11-data'); if(!el||!raw)return;
var P=JSON.parse(raw.textContent), SC=JSON.parse(document.getElementById('replay-scale').textContent);
var W=P.weeks, N=W.length, byId={}, cur=null, rangeW=260, replayWeek=P.latest;
P.series.forEach(function(s){byId[s.id]=s;});
function col(v){if(v===null||v===undefined)return SC[2][1];var t=Math.min(Math.max(v/100,0),1);
 for(var i=0;i<SC.length-1;i++){var a=SC[i],b=SC[i+1];if(t<=b[0]){var u=(t-a[0])/(b[0]-a[0]),o='#';
  for(var k=1;k<7;k+=2){var x=parseInt(a[1].substr(k,2),16),y=parseInt(b[1].substr(k,2),16);var h=Math.round(x+(y-x)*u).toString(16);o+=(h.length<2?'0':'')+h;}return o;}}
 return SC[SC.length-1][1];}
function sig(v,sg){if(v===null||v===undefined)return 'n/a';var x=Number(Number(v).toPrecision(4));return (sg&&x>0?'+':'')+String(x);}
function at(a,i0,i){var j=i-i0;return (j>=0&&j<a.length)?a[j]:null;}
function chg(v1,v0,unit){if(v1===null||v0===null)return 'n/a';var t=sig(v1-v0,true);
 if(unit!=='pct'&&v0>0)t+=' ('+(((v1/v0-1)*100>=0)?'+':'')+((v1/v0-1)*100).toFixed(1)+'%)';return t;}
function lastIdx(s){for(var i=N-1;i>=0;i--){if(at(s.v,s.i0,i)!==null||at(s.s,s.i0,i)!==null)return i;}return N-1;}
function title(s){var li=lastIdx(s),v=at(s.v,s.i0,li),sc=at(s.s,s.i0,li);
 var t=s.id+' \u00B7 '+s.name+' | unit: '+s.unit+' | module: '+s.module+' | scoring: '+s.method+' | higher is better: '+(s.hib===null?'n/a':(s.hib?'yes':'no'))+'\n'+
  'Latest ('+W[li]+'): '+(s.ph?'stand-in ':'')+'value '+sig(v)+' \u00B7 score '+(sc===null?'n/a':sc.toFixed(1))+' \u00B7 4-week change '+chg(v,at(s.v,s.i0,li-4),s.unit)+' \u00B7 52-week change '+chg(v,at(s.v,s.i0,li-52),s.unit);
 if(s.ph){t+='\n[PLACEHOLDER] stand-in value above is frozen';
  var sj=-1; if(s.sh){for(var q=li;q>=0;q--){if(at(s.sh,s.i0,q)!==null){sj=q;break;}}}
  if(sj>=0)t+='; '+P.shadow_value_label+': '+sig(at(s.sh,s.i0,sj))+' on '+W[sj];}
 return t;}
function day(w,k){var d=new Date(w+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+k);return d.toISOString().slice(0,10);}
function xr(){var st=(rangeW>0)?Math.max(0,N-1-rangeW):0;return [day(W[st],-4),day(W[N-1],4)];}
function yr(s){var st=(rangeW>0)?Math.max(0,N-1-rangeW):0,lo=Infinity,hi=-Infinity;
 [s.v,s.sh||[]].forEach(function(a){a.forEach(function(x,j){if(x!==null&&s.i0+j>=st){if(x<lo)lo=x;if(x>hi)hi=x;}});});
 if(lo===Infinity)return null;var p=(hi-lo)*0.06||Math.abs(hi)*0.02||1;return [lo-p,hi+p];}
function replayTxt(){var s=cur,i=W.indexOf(replayWeek);if(i<0)return '';
 var v=at(s.v,s.i0,i),sc=at(s.s,s.i0,i);return (replayWeek===P.latest?'Latest week ':'Replay week ')+replayWeek+': value '+sig(v)+' \u00B7 score '+(sc===null?'n/a':sc.toFixed(1))+(s.ph?' ([PLACEHOLDER] stand-in)':'');}
function ranges(){var r=xr(),u={'xaxis.range':r,'xaxis2.range':r},y=cur&&yr(cur);
 if(y){u['yaxis.range']=y;}Plotly.relayout(el,u);}
function draw(){var s=cur,xs=W.slice(s.i0),hasSh=!!s.sh;
 Plotly.restyle(el,{x:[xs],y:[s.v],name:[s.ph?'[PLACEHOLDER] stand-in data':'raw value ('+s.unit+')'],'line.color':[s.ph?'#7f8793':'#1f2933'],'line.dash':[s.ph?'dash':'solid']},[1]);
 Plotly.restyle(el,{x:[xs],y:[s.sh||[]],visible:[hasSh]},[2]);
 Plotly.restyle(el,{x:[xs],y:[s.s],'marker.color':[s.s.map(col)],opacity:[s.ph?0.45:1]},[3]);
 Plotly.restyle(el,{visible:[s.ph]},[0]);
 Plotly.relayout(el,{'yaxis.title.text':s.unit});
 var sn=document.getElementById('p11-shadow-note');if(sn)sn.style.display=hasSh?'':'none';
 ranges();
 var t=document.getElementById('p11-title');if(t)t.textContent=title(s);
 var r=document.getElementById('p11-replay');if(r)r.textContent=replayTxt();}
var sel=document.getElementById('p11-select');
cur=byId[P.default]||P.series[0];
if(sel){sel.value=cur.id;sel.addEventListener('change',function(){cur=byId[sel.value];draw();});}
var btns=document.querySelectorAll('#p11-ranges button');
Array.prototype.forEach.call(btns,function(b){b.addEventListener('click',function(){rangeW=parseInt(b.getAttribute('data-w'),10);
 Array.prototype.forEach.call(btns,function(o){o.style.fontWeight=(o===b)?'700':'400';});ranges();});});
window.ipos_p11_week=function(w){replayWeek=w;var r=document.getElementById('p11-replay');if(r&&cur)r.textContent=replayTxt();};
var r0=document.getElementById('p11-replay');if(r0&&cur)r0.textContent=replayTxt();
Array.prototype.forEach.call(btns,function(o){if(o.getAttribute('data-w')==='260')o.style.fontWeight='700';});
ranges();
})();
"""


JS_P12 = r"""
(function(){
var raw=document.getElementById('p12-data'); if(!raw)return;
var P=JSON.parse(raw.textContent), st={shadow:false,win:'26',ref:'base_budget',replay:null};
function ax(v){return v.n_excluded?' '+v.n_excluded+' artefact weeks excluded (holiday Fridays with stale-vintage data, and the week after each; their weekly changes are left out).':'';}
var SH=' (shadow, not used)', RN=P.ref_labels;
st.ref=P.default_ref;
function el(id){return document.getElementById(id);}
function set(id,t){var e=el(id);if(e)e.textContent=t;}
function V(){return (st.shadow&&P.shadow)?P.shadow:P['default'];}
function sg(x,d){return (x>=0?'+':'')+x.toFixed(d);}
function ok(id){var e=el(id);return e&&window.Plotly&&e.data;}
function render(){
 var v=V(), n=v.modules.length, sh=!!(st.shadow&&P.shadow), wk=st.replay||v.last_week;
 var lab=function(k){return (sh&&P.excluded.indexOf(k)>=0)?k+SH:k;}, labs=v.modules.map(lab);
 var idx=v.weeks.indexOf(wk), flat=idx>=0?v.corr[st.win][idx]:null, z=[], i;
 for(i=0;i<n;i++){z.push(flat?flat.slice(i*n,(i+1)*n):new Array(n).fill(null));}
 var tag=(wk===v.last_week)?'latest week':'replay week', t;
 var nu=(idx>=0&&v.n_used&&v.n_used[st.win][idx]!==null)?v.n_used[st.win][idx]:st.win;
 if(flat)t=st.win+'-week window ending '+wk+' ('+tag+'): correlation of the last '+st.win+' weekly changes of module scores ('+nu+' weeks used). ';
 else if(idx<0)t='No data for the replay week '+wk+' in this variant (it covers '+v.first_week+' to '+v.last_week+', '+v.n_weeks+' weeks). ';
 else t='Not enough weeks yet before '+wk+': a '+st.win+'-week window needs '+st.win+' weekly changes (data starts '+v.first_week+'). ';
 t+=(sh?'Shadow, not used: all '+n+' modules from real FRED data, '+v.n_weeks+' weeks in all.':'Live modules only ('+n+'; left out as placeholder-only: '+(P.excluded.join(', ')||'none')+').')+ax(v);
 set('p12-corr-note',t); set('p12-badge',sh?'SHADOW: real FRED data (history_real), not used':'');
 if(ok('fig-p12-corr')){Plotly.restyle('fig-p12-corr',{x:[labs],y:[labs],z:[z]},[0]);
  Plotly.relayout('fig-p12-corr',{'margin.l':sh?200:110,'margin.b':sh?170:80});}
 var L=v.leadlag[st.ref]; set('p12-verdict',(v.verdict&&v.verdict[st.ref])||'');
 if(L&&ok('fig-p12-lag')){Plotly.restyle('fig-p12-lag',{x:[v.lags],y:[labs],z:[L.z],text:[L.n.map(function(r){return r.map(function(c){return c+' weeks used';});})]},[0]);
  Plotly.relayout('fig-p12-lag',{'margin.l':sh?200:110});}
 set('p12-guide','Reading guide: a peak at lag +k means this area moved k weeks before the '+RN[st.ref]+' in this sample.');
 set('p12-lag-note','Full window '+v.first_week+' to '+v.last_week+': '+v.n_changes+' weekly changes of module scores against the weekly change of the '+RN[st.ref]+(sh?' (shadow, not used)':'')+'. Weeks used per lag are in the hover.'+ax(v));
 var pk=(v.peaks[st.ref]||[]).map(function(r){var s=r.module+' lag '+sg(r.lag,0)+' (r '+sg(r.corr,2)+', '+r.n+' weeks)';
  if(r.lag===0&&r.lag_nonzero!==null)s+=', away from lag 0: lag '+sg(r.lag_nonzero,0)+' (r '+sg(r.corr_nonzero,2)+')';return s;});
 var ch=v.n_changes>0?(2/Math.sqrt(v.n_changes)).toFixed(2):'n/a';
 set('p12-peaks','Strongest relation per area, full window '+v.first_week+' to '+v.last_week+' ('+v.n_changes+' weekly changes): '+pk.join('; ')+'. At this n, correlations between -'+ch+' and +'+ch+' are within what chance produces. '+(st.ref==='SPX_score'?'Lag 0 is partly built in: the base budget is the mean of the module scores; EquityRisk contains the SPX score.':(st.ref==='live_only_budget'?'Lag 0 is partly built in: the live-modules budget is built from the same module scores.':'Lag 0 is partly built in: the base budget is the mean of the module scores.')));
 var tp=idx>=0?v.top[idx]:[];
 set('p12-div-note',idx<0?'No data for the replay week '+wk+' in this variant.':'Week '+wk+': the '+tp.length+' inputs furthest from their own module score (input score minus module score, points); considered: '+(sh?'all '+v.n_inputs+' inputs, real FRED shadow, not used':v.n_inputs+' live inputs of live modules; placeholder inputs left out')+'.');
 if(ok('fig-p12-div')){Plotly.restyle('fig-p12-div',{x:[tp.map(function(r){return r[1];})],y:[tp.map(function(r){return r[0]+' ('+r[2]+')';})],
  'marker.color':[tp.map(function(r){return r[1]>=0?'#1f5a96':'#9a4a0a';})]},[0]);}
}
var w=el('p12-window'),r=el('p12-ref'),s=el('p12-shadow');
if(w)w.addEventListener('change',function(){st.win=w.value;render();});
if(r)r.addEventListener('change',function(){st.ref=r.value;render();});
if(s)s.addEventListener('change',function(){st.shadow=s.checked;render();});
window.ipos_p12_week=function(wk){st.replay=wk;render();};
['fig-p12-corr','fig-p12-lag','fig-p12-div'].forEach(function(id){if(ok(id))Plotly.Plots.resize(el(id));});  /* figures were drawn before their flex column had its final width */
})();
"""


JS_MARKER_CLICK = r"""(function(){var el=document.getElementById('fig-p3');if(!el||!el.on)return;
el.on('plotly_click',function(d){var p=d.points&&d.points[0];if(p&&typeof p.customdata==='string'&&p.customdata)window.open(p.customdata,'_blank');});})();"""


NAV_LINKS = [("t-summary", "Verdict"), ("t-changed", "What changed"), ("t-macro", "Macro areas"), ("t-sectors", "Sectors"), ("t-research", "Research"),
             ("t-holdings", "Holdings"), ("p2", "Budget history"), ("p3", "Area charts"), ("p7", "Data trust")]
CSS_NAV = ".stickynav{position:sticky;top:0;z-index:10;background:#f6f7f9;border-bottom:1px solid #d9dee4;padding:6px 0;margin:4px 0 8px;display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px}.stickynav a{color:#1f5a96;text-decoration:none}.stickynav a:hover{text-decoration:underline}"


def _start_href(out: Path) -> str | None:
    """Relative link from the page to data/exports/index.html (the start page), None when it cannot be expressed."""
    try:
        return os.path.relpath(REPO_ROOT / "data" / "exports" / "index.html", Path(out).resolve().parent).replace("\\", "/")
    except ValueError:
        return None


def _panel(pid: str, title: str, how: str, data_date: str, body: str) -> str:
    return (f'<section class="panel" id="{pid}"><h2 title="internal panel id {pid.upper()}">{_esc(title)}</h2>'
            f'<p class="how"><b>How to read:</b> {how}</p><p class="date">Data date: {_esc(data_date)}</p>{body}</section>')


def _cell(cid: str, label: str, value: str, sub: str = "", color: str | None = None, vid: str | None = None,
          sub_id: str | None = None) -> str:
    style = f' style="border-left-color:{color}"' if color else ""
    sid = f' id="{sub_id}"' if sub_id else ""
    return (f'<div class="cell" id="{cid}"{style}><div class="l">{_esc(label)}</div>'
            f'<div class="v" id="{vid or cid + "-v"}">{_esc(value)}</div><div class="s"{sid}>{sub}</div></div>')


def build_dashboard(history_dir, out_path, db_path=None, real_dir=DEFAULT_REAL, shadow_db_path=None,
                    markers_path=mkr.DEFAULT_PATH, plotly: str = "file") -> Path:
    """Build the single-file operator dashboard. Returns ``out_path``.

    ``real_dir`` holds the MA-19 real-data shadow (``compare.csv``); absent -> one line "No real-data shadow found".
    ``db_path`` (warehouse, read-only) also feeds the P11 raw values; ``shadow_db_path`` (shadow warehouse, read-only)
    adds the real FRED line for the placeholder series in P11.
    """
    global SHORT_WINDOW_END
    prev_cut = SHORT_WINDOW_END  # the cut computed from data holds for this build only
    d = load_history(Path(history_dir))
    b, m, s, r = d["budget"], d["module"], d["series"], d["regime"]
    man = d["manifest"]
    diff = stored_differs(man, b, r)
    shadow = load_real_shadow(real_dir)
    if shadow is not None and not (s[s["as_of_date"] == s["as_of_date"].max()]["data_basis"] != "real").any():
        shadow = None  # no placeholder input left in the newest week: the real-data shadow is obsolete and is not drawn
    real_frames = rel.load_frames(real_dir) if real_dir is not None else None
    cut = short_window_end(real_frames["series"]) if real_frames is not None else None
    if cut is not None:  # RM-16 / MA-26 F4: first week with 52 HY_OAS observations, from data
        SHORT_WINDOW_END = cut
    art_weeks, art_note = rel.detect_artefact_weeks(Path(db_path) if db_path is not None else None)
    art_skipped = art_note if (not art_weeks and "skipped" in art_note) else ""
    weekly = build_weekly(d, diff, shadow, art_weeks)
    n = len(weekly["weeks"])
    li = n - 1
    last_week = weekly["weeks"][li]
    first_week = weekly["weeks"][0]
    targets: dict[str, list[int]] = {}
    run, run_note = load_run_status(Path(db_path) if db_path is not None else None)

    f2 = fig_p2(d, diff, targets, shadow, art_weeks)
    mk = mkr.load(Path(markers_path) if markers_path else None, Path(out_path).resolve().parent, REPO_ROOT)
    f3 = fig_p3(d, targets, shadow, art_weeks, mk)
    try:  # P0: the trend panel (state, direction, history, sectors, research markers); a failure is shown, never hidden
        p0 = trends.load_section(history_dir, db_path, markers_path, Path(out_path).resolve().parent)
        p0_html = _panel("p0", "What is favorable, what is not, and which way is it moving?", p0["how"], p0["data_date"], p0["body"])
        p0_css, p0_js, p0_source = p0["css"], f"<script>{p0['js']}</script>", p0["source"]
    except Exception as exc:  # noqa: BLE001 - e.g. warehouse locked by a pipeline run
        p0_html = _panel("p0", "What is favorable, what is not, and which way is it moving?", "", "n/a",
                         f'<p class="warn">Trend panel not built: {_esc(exc)}</p>')
        p0_css, p0_js, p0_source = "", "", "not built"
    f4 = fig_p4(d)
    p12 = rel.panel_payload({"module": m, "budget": b, "series": s}, real_frames, art_weeks)
    n_ph_mod = len(p12["excluded"])
    p12["ref_labels"] = {k: (v.replace("the placeholder-only modules", f"the {n_ph_mod} placeholder-only modules") if n_ph_mod else v)
                         for k, v in P12_REFS.items()}
    p12["artefact_note"] = art_skipped
    p12_json = json.dumps(p12, allow_nan=False, separators=(",", ":"))
    f12c, f12l, f12d = fig_p12_corr(p12), fig_p12_lag(p12), fig_p12_div(p12)
    f5 = fig_p5(d, targets)
    f6 = fig_p6(d, targets)
    f7 = fig_p7(d, run)
    f9 = fig_p9(d, targets)
    f10 = fig_p10(shadow) if shadow is not None else None
    ph_ids = {sid for _, sid, ph in _series_order(s) if ph}
    p11 = None
    for wk_arg in (None, 260):  # all weeks while the JSON stays small, else 260 weeks
        idx = load_index_values(db_path, shadow_db_path, wk_arg, ph_ids)
        p11 = p11_data(d, idx, wk_arg)
        p11_json = json.dumps(p11, allow_nan=False, separators=(",", ":"))
        if len(p11_json) <= P11_ALL_MAX_BYTES:
            break
    f11 = fig_p11(p11, targets, art_weeks)
    art_hatch = " Thin hatched columns = weeks with stale-vintage data (holiday Friday); hover for the note." if art_weeks else ""

    # P1 ------------------------------------------------------------------
    def ago(k):
        return _num(weekly["base"][li - k], 1) if li >= k else "n/a"
    ph_series = [sid for _, sid, ph in _series_order(s) if ph]
    n_series = weekly["total"][li]
    p1 = '<div class="cells">' + "".join([
        _cell("p1-basecell", "Base budget", _num(weekly["base"][li]),
              f'1w ago <span id="p1-base-ago1">{ago(1)}</span> · 4w ago <span id="p1-base-ago4">{ago(4)}</span>',
              _scale_color(weekly["base"][li]), vid="p1-base"),
        _cell("p1-scaledcell", "Scaled budget (x regime scaler)", _num(weekly["scaled"][li]), weekly["scalesub"][li],
              _scale_color(weekly["scaled"][li]), vid="p1-scaled", sub_id="p1-scaledsub"),
        _cell("p1-regimecell", "Regime", str(weekly["regime"][li]), "", None, vid="p1-regime"),
        _cell("p1-confcell", "Confidence (0-100)", _num(weekly["conf"][li], 0), "", None, vid="p1-conf"),
        _cell("p1-c1cell", "Change 1 week", _arrow(weekly["c1"][li]), "base budget points", None, vid="p1-c1"),
        _cell("p1-c4cell", "Change 4 weeks", _arrow(weekly["c4"][li]), "base budget points", None, vid="p1-c4"),
        _cell("p1-opencell", "Research items open",
              str(weekly["open"][li]) if d["watch"] is not None else "n/a", "current status, created by this week",
              None, vid="p1-open"),
        _cell("p1-weekcell", "Last data week", last_week, "", None, vid="p1-week"),
    ]) + "</div>"
    p1 += (f'<p class="note"><b id="p1-livecount">Live {weekly["live"][li]}/{n_series} · Placeholder '
           f'{n_series - weekly["live"][li]}/{n_series}</b> &nbsp;|&nbsp; <b id="p1-phmod">{weekly["phmod"][li]} of '
           f'{weekly["nmod"][li]} modules placeholder-only'
           + (f' ({_esc(", ".join(weekly["phnames"][li]))})' if weekly["phnames"][li] else "") +
           f'</b> &nbsp;|&nbsp; placeholder series: {_esc(", ".join(ph_series))}</p>'
           f'<p class="note" id="p1-drivers">{_esc(weekly["drivers"][li])}</p>'
           f'<p class="note" id="p1-rules">{_esc(weekly["rules_line"][li])}</p>')
    p1 += (f'<p class="warn" id="p1-artefact"{"" if weekly["artefact"][li] else " style=display:none"}>'
           f'{_esc(weekly["artefact"][li])}</p>')
    p1 += (f'<p class="note" id="p1-shadow">{_esc(weekly["shadow"]["line"][li])}</p>' if shadow is not None
           else f'<p class="note" id="p1-shadow">{SHADOW_NONE}</p>')

    # P6 ------------------------------------------------------------------
    if f6 is None:
        p6body = '<p class="warn">No research layer found: run python -I -m ipos.history.research</p>'
    else:
        ri, wi = d["research"], d["watch"]
        ne = int((ri["item_kind"] == "email").sum()) if ri is not None else 0
        nd = int((ri["item_kind"] == "document").sum()) if ri is not None else 0
        ni = len(wi) if wi is not None else 0
        p6body = (f'<p class="note">Only {ne} e-mail{"" if ne == 1 else "s"}, {nd} document{"" if nd == 1 else "s"} and {ni} watch/action item{"" if ni == 1 else "s"} exist, so this lane is '
                  f'sparse by fact. Markers show ids, class, status and dates only; no e-mail or document text. '
                  f'Status is the latest stored status; past weeks are not reconstructed.</p>' + _fig_html(f6, "fig-p6"))

    # P7 ------------------------------------------------------------------
    p7body = f'<p class="note">{_esc(run_note)}.</p>' + _fig_html(f7, "fig-p7")

    # P9 ------------------------------------------------------------------
    if f9 is None:
        p9body = ('<p class="warn">No rules history found (rules_weekly.csv, rule_hits_history.csv): '
                  'run python -I -m ipos.history.rules</p>')
    else:
        rv = rules_view(d)
        p9body = (f'<p class="note"><b>{rv["n_rules"]} rules, {rv["n_not_eval"]} cannot run on today\'s inputs; rules do not '
                  f'change any number on this page (decision D2 open).</b> Market hits = fired minus data gap. '
                  f'Information only.</p>' + _fig_html(f9, "fig-p9"))

    body = [p0_html]
    body.append(_panel("p1", "How much risk does the model allow this week, and how sure is it?",
                       "Left colour edge = budget on one scale (blue supportive, slate neutral, brown adverse). "
                       "Arrows show the change in base budget points. Scaled = base x regime scaler. "
                       "Third line: the biggest module pushes up and down and the budget from live inputs only."
                       + (" Last line: the same week recomputed with real FRED data for the placeholders "
                          "(shadow, not used; it changes nothing above)." if shadow is not None else ""),
                       last_week, p1))
    body.append(_panel(
        "p2", "Where is the risk budget, and which modules push it up or down?",
        "Black line = base budget; dashed grey = base x regime scaler; thin dotted blue = overall confidence (right axis). "
        "Coloured bars stack module contributions around 50 (sum = base - 50); [placeholder-only] modules have no live input. "
        "Background = regime (CHOPPY = darker grey). Hollow circle = week where the stored value differs from the "
        "recomputed one (hover). Light ribbon 40-60 = D3 default, not decided. Buttons set the range."
        + art_hatch
        + (f" Dotted purple lines = base and scaled budget recomputed with real FRED data for the placeholders "
           f"({SHADOW_LEG}; they replace nothing); lighter = {SHADOW_SHORT}." if shadow is not None else ""),
        last_week, _artefact_warn(art_weeks) + _fig_html(f2, "fig-p2")))
    body.append(_panel(
        "p3", "Is each area improving or worsening, and how fast?",
        "One 0-100 scale for all eight modules, 52 weeks by default. Dashed line + [placeholder-only] = module without a "
        "live input. Dotted black = score from live inputs only, where it differs. Titles show the change as of the "
        "selected week (latest by default). Light ribbon 40-60 = D3 default, not decided."
        + art_hatch
        + (f" Dotted purple line + title line \"real-data shadow\" (five modules): score recomputed with real FRED data "
           f"({SHADOW_LEG}); lighter = {SHADOW_SHORT}." if shadow is not None else ""),
        last_week, _artefact_warn(art_weeks) + _fig_html(f3, "fig-p3")))
    body.append(_panel(
        "p4", "Do the areas agree or diverge?",
        "Left: how far each module sits above (right) or below (left) the base budget; hollow = 4 weeks ago, filled = now. "
        "Right: dispersion = spread of the module scores (title: this week against all weeks); confidence = overall confidence. "
        "Latest week shown by default; the replay selector moves it.",
        last_week, _fig_html(f4, "fig-p4")))
    pv = p12["default"]
    refopts = "".join(f'<option value="{k}">{_esc(v)}</option>' for k, v in p12["ref_labels"].items())
    dref = p12["default_ref"]
    p12body = (
        '<div class="ctl"><label for="p12-window"><b>Window</b></label><select id="p12-window">'
        '<option value="26">26 weeks</option><option value="52">52 weeks</option></select>'
        f'<label for="p12-ref"><b>Compare with</b></label><select id="p12-ref">{refopts}</select>'
        f'<label><input type="checkbox" id="p12-shadow"{"" if p12["shadow"] else " disabled"}> include placeholder-only modules '
        f'(real FRED shadow, not used)</label> <b class="shadowtag" id="p12-badge"></b></div>'
        + (f'<p class="warn">{_esc(art_skipped)} Correlations include any stale-vintage holiday weeks.</p>' if art_skipped else "")
        + ("" if p12["shadow"] else f'<p class="note">No real FRED shadow history found (history_real); '
           f'the placeholder-only modules ({_esc(", ".join(p12["excluded"]))}) stay out.</p>')
        + '<div class="p12row"><div>'
        f'<p class="note" id="p12-corr-note">{_esc(p12_corr_text(pv, "26", None, p12["excluded"], False))}</p>'
        + _fig_html(f12c, "fig-p12-corr") + '</div><div>'
        f'<p class="note" id="p12-verdict" style="font-size:13px;color:#1f2933"><b>{_esc(pv["verdict"].get(dref, ""))}</b></p>'
        f'<p class="note" id="p12-lag-note">Full window {pv["first_week"]} to {pv["last_week"]}: {pv["n_changes"]} weekly changes of '
        f'module scores against the weekly change of the {_esc(p12["ref_labels"][dref])}. Weeks used per lag are in the hover.'
        f'{_esc(p12_artefact_text(pv))}</p>'
        + _fig_html(f12l, "fig-p12-lag") +
        f'<p class="note" id="p12-guide">Reading guide: a peak at lag +k means this area moved k weeks before the {_esc(p12["ref_labels"][dref])} in this sample.</p>'
        '</div></div>'
        f'<p class="note" id="p12-peaks">{_esc(p12_peaks_text(pv, dref))}</p>'
        f'<p class="note" id="p12-div-note">{_esc(p12_div_text(pv, None, False))}</p>'
        + _fig_html(f12d, "fig-p12-div")
        + f'<script id="p12-data" type="application/json">{p12_json}</script>')
    body.append(_panel(
        "p12", "Which areas move together, and which moved first?",
        "Description of the past only. Left: how closely the weekly changes of two modules moved together over the "
        "window (blue = same direction, brown = opposite; 26 or 52 weeks; the replay selector (P8) moves the week). Right: each "
        "module's weekly change at week t against the reference's weekly change at week t+k; a peak at lag +k means the area moved "
        "k weeks before the reference in this sample, a peak at lag 0 means the same week. Below: the four inputs furthest from "
        "their module in the selected week. Placeholder-only modules use stand-in data and stay out unless the shadow box is ticked "
        "(real FRED data, 156 weeks, not used)."
        + (" Holiday-Friday weeks with stale-vintage data, and the week after each, are left out of both views until the upstream fix lands."
           if art_weeks else ""),
        f"{pv['first_week']} to {pv['last_week']}, {pv['n_weeks']} weeks"
        + (f" (real FRED shadow, not used: {p12['shadow']['first_week']} to {p12['shadow']['last_week']}, {p12['shadow']['n_weeks']} weeks)"
           if p12["shadow"] else ""), p12body))
    body.append(_panel(
        "p5", "What is each of the 22 inputs saying, week by week?",
        "Rows grouped by module; colour = score 0-100 (brown adverse, slate neutral, blue supportive). Hatched, faded rows "
        "marked [PLACEHOLDER] hold frozen stand-in data. Drag the slider below the chart to widen from 52 weeks to all.",
        last_week, _fig_html(f5, "fig-p5")))
    dflt = next((x for x in p11["series"] if x["id"] == p11["default"]), None)
    opts = []
    for mod in dict.fromkeys(x["module"] for x in p11["series"]):
        opts.append(f'<optgroup label="{_esc(mod)}">' + "".join(
            f'<option value="{_esc(x["id"])}"{" selected" if x["id"] == p11["default"] else ""}>{_esc(x["id"])} · '
            f'{_esc(x["name"])}{" [PLACEHOLDER]" if x["ph"] else ""}</option>'
            for x in p11["series"] if x["module"] == mod) + "</optgroup>")
    rbtn = "".join(f'<button type="button" data-w="{w}">{"all" if w == 0 else f"{w}w"}</button>' for w in p11["ranges"])
    p11body = (f'<div class="ctl"><label for="p11-select"><b>Index</b></label><select id="p11-select">{"".join(opts)}</select>'
               f'<span id="p11-ranges">{rbtn}</span></div>'
               f'<p class="note" id="p11-title" style="white-space:pre-line;font-size:13px;color:#1f2933">'
               f'{_esc(p11_title(p11, dflt)) if dflt else ""}</p>'
               f'<p class="note" id="p11-replay"></p>'
               + (f'<p class="warn">{_esc(p11["note"])}</p>' if p11["note"] else "")
               + (f'<p class="note" id="p11-shadow-note"{"" if dflt and dflt["sh"] else " style=display:none"}>Purple dotted line = '
                  f'{SHADOW_TAG}: real FRED data for a placeholder series; it replaces nothing.</p>' if p11["has_shadow"] else "")
               + _artefact_warn(art_weeks)
               + _fig_html(f11, "fig-p11")
               + f'<script id="p11-data" type="application/json">{p11_json}</script>')
    body.append(_panel(
        "p11", "How has one index moved, and what is its score made of?",
        "Pick an index; the page swaps its data without redrawing. Top: the weekly raw value in its registry unit. Bottom: the 0-100 score "
        "(markers on the same diverging scale as P5: brown adverse, slate neutral, blue supportive); light ribbon 40-60 = D3 default, not "
        "decided. A [PLACEHOLDER] series is drawn grey, dashed and hatched as [PLACEHOLDER] stand-in data"
        + (f"; the purple dotted line beside it is {SHADOW_TAG}" if p11["has_shadow"] else "") +
        ". Buttons set the range (52, 156, 260 weeks" + (", all" if 0 in p11["ranges"] else "") + "). The black marker follows the "
        "replay week (P8). Changes are in the raw unit and as percent of the earlier value." + art_hatch,
        last_week, p11body))
    body.append(_panel("p6", "What research and watch items exist, and how old are they?",
                       "Each marker is one dated item on the same time axis. Filled = status OPEN; grey bar = age. "
                       "Shape = item type, not a score. \"x2\" = two items in the same lane and week (hover lists their ids).", last_week, p6body))
    body.append(_panel(
        "p7", "Can I trust this week's data?",
        "Top: weeks since each series had a real, fresh observation (hatched = placeholder: never real; outline = flagged "
        "stale in the latest week; \"fresh\" = 0 weeks). Bottom: one cell per week since run_log starts, solid = run OK, "
        "hatched = a stage not OK, empty = no run that week.",
        last_week, p7body))
    p8 = ('<div class="ctl"><button id="p8-prev" type="button">&#9664; previous week</button>'
          '<select id="p8-select"></select><button id="p8-next" type="button">next week &#9654;</button>'
          '<input id="p8-slider" type="range" min="0" max="0" step="1" value="0">'
          '<button id="p8-latest" type="button">latest</button></div>'
          f'<p class="note" id="p8-status">Week {last_week}. Latest week.</p>'
          '<table class="m" id="p8-mods"><tr><th>Module</th><th>Score</th></tr>' +
          "".join(f'<tr><td style="text-align:left">{_esc(k)}{PH_TAG if k in weekly["phonly"] else ""}</td>'
                  f'<td>{_num(weekly["mods"][k][li], 1)}</td></tr>'
                  for k in weekly["modules"]) + "</table>")
    body.append(_panel("p8", "What did this look like in an earlier week?",
                       "Pick a week. A black vertical marker moves across P2, P3, P5, P6, P9 and P11; the numbers in P1, the "
                       "P3 panel titles, the P4 lollipop and the table update to that week. Numbers only; nothing is "
                       "recomputed in the browser.", f"{first_week} to {last_week}, {n} weeks", p8))
    body.append(_panel(
        "p9", "Which playbook rules fired, week by week? (shadow only, not used in the budget)",
        "Top: rules fired per week, dark = on live inputs only, hatched = reads placeholder data, light grey = data gap "
        "(a data-availability check, not a market signal). Bottom: one row per rule that fired at least once, grouped by "
        "bucket (A, C, D, U); a filled cell = fired that week; rows marked [reads placeholder] use frozen stand-in data. "
        "52 weeks by default; buttons widen the range.",
        _week_str(d["rules"]["as_of_date"].iloc[-1]) if d["rules"] is not None and len(d["rules"]) else last_week, p9body))
    if shadow is not None:
        st = shadow_flip_stats(shadow)
        cw = shadow["compare"]["as_of_date"]
        p10body = (f'<p class="note"><b>Every element here is {SHADOW_LEG}; nothing above uses it.</b> '
                   f'Mean absolute difference of the scaled budget {_num(st["mean_abs"], 1)} points, largest '
                   f'{_num(st["max_abs"], 1)}; at least one module flips its tilt sign in {st["n_any"]} of '
                   f'{st["n_weeks"]} weeks.</p>'
                   f'<p class="note">Caveat: weeks before {SHORT_WINDOW_END} ({st["n_early"]} weeks, drawn lighter) have under '
                   f'52 weeks of HY/IG window; every week before {_week_str(cw.max())} has less than the {SCORING_LOOKBACK_WEEKS}-week '
                   f'scoring window, so Credit differences before then may be exaggerated.</p>'
                   + _fig_html(fig_p10(shadow), "fig-p10"))
        body.append(_panel(
            "p10", "How much do the placeholders bend the numbers?",
            "Left: scaled budget with real FRED data minus the scaled budget with placeholders, per week; bars above 0 = "
            "real data gives a higher budget, below 0 = lower. Right: per module, the number of weeks in which the tilt "
            f"changes sign (positive vs negative) when real data replaces the placeholders. Shadow only ({SHADOW_LEG}).",
            f"{_week_str(cw.min())} to {_week_str(cw.max())}, {st['n_weeks']} weeks", p10body))

    # footer ---------------------------------------------------------------
    rc = man.get("row_counts") or {}
    src = []
    for fn, key in (("budget_history.csv", "budget"), ("module_history.csv", "module"),
                    ("series_history.csv", "series"), ("regime_history.csv", "regime")):
        src.append(f"{fn}: {rc.get(fn, len(d[key]))} rows, {_week_str(d[key]['as_of_date'].min())} to "
                   f"{_week_str(d[key]['as_of_date'].max())}")
    for fn, key, col in (("research_items.csv", "research", "received_week"), ("watch_items.csv", "watch", "created_week"),
                         ("research_weekly.csv", "weekly", "week_end")):
        if d[key] is not None and len(d[key]):
            src.append(f"{fn}: {len(d[key])} rows, {_week_str(d[key][col].min())} to {_week_str(d[key][col].max())}")
        else:
            src.append(f"{fn}: absent")
    for fn, key in (("rules_weekly.csv", "rules"), ("rule_hits_history.csv", "hits")):
        src.append(f"{fn}: {len(d[key])} rows, {_week_str(d[key]['as_of_date'].min())} to {_week_str(d[key]['as_of_date'].max())}"
                   if d[key] is not None and len(d[key]) else f"{fn}: absent")
    if shadow is not None:
        cw = shadow["compare"]["as_of_date"]
        src.append(f"history_real/compare.csv ({SHADOW_TAG}): {len(cw)} rows, {_week_str(cw.min())} to {_week_str(cw.max())}")
    src.append("run_log (warehouse, read-only): " + (run_note if run is not None else "skipped"))
    src.append(art_note)
    footer = ('<footer><div><b>Data sources:</b> ' + _esc(" · ".join(src)) + '</div>'
              f'<div><b>History built at git commit:</b> {_esc(man.get("git_commit", "unknown"))} · '
              f'<b>repository HEAD:</b> {_esc(_git_head())}'
              + (' · <b>built from working tree (uncommitted)</b>' if _history_dirty() else "") +
              f' · <b>manifest as_of:</b> {_esc(man.get("as_of", "n/a"))}</div>'
              f'<div id="gen-time"><b>Run stamp:</b> generated {dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")} · newest market week {_esc(last_week)} · '
              f'research markers file generated {_esc((mk or {}).get("generated") or "n/a")} (as of {_esc((mk or {}).get("as_of") or "n/a")}) · '
              f'trend panel source: {_esc(p0_source)}'
              + (f' · <a href="{_esc(_start_href(Path(out_path)))}">Start page</a>' if _start_href(Path(out_path)) else "") + '</div>'
              '<div><b>Open decisions:</b> D3 bands for sound/neutral/bad (40 and 60 shown only as "D3 default, not decided"); '
              'D4 which existing tool and composite method to use (decided after the research result); '
              'D5 time horizontal and score vertical (drawn as the default, not confirmed).</div>'
              '<div><b>Information only. IPOS never places orders.</b></div></footer>')

    scale_json = json.dumps([[t, c] for t, c in SCALE])
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if plotly == "inline":
        plotly_tag = f'<script id="plotlyjs" type="text/javascript">{get_plotlyjs()}</script>'
    else:  # one shared file: the page itself stays small and every version of it uses the same copy
        js_file = out.parent / "plotly.min.js"
        js = get_plotlyjs()
        if not js_file.exists() or js_file.stat().st_size != len(js.encode("utf-8")):
            js_file.write_text(js, encoding="utf-8")
        plotly_tag = '<script id="plotlyjs" src="plotly.min.js"></script>'
    start_href = _start_href(out)
    nav = ('<nav class="stickynav" aria-label="sections">'
           + "".join(f'<a href="#{a}">{_esc(n)}</a>' for a, n in NAV_LINKS)
           + (f'<a href="{_esc(start_href)}">Start page</a>' if start_href else "") + '</nav>')
    page = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Machine A operator dashboard</title>'
        f'<style>{CSS}{CSS_NAV}{p0_css}</style>'
        + plotly_tag + '</head><body>'
        '<h1>Machine A dashboard: is the environment favorable, and which way is it moving?</h1>'
        f'<div class="sub">Weekly data to {last_week}. Information only; IPOS never trades.</div>'
        + nav + "".join(body) + footer +
        f'<script id="replay-data" type="application/json">{json.dumps(weekly, allow_nan=False)}</script>'
        f'<script id="replay-targets" type="application/json">{json.dumps(targets)}</script>'
        f'<script id="replay-scale" type="application/json">{scale_json}</script>'
        f'<script>{JS}</script><script>{JS_P11}</script><script>{JS_P12}</script>{p0_js}<script>{JS_MARKER_CLICK}</script></body></html>')
    out.write_text(page, encoding="utf-8")
    SHORT_WINDOW_END = prev_cut
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the Machine A operator dashboard (one HTML file).")
    ap.add_argument("--history", default=str(DEFAULT_HISTORY))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--db", default=str(DEFAULT_DB), help="warehouse for run_log (read-only); 'none' to skip")
    ap.add_argument("--real", default=str(DEFAULT_REAL), help="real-data shadow folder (MA-19 history_real); optional")
    ap.add_argument("--markers", default=str(mkr.DEFAULT_PATH), help="research_markers.json (ipos.research.markers); 'none' to skip")
    ap.add_argument("--plotly", choices=("file", "inline"), default="file", help="plotly.js as one shared file next to the page (default) or inline")
    ap.add_argument("--shadow-db", default=str(DEFAULT_SHADOW_DB),
                    help="shadow warehouse for the P11 real FRED line (read-only); 'none' to skip")
    a = ap.parse_args(argv)
    db = None if a.db.lower() == "none" else Path(a.db)
    sdb = None if a.shadow_db.lower() == "none" else Path(a.shadow_db)
    out = build_dashboard(Path(a.history), Path(a.out), db, Path(a.real), sdb, None if a.markers.lower() == "none" else Path(a.markers), a.plotly)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
