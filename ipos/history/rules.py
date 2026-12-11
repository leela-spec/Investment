"""Machine A history layer, rules (MA-08): which advisor rules fired in which week.

SHADOW ONLY. The 126 advisor rules (``ipos/advisor/rule_engine.py``) are not
called by the weekly run. This module evaluates them for every historical week
and records the hits as information. It changes no budget, tilt or report and
builds no rules score (owner decisions D2/D6 are open).

``AdvisorState`` is filled the way ``docs/machine-a/analysis/shadow_advisor.py``
fills it for one week, here for every week:

* module score / confidence : ``module_history`` (recomputed, all weeks)
* module spread             : max - min of the member series scores per module
* indicator scores          : ``series_history`` (enabled series)
* indicator values          : ``fact_weekly``
* regime / confidence       : ``regime_history``

``stored_week_state`` rebuilds the state from the stored ``agg_*`` /
``fact_score`` rows exactly as shadow_advisor.py does (only 11 weeks exist).

CLI: ``python -I -m ipos.history.rules [--out data/exports/machine-a/history]``
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import duckdb
import pandas as pd

from ipos.advisor.rule_engine import RULES, AdvisorState, _safe_call
from ipos.config.load import REPO_ROOT, load_registry
from ipos.config.models import Registry
from ipos.history.build import (
    DEFAULT_OUT,
    WAREHOUSE,
    build_all,
    detect_placeholder_series,
)

RULE_MAP = REPO_ROOT / "docs" / "machine-a" / "rule-map.csv"

HIT_COLUMNS = ["as_of_date", "rule_id", "result", "severity", "rulebook", "bucket",
               "reads_placeholder", "is_data_gap"]
WEEKLY_COLUMNS = ["as_of_date", "n_fired", "n_false", "n_not_evaluable",
                  "n_fired_live_only", "n_data_gap", "fired_rule_ids"]

# A rule whose name contains one of these words reports data availability, not a market view (RM-13).
DATA_GAP_WORDS = ("stale", "unavailable")


# --------------------------------------------------------------------------
# rule map
# --------------------------------------------------------------------------
def load_rule_map(path: Path = RULE_MAP) -> dict[str, dict]:
    """rule_id -> {bucket, inputs: [tokens]} from docs/machine-a/rule-map.csv."""
    out: dict[str, dict] = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            inputs = [t.strip() for t in row["inputs_needed"].split(";") if t.strip()]
            out[row["rule_id"]] = {"bucket": row["bucket"], "inputs": inputs}
    return out


def placeholder_only_modules(module_hist: pd.DataFrame) -> frozenset[str]:
    """Modules with no live member of weight > 0 in the latest week (``n_live == 0``).

    Derived from ``module_history``; nothing is hard-coded (Credit, Fundamentals and
    Liquidity today).
    """
    if module_hist is None or module_hist.empty:
        return frozenset()
    last = module_hist[module_hist["as_of_date"].astype(str) == str(module_hist["as_of_date"].astype(str).max())]
    return frozenset(last.loc[last["n_live"] == 0, "module_id"])


def reads_placeholder(inputs: list[str], placeholders: set[str],
                      placeholder_modules: frozenset[str] | set[str] = frozenset()) -> bool:
    """True when a rule reads a placeholder *series* directly, or a module token
    (``module:X`` / ``module_spread:X``) of a placeholder-only module (RM-12).
    """
    for t in inputs:
        if t in placeholders:
            return True
        if ":" in t and t.split(":", 1)[1] in placeholder_modules:
            return True
    return False


def is_data_gap(rule_name: str) -> bool:
    """True for a rule that marks data availability (name contains ``stale`` or ``unavailable``)."""
    n = rule_name.lower()
    return any(w in n for w in DATA_GAP_WORDS)


# --------------------------------------------------------------------------
# one week
# --------------------------------------------------------------------------
def classify(raw: bool | None) -> str:
    """Rule predicate result -> fired | false | not_evaluable (None = cannot evaluate)."""
    if raw is None:
        return "not_evaluable"
    return "fired" if raw else "false"


def evaluate_state(state: AdvisorState, rule_map: dict[str, dict],
                   placeholders: set[str],
                   placeholder_modules: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    """One row per rule for one ``AdvisorState``. Same call as ``advise``."""
    rows = []
    for rule in RULES:
        meta = rule_map.get(rule.rule_id, {"bucket": "", "inputs": []})
        rows.append(dict(
            as_of_date=state.as_of, rule_id=rule.rule_id,
            result=classify(_safe_call(rule.when, state)),
            severity=rule.severity, rulebook=rule.rulebook, bucket=meta["bucket"],
            reads_placeholder=reads_placeholder(meta["inputs"], placeholders, placeholder_modules),
            is_data_gap=is_data_gap(rule.name)))
    return rows


def stored_week_state(con: duckdb.DuckDBPyConnection, as_of: str) -> AdvisorState:
    """State from the stored agg_* / fact_score / fact_weekly rows, as
    docs/machine-a/analysis/shadow_advisor.py:6-17 builds it."""
    ms = {m: s for m, s in con.execute(
        "select module_id,module_score from agg_module where as_of_date=?", [as_of]).fetchall()}
    mc = {m: s for m, s in con.execute(
        "select module_id,module_confidence from agg_module where as_of_date=?", [as_of]).fetchall()}
    sc = con.execute(
        "select s.series_id,s.score_0_100,d.module_id from fact_score s "
        "join dim_series d using(series_id) where as_of_date=?", [as_of]).fetchall()
    isc = {a: b for a, b, _ in sc}
    spread = {}
    for m in ms:
        v = [b for _, b, mm in sc if mm == m]
        spread[m] = max(v) - min(v) if v else 0
    iv = {a: b for a, b in con.execute(
        "select series_id,value from fact_weekly where as_of_date=?", [as_of]).fetchall()}
    r = con.execute(
        "select regime_label,regime_confidence from agg_regime where as_of_date=?",
        [as_of]).fetchone()
    return AdvisorState(as_of=str(as_of), module_scores=ms, module_confidence=mc,
                        module_spread=spread, indicator_scores=isc, indicator_values=iv,
                        regime=r[0], regime_confidence=r[1])


def count_results(rows: list[dict]) -> tuple[int, int, int]:
    """(fired, false, not_evaluable) for one week's rows."""
    n = {"fired": 0, "false": 0, "not_evaluable": 0}
    for r in rows:
        n[r["result"]] += 1
    return n["fired"], n["false"], n["not_evaluable"]


