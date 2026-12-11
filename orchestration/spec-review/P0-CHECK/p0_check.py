"""Independent verifier for the spec-review Phase 0 audit. Written without reading phase0/p0_checks.py.
Run: C:\\GitDev\\Investment\\.venv\\Scripts\\python.exe orchestration\\spec-review\\P0-CHECK\\p0_check.py [--skip-backtest]
Read-only: warehouse opened read_only=True, no network, no .env read, no Telegram call, prints no ticket contents.
Writes only p0_check.json next to this file.
"""
from __future__ import annotations

import ast
import datetime as dt
import inspect
import json
import os
import re
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import yaml

REPO = Path(r"C:\GitDev\Investment")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
OUT: dict = {"run_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
             "python": sys.version.split()[0]}
SKIP_BT = "--skip-backtest" in sys.argv
REUSE_BT = "--reuse-backtest" in sys.argv
_prev = json.loads((HERE / "p0_check.json").read_text(encoding="utf-8")) if REUSE_BT and (HERE / "p0_check.json").exists() else {}
EXCL = ("\\.venv\\", "\\.git\\", "\\node_modules\\", "\\__pycache__\\", "\\Sources\\")


def repo_files(exts):
    for p in REPO.rglob("*"):
        s = str(p)
        if p.is_file() and p.suffix.lower() in exts and not any(e in s for e in EXCL):
            yield p


def lines_of(rel, a, b=None):
    ls = (REPO / rel).read_text(encoding="utf-8", errors="replace").splitlines()
    return ls[a - 1] if b is None else ls[a - 1:b]


def save():
    (HERE / "p0_check.json").write_text(json.dumps(OUT, indent=1, default=str), encoding="utf-8")


con = duckdb.connect(str(REPO / "data" / "warehouse.duckdb"), read_only=True)

# ---------------------------------------------------------------- BACKTEST inputs
from ipos.backtest import engine as E  # noqa: E402
from ipos.aggregate import regime as RG  # noqa: E402

B: dict = {}
OUT["backtest"] = B
B["run_backtest_params"] = list(inspect.signature(E.run_backtest).parameters)
B["cost_param_present"] = any(k in B["run_backtest_params"] for k in ("cost", "costs", "fee", "fees", "tc", "transaction_cost", "slippage"))
B["src_lines"] = {
    "dataclass_comment_time_in_market": lines_of("ipos/backtest/engine.py", 70).strip(),
    "calc_time_in_market": lines_of("ipos/backtest/engine.py", 279).strip(),
    "format_report_label": lines_of("ipos/backtest/engine.py", 327).strip(),
    "scaled_alignment_line": [i + 1 for i, l in enumerate((REPO / "ipos/backtest/engine.py").read_text(encoding="utf-8").splitlines()) if "simulate_scaled(rets, budgets[1:])" in l],
}
B["fact_weekly_cols"] = [r[0] for r in con.execute("describe fact_weekly").fetchall()]
tot, syn = con.execute("select count(*), count(*) filter (where vintage_id like 'synthetic%') from fact_weekly where series_id='SPX'").fetchone()
B["spx_weekly_rows"] = tot
B["spx_weekly_synthetic_rows"] = syn
B["synthetic_vintage_rows_any_series"] = con.execute("select count(*) from fact_weekly where vintage_id like 'synthetic%'").fetchone()[0]
B["fact_weekly_series_like_spx"] = [r[0] for r in con.execute("select distinct series_id from fact_weekly where series_id ilike '%spx%' or series_id ilike '%gspc%'").fetchall()]

wk = con.execute("""select as_of_date, value from (select as_of_date, value, row_number() over (partition by as_of_date order by vintage_id desc) rn
    from fact_weekly where series_id='SPX' and vintage_id not like 'synthetic%') where rn=1 order by as_of_date""").fetchall()
fb_dates = [str(r[0]) for r in wk]
fb_closes = [float(r[1]) for r in wk]
B["fallback_input"] = {"table": "fact_weekly", "n_weeks": len(wk), "span": [fb_dates[0], fb_dates[-1]], "highs_lows_used": False, "synthetic_rows_excluded": syn}

# production path: same SQL as regime._weekly_ohlc, copied by hand (not imported) for the build; verified equal below
as_of = dt.date.fromisoformat(fb_dates[-1])
rows = con.execute("""
        WITH bars AS (
          SELECT obs_date, high, low, close,
                 date_trunc('week', obs_date) AS wk,
                 row_number() OVER (PARTITION BY date_trunc('week', obs_date)
                                    ORDER BY obs_date DESC) AS rn
          FROM (SELECT obs_date, high, low, close,
                       row_number() OVER (PARTITION BY obs_date ORDER BY vintage_id DESC) AS vrn
                FROM fact_ohlc WHERE series_id = ? AND obs_date <= ?)
          WHERE vrn = 1
        )
        SELECT wk, max(high) AS h, min(low) AS l, max(close) FILTER (WHERE rn = 1) AS c
        FROM bars GROUP BY wk ORDER BY wk""", ["SPX", as_of]).fetchall()
pr_dates = [str(r[0])[:10] for r in rows]
pr_h = [float(r[1]) for r in rows]
pr_l = [float(r[2]) for r in rows]
pr_c = [float(r[3]) for r in rows]
imp = RG._weekly_ohlc(con, "SPX", as_of)  # equality check against the production helper
B["prod_sql_equals_regime_weekly_ohlc"] = bool(imp is not None and imp[0] == pr_h and imp[1] == pr_l and imp[2] == pr_c)
B["prod_input"] = {"table": "fact_ohlc", "n_weeks": len(rows), "span": [pr_dates[0], pr_dates[-1]], "highs_lows_used": True, "synthetic_rows_excluded": con.execute("select count(*) from fact_ohlc where series_id='SPX' and vintage_id like 'synthetic%'").fetchone()[0]}
B["fact_ohlc_spx"] = {
    "vintages": con.execute("select count(distinct vintage_id) from fact_ohlc where series_id='SPX'").fetchone()[0],
    "span": [str(x) for x in con.execute("select min(obs_date), max(obs_date) from fact_ohlc where series_id='SPX'").fetchone()],
    "rows_null_high_or_low": con.execute("select count(*) from fact_ohlc where series_id='SPX' and (high is null or low is null)").fetchone()[0],
    "rows_high_eq_low": con.execute("select count(*) from (select obs_date, high, low, row_number() over (partition by obs_date order by vintage_id desc) r from fact_ohlc where series_id='SPX') where r=1 and high=low").fetchone()[0],
    "rows_high_eq_low_before_1983": con.execute("select count(*) from (select obs_date, high, low, row_number() over (partition by obs_date order by vintage_id desc) r from fact_ohlc where series_id='SPX') where r=1 and high=low and obs_date<'1983-01-01'").fetchone()[0],
    "latest_vintage_rows": con.execute("select count(*) from fact_ohlc where series_id='SPX' and vintage_id='SPX@2026-12-04'").fetchone()[0],
}
# prod weekly close vs fact_weekly close at the same ISO week
fw = {}
for d, v in zip(fb_dates, fb_closes):
    dd = dt.date.fromisoformat(d)
    fw[(dd.isocalendar()[0], dd.isocalendar()[1])] = v
