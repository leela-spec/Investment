import sys, duckdb
sys.path.insert(0, r"C:\GitDev\Investment")
from ipos.backtest.engine import run_backtest, format_report
con = duckdb.connect(r"C:\GitDev\Investment\data\warehouse.duckdb", read_only=True)
rows = con.execute("select as_of_date, value from fact_weekly where series_id='SPX' and as_of_date<=DATE '2026-12-04' order by as_of_date").fetchall()
print("weeks", len(rows), rows[0][0], rows[-1][0])
print(format_report(run_backtest([str(r[0]) for r in rows], [float(r[1]) for r in rows])))
import numpy as np
from ipos.backtest.engine import _weekly_returns, compute_metrics
p=np.array([float(r[1]) for r in rows]); r=_weekly_returns(p)
m=compute_metrics(r*0.5214); print("CONSTANT 0.5214 exposure:", m.max_drawdown_pct, "sharpe", m.sharpe, "annRet", m.ann_return_pct if hasattr(m,'ann_return_pct') else '')
