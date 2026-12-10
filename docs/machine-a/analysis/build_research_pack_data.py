import sys, json, csv
sys.path.insert(0, r"C:\GitDev\Investment")
import duckdb, pandas as pd
from ipos.config.load import load_registry
reg = load_registry()
OUT = r"C:\GitDev\Investment\docs\machine-a\research-pack\data"
FROZEN = {"DFF","DTWEXBGS","HY_OAS","ICSA","IG_OAS","NFCI","UMCSENT","WALCL","WRESBAL"}
con = duckdb.connect(r"C:\GitDev\Investment\data\warehouse.duckdb", read_only=True)

# 1 catalog
rows=[]
for e in reg.active():
    iw = reg.weights.module_indicator_weights.get(e.module_id, {})
    rows.append(dict(series_id=e.series_id, name=e.name, module=e.module_id, asset_class=e.asset_class,
        frequency=e.frequency, unit=e.unit, scoring_method=e.scoring_method, higher_is_better=e.higher_is_better,
        weight_in_module=iw.get(e.series_id,0.0), module_weight_in_budget=reg.weights.risk_budget_weights.get(e.module_id),
        data_state=("PLACEHOLDER_frozen_2026-07-17" if e.series_id in FROZEN else "live")))
pd.DataFrame(rows).to_csv(OUT+r"\indicators_catalog.csv", index=False)

# 2 weekly series scores, last 260 weeks
last = con.execute("select max(as_of_date) from fact_score").fetchone()[0]
df = con.execute("""select s.as_of_date, s.series_id, d.module_id, round(s.score_0_100,2) score, round(s.confidence_0_100,1) confidence, s.stale
  from fact_score s join dim_series d using(series_id)
  where s.as_of_date > ? - INTERVAL 260 WEEK order by 1,2""", [last]).df()
df["data_state"] = df.series_id.map(lambda x: "PLACEHOLDER" if x in FROZEN else "live")
df.to_csv(OUT+r"\series_scores_weekly_260w.csv", index=False)

# 3 module scores recomputed for every week from series scores and weights
rec=[]
for wk, g in df.groupby("as_of_date"):
    for m, gm in g.groupby("module_id"):
        iw = reg.weights.module_indicator_weights.get(m, {})
        w = [(iw.get(r.series_id,0.0), r.score) for r in gm.itertuples()]
        tw = sum(x for x,_ in w)
        if tw>0:
            fake = sum(iw.get(r.series_id,0.0) for r in gm.itertuples() if r.series_id in FROZEN)/tw
            rec.append(dict(as_of_date=wk, module_id=m, module_score=round(sum(x*s for x,s in w)/tw,2), share_of_module_weight_from_placeholder_series=round(fake,2)))
mod = pd.DataFrame(rec)
mod.to_csv(OUT+r"\module_scores_weekly_260w_recomputed.csv", index=False)
bud = mod.pivot(index="as_of_date", columns="module_id", values="module_score").dropna()
rb = reg.weights.risk_budget_weights
bud["base_risk_budget"] = sum(bud[m]*w for m,w in rb.items())/sum(rb.values())
bud.round(2).to_csv(OUT+r"\base_risk_budget_weekly_recomputed.csv")
print("series rows", len(df), "module rows", len(mod), "budget weeks", len(bud), df.as_of_date.min(), df.as_of_date.max())

# 4 regime history stored
con.execute("select as_of_date, regime_label, regime_confidence, risk_scaler, round(risk_budget_0_100,2) risk_budget, round(confidence_0_100,1) confidence from agg_regime order by 1").df().to_csv(OUT+r"\regime_and_budget_stored_11w.csv", index=False)

# 5 sanitized snapshot
d=json.load(open(r"C:\GitDev\Investment\data\exports\snapshots\2026-12-04\snapshot.json",encoding="utf-8-sig"))
keep=["as_of","scoring_version","schema_version","overall","regime","modules","indicators","breadth","budget_attribution","contradictions","data_quality","flags","top_movers"]
json.dump({k:d[k] for k in keep}, open(OUT+r"\snapshot_2026-12-04_sanitized.json","w",encoding="utf-8"), indent=1)
print("sanitized keys", keep)