diffs = []
for d, c in zip(pr_dates, pr_c):
    dd = dt.date.fromisoformat(d)
    k = (dd.isocalendar()[0], dd.isocalendar()[1])
    if k in fw:
        diffs.append(abs(c / fw[k] - 1) * 100)
B["prod_vs_fallback_close"] = {"matched_weeks": len(diffs), "max_abs_diff_pct": round(max(diffs), 4), "n_over_0p5pct": int(sum(x > 0.5 for x in diffs)),
                               "unmatched_prod_weeks": len(pr_dates) - len(diffs)}


def run_variant(name, dates, c, h=None, l=None):
    t0 = time.time()
    rep = E.run_backtest(dates, c, h, l)
    ds = rep.drawdown_suppression
    p = np.asarray(c, float)
    rets = E._weekly_returns(p)
    budgets, labels = E.risk_budget_series(c, h, l)
    n = len(rets)
    b_engine = budgets[1:n + 1]        # what run_backtest applies (budget[k+1] on ret k)
    b_lag = budgets[:n]                # budget[k] on ret k (strictly known before the return)
    scaled_engine = rets * b_engine
    scaled_lag = rets * b_lag
    avg_engine = float(np.mean(b_engine))
    avg_lag = float(np.mean(b_lag))

    def m(r):
        x = E.compute_metrics(r)
        return {"total_return_pct": x.total_return_pct, "ann_vol_pct": x.ann_vol_pct, "max_dd_pct": x.max_drawdown_pct,
                "worst_week_pct": round(float(r.min()) * 100, 4), "sharpe": x.sharpe, "calmar": x.calmar}

    emp = rep.regime_accuracy
    col = {}
    for pr, slot in emp.confusion.items():
        for ac, k in slot.items():
            col[ac] = col.get(ac, 0) + k
    tot = sum(col.values())
    res = {
        "n_weeks": len(c), "seconds": round(time.time() - t0, 1),
        "accuracy": {"pct": emp.accuracy_pct, "n_evaluated": emp.n_weeks_evaluated, "hits": emp.hits, "ambiguous": emp.ambiguous,
                     "confusion": emp.confusion, "recall_by_regime": emp.by_regime_recall,
                     "realized_label_share_pct": {k: round(v / tot * 100, 2) for k, v in col.items()},
                     "always_most_common_realized_label_pct": round(max(col.values()) / tot * 100, 2),
                     "predicted_label_counts": {k: sum(v.values()) for k, v in emp.confusion.items()}},
        "engine_headline": {"static_max_dd_pct": ds.static_max_dd_pct, "scaled_max_dd_pct": ds.scaled_max_dd_pct, "suppression_pct": ds.suppression_pct,
                            "avg_risk_budget": ds.avg_risk_budget, "time_in_market_pct": ds.time_in_market_pct,
                            "static_worst_week_pct": ds.static_worst_week_pct, "scaled_worst_week_pct": ds.scaled_worst_week_pct},
        "static": m(rets),
        "scaled_as_engine_applies": m(scaled_engine),
        "scaled_budget_lagged_one_week": m(scaled_lag),
        "avg_risk_budget_engine_slice": round(avg_engine, 6),
        "avg_risk_budget_lagged_slice": round(avg_lag, 6),
        "exposure_matched_engine_avg": m(rets * avg_engine),
        "exposure_matched_lagged_avg": m(rets * avg_lag),
        "exposure_matched_rounded_0p5214": m(rets * 0.5214),
        "linear_estimate_static_dd_x_avg": round(abs(E._max_drawdown(rets)) * 100 * avg_engine, 2),
        "pct_weeks_budget_eq_floor": round(float(np.mean(b_engine <= 0.15 + 1e-9)) * 100, 2),
        "weeks_budget_eq_floor": int(np.sum(b_engine <= 0.15 + 1e-9)),
        "min_budget_after_warmup": round(float(budgets[16:].min()), 4),
        "budget_label_share_pct": {k: round(labels.count(k) / len(labels) * 100, 2) for k in sorted(set(labels))},
        "weeks_with_budget_eq_1p0_pct": round(float(np.mean(b_engine >= 0.999)) * 100, 2),
    }
    # look-ahead evidence: correlation of engine-applied budget with sign of the return it multiplies, vs lagged
    res["corr_budget_with_return_engine"] = round(float(np.corrcoef(b_engine, rets)[0, 1]), 4)
    res["corr_budget_with_return_lagged"] = round(float(np.corrcoef(b_lag, rets)[0, 1]), 4)
    # max dd of the worst static window and the scaler's exposure in it
    eq = np.cumprod(1 + rets)
    pk = np.maximum.accumulate(eq)
    dd = eq / pk - 1
    tr = int(dd.argmin())
    pkidx = int(np.argmax(eq[:tr + 1]))
    res["worst_static_dd_window"] = {"peak": dates[pkidx], "trough": dates[tr + 1],
                                     "avg_engine_budget_in_window": round(float(np.mean(b_engine[pkidx:tr + 1])), 4),
                                     "avg_lagged_budget_in_window": round(float(np.mean(b_lag[pkidx:tr + 1])), 4)}
    return res


if REUSE_BT and "fallback" in _prev.get("backtest", {}) and "prod" in _prev["backtest"]:
    B["fallback"] = _prev["backtest"]["fallback"]
    B["prod"] = _prev["backtest"]["prod"]
    B["backtest_block_reused_from_run_utc"] = _prev.get("run_utc")
elif not SKIP_BT:
    B["fallback"] = run_variant("fallback", fb_dates, fb_closes)
    save()
    B["prod"] = run_variant("prod", pr_dates, pr_c, pr_h, pr_l)
save()

# ---------------------------------------------------------------- ADVISOR
from ipos.advisor import rule_engine as RE  # noqa: E402

A: dict = {}
OUT["advisor"] = A
snap = json.loads((REPO / "data/exports/snapshots/2026-12-04/snapshot.json").read_text(encoding="utf-8"))
A["snapshot_as_of"] = snap["as_of"]
A["snapshot_indicator_count"] = len(snap["indicators"])
A["snapshot_indicators_stale"] = sum(1 for i in snap["indicators"] if i.get("stale"))
A["snapshot_spread_keys"] = []


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if "spread" in str(k).lower():
                A["snapshot_spread_keys"].append(path + "/" + str(k))
            walk(v, path + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o[:50]):
            walk(v, path + f"[{i}]")


