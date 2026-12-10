import pandas as pd, numpy as np
P = r"C:\GitDev\Investment\docs\machine-a\research-pack\data"
m = pd.read_csv(P + r"\module_scores_weekly_260w_recomputed.csv")
b = pd.read_csv(P + r"\base_risk_budget_weekly_recomputed.csv", index_col=0)
print("module hist 0-100 by 10:", np.histogram(m.module_score, bins=range(0, 101, 10))[0].tolist(), len(m))
print("budget hist 25-70 by 5:", np.histogram(b.base_risk_budget, bins=range(25, 75, 5))[0].tolist(), len(b))
