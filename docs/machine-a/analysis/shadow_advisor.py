import sys, json, collections
sys.path.insert(0, r"C:\GitDev\Investment")
import duckdb
from ipos.advisor.rule_engine import AdvisorState, advise, RULES, CONTRADICTION_TRIGGERS
c=duckdb.connect(r"C:\GitDev\Investment\data\warehouse.duckdb",read_only=True)
D="2026-12-04"
ms={m:s for m,s in c.execute("select module_id,module_score from agg_module where as_of_date=?",[D]).fetchall()}
mc={m:s for m,s in c.execute("select module_id,module_confidence from agg_module where as_of_date=?",[D]).fetchall()}
sc=c.execute("select s.series_id,s.score_0_100,d.module_id from fact_score s join dim_series d using(series_id) where as_of_date=?",[D]).fetchall()
isc={a:b for a,b,_ in sc}
spread={}
for m in ms:
    v=[b for a,b,mm in sc if mm==m]; spread[m]=max(v)-min(v) if v else 0
iv={a:b for a,b in c.execute("select series_id,value from fact_weekly where as_of_date=?",[D]).fetchall()}
r=c.execute("select regime_label,regime_confidence from agg_regime where as_of_date=?",[D]).fetchone()
st=AdvisorState(as_of=D,module_scores=ms,module_confidence=mc,module_spread=spread,indicator_scores=isc,indicator_values=iv,regime=r[0],regime_confidence=r[1])
v=advise(st)
print("rules total",len(RULES),"fired",len(v.fired_rules),"skipped(cannot evaluate)",len(v.skipped_rules),"evaluated false",len(RULES)-len(v.fired_rules)-len(v.skipped_rules))
print("posture",v.posture,"confidence",v.confidence)
print("tilts advisor",{k:round(x,2) for k,x in v.tilts.items()})
print("by rulebook:",collections.Counter(r.rulebook for r in RULES))
print("fired:",[(h.rule_id,h.severity) for h in v.fired_rules][:15])
print("skipped sample:",v.skipped_rules[:12])
print("process steps",len(v.process_checklist), collections.Counter(x.get('status') for x in v.process_checklist))
print("module tilts (agg_module):",c.execute("select stance_dim,round(stance_value,2) from agg_module where as_of_date=?",[D]).fetchall())
print("=====FIRED DETAIL")
byid={r.rule_id:r for r in RULES}
for h in v.fired_rules:
    r=byid[h.rule_id]; print(h.rule_id,"|",r.name,"|",r.rulebook,"|",h.severity,"|",r.tilt_delta)
print("=====contradictions in snapshot")
import json
d=json.load(open(r"C:\GitDev\Investment\data\exports\snapshots\2026-12-04\snapshot.json",encoding="utf-8-sig"))
for x in d["contradictions"]: print(x.get("id"),x.get("severity"),x.get("summary"))
print("=====false-but-evaluated sample")
fired={h.rule_id for h in v.fired_rules}; sk=set(v.skipped_rules)
print([ (r.rule_id,r.name) for r in RULES if r.rule_id not in fired and r.rule_id not in sk][:6])
print("=====skipped sample names")
print([ (r.rule_id,r.name) for r in RULES if r.rule_id in sk][:10])
print(v.notes)
print("=====COVERAGE")
sk=set(v.skipped_rules); fi={h.rule_id for h in v.fired_rules}
cov=collections.defaultdict(lambda:[0,0,0])
for r in RULES:
    k=cov[r.rulebook]; k[0]+=1
    if r.rule_id in sk: k[2]+=1
    else: k[1]+=1
for rb,(n,ev,s) in cov.items(): print(rb,"total",n,"evaluated",ev,"not_evaluated",s,"fired",sum(1 for r in RULES if r.rulebook==rb and r.rule_id in fi))
print("=====EVALWEIGHT")
SW={"low":1,"med":2,"high":3}
sk=set(v.skipped_rules)
ev=[r for r in RULES if r.rule_id not in sk]
tot=sum(SW[r.severity] for r in ev); print("evaluated",len(ev),"total severity weight",tot, collections.Counter(r.severity for r in ev))
print("all rules sev",collections.Counter(r.severity for r in RULES))
