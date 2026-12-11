"""Phase 0 premise checks for the spec review (read-only).

Run: C:\\GitDev\\Investment\\.venv\\Scripts\\python.exe orchestration\\spec-review\\phase0\\p0_checks.py
Writes p0_checks.json next to this file. Opens the warehouse read_only=True.
Prints no order-ticket contents: Telegram ticket lines are counted, not shown.
"""
from __future__ import annotations

import datetime as dt
import inspect
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
OUT = Path(__file__).with_name("p0_checks.json")
SNAP = REPO / "data" / "exports" / "snapshots" / "2026-12-04"

res: dict = {"run_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
             "python": sys.version.split()[0]}

# --- Backtester premises -------------------------------------------------------
import duckdb  # noqa: E402

con = duckdb.connect(str(REPO / "data" / "warehouse.duckdb"), read_only=True)
cols = [r[0] for r in con.execute("describe fact_weekly").fetchall()]
spx_like = [r[0] for r in con.execute(
    "select distinct series_id from fact_weekly where upper(series_id) like '%SPX%' "
    "or upper(series_id) like '%GSPC%' or upper(series_id) like '%SP500%' order by 1").fetchall()]
rows = con.execute("select as_of_date, value, vintage_id from fact_weekly "
                   "where series_id='SPX' order by 1").fetchall()
syn = [r for r in rows if str(r[2]).startswith("synthetic")]
real = [r for r in rows if not str(r[2]).startswith("synthetic")]
dup_dates = con.execute("select count(*) from (select as_of_date from fact_weekly where series_id='SPX' "
                        "and vintage_id not like 'synthetic%' group by 1 having count(*)>1)").fetchone()[0]
vint = con.execute("select split_part(vintage_id,'_',1) p, count(*) from fact_weekly where series_id='SPX' "
                   "group by 1 order by 2 desc").fetchall()
res["backtest"] = {
    "fact_weekly_columns": cols,
    "spx_like_series": spx_like,
    "spx_rows_total": len(rows),
    "spx_rows_synthetic": len(syn),
    "spx_rows_real": len(real),
    "spx_real_span": [str(real[0][0]), str(real[-1][0])] if real else None,
    "spx_real_duplicate_dates": dup_dates,
    "spx_vintage_prefix_counts": [[p, n] for p, n in vint],
    "run_backtest_signature": str(inspect.signature(__import__("ipos.backtest.engine", fromlist=["x"]).run_backtest)),
}
con.close()

from ipos.backtest.engine import run_backtest  # noqa: E402

if real:
    rep = run_backtest([str(r[0]) for r in real], [float(r[1]) for r in real])
    dd = rep.drawdown_suppression
    res["backtest"]["rerun_default_params_no_highs_lows"] = {
        "accuracy_pct": rep.regime_accuracy.accuracy_pct,
        "n_evaluated": rep.regime_accuracy.n_weeks_evaluated,
        "ambiguous": rep.regime_accuracy.ambiguous,
        "static_max_dd_pct": dd.static_max_dd_pct,
        "scaled_max_dd_pct": dd.scaled_max_dd_pct,
        "suppression_pct": dd.suppression_pct,
        "avg_risk_budget": dd.avg_risk_budget,
        "time_in_market_pct": dd.time_in_market_pct,
        "static_total_return_pct": rep.static_metrics.total_return_pct,
        "scaled_total_return_pct": rep.scaled_metrics.total_return_pct,
    }

# --- Advisor premises ----------------------------------------------------------
from ipos.advisor import rule_engine as re_mod  # noqa: E402

src = (REPO / "ipos" / "advisor" / "rule_engine.py").read_text(encoding="utf-8")
snap = json.loads((SNAP / "snapshot.json").read_text(encoding="utf-8"))


