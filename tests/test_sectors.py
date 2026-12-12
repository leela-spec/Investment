"""ipos.sectors: weekly resample, metrics, classification rule, store idempotency. No network."""
from __future__ import annotations

import datetime as dt

import duckdb
import numpy as np
import pandas as pd
import pytest

from ipos.sectors import calc, store
from ipos.sectors.config import Rule, load_config, load_holdings

RULE = Rule()
IDX = [dt.date(2020, 1, 3) + dt.timedelta(weeks=i) for i in range(260)]   # Fridays, 5 years


def _series(weekly_ret: np.ndarray, start: float = 100.0) -> pd.Series:
    return pd.Series(start * np.cumprod(1 + weekly_ret), index=IDX)


def _noise(seed: int = 1) -> np.ndarray:
    return np.random.default_rng(seed).normal(0.0, 0.01, len(IDX))


def _daily(prices: dict[dt.date, float]) -> pd.DataFrame:
    return pd.DataFrame({"obs_date": list(prices), "value": list(prices.values())})


# --- weekly resample ---------------------------------------------------

def test_to_weekly_uses_last_obs_of_week_and_drops_partial_week():
    d = _daily({dt.date(2026, 12, 7): 10.0, dt.date(2026, 12, 9): 11.0, dt.date(2026, 12, 10): 12.0,   # Mon, Wed, Thu
                dt.date(2026, 12, 14): 20.0, dt.date(2026, 12, 15): 21.0})
    w = calc.to_weekly(d, as_of=dt.date(2026, 12, 15))        # Tuesday: week of Dec 18 is still running
    assert list(w["week_end"]) == [dt.date(2026, 12, 11)]
    assert w["close"].iloc[0] == 12.0                          # Thursday close labels Friday Dec 11
    assert w["last_obs_date"].iloc[0] == dt.date(2026, 12, 10)
    w2 = calc.to_weekly(d, as_of=dt.date(2026, 12, 18))        # Friday: week complete
    assert list(w2["week_end"]) == [dt.date(2026, 12, 11), dt.date(2026, 12, 18)]
    assert w2["close"].iloc[1] == 21.0


def test_to_weekly_empty():
    assert calc.to_weekly(pd.DataFrame(columns=["obs_date", "value"])).empty


# --- metrics and classification rule -----------------------------------

def test_outperformer_is_favorable_and_underperformer_unfavorable():
    n = _noise()
    bench = _series(n)
    up = _series(n + 0.004)            # +0.4pp every week vs benchmark
    down = _series(n - 0.004)
    m_up = calc.compute_metrics(up, bench, RULE).iloc[-1]
    m_dn = calc.compute_metrics(down, bench, RULE).iloc[-1]
    assert m_up["state"] == "favorable" and m_up["score"] == 4
    assert m_up["rs_pctl"] == 100
    assert m_dn["state"] == "unfavorable" and m_dn["score"] == -4
    assert m_dn["rs_pctl"] < 5


def test_identical_to_benchmark_is_neutral_stable():
    s = _series(_noise())
    m = calc.compute_metrics(s, s, RULE).iloc[-1]
    assert m["rel26"] == pytest.approx(0)
    assert m["state"] == "neutral"       # relative votes are 0; trend vote alone cannot reach |score| 2
    assert m["direction"] == "stable"


def test_zero_noise_with_real_outperformance_does_not_crash():
    # benchmark flat, sector +0.2%/week: noise unit 0, change > 0 -> z = inf, still a clean "favorable"
    bench = _series(np.zeros(len(IDX)))
    m = calc.compute_metrics(_series(np.full(len(IDX), 0.002)), bench, RULE)
    assert m["state"].iloc[-1] == "favorable"


def test_direction_improving_vs_worsening():
    n = _noise(3)
    bench = _series(n)
    # sector lags for 200 weeks, then outperforms for the last 12 -> improving; mirror -> worsening
    lag = n - 0.001
    rec = lag.copy(); rec[-12:] += 0.012
    fade = n + 0.001
    fade[-12:] -= 0.012
    assert calc.compute_metrics(_series(rec), bench, RULE).iloc[-1]["direction"] == "improving"
    assert calc.compute_metrics(_series(fade), bench, RULE).iloc[-1]["direction"] == "worsening"


def test_no_lookahead_truncated_history_gives_same_classification():
    n = _noise(5)
    bench, sec = _series(n), _series(n + 0.002)
    full = calc.compute_metrics(sec, bench, RULE)
    cut = calc.compute_metrics(sec.iloc[:200], bench.iloc[:200], RULE)
    cols = ["score", "state", "direction", "rs_pctl", "z26", "z_dir"]
    pd.testing.assert_frame_equal(full.iloc[:200][cols], cut[cols], check_dtype=False)


