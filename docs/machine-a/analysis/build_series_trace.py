import sys, csv, re, json
sys.path.insert(0, r"C:\GitDev\Investment")
from ipos.config.load import load_registry
reg = load_registry()
FROZEN = {"DFF","DTWEXBGS","HY_OAS","ICSA","IG_OAS","NFCI","UMCSENT","WALCL","WRESBAL"}
adv = open(r"C:\GitDev\Investment\ipos\advisor\rule_engine.py", encoding="utf-8").read()
B_DIMS = {"equity","duration","commodities","credit","growth","usd"}
rows=[]
for e in reg.active():
    m = reg.modules[e.module_id]
    iw = reg.weights.module_indicator_weights.get(e.module_id, {})
    rows.append({
        "series_id": e.series_id, "module": e.module_id, "stance_dim": m.stance_dim,
        "weight_in_module": iw.get(e.series_id, ""),
        "critical": e.critical,
        "seminar_provenance": e.extract_ref or "none",
        "playbook_refs": "+".join(dict.fromkeys(list(m.playbook_refs)+list(e.playbook_refs))) or "none",
        "advisor_rule_mentions": len(re.findall(r"\b%s\b" % e.series_id, adv)),
        "advisor_wired_into_weekly_run": "no",
        "data_state": "frozen_2026-07-17" if e.series_id in FROZEN else "live",
        "read_by_machine_B_via_stance": "yes" if m.stance_dim in B_DIMS else "no (budget and confidence only)",
    })
out = r"C:\GitDev\Investment\docs\machine-a\series-trace.csv"
with open(out,"w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows),"rows ->",out)
for r in rows: print(r["series_id"],r["module"],r["seminar_provenance"][:30],r["playbook_refs"],r["advisor_rule_mentions"],r["read_by_machine_B_via_stance"])