# --------------------------------------------------------------------------
# all weeks
# --------------------------------------------------------------------------
def _read_history(history_dir: Path, name: str) -> pd.DataFrame | None:
    p = Path(history_dir) / name
    if not p.exists():
        return None
    return pd.read_csv(p)


def _load_inputs(con, registry: Registry, history_dir: Path):
    """module / series / regime history: CSVs when present, else recomputed."""
    sh = _read_history(history_dir, "series_history.csv")
    mh = _read_history(history_dir, "module_history.csv")
    rh = _read_history(history_dir, "regime_history.csv")
    if sh is None or mh is None or rh is None:
        res = build_all(con, registry)
        sh, mh, rh = res["series"], res["module"], res["regime"]
    for df in (sh, mh, rh):
        df["as_of_date"] = df["as_of_date"].astype(str)
    return sh, mh, rh


def states_from_history(con, registry: Registry, history_dir: Path) -> list[AdvisorState]:
    """One recomputed-input ``AdvisorState`` per week, ascending."""
    sh, mh, rh = _load_inputs(con, registry, history_dir)
    values: dict[str, dict[str, float]] = {}
    for d, sid, v in con.execute(
            "select as_of_date, series_id, value from fact_weekly").fetchall():
        values.setdefault(str(d), {})[sid] = v
    mod_by_week = {wk: g for wk, g in mh.groupby("as_of_date")}
    ser_by_week = {wk: g for wk, g in sh.groupby("as_of_date")}
    states = []
    for wk, label, conf in zip(rh["as_of_date"], rh["regime_label"], rh["regime_confidence"]):
        mg, sg = mod_by_week[wk], ser_by_week[wk]
        ms = dict(zip(mg["module_id"], mg["module_score"]))
        mc = dict(zip(mg["module_id"], mg["module_confidence"]))
        spread = {}
        for m in ms:
            v = sg.loc[sg["module_id"] == m, "score"]
            spread[m] = float(v.max() - v.min()) if len(v) else 0
        states.append(AdvisorState(
            as_of=wk, module_scores=ms, module_confidence=mc, module_spread=spread,
            indicator_scores=dict(zip(sg["series_id"], sg["score"])),
            indicator_values=values.get(wk, {}), regime=label,
            regime_confidence=float(conf)))
    return sorted(states, key=lambda s: s.as_of)