def state(spread: dict) -> "re_mod.AdvisorState":
    return re_mod.AdvisorState(
        as_of=snap["as_of"],
        module_scores={m["module"]: m["score"] for m in snap["modules"]},
        module_confidence={m["module"]: m["confidence"] for m in snap["modules"]},
        module_spread=spread,
        indicator_scores={i["id"]: i["score"] for i in snap["indicators"]},
        indicator_values={i["id"]: i["value"] for i in snap["indicators"]},
        regime=snap["regime"]["label"], regime_confidence=snap["regime"]["confidence"],
        contradictions=snap["contradictions"],
    )


v0 = re_mod.advise(state({}))
v1 = re_mod.advise(state({m["module"]: 99.0 for m in snap["modules"]}))
fired0 = sorted(h.rule_id for h in v0.fired_rules)
fired1 = sorted(h.rule_id for h in v1.fired_rules)
reg = (REPO / "configs" / "registry.yaml").read_text(encoding="utf-8")
reg120 = (REPO / "configs" / "registry_120.yaml").read_text(encoding="utf-8")
users_120 = sorted(str(p.relative_to(REPO)) for p in (REPO / "ipos").rglob("*.py")
                   if "registry_120" in p.read_text(encoding="utf-8", errors="ignore"))
res["advisor"] = {
    "snapshot_keys": sorted(snap.keys()),
    "snapshot_indicator_count": len(snap["indicators"]),
    "rule_ids_in_source": len(set(re.findall(r'"(R\d{3}[A-Za-z0-9_]*)"', src))),
    "rules_registered": len(getattr(re_mod, "RULES", []) or []),
    "lambda_true_count": src.count("lambda s: True"),
    "risk_scaler_defs": [f"{p}:{i}" for p in ("ipos/aggregate/regime.py", "ipos/advisor/rule_engine.py")
                         for i, l in enumerate((REPO / p).read_text(encoding="utf-8").splitlines(), 1)
                         if re.match(r"\s*RISK_SCALER\s*=", l)],
    "spread_rules_in_source": len(re.findall(r"module_spread\.get\(", src)),
    "spread_empty": {"posture": v0.posture, "confidence": v0.confidence,
                     "fired": len(fired0), "skipped": len(v0.skipped_rules)},
    "spread_99_all_modules": {"posture": v1.posture, "confidence": v1.confidence,
                              "fired": len(fired1), "skipped": len(v1.skipped_rules)},
    "rules_fired_only_when_spread_supplied": sorted(set(fired1) - set(fired0)),
    "registry_yaml_id_lines": len(re.findall(r"^\s*-\s*id:", reg, flags=re.M)),
    "registry_120_yaml_id_lines": len(re.findall(r"^\s*-\s*id:", reg120, flags=re.M)),
    "ipos_modules_referencing_registry_120": users_120,
    "report_stance_lines": [l.strip() for l in (SNAP / "report.md").read_text(encoding="utf-8").splitlines()
                            if l.startswith("- **") and any(k in l for k in ("Risk budget", "Regime", "Confidence"))][:5],
}

# --- Telegram premises (dry run, nothing sent, ticket contents masked) --------
from ipos.export import telegram as tg  # noqa: E402

tg_res = {}
for d in sorted(p.parent.name for p in (REPO / "data" / "exports" / "snapshots").glob("*/report.md"))[-3:]:
    text = (REPO / "data" / "exports" / "snapshots" / d / "report.md").read_text(encoding="utf-8")
    dig = tg.extract_digest_from_report(text)
    tg_res[d] = {
        "chars": len(dig),
        "ticket_lines": sum(1 for l in dig.splitlines() if l.startswith("• *") and "@" in l),
        "has_cash_or_value_tokens": bool(re.search(r"(EUR|€|~\d)", dig)),
        "missing_markers": [l for l in dig.splitlines() if re.search(r"(?i)missing|not found|n/a", l)],
        "headers": [l[:60] for l in dig.splitlines()
                    if l[:1] and not l[0].isascii() and not l.startswith("•")][:12],
    }
res["telegram"] = {"per_report": tg_res,
                   "dispatch_signature": str(inspect.signature(tg.dispatch_weekly_digest))}

OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
print(f"wrote {OUT} at {res['run_utc']}")