def test_short_history_is_not_classified():
    n = _noise()[:50]
    idx = IDX[:50]
    sec = pd.Series(100 * np.cumprod(1 + n + 0.003), index=idx)
    bench = pd.Series(100 * np.cumprod(1 + n), index=idx)
    m = calc.compute_metrics(sec, bench, RULE)
    assert m["state"].isna().all()       # fewer than 40 weeks for the average and 52 for the percentile


def test_score_votes_are_exactly_the_documented_rule():
    # hand-built row set: rs rises steadily -> all four votes +1
    n = np.zeros(len(IDX))
    bench = _series(n)
    sec = _series(n + 0.003)
    r = calc.compute_metrics(sec, bench, RULE).iloc[-1]
    assert r["pct_vs_ma40"] > 0 and r["ma40_slope"] > 0      # trend vote +1
    assert r["rs_pctl"] >= RULE.pctl_hi                      # percentile vote +1
    assert r["score"] == 4 and r["weeks_in_state"] > 100


def test_state_change_columns():
    n = _noise(9)
    bench = _series(n)
    sec_ret = n.copy(); sec_ret[:130] += 0.004; sec_ret[130:] -= 0.004
    m = calc.compute_metrics(_series(sec_ret), bench, RULE)
    changes = m[(m["state"] != m["state_prev"]) & m["state_prev"].notna()]
    assert len(changes) >= 1 and set(changes["state"]) <= set(calc.STATES)
    assert m["state"].iloc[-1] == "unfavorable" and m["state_prev"].iloc[-1] == "unfavorable"


def test_cluster_rollup_mean_and_state():
    ws = pd.DataFrame({"week_end": [dt.date(2026, 1, 2)] * 3, "sector_id": ["A", "B", "C"],
                       "score": [4.0, 3.0, -1.0], "z_dir": [1.0, 0.6, 0.0]})
    r = calc.cluster_rollup(ws, RULE).iloc[0]
    assert r["n_sectors"] == 3 and r["score_mean"] == pytest.approx(2.0)
    assert r["state"] == "favorable" and r["n_favorable"] == 2 and r["n_unfavorable"] == 0
    assert r["direction"] == "improving"


# --- config ------------------------------------------------------------

def test_real_config_loads_and_clusters_exist_in_portfolio_mapping():
    cfg = load_config()
    clusters = set(load_holdings())
    for s in cfg.universe:
        assert set(s.clusters) <= clusters, s.id
    assert {"XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"} <= {s.id for s in cfg.universe}
    assert set(cfg.source_chain) <= set(store.CONNECTORS)


def test_market_lines_are_not_sectors_and_never_join_a_cluster():
    cfg = load_config()
    market = {s.id: s for s in cfg.universe if s.kind == "market"}
    assert {"DJI", "IXIC", "BRENT"} <= set(market)
    assert market["DJI"].ticker == "^DJI" and market["IXIC"].ticker == "^IXIC" and market["BRENT"].ticker == "BZ=F"
    assert all(s.clusters == [] and s.group.startswith("market_") for s in market.values())
    assert all(s.kind == "sector" for s in cfg.universe if s.id not in market)
    members = {s.id: s.clusters for s in cfg.universe}                  # the cluster rollup's own membership rule
    assert not any(sid in {c for ids in [[k for k, v in members.items() if cid in v] for cid in {c for v in members.values() for c in v}] for c in ids}
                   for sid in market)


def test_market_line_with_cluster_or_bad_kind_is_rejected():
    from ipos.sectors.config import Sector
    base = dict(id="X", name="x", group="market_index", region="US", ticker="^X", benchmark="SPY")
    with pytest.raises(ValueError):
        Sector(**base, kind="market", clusters=["TECHNOLOGY_AI"])
    with pytest.raises(ValueError):
        Sector(**base, kind="etf")
    assert Sector(**base, kind="market").clusters == []


# --- store: idempotent, fail-degraded -----------------------------------

