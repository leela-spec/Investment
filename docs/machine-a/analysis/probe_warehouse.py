import duckdb, pandas as pd, glob, os
con = duckdb.connect(r"C:\GitDev\Investment\data\warehouse.duckdb", read_only=True)
print("FRED_API_KEY set in this shell:", bool(os.environ.get("FRED_API_KEY")))
print(con.execute("select series_id, count(*), min(obs_date), max(obs_date), count(distinct vintage_id) from fact_observation where series_id in ('ICSA','DFF','DGS10','SPX') group by 1 order by 1").fetchall())
print(con.execute("select vintage_id, count(*), max(obs_date), arg_max(value, obs_date) from fact_observation where series_id='ICSA' group by 1 order by 1 desc limit 6").fetchall())
print(con.execute("select as_of_date, risk_budget_0_100, confidence_0_100, regime_label, risk_scaler, params_json from agg_regime order by as_of_date desc limit 3").fetchall())
print(con.execute("select s.series_id, d.module_id, round(s.score_0_100,2), round(s.confidence_0_100,1) from fact_score s join dim_series d using(series_id) where as_of_date=DATE '2026-12-04' order by 2,1").fetchall())
for f in sorted(glob.glob(r"C:\GitDev\Investment\data\archive\fred\ICSA\*.parquet")):
    df = pd.read_parquet(f); print(f, len(df), df.obs_date.max(), df.value.iloc[-1])