walk(snap)
mods = {m["module"]: m for m in snap["modules"]}
ind = {i["id"]: i for i in snap["indicators"]}
reg = snap["regime"]
contras = snap.get("contradictions")
A["snapshot_contradictions_type"] = type(contras).__name__
state = RE.AdvisorState(
    as_of=snap["as_of"],
    module_scores={k: v["score"] for k, v in mods.items()},
    module_confidence={k: v["confidence"] for k, v in mods.items()},
    module_spread={},
    indicator_scores={k: v["score"] for k, v in ind.items() if v.get("score") is not None},
    indicator_values={k: v["value"] for k, v in ind.items() if v.get("value") is not None},
    regime=reg["label"], regime_confidence=reg["confidence"],
    portfolio_weights=None, contradictions=list(contras) if isinstance(contras, list) else [])
v = RE.advise(state)
A["verdict"] = {"posture": v.posture, "confidence": v.confidence, "tilts": v.tilts, "regime": v.regime, "regime_scaler": v.regime_risk_scaler,
                "fired": [[r.rule_id, r.name, r.rulebook if hasattr(r, "rulebook") else r.detail, r.severity] for r in v.fired_rules],
                "fired_count": len(v.fired_rules), "skipped_count": len(v.skipped_rules), "notes": v.notes}
A["rule_count"] = len(RE.RULES)
A["rule_ids_unique"] = len({r.rule_id for r in RE.RULES})
A["not_fired_count"] = len(RE.RULES) - len(v.fired_rules) - len(v.skipped_rules)
A["fired_skipped_notfired_sum"] = len(v.fired_rules) + len(v.skipped_rules) + A["not_fired_count"]
src = (REPO / "ipos/advisor/rule_engine.py").read_text(encoding="utf-8")
A["rule_id_regex_unique_in_source"] = len(set(re.findall(r'"(R\d{3})"', src)))
A["rules_by_rulebook"] = {}
for r in RE.RULES:
    A["rules_by_rulebook"][r.rulebook] = A["rules_by_rulebook"].get(r.rulebook, 0) + 1

# process steps via AST
tree = ast.parse(src)
steps = []
for node in ast.walk(tree):
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        tgt = node.targets[0] if isinstance(node, ast.Assign) else node.target
        if isinstance(tgt, ast.Name) and tgt.id == "PROCESS_STEPS":
            for el in node.value.elts:
                sid, name, fn = el.elts
                const_true = isinstance(fn, ast.Lambda) and isinstance(fn.body, ast.Constant) and fn.body.value is True
                steps.append({"id": sid.value, "name": name.value, "constant_true": bool(const_true), "line": el.lineno})
A["process_steps"] = steps
A["process_steps_n"] = len(steps)
A["process_steps_constant_true"] = sum(s["constant_true"] for s in steps)
A["process_steps_registry_len"] = len(RE.PROCESS_STEPS)
A["grep_lambda_s_true_count"] = src.count("lambda s: True")
ck = v.process_checklist
A["checklist_ok_true"] = sum(1 for c in ck if c["ok"] is True)
A["checklist_ok_false_or_none"] = [c["step"] for c in ck if c["ok"] is not True]
A["summarize_line"] = [l for l in RE.summarize(v).splitlines() if l.startswith("Process")]

# registries
R22 = yaml.safe_load((REPO / "configs/registry.yaml").read_text(encoding="utf-8"))["indicators"]
R120 = yaml.safe_load((REPO / "configs/registry_120.yaml").read_text(encoding="utf-8"))["indicators"]
ids22 = [x["series_id"] for x in R22]
ids120 = [x["series_id"] for x in R120]
A["registry_active_n"] = len(ids22)
A["registry_candidate_n"] = len(ids120)
A["registry_active_subset_of_candidate"] = set(ids22) <= set(ids120)
A["registry_active_not_in_candidate"] = sorted(set(ids22) - set(ids120))
A["snapshot_ids_equal_active_registry"] = set(ind) == set(ids22)
A["id_key_in_registry"] = "series_id"
A["registry_120_lines_with_dash_id"] = len(re.findall(r"^\s*-\s*id:", (REPO / "configs/registry_120.yaml").read_text(encoding="utf-8"), flags=re.M))

# skip reasons by recording state
class Rec(RE.AdvisorState):
    pass


skip_info = {}
for rule in RE.RULES:
    accessed_ind, accessed_mod, spread_acc = [], [], []

    class S(RE.AdvisorState):
        def ind(self, sid):
            accessed_ind.append(sid)
            return super().ind(sid)

        def val(self, sid):
            accessed_ind.append(sid)
            return super().val(sid)

        def mod(self, mid):
            accessed_mod.append(mid)
            return super().mod(mid)

    s2 = S(**{f.name: getattr(state, f.name) for f in state.__dataclass_fields__.values()})
    err = None
    try:
        r = rule.when(s2)
    except Exception as e:  # noqa: BLE001
        r, err = None, type(e).__name__
    skip_info[rule.rule_id] = {"result": r, "err": err, "ind": sorted(set(accessed_ind)), "mod": sorted(set(accessed_mod))}
sk = [rid for rid, i in skip_info.items() if i["result"] is None]
A["skipped_recomputed_n"] = len(sk)
A["skipped_matches_advise"] = sorted(sk) == sorted(v.skipped_rules)
cls = {"a_in_120_only": [], "b_in_neither": [], "c_predicate_error": [], "mixed_a_and_b": [], "other_ids_present": []}
miss_ids = {}
for rid in sk:
    i = skip_info[rid]
    if i["err"]:
        cls["c_predicate_error"].append(rid)
        continue
    missing = [x for x in i["ind"] if x not in ind]
    miss_ids[rid] = missing
    if not missing:
        cls["other_ids_present"].append(rid)
        continue
    a = [x for x in missing if x in ids120 and x not in ids22]
    b = [x for x in missing if x not in ids120]
    if a and b:
        cls["mixed_a_and_b"].append(rid)
    elif a:
        cls["a_in_120_only"].append(rid)
    else:
        cls["b_in_neither"].append(rid)
A["skip_classes_counts"] = {k: len(x) for k, x in cls.items()}
A["skip_classes_examples"] = {k: [{"rule": rid, "missing": miss_ids.get(rid)} for rid in x[:5]] for k, x in cls.items()}
all_missing = sorted({m for ms in miss_ids.values() for m in ms})
A["missing_ids_distinct"] = len(all_missing)
A["missing_ids_in_120"] = sorted(m for m in all_missing if m in ids120)
A["missing_ids_in_neither"] = sorted(m for m in all_missing if m not in ids120)
# promote_registry replicate (no import, no write): first candidates not in active until total 60
prom = []
for sid in ids120:
    if sid not in ids22:
        prom.append(sid)
        if len(ids22) + len(prom) >= 60:
            break
A["promote_registry_default_promotes_n"] = len(prom)
A["promote_registry_default_ids_unblock_rules"] = {}
fw_ids = {r[0] for r in con.execute("select distinct series_id from fact_weekly").fetchall()}
A["missing_ids_in_120_with_fact_weekly_data"] = sorted(m for m in A["missing_ids_in_120"] if m in fw_ids)
unblock_now = set(); unblock_after = set()
for rid, ms in miss_ids.items():
    if ms and all(m in prom or m in ind for m in ms):
        unblock_after.add(rid)