def _daily_from_weekly(s: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({"obs_date": list(s.index), "value": s.values})


def _fake_connector(prices: dict[str, pd.Series], broken: set[str]):
    def fn(entry, source, start, end):
        if source.locator in broken:
            raise RuntimeError("boom")
        return _daily_from_weekly(prices[source.locator])
    return fn


@pytest.fixture
def small_cfg():
    cfg = load_config()
    cfg.universe = [s for s in cfg.universe if s.id in ("XLK", "XLE", "SMH", "EU_BANKS")]
    cfg.benchmarks = {k: v for k, v in cfg.benchmarks.items()}
    return cfg


def _prices(cfg) -> dict[str, pd.Series]:
    n = _noise(11)
    out = {b.ticker: _series(n) for b in cfg.benchmarks.values()}
    for i, s in enumerate(cfg.universe):
        out[s.ticker] = _series(n + (0.003 if i % 2 == 0 else -0.003))
    return out


def test_store_roundtrip_idempotent_and_fail_degraded(small_cfg, tmp_path, monkeypatch):
    import ipos.etl.base as base
    monkeypatch.setattr(base, "ARCHIVE_ROOT", tmp_path / "archive")
    cfg = small_cfg
    prices = _prices(cfg)
    as_of = IDX[-1]
    now = dt.datetime(2026, 12, 11, 12, 0)
    con = duckdb.connect(":memory:")
    store.ensure_schema(con)
    broken = {"SMH"}
    conns = {"yahoo": _fake_connector(prices, broken)}

    series = store.pull_series(cfg, as_of=as_of, connectors=conns)
    assert series["SMH"].status == "failed" and series["XLK"].status == "ok"
    store.store_prices(con, series, now)
    store.compute_and_store(con, cfg, series, now)

    def snapshot():
        return (con.execute("SELECT count(*), count(state) FROM sector_weekly").fetchone(),
                con.execute("SELECT count(*) FROM sector_price_weekly").fetchone(),
                con.execute("SELECT count(*) FROM cluster_weekly").fetchone(),
                con.execute("SELECT sector_id, status FROM sector_dim ORDER BY 1").fetchall())
    first = snapshot()
    assert dict(first[3])["SMH"] == "failed" and dict(first[3])["XLK"] == "ok"
    assert con.execute("SELECT count(*) FROM sector_weekly WHERE sector_id='SMH'").fetchone()[0] == 0

    # re-run twice (pull + compute, then compute only): identical tables, no duplicate rows
    series2 = store.pull_series(cfg, as_of=as_of, connectors=conns)
    store.store_prices(con, series2, now)
    store.compute_and_store(con, cfg, series2, now)
    store.compute_and_store(con, cfg, None, now)
    assert snapshot() == first

    latest = con.execute("SELECT sector_id, state FROM v_sector_latest ORDER BY 1").fetchall()
    assert dict(latest)["XLK"] == "favorable" and dict(latest)["XLE"] == "unfavorable"
    cl = con.execute("SELECT cluster_id, state FROM cluster_weekly WHERE week_end = ?", [as_of]).fetchall()
    assert dict(cl)["TECHNOLOGY_AI"] == "favorable"       # XLK favorable, SMH has no data


def test_failed_source_replays_archive_as_stale(small_cfg, tmp_path, monkeypatch):
    import ipos.etl.base as base
    monkeypatch.setattr(base, "ARCHIVE_ROOT", tmp_path / "archive")
    cfg = small_cfg
    prices = _prices(cfg)
    as_of = IDX[-1]
    ok = store.pull_series(cfg, as_of=as_of, connectors={"yahoo": _fake_connector(prices, set())})
    assert ok["XLK"].status == "ok"
    down = store.pull_series(cfg, as_of=as_of, connectors={"yahoo": _fake_connector(prices, {"XLK"})})
    assert down["XLK"].status == "stale" and down["XLK"].stale and not down["XLK"].weekly.empty


# --- hysteresis --------------------------------------------------------

def test_state_hysteresis_enter_at_2_exit_below_1():
    sc = pd.Series([np.nan, 0, 1, 2, 1, 1, 0, 1, -1, -2, -1, 0, 2, -2], dtype=float)
    got = list(calc._sticky_state(sc, RULE))
    assert got == [None, "neutral", "neutral", "favorable", "favorable", "favorable", "neutral", "neutral",
                   "neutral", "unfavorable", "unfavorable", "neutral", "favorable", "unfavorable"]


def test_direction_hysteresis_enter_half_unit_exit_quarter():
    z = pd.Series([0.1, 0.6, 0.3, 0.2, -0.3, -0.6, -0.3, -0.1], dtype=float)
    sc = pd.Series([1.0] * len(z))
    got = list(calc._sticky_direction(z, sc, RULE))
    assert got == ["stable", "improving", "improving", "stable", "stable", "worsening", "worsening", "stable"]