def rule_hits_history(con: duckdb.DuckDBPyConnection, registry: Registry,
                      history_dir: Path | str = DEFAULT_OUT) -> pd.DataFrame:
    """One row per (as_of_date, rule_id) for every week in the history files."""
    history_dir = Path(history_dir)
    if not history_dir.is_absolute():
        history_dir = REPO_ROOT / history_dir
    placeholders, _ = detect_placeholder_series(con)
    _, mh, _ = _load_inputs(con, registry, history_dir)
    ph_modules = placeholder_only_modules(mh)
    rule_map = load_rule_map()
    rows: list[dict] = []
    for st in states_from_history(con, registry, history_dir):
        rows.extend(evaluate_state(st, rule_map, placeholders, ph_modules))
    df = pd.DataFrame(rows, columns=HIT_COLUMNS)
    return df.sort_values(["as_of_date", "rule_id"]).reset_index(drop=True)


def rules_weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Per-week summary of ``rule_hits_history`` output.

    ``n_fired`` counts every fired rule. ``n_data_gap`` counts fired data-gap rules (R092: a
    data-availability flag, not a market hit). ``n_fired_live_only`` counts fired rules that
    neither read placeholder data nor are data-gap rules.
    """
    rows = []
    for wk, g in df.groupby("as_of_date", sort=True):
        fired = g[g["result"] == "fired"]
        gap = fired["is_data_gap"].astype(bool) if "is_data_gap" in fired else pd.Series(False, index=fired.index)
        rows.append(dict(
            as_of_date=wk,
            n_fired=len(fired),
            n_false=int((g["result"] == "false").sum()),
            n_not_evaluable=int((g["result"] == "not_evaluable").sum()),
            n_fired_live_only=int((~fired["reads_placeholder"].astype(bool) & ~gap).sum()),
            n_data_gap=int(gap.sum()),
            fired_rule_ids=";".join(sorted(fired["rule_id"]))))
    return pd.DataFrame(rows, columns=WEEKLY_COLUMNS)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Advisor rule hits per week (shadow, read-only).")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--db", default=str(WAREHOUSE))
    args = ap.parse_args(argv)
    out = Path(args.out)
    if not out.is_absolute():
        out = REPO_ROOT / out
    out.mkdir(parents=True, exist_ok=True)

    registry = load_registry()
    con = duckdb.connect(args.db, read_only=True)
    try:
        hits = rule_hits_history(con, registry, out)
    finally:
        con.close()
    weekly = rules_weekly(hits)
    hits.to_csv(out / "rule_hits_history.csv", index=False, lineterminator="\n")
    weekly.to_csv(out / "rules_weekly.csv", index=False, lineterminator="\n")
    print(f"weeks={len(weekly)} rows={len(hits)} fired_total={int(weekly['n_fired'].sum())} out={out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