A["rules_unblockable_by_default_promotion_ids_only"] = len(unblock_after)
A["rules_unblockable_if_all_120_promoted_ids_only"] = len([rid for rid, ms in miss_ids.items() if ms and all(m in ids120 for m in ms)])
A["promote_script_selection"] = "file order, first (60 - active) not in active; no per-indicator selection"
A["promote_script_has_validation_code"] = ("validate" in (REPO / "scripts/promote_registry.py").read_text(encoding="utf-8").lower().replace("validated series", ""))

# D6 spread rules
spread_rules = []
for rule in RE.RULES:
    try:
        srcl = inspect.getsource(rule.when)
    except Exception:  # noqa: BLE001
        srcl = ""
    if "module_spread" in srcl:
        spread_rules.append(rule.rule_id)
A["spread_rules"] = spread_rules
A["spread_rules_lines"] = [i + 1 for i, l in enumerate(src.splitlines()) if "module_spread.get" in l]
A["spread_rules_result_with_empty_spread"] = {r: skip_info[r]["result"] for r in spread_rules}
A["spread_rules_fired_with_spread_supplied"] = []
import copy  # noqa: E402
st_sp = copy.copy(state)
st_sp.module_spread = {m: 100.0 for m in mods}
for rr in RE.RULES:
    if rr.rule_id in spread_rules and RE._safe_call(rr.when, st_sp):
        A["spread_rules_fired_with_spread_supplied"].append(rr.rule_id)
A["agg_module_columns"] = [r[0] for r in con.execute("describe agg_module").fetchall()]
A["spread_computable_from_fact_score"] = con.execute(
    "select count(*) from (select d.module_id, max(s.score_0_100)-min(s.score_0_100) sp from fact_score s join dim_series d using (series_id) where s.as_of_date=(select max(as_of_date) from fact_score) and d.enabled group by 1)").fetchone()[0]
A["contradictions_py_computes_spread_lines"] = [163, 175]
A["contradictions_py_spread_text"] = lines_of("ipos/aggregate/contradictions.py", 163, 166)
# real spreads: rerun advisor with spreads computed from fact_score
spr = {m: sp for m, sp in con.execute(
    "select d.module_id, max(s.score_0_100)-min(s.score_0_100) from fact_score s join dim_series d using (series_id) where s.as_of_date=? and d.enabled group by 1",
    [dt.date.fromisoformat(snap["as_of"])]).fetchall()}
st_real = copy.copy(state)
st_real.module_spread = spr
v2 = RE.advise(st_real)
A["verdict_with_real_spreads"] = {"posture": v2.posture, "fired_count": len(v2.fired_rules), "skipped_count": len(v2.skipped_rules),
                                  "spread_rules_fired": [r.rule_id for r in v2.fired_rules if r.rule_id in spread_rules], "spreads": {k: round(x, 2) for k, x in spr.items()}}
# posture insensitivity: posture with no rules (base tilts only)
base = RE._base_tilts(state)
damp = RE.REGIME_TILT_DAMPING[state.regime]
net_base = sum(round(max(-1, min(1, x)) * damp, 4) for x in base.values())
A["posture_base_tilts_only_net"] = round(net_base, 4)
A["posture_net_with_rules"] = round(sum(v.tilts.values()), 4)
A["posture_rule_independent_reason"] = "regime == UNCERTAIN or >=2 high rules -> HEDGED; else thresholds on net tilt"
A["high_severity_fired"] = sum(1 for r in v.fired_rules if r.severity == "high")
# RISK_SCALER
A["risk_scaler_defs"] = [f"{p}:{i + 1}" for p in ("ipos/aggregate/regime.py", "ipos/advisor/rule_engine.py")
                         for i, l in enumerate((REPO / p).read_text(encoding="utf-8").splitlines()) if re.match(r"^RISK_SCALER\s*=", l)]
A["risk_scaler_equal"] = RE.RISK_SCALER == RG.RISK_SCALER
# wiring
def grep_files(pat, roots, exts=(".py", ".ps1", ".sh", ".yaml", ".yml", ".toml", ".md"), skip=()):
    rx = re.compile(pat)
    hits = []
    for p in repo_files(set(exts)):
        rel = str(p.relative_to(REPO)).replace("\\", "/")
        if not any(rel.startswith(r) for r in roots) or any(rel.startswith(s) for s in skip):
            continue
        try:
            if rx.search(p.read_text(encoding="utf-8", errors="ignore")):
                hits.append(rel)
        except OSError:
            pass
    return hits


A["files_importing_rule_engine"] = grep_files(r"rule_engine|ipos\.advisor", ["ipos/", "scripts/", "tests/"])
A["files_importing_backtest"] = grep_files(r"ipos\.backtest|from ipos import backtest", ["ipos/", "scripts/", "tests/"])
A["files_importing_export_telegram"] = grep_files(r"export\.telegram|export import telegram|dispatch_weekly_digest", ["ipos/", "scripts/", "tests/"])
A["run_py_mentions"] = {k: (k in (REPO / "ipos/run.py").read_text(encoding="utf-8")) for k in ("advisor", "backtest", "telegram")}
A["tests_dir_files_matching_component"] = {
    "advisor": grep_files(r"rule_engine|advisor", ["tests/"]),
    "backtest": grep_files(r"ipos\.backtest|run_backtest", ["tests/"]),
    "telegram": grep_files(r"export\.telegram|extract_digest_from_report", ["tests/"]),
}
OUT["advisor_vs_report"] = {"report_md_risk_line": [l for l in (REPO / "data/exports/snapshots/2026-12-04/report.md").read_text(encoding="utf-8").splitlines() if "Risk budget" in l or l.startswith("- **Regime")]}
save()

# ---------------------------------------------------------------- TELEGRAM
T: dict = {}
OUT["telegram"] = T
from ipos.export import telegram as TG  # noqa: E402

T["dispatch_dry_run_returns_before_send"] = {"dry_run_branch_line": [i + 1 for i, l in enumerate((REPO / "ipos/export/telegram.py").read_text(encoding="utf-8").splitlines()) if "if dry_run:" in l],
                                              "send_call_line": [i + 1 for i, l in enumerate((REPO / "ipos/export/telegram.py").read_text(encoding="utf-8").splitlines()) if "resp = send_telegram_message(" in l]}
snaps = sorted(p for p in (REPO / "data/exports/snapshots").iterdir() if p.is_dir() and re.match(r"\d{4}-\d{2}-\d{2}$", p.name))
T["snapshot_dirs_total"] = len(snaps)
T["snapshot_dirs_with_report_md"] = sum(1 for p in snaps if (p / "report.md").exists())
last3 = [p for p in snaps if (p / "report.md").exists()][-3:]
T["last3"] = [p.name for p in last3]


def num_tokens(s):
    return re.findall(r"\d[\d.,]*\d|\d", s)


