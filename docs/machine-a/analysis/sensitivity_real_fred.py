import sys, io, math, datetime as dt
sys.path.insert(0, r"C:\GitDev\Investment")
import numpy as np, pandas as pd, requests, duckdb
from ipos.config.load import load_registry
from ipos.transforms.scoring import band_score
reg = load_registry()
FAKE = ["DFF","DTWEXBGS","HY_OAS","ICSA","IG_OAS","NFCI","UMCSENT","WALCL","WRESBAL"]
ASOF = pd.Timestamp("2026-12-04")
d = reg.defaults
con = duckdb.connect(r"C:\GitDev\Investment\data\warehouse.duckdb", read_only=True)
cur = dict(con.execute("select series_id, score_0_100 from fact_score where as_of_date=DATE '2026-12-04'").fetchall())
real_scores, real_last = {}, {}
for sid in FAKE:
    e = reg.by_id(sid); loc = e.sources[0].locator
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": loc}, timeout=60)
    df = pd.read_csv(io.StringIO(r.text)); df.columns=["d","v"]
    df["v"]=pd.to_numeric(df["v"],errors="coerce"); df=df.dropna(); df["d"]=pd.to_datetime(df["d"])
    df = df[df.d<=ASOF]
    fr = pd.date_range(end=ASOF, periods=400, freq="7D")
    s = df.set_index("d")["v"].sort_index()
    wk = s.reindex(s.index.union(fr)).ffill().reindex(fr)
    # FRED HY/IG are in % ; keep as-is
    sp = e.scoring_params
    pl = sp.lookback_weeks or d.percentile_lookback_weeks
    zl = sp.z_lookback_weeks or d.zscore_lookback_weeks
    k = sp.z_k or d.zscore_k
    if e.scoring_method=="percentile":
        w = wk.iloc[-pl:].to_numpy(); sc = float(np.mean(w<=w[-1])*100); sc = sc if e.higher_is_better else 100-sc
    elif e.scoring_method=="zscore":
        w = wk.iloc[-zl:].to_numpy(); sig=w.std(); z=(w[-1]-w.mean())/sig if sig>0 else 0; sc=min(100,max(0,50*(math.tanh(z/k)+1))); sc = sc if e.higher_is_better else 100-sc
    else:
        sc = band_score(wk.iloc[-1], sp.bands)
    real_scores[sid]=sc; real_last[sid]=(df.d.iloc[-1].date(), float(df.v.iloc[-1]))
    print(f"{sid:9s} locator={loc:14s} FRED last {real_last[sid]}  score real={sc:6.2f}  report score={cur[sid]:6.2f}")
w = reg.weights
def budget(sc, drop=()):
    mod={}
    for m, iw in w.module_indicator_weights.items():
        mem=[(s,iw[s]) for s in iw if s in sc and s not in drop and iw[s]>0]
        tw=sum(x for _,x in mem)
        if tw>0: mod[m]=sum(sc[s]*x for s,x in mem)/tw
    rb=w.risk_budget_weights; cov={m:rb[m] for m in mod}
    return sum(cov[m]*mod[m] for m in mod)/sum(cov.values()), mod
A = budget(cur)
B = budget({**cur, **real_scores})
C = budget(cur, drop=set(FAKE))
for name,(b,m) in [("A as reported (fake in)",A),("B fake replaced by real FRED",B),("C fake excluded",C)]:
    print(f"{name:32s} base={b:6.2f} x0.5 = {b*0.5:5.2f}   modules=" + ", ".join(f"{k}:{v:.1f}" for k,v in sorted(m.items())))
