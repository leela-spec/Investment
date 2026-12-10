import pandas as pd, numpy as np
P=r"C:\GitDev\Investment\docs\machine-a\research-pack\data"
m=pd.read_csv(P+r"\module_scores_weekly_260w_recomputed.csv")
b=pd.read_csv(P+r"\base_risk_budget_weekly_recomputed.csv",index_col=0)
last=m[m.as_of_date==m.as_of_date.max()].set_index("module_id").module_score
print("last week modules", last.round(1).to_dict())
for lo,hi in [(40,60),(35,65),(45,55),(30,70)]:
    cnt={"adverse":(last<lo).sum(),"neutral":((last>=lo)&(last<hi)).sum(),"supportive":(last>=hi).sum()}
    allw=m.module_score
    sh=((allw<lo).mean()*100,((allw>=lo)&(allw<hi)).mean()*100,(allw>=hi).mean()*100)
    bw=b.base_risk_budget
    bsh=((bw<lo).mean()*100,((bw>=lo)&(bw<hi)).mean()*100,(bw>=hi).mean()*100)
    print(f"{lo}/{hi}: today {cnt} | all module-weeks adverse/neutral/supportive % = {[round(x) for x in sh]} | base budget weeks % = {[round(x) for x in bsh]} (today base {bw.iloc[-1]:.1f})")
print("module score spread (all weeks): pctiles 10/25/50/75/90", m.module_score.quantile([.1,.25,.5,.75,.9]).round(1).tolist())
print("base budget pctiles", b.base_risk_budget.quantile([.1,.25,.5,.75,.9]).round(1).tolist(), "min",b.base_risk_budget.min().round(1),"max",b.base_risk_budget.max().round(1))
s=pd.read_csv(P+r"\series_scores_weekly_260w.csv")
ls=s[s.as_of_date==s.as_of_date.max()]
for lo,hi in [(40,60),(35,65)]:
    print(lo,hi,"series today adverse/neutral/supportive:",(ls.score<lo).sum(),((ls.score>=lo)&(ls.score<hi)).sum(),(ls.score>=hi).sum())
# rules stance example
W_={"low":1,"med":2,"high":3}
fired=[("R001","low",+1),("R003","high",-1),("R013","low",-1),("R038","high",-1),("R046","low",-1),("R064","high",-1),("R071","low",+1),("R111","low",+1)]
fav=sum(W_[s] for _,s,d in fired if d>0); dan=sum(W_[s] for _,s,d in fired if d<0)
print("fav weight",fav,"danger weight",dan,"net",fav-dan,"normalized by fired",round(100*(fav-dan)/(fav+dan)),"high-severity danger rules",sum(1 for _,s,d in fired if d<0 and s=="high"))