def sections(txt):
    return {
        "title": bool(re.search(r"#\s*IPOS Weekly Report\s*—\s*[0-9]{4}-[0-9]{2}-[0-9]{2}", txt)),
        "risk_budget": bool(re.search(r"-\s*\*\*Risk budget:\*\*\s*(.+)", txt)),
        "confidence": bool(re.search(r"-\s*\*\*Confidence:\*\*\s*(.+)", txt)),
        "breadth": bool(re.search(r"-\s*\*\*Breadth:\*\*\s*(.+)", txt)),
        "regime": bool(re.search(r"-\s*\*\*Regime:\*\*\s*([A-Za-z0-9_-]+)", txt)),
        "risk_scaler": bool(re.search(r"risk_scaler\s*([0-9.]+)", txt)),
        "stance_vector": bool(re.search(r"### Stance vector\s*\n\| Dimension \| Tilt \|\s*\n\|---\|---\|\s*\n([\s\S]*?)(?=\n## |\Z)", txt)),
        "contradictions": bool(re.search(r"## Contradictions\s*\n([\s\S]*?)(?=\n## |\Z)", txt)),
        "order_ticket_summary": bool(re.search(r"## Staged Broker Order Tickets[^\n]*\n_([^_]+)_", txt)),
        "batch1_table": bool(re.search(r"### Batch 1: Capital Release & Risk Reduction[\s\S]*?\| Priority \| Broker[\s\S]*?\n([\s\S]*?)(?=\n### |\n## |\Z)", txt)),
    }


def md_risk(s):
    return {"underscore": s.count("_"), "asterisk": s.count("*"), "backtick": s.count("`"), "open_bracket": s.count("["),
            "lines_odd_asterisk": sum(1 for l in s.splitlines() if l.count("*") % 2), "lines_odd_underscore": sum(1 for l in s.splitlines() if l.count("_") % 2),
            "lines_odd_backtick": sum(1 for l in s.splitlines() if l.count("`") % 2)}


T["per_report"] = {}
for p in last3:
    txt = (p / "report.md").read_text(encoding="utf-8")
    d = TG.extract_digest_from_report(txt)
    lines = d.splitlines()
    ticket_lines = [l for l in lines if l.startswith("• *") and "x " in l and "@" in l]
    toks = num_tokens(d)
    offending = [t for t in toks if t not in txt]
    summary_line = next((l for l in lines if l.startswith("_") and l.endswith("_") and not l.startswith("_Det")), "")
    T["per_report"][p.name] = {
        "chars": len(d), "under_3900": len(d) <= 3900, "truncated_marker": "Truncated" in d,
        "sections_found": sections(txt), "sections_missing": [k for k, x in sections(txt).items() if not x],
        "ticket_lines": len(ticket_lines), "ticket_lines_with_share_token": sum(1 for l in ticket_lines if re.search(r"\d+x ", l)),
        "ticket_lines_with_limit_token": sum(1 for l in ticket_lines if re.search(r"@ \S+", l)),
        "ticket_lines_with_value_token": sum(1 for l in ticket_lines if "(~" in l),
        "more_tickets_line": any("more tickets" in l for l in lines),
        "ticket_summary_line_present": bool(summary_line), "ticket_summary_number_tokens": len(num_tokens(summary_line)),
        "ticket_summary_currency_markers": len(re.findall(r"€|\$|EUR|USD|CHF", summary_line)),
        "digest_numbers_total": len(toks), "digest_numbers_not_verbatim_in_report": len(offending),
        "markdown_risk_digest": md_risk(d),
        "markdown_risk_ticket_lines_only": md_risk("\n".join(ticket_lines)),
        "report_md_sections_h2": re.findall(r"^## .+$", txt, flags=re.M)[:0] or len(re.findall(r"^## ", txt, flags=re.M)),
    }

# deleted-section test on the latest report (in memory only)
latest = (last3[-1] / "report.md").read_text(encoding="utf-8")
base_d = TG.extract_digest_from_report(latest)


def drop_section(txt, head, level):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", txt, flags=re.M)
    if not m:
        return None
    start = m.start()
    stop_rx = r"\n## " if level == 2 else r"\n##+ "
    mm = re.search(stop_rx, txt[m.end():])
    end = m.end() + (mm.start() + 1 if mm else len(txt) - m.end())
    return txt[:start] + txt[end:]


def drop_line(txt, key):
    return "\n".join(l for l in txt.splitlines() if key not in l)


tests = {
    "Contradictions": drop_section(latest, "## Contradictions", 2),
    "Stance vector": drop_section(latest, "### Stance vector", 3),
    "Staged Broker Order Tickets": drop_section(latest, "## Staged Broker Order Tickets", 2),
    "Batch 1": drop_section(latest, "### Batch 1: Capital Release & Risk Reduction", 3),
    "Risk budget line": drop_line(latest, "**Risk budget:**"),
    "Confidence line": drop_line(latest, "**Confidence:**"),
    "Breadth line": drop_line(latest, "**Breadth:**"),
    "Regime line": drop_line(latest, "**Regime:**"),
    "risk_scaler token": latest.replace("risk_scaler", "rscaler"),
}
T["deleted_section_test"] = {}
for k, t in tests.items():
    if t is None:
        T["deleted_section_test"][k] = {"section_found_to_delete": False}
        continue
    d = TG.extract_digest_from_report(t)
    low = d.lower()
    T["deleted_section_test"][k] = {
        "digest_changed": d != base_d,
        "says_missing_explicitly": any(w in low for w in ("missing", "not found", "absent", "unavailable")),
        "prints_NA_default": "N/A" in d and "N/A" not in base_d,
        "prints_none_flagged_default": ("None flagged this week" in d) and ("None flagged this week" not in base_d),
        "prints_no_capital_release_default": ("No capital release actions staged" in d) and ("No capital release actions staged" not in base_d),
        "prints_scaler_1_0_default": ("Scaler: `1.0`" in d) and ("Scaler: `1.0`" not in base_d),
        "default_printed_as_data": (("N/A" in d and "N/A" not in base_d) or ("None flagged this week" in d and "None flagged this week" not in base_d)
                                    or ("No capital release actions staged" in d and "No capital release actions staged" not in base_d)
                                    or ("Scaler: `1.0`" in d and "Scaler: `1.0`" not in base_d)),
    }
