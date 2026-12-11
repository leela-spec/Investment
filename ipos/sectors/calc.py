"""Pure calculations: weekly resample, relative-strength metrics, classification.

No I/O, no network. The rule is documented in docs/sectors/README.md and its
thresholds live in configs/sectors.yaml (`rule:`). Every window is trailing, so
a week's classification never uses later data.
"""

from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pandas as pd

from ipos.sectors.config import Rule

STATES = ("unfavorable", "neutral", "favorable")
DIRECTIONS = ("worsening", "stable", "improving")


def to_weekly(daily: pd.DataFrame, as_of: dt.date | None = None) -> pd.DataFrame:
    """Daily [obs_date, value] -> weekly closes labelled by the Friday of the
    week (last observation in the week). Weeks labelled after ``as_of`` are
    dropped: a week still in progress is never classified."""
    if daily is None or daily.empty:
        return pd.DataFrame({"week_end": pd.Series(dtype="object"), "close": pd.Series(dtype="float64"),
                             "last_obs_date": pd.Series(dtype="object")})
    s = daily.copy()
    s["obs_date"] = pd.to_datetime(s["obs_date"])
    s = s.dropna(subset=["value"]).sort_values("obs_date").drop_duplicates("obs_date", keep="last")
    g = s.set_index("obs_date")
    wk = g["value"].resample("W-FRI").last().dropna()
    last = g["value"].resample("W-FRI").apply(lambda x: x.index.max() if len(x) else pd.NaT)
    out = pd.DataFrame({"week_end": wk.index, "close": wk.values, "last_obs_date": last.loc[wk.index].values})
    if as_of is not None:
        out = out[out["week_end"] <= pd.Timestamp(as_of)]
    out["week_end"] = pd.to_datetime(out["week_end"]).dt.date
    out["last_obs_date"] = pd.to_datetime(out["last_obs_date"]).dt.date
    return out.reset_index(drop=True)


def _pctl_rank(window: np.ndarray) -> float:
    """Percentile (0-100) of the last value within the window, ties counted as <=."""
    return float((window <= window[-1]).mean() * 100.0)


def _vote(x: pd.Series, hi: float, lo: float) -> pd.Series:
    """+1 if x >= hi, -1 if x <= lo, else 0; NaN stays NaN."""
    v = pd.Series(0.0, index=x.index)
    v[x >= hi] = 1.0
    v[x <= lo] = -1.0
    v[x.isna()] = np.nan
    return v


def _z(change: pd.Series, te: pd.Series, n: int) -> pd.Series:
    """Excess return over n weeks in noise units. A benchmark-identical series
    (zero noise, zero change) scores 0; zero noise with a real change is +/-inf."""
    z = change / (te * math.sqrt(n))
    return z.where(~(te.notna() & (te == 0) & (change == 0)), 0.0)