# text-only report with no matching sections
d_empty = TG.extract_digest_from_report("# nothing here")
T["empty_report_digest_chars"] = len(d_empty)
T["empty_report_prints_defaults"] = {"NA_count": d_empty.count("N/A"), "none_flagged": "None flagged" in d_empty, "no_capital": "No capital release" in d_empty, "scaler_1_0": "`1.0`" in d_empty}
# sender overlap
tg_src = (REPO / "ipos/export/telegram.py").read_text(encoding="utf-8")
sd_src = (REPO / "ipos/alerts/sender.py").read_text(encoding="utf-8")
T["sender_overlap"] = {
    "export_telegram": {"parse_mode": re.findall(r'"parse_mode":\s*"([A-Za-z0-9]+)"', tg_src), "env_vars": sorted(set(re.findall(r'environ\.get\("([A-Z_]+)"', tg_src))),
                        "callers": grep_files(r"export\.telegram|dispatch_weekly_digest", ["ipos/", "scripts/", "tests/"]),
                        "tests": grep_files(r"export\.telegram|extract_digest_from_report|dispatch_weekly_digest", ["tests/"])},
    "alerts_sender": {"parse_mode": re.findall(r'"parse_mode":\s*"([A-Za-z0-9]+)"', sd_src), "env_vars": sorted(set(re.findall(r'environ\.get\("([A-Z_]+)"', sd_src))),
                      "callers": grep_files(r"alerts\.sender|from \.sender|from ipos\.alerts import sender|send_telegram_message", ["ipos/alerts/", "scripts/", "tests/"], skip=["ipos/alerts/sender.py"]),
                      "docstring_line1_3": lines_of("ipos/alerts/sender.py", 1, 3)},
    "functions_identical_body": None,
}
def body(s):
    m = re.search(r"def send_telegram_message[\s\S]*?\n    return data", s)
    return re.sub(r"\s+", " ", m.group(0)) if m else ""
a, b = body(tg_src), body(sd_src)
T["sender_overlap"]["functions_identical_body"] = (a == b) or (re.sub(r"[^a-z]", "", a.lower()).count("") and re.sub(r"[^a-z]", "", a.lower()) == re.sub(r"[^a-z]", "", b.lower()))
T["sender_overlap"]["body_normalized_equal"] = (re.sub(r"[^a-z]", "", a.lower()) == re.sub(r"[^a-z]", "", b.lower()))
# D2 evidence (lines only, no secrets)
d2 = {}
for rel, ln in (("orchestration/chart-alerts-runs/runs-out/RUN-04.md", 60), ("05_blueprint/specs/chart-alerts/digest-sender.md", 132)):
    try:
        d2[f"{rel}:{ln}"] = lines_of(rel, ln).strip()[:240]
    except Exception as e:  # noqa: BLE001
        d2[f"{rel}:{ln}"] = f"ERR {type(e).__name__}"
T["D2_cited_lines"] = d2
hits = []
for p in (REPO / "orchestration").rglob("*"):
    if p.is_file() and p.suffix in (".md", ".json", ".yaml", ".txt", ".log"):
        s = p.read_text(encoding="utf-8", errors="ignore")
        for kw in ("message_id", '"ok": true', "SENT", "real send"):
            if kw in s:
                hits.append([str(p.relative_to(REPO)).replace("\\", "/"), kw])
T["D2_grep_hits_orchestration"] = hits[:40]
T["D2_hits_excluding_spec_review"] = [h for h in hits if "spec-review" not in h[0]][:40]
for ext in ("*.log", "*.jsonl"):
    pass
T["log_files_mentioning_telegram_sendMessage_ok"] = [str(p.relative_to(REPO)).replace("\\", "/") for p in (REPO / "logs").rglob("*") if p.is_file() and 'sendMessage' in p.read_text(encoding="utf-8", errors="ignore")][:10] if (REPO / "logs").exists() else "no logs dir"
save()

# ---------------------------------------------------------------- KARAKEEP
K: dict = {}
OUT["karakeep"] = K
exts = {".py", ".md", ".yaml", ".toml", ".ps1"}
rx = re.compile("karakeep", re.I)
excl_pref = ("docs/architecture/openclaw_research/", "05_blueprint/research/")
files = []
for p in repo_files(exts):
    rel = str(p.relative_to(REPO)).replace("\\", "/")
    if rel.startswith(excl_pref):
        continue
    try:
        if rx.search(p.read_text(encoding="utf-8", errors="ignore")):
            files.append(rel)
    except OSError:
        pass
files.sort()
K["count_all_excl_sources_and_two_dirs"] = len(files)
K["count_excl_spec_review_outputs"] = len([f for f in files if not f.startswith("orchestration/spec-review/")])
K["count_excl_orchestration_spec_review_and_chart_runs"] = len([f for f in files if not f.startswith("orchestration/spec-review/")])
by = {}
for f in files:
    by.setdefault(f.split("/")[0] if "/" in f else "(root)", []).append(f)
K["by_top_dir"] = {k: len(x) for k, x in sorted(by.items(), key=lambda kv: -len(kv[1]))}
K["code_and_tests_py"] = [f for f in files if f.endswith(".py")]
K["ps1_toml_yaml"] = [f for f in files if f.endswith((".ps1", ".toml", ".yaml"))]
K["exists"] = {f: (REPO / f).exists() for f in ("ipos/etl/karakeep.py", "tests/test_karakeep_adapter.py", "tests/test_karakeep_ingest.py", "ROADMAP_FUTURE_STEPS.md", "05_blueprint/decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md")}
K["docling_trafilatura_hits_code_and_pyproject"] = grep_files(r"(?i)docling|trafilatura", ["ipos/", "scripts/", "pyproject.toml", "configs/", "tests/"])
K["docling_trafilatura_hits_any_text_excl_research"] = [f for f in grep_files(r"(?i)docling|trafilatura", [""], exts=(".py", ".toml", ".yaml", ".ps1", ".txt")) if not f.startswith(excl_pref)][:15]
K["karakeep_in_pyproject_or_state"] = {f: bool(rx.search((REPO / f).read_text(encoding="utf-8", errors="ignore"))) for f in ("pyproject.toml", "PROJECT_STATE.md", "orchestration/state.yaml") if (REPO / f).exists()}
K["agents_md_names_karakeep"] = bool(rx.search((REPO / "AGENTS.md").read_text(encoding="utf-8")))
K["research_intake_scripts"] = sorted(str(p.relative_to(REPO)).replace("\\", "/") for p in (REPO / "scripts").glob("*research*")) + sorted(str(p.relative_to(REPO)).replace("\\", "/") for p in (REPO / "scripts").glob("fetch_*"))
save()

# ---------------------------------------------------------------- misc drift (D7, D8, D10, H7)
M: dict = {}
OUT["misc"] = M
M["registry_120_referenced_by_files"] = [f for f in grep_files(r"registry_120", [""], exts=(".py", ".ps1", ".yaml", ".md", ".sh", ".toml")) if not f.startswith(("orchestration/spec-review/", "Sources/"))][:30]
M["ipos_modules_referencing_registry_120"] = [f for f in M["registry_120_referenced_by_files"] if f.startswith("ipos/")]
M["classify_history_consumers"] = grep_files(r"classify_history", ["ipos/", "scripts/", "tests/"])
M["classify_from_db_consumers"] = grep_files(r"classify_from_db", ["ipos/", "scripts/", "tests/"])
M["regime_py_lines_ohlc_fallback"] = [i + 1 for i, l in enumerate((REPO / "ipos/aggregate/regime.py").read_text(encoding="utf-8").splitlines()) if "def classify_from_db" in l or "prefer real weekly OHLC" in l or "return classify_history" in l]
M["derive_py_lines"] = [i + 1 for i, l in enumerate((REPO / "ipos/alerts/rules/derive.py").read_text(encoding="utf-8").splitlines()) if "classify_history" in l]
M["derive_py_passes_highs_lows"] = "self._h[:i + 1]" in (REPO / "ipos/alerts/rules/derive.py").read_text(encoding="utf-8")
M["ledger_scratch_script_exists"] = Path(r"C:\Users\gehma\AppData\Local\Temp\claude\5380db6ccb48ef4d\0a91a611-854e-45e0-874b-acda95a16423\scratchpad\smoke_unwired.py").exists()
M["ledger_mentions_scratch_path"] = "smoke_unwired.py" in (REPO / "05_blueprint/specs/COMPONENT_LEDGER.md").read_text(encoding="utf-8")
# H7 paths named in prompts
hv = (REPO / "HANDOVER_SPEC_REVIEW_CONTINUATION_2026-12-07.md").read_text(encoding="utf-8")
paths = sorted(set(re.findall(r"(?:`|\s)((?:05_blueprint|ipos|configs|data|tests|scripts)/[A-Za-z0-9_./\-]+\.[A-Za-z0-9]+)", hv)))
M["h7_paths_named"] = {p: (REPO / p).exists() for p in paths}
M["h7_missing"] = [p for p, ok in M["h7_paths_named"].items() if not ok]
M["h7_snapshot_dir_exists"] = (REPO / "data/exports/snapshots/2026-12-04").exists()
M["handover_run_py_call_site_exists"] = (REPO / "ipos/run.py").exists()
M["run_py_has_aggregate_step_text"] = [i + 1 for i, l in enumerate((REPO / "ipos/run.py").read_text(encoding="utf-8").splitlines()) if re.search(r"aggregate|agg_", l)][:8]
save()
print("done", OUT["run_utc"])


# ---------------------------------------------------------------- EXTRA checks added after first pass
X: dict = {}
OUT["extra"] = X
# fact_weekly vs prod weekly closes: which weeks differ
bad = []
for d, c in zip(pr_dates, pr_c):
    dd = dt.date.fromisoformat(d)
    k = (dd.isocalendar()[0], dd.isocalendar()[1])
    if abs(c / fw[k] - 1) * 100 > 0.5:
        bad.append({"prod_week_monday": d, "diff_pct": round((c / fw[k] - 1) * 100, 2)})
X["weeks_prod_vs_fact_weekly_over_0p5pct"] = bad
X["fact_weekly_spx_weekday_counts"] = {str(k): v for k, v in con.execute("select dayofweek(as_of_date), count(*) from fact_weekly where series_id='SPX' group by 1 order by 1").fetchall()}
X["fact_weekly_spx_vintage_by_year_of_7_rows"] = [[str(r[0]), r[1]] for r in con.execute("select as_of_date, vintage_id from fact_weekly where series_id='SPX' and vintage_id='SPX@2026-10-02' order by 1").fetchall()]
# weekly returns extremes in each input
for nm, cc, dd_ in (("fallback", fb_closes, fb_dates), ("prod", pr_c, pr_dates)):
    r = np.diff(cc) / np.array(cc[:-1])
    idx = np.argsort(r)[:3]
    X[f"worst3_weekly_returns_{nm}"] = [{"week_end": dd_[i + 1], "ret_pct": round(float(r[i]) * 100, 2)} for i in idx]
# candidate registry fields for the ids missing from the snapshot
c120 = {x["series_id"]: x for x in R120}
miss120 = A["missing_ids_in_120"]
X["missing_ids_in_120_needs_verification_true"] = sum(1 for m in miss120 if c120[m].get("needs_verification"))
X["missing_ids_in_120_source_types"] = {}
for m in miss120:
    srcs = c120[m].get("sources") or []
    t0 = srcs[0].get("type") if srcs and isinstance(srcs[0], dict) else str(c120[m].get("source_type"))
    X["missing_ids_in_120_source_types"][t0] = X["missing_ids_in_120_source_types"].get(t0, 0) + 1
X["missing_ids_in_120_with_any_row_in_fact_weekly_or_observation"] = [m for m in miss120 if m in fw_ids or con.execute("select count(*) from fact_observation where series_id=?", [m]).fetchone()[0] > 0]
X["promote_default_38_ids_in_neededset"] = sorted(set(prom) & set(miss120))
X["promote_default_38_first3_last3"] = prom[:3] + prom[-3:]
# stale indicators in snapshot
X["stale_indicator_ids"] = sorted(i["id"] for i in snap["indicators"] if i.get("stale"))
X["R092_source_line"] = [l.strip() for l in src.splitlines() if '"R092"' in l or ("R092" in l)][:2]
rsl = src.splitlines()
X["R092_block"] = " ".join(x.strip() for x in rsl[[i for i, l in enumerate(rsl) if '"R092"' in l][0]: [i for i, l in enumerate(rsl) if '"R092"' in l][0] + 4])[:400]
# reports identical across weeks?
import hashlib
def norm(t):
    return re.sub(r"\d{4}-\d{2}-\d{2}", "DATE", t)
hs = {p.name: hashlib.sha1(norm((p / "report.md").read_text(encoding="utf-8")).encode()).hexdigest()[:10] for p in snaps}
X["report_md_hash_after_date_mask"] = hs
X["reports_distinct_after_mask"] = len(set(hs.values()))
# H7 extras named in prompts but not path-formatted
X["h7_extra_paths"] = {f: (REPO / f).exists() for f in ("ROADMAP_FUTURE_STEPS.md", "06_modular_pipeline_alignment/ROADMAP_FUTURE_STEPS.md", ".env.example", "data/exports/snapshots/2026-12-04/report.html", "okf_validator.py", "05_blueprint/okf_validator.py", "scripts/okf_validator.py")}
X["okf_validator_found"] = [str(p.relative_to(REPO)).replace("\\", "/") for p in REPO.rglob("okf_validator.py") if ".venv" not in str(p)][:5]
X["m07_plan_files"] = [str(p.relative_to(REPO)).replace("\\", "/") for p in (REPO / "05_blueprint" / "meso").glob("*07*")][:5] if (REPO / "05_blueprint" / "meso").exists() else []
X["roadmap_step1_karakeep_lines"] = [l.strip()[:160] for l in (REPO / "06_modular_pipeline_alignment/ROADMAP_FUTURE_STEPS.md").read_text(encoding="utf-8").splitlines() if re.search("karakeep", l, re.I)][:3] if (REPO / "06_modular_pipeline_alignment/ROADMAP_FUTURE_STEPS.md").exists() else None
X["agents_md_karakeep_lines"] = [l.strip()[:200] for l in (REPO / "AGENTS.md").read_text(encoding="utf-8").splitlines() if re.search("karakeep", l, re.I)]
X["engine_docstring_close_only_claim"] = [l.strip() for l in (REPO / "ipos/backtest/engine.py").read_text(encoding="utf-8").splitlines()[:8] if "close-only" in l]
X["regime_docstring_close_only_claim"] = [l.strip() for l in (REPO / "ipos/aggregate/regime.py").read_text(encoding="utf-8").splitlines()[:8] if "Close-only" in l or "close-only" in l.lower()][:2]
X["engine_alignment_context"] = [l.strip() for l in (REPO / "ipos/backtest/engine.py").read_text(encoding="utf-8").splitlines()[259:265]]
X["simulate_scaled_doc"] = inspect.getdoc(E.simulate_scaled)
X["risk_budget_series_doc_first_lines"] = inspect.getdoc(E.risk_budget_series).splitlines()[:2]
rp = (REPO / "ipos/run.py").read_text(encoding="utf-8").splitlines()
X["run_py_key_lines"] = [[i + 1, l.strip()[:110]] for i, l in enumerate(rp) if re.search(r"classify_from_db|export_snapshot|write_report|render|def run|def main|log_run|run_log", l)][:14]
# D2: context of message_id / SENT in goose logs (keyword +-60 chars; no token digits expected)
ctx = []
for fn in ("RUN-04.20261209-191730.goose.json",):
    t = (REPO / "orchestration/chart-alerts-runs" / fn).read_text(encoding="utf-8", errors="ignore")
    for kw in ("message_id", "SENT"):
        for m in list(re.finditer(kw, t))[:3]:
            ctx.append([fn, kw, re.sub(r"\d{6,}", "<digits>", t[max(0, m.start() - 70): m.end() + 70])])