def compute_metrics(close: pd.Series, bench: pd.Series, rule: Rule) -> pd.DataFrame:
    """Per-week metrics and classification for one sector against its benchmark.

    ``close`` and ``bench`` are weekly closes indexed by week_end. Rows are the
    inner join of both. Returns one row per week; classification columns are
    None until ``rule.min_weeks`` of history plus every window are available.
    """
    df = pd.concat([close.rename("close"), bench.rename("bench_close")], axis=1, join="inner").dropna()
    df = df.sort_index()
    if df.empty:
        return df
    rs = df["close"] / df["bench_close"]
    df["rs"] = rs / rs.iloc[0] * 100.0          # relative strength line, 100 at the first common week

    n13, n26 = rule.mom_short_weeks, rule.mom_long_weeks
    df["mom13"] = df["close"] / df["close"].shift(n13) - 1
    df["mom26"] = df["close"] / df["close"].shift(n26) - 1
    df["rel13"] = df["rs"] / df["rs"].shift(n13) - 1      # excess return vs benchmark
    df["rel26"] = df["rs"] / df["rs"].shift(n26) - 1

    logrs = np.log(df["rs"])
    # noise unit: stdev of the weekly change of log relative strength, trailing te_weeks
    te = logrs.diff().rolling(rule.te_weeks, min_periods=rule.te_weeks // 2).std()
    df["te_week"] = te
    nd = rule.direction_weeks
    df["z13"] = _z(logrs - logrs.shift(n13), te, n13)
    df["z26"] = _z(logrs - logrs.shift(n26), te, n26)
    df["z_dir"] = _z(logrs - logrs.shift(nd), te, nd)

    df["ma40"] = df["close"].rolling(rule.ma_weeks, min_periods=rule.ma_weeks).mean()
    df["pct_vs_ma40"] = df["close"] / df["ma40"] - 1
    df["ma40_slope"] = df["ma40"] / df["ma40"].shift(rule.slope_weeks) - 1
    df["rs_pctl"] = df["rs"].rolling(rule.pctl_weeks, min_periods=rule.min_weeks).apply(_pctl_rank, raw=True)

    # votes, each -1 / 0 / +1
    v_long = _vote(df["z26"], rule.z_long, -rule.z_long)
    v_short = _vote(df["z13"], rule.z_short, -rule.z_short)
    v_pctl = _vote(df["rs_pctl"], rule.pctl_hi, rule.pctl_lo)
    v_trend = pd.Series(0.0, index=df.index)
    v_trend[(df["pct_vs_ma40"] > 0) & (df["ma40_slope"] > 0)] = 1.0
    v_trend[(df["pct_vs_ma40"] < 0) & (df["ma40_slope"] < 0)] = -1.0
    v_trend[df["pct_vs_ma40"].isna() | df["ma40_slope"].isna()] = np.nan

    votes = pd.concat([v_long, v_short, v_trend, v_pctl], axis=1)
    df["score"] = votes.sum(axis=1, skipna=False)          # NaN until all four votes exist
    df["state"] = _sticky_state(df["score"], rule)
    df["direction"] = _sticky_direction(df["z_dir"], df["score"], rule)
    df["state_prev"] = df["state"].shift(1)
    df["direction_prev"] = df["direction"].shift(1)
    df["weeks_in_state"] = _run_length(df["state"])
    df.index.name = "week_end"
    return df


def _sticky_state(score: pd.Series, rule: Rule) -> pd.Series:
    """Entry at |score| >= state_score_min, exit only when the score falls to
    state_exit_score or below (hysteresis), so a score hovering at the
    threshold does not flip the label every week."""
    out, cur = [], None
    for x in score.to_numpy():
        if np.isnan(x):
            cur = None
        elif cur == "favorable":
            cur = "favorable" if x >= rule.state_exit_score else ("unfavorable" if x <= -rule.state_score_min else "neutral")
        elif cur == "unfavorable":
            cur = "unfavorable" if x <= -rule.state_exit_score else ("favorable" if x >= rule.state_score_min else "neutral")
        else:
            cur = "favorable" if x >= rule.state_score_min else ("unfavorable" if x <= -rule.state_score_min else "neutral")
        out.append(cur)
    return pd.Series(out, index=score.index, dtype=object)


def _sticky_direction(z: pd.Series, score: pd.Series, rule: Rule) -> pd.Series:
    """Same hysteresis for the direction: enter at |z| >= z_direction, leave
    when |z| falls below z_direction_exit."""
    out, cur = [], None
    for x, sc in zip(z.to_numpy(), score.to_numpy()):
        if np.isnan(x) or np.isnan(sc):
            cur = None
        elif cur == "improving" and x >= rule.z_direction_exit:
            pass
        elif cur == "worsening" and x <= -rule.z_direction_exit:
            pass
        else:
            cur = "improving" if x >= rule.z_direction else ("worsening" if x <= -rule.z_direction else "stable")
        out.append(cur)
    return pd.Series(out, index=z.index, dtype=object)


def _run_length(state: pd.Series) -> pd.Series:
    """Consecutive weeks (including this one) with the same state; NaN where state is None."""
    st = state.astype(object)
    key = (st != st.shift(1)).cumsum()
    run = st.groupby(key).cumcount() + 1
    return run.where(st.notna())


def cluster_rollup(week_scores: pd.DataFrame, rule: Rule) -> pd.DataFrame:
    """week_scores: columns [week_end, sector_id, score, z_dir]. Returns per
    week mean score / z_dir over the cluster's classified sectors and the
    cluster state and direction using the same cut-offs idea as sectors."""
    g = week_scores.dropna(subset=["score"]).groupby("week_end")
    out = g.agg(n_sectors=("sector_id", "count"), score_mean=("score", "mean"), z_dir_mean=("z_dir", "mean"),
                n_favorable=("score", lambda x: int((x >= rule.state_score_min).sum())),
                n_unfavorable=("score", lambda x: int((x <= -rule.state_score_min).sum()))).reset_index()
    m = out["score_mean"]
    out["state"] = np.where(m >= rule.cluster_state_min, "favorable",
                            np.where(m <= -rule.cluster_state_min, "unfavorable", "neutral"))
    z = out["z_dir_mean"]
    out["direction"] = np.where(z >= rule.z_direction, "improving", np.where(z <= -rule.z_direction, "worsening", "stable"))
    return out