X["D2_message_id_SENT_contexts"] = ctx
# chart-alert real-send evidence: any run output saying a real message was delivered
X["D2_files_with_delivered_or_real_send_done"] = []
for p in (REPO / "orchestration/chart-alerts-runs").rglob("*.md"):
    tt = p.read_text(encoding="utf-8", errors="ignore")
    if re.search(r"(?i)delivered to telegram|message_id\s*[:=]\s*\d|status\s*[:=]\s*SENT|real send (done|ok|passed)", tt):
        X["D2_files_with_delivered_or_real_send_done"].append(str(p.relative_to(REPO)).replace("\\", "/"))
save()
print("extra done")

# ---------------------------------------------------------------- EXTRA2
X2: dict = {}
OUT["extra2"] = X2
# posture with the rule list emptied (only base tilts, contradiction triggers, regime damping, S30 logic remain)
_saved = list(RE.RULES)
RE.RULES.clear()
v0 = RE.advise(copy.copy(state))
RE.RULES.extend(_saved)
X2["posture_with_no_rules"] = {"posture": v0.posture, "net_tilt": round(sum(v0.tilts.values()), 4), "confidence": v0.confidence}
X2["posture_with_all_rules"] = {"posture": v.posture, "net_tilt": round(sum(v.tilts.values()), 4), "confidence": v.confidence}
X2["high_severity_fired_ids"] = [r.rule_id for r in v.fired_rules if r.severity == "high"]
X2["rules_restored_n"] = len(RE.RULES)
# true recall vs the engine's 'by_regime_recall' (which is per predicted label)
for nm in ("fallback", "prod"):
    cf = B[nm]["accuracy"]["confusion"]
    col = {}
    for pr, slot in cf.items():
        for ac, k in slot.items():
            col[ac] = col.get(ac, 0) + k
    X2[f"true_recall_by_realized_{nm}"] = {a: round(cf.get(a, {}).get(a, 0) / col[a] * 100, 2) for a in col}
    X2[f"engine_by_regime_recall_is_precision_{nm}"] = {p: round(cf[p].get(p, 0) / sum(cf[p].values()) * 100, 2) for p in cf}
    X2[f"engine_reported_by_regime_recall_{nm}"] = B[nm]["accuracy"]["recall_by_regime"]
# seminar rulebook sources
rj = [json.loads(l) for l in (REPO / "03_extract/rules.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
X2["rules_jsonl_n"] = len(rj)
X2["rules_jsonl_keys"] = sorted(rj[0].keys())
X2["rules_jsonl_id_style_sample"] = [r["id"] for r in rj[:3]]
X2["rules_jsonl_ids_matching_R_number"] = sum(1 for r in rj if re.match(r"^R\d{3}", r["id"]))
rj_text = (REPO / "03_extract/rules.jsonl").read_text(encoding="utf-8")
X2["advisor_rule_ids_found_in_rules_jsonl"] = sum(1 for r in RE.RULES if r.rule_id in rj_text)
X2["advisor_rule_names_found_in_rules_jsonl"] = sum(1 for r in RE.RULES if r.name.lower() in rj_text.lower())
X2["rules_jsonl_scopes"] = {}
for r in rj:
    X2["rules_jsonl_scopes"][r.get("scope")] = X2["rules_jsonl_scopes"].get(r.get("scope"), 0) + 1
X2["rules_jsonl_with_page_refs"] = sum(1 for r in rj if r.get("page_refs"))
X2["rules_jsonl_needs_verification_true"] = sum(1 for r in rj if r.get("needs_verification"))
pj = [l for l in (REPO / "03_extract/process.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
X2["process_jsonl_n"] = len(pj)
X2["advisor_other_files_citing_rule_ids"] = [f for f in grep_files(r"\bR038\b", [""], exts=(".md", ".yaml", ".jsonl")) if not f.startswith((".agents", "orchestration", "Sources"))][:6]
import difflib
a_l = [re.sub(r"\s+", " ", l.strip()) for l in tg_src.splitlines()]
b_l = [re.sub(r"\s+", " ", l.strip()) for l in sd_src.splitlines()]
def fn_lines(ls):
    i = next(k for k, l in enumerate(ls) if l.startswith("def send_telegram_message"))
    j = next(k for k, l in enumerate(ls) if l == "return data")
    return ls[i:j + 1]
fa, fb = fn_lines(a_l), fn_lines(b_l)
X2["sender_function_diff_lines"] = [l for l in difflib.unified_diff(fa, fb, lineterm="", n=0) if l[:1] in "+-" and not l.startswith(("+++", "---"))][:10]
X2["karakeep_files_added_by_spec_review_work"] = [f for f in files if f.startswith("orchestration/spec-review/")]
X2["karakeep_count_without_agents_dir"] = len([f for f in files if not f.startswith((".agents/", "orchestration/spec-review/"))])
X2["karakeep_live_rule_files"] = [f for f in ("AGENTS.md", "PROJECT_STATE.md", "orchestration/state.yaml", "README.md", "HANDOVER.md") if f in files]
X2["intake_dirs_exist"] = {d: (REPO / d).exists() for d in ("data/inbox", "data/inbox/research", "ipos/evidence")}
X2["handover_lean_docling_exists"] = (REPO / "HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md").exists()
X2["okf_validator_in_repo"] = (REPO / "okf_validator.py").exists()
save()
print("extra2 done")
