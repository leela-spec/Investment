"""Machine A backfilled history: coverage rule, basis labelling, re-runnability,
and parity with the live agg_* rows in the real warehouse (read-only)."""

from __future__ import annotations

import datetime as dt

import duckdb
import pytest

from ipos.config.load import REPO_ROOT, load_registry
from ipos.config.models import ModuleDef, Registry, ScoringDefaults, Weights
from ipos.history.backfill import BASIS, build_backfill, store

N = 12
WEEKS = [dt.date(2026, 1, 2) + dt.timedelta(days=7 * i) for i in range(N)]
S3_FIRST = 6  # s3 has no history before this week index


@pytest.fixture()
def fx():
    con = duckdb.connect(":memory:")
    con.execute("CREATE TABLE dim_series (series_id VARCHAR, module_id VARCHAR, enabled BOOLEAN)")
    con.execute("CREATE TABLE fact_score (series_id VARCHAR, as_of_date DATE, score_0_100 DOUBLE, "
                "confidence_0_100 DOUBLE, stale BOOLEAN)")
    con.execute("CREATE TABLE fact_weekly (series_id VARCHAR, as_of_date DATE, value DOUBLE, obs_date DATE)")
    con.execute("CREATE TABLE fact_ohlc (series_id VARCHAR, obs_date DATE, high DOUBLE, low DOUBLE, "
                "close DOUBLE, vintage_id VARCHAR)")
    for sid, mod in [("s1", "A"), ("s2", "A"), ("s3", "B")]:
        con.execute("INSERT INTO dim_series VALUES (?, ?, TRUE)", [sid, mod])
    for i, wk in enumerate(WEEKS):
        for sid in ("s1", "s2", "s3"):
            if sid == "s3" and i < S3_FIRST:
                continue
            base = {"s1": 40.0, "s2": 70.0, "s3": 20.0}[sid]
            con.execute("INSERT INTO fact_score VALUES (?, ?, ?, 80, FALSE)", [sid, wk, base + 2 * i])
            con.execute("INSERT INTO fact_weekly VALUES (?, ?, ?, ?)", [sid, wk, 100.0 + i, wk])
        con.execute("INSERT INTO fact_weekly VALUES ('SPX', ?, ?, ?)", [wk, 4000.0 + 10 * i, wk])
    reg = Registry(
        entries=[],
        modules={"A": ModuleDef(module_id="A", name="A", stance_dim="equity"),
                 "B": ModuleDef(module_id="B", name="B", stance_dim="usd")},
        weights=Weights(module_indicator_weights={"A": {"s1": 0.75, "s2": 0.25}, "B": {"s3": 1.0}},
                        risk_budget_weights={"A": 0.6, "B": 0.4}),
        defaults=ScoringDefaults(),
    )
    yield con, reg
    con.close()


def test_partial_coverage_weeks_are_kept_and_flagged(fx):
    con, reg = fx
    fr = build_backfill(con, reg, since=WEEKS[0], min_weeks=1)
    b = fr["budget"].set_index("as_of_date")
    assert len(b) == N
    # s3 counts from its first weekly value (index S3_FIRST): before that module B is absent
    first_b = WEEKS[S3_FIRST]
    assert set(b.loc[b.index < first_b, "n_modules"]) == {1}
    assert set(b.loc[b.index >= first_b, "n_modules"]) == {2}
    wk0 = WEEKS[0]
    a_score = 0.75 * 40.0 + 0.25 * 70.0
    assert b.loc[wk0, "base_risk_budget"] == pytest.approx(a_score)        # re-normalised over A only
    i = S3_FIRST
    mod_a = 0.75 * (40.0 + 2 * i) + 0.25 * (70.0 + 2 * i)
    assert b.loc[first_b, "base_risk_budget"] == pytest.approx(0.6 * mod_a + 0.4 * (20.0 + 2 * i))
    assert (b["scaled_risk_budget"] - b["base_risk_budget"] * b["risk_scaler"]).abs().max() < 1e-9
    assert b["n_series"].iloc[0] == 2 and b["n_series"].iloc[-1] == 3


def test_min_weeks_and_since_restrict_the_span(fx):
    con, reg = fx
    fr = build_backfill(con, reg, since=WEEKS[4], min_weeks=5)
    assert fr["budget"]["as_of_date"].min() == WEEKS[4]
    s = fr["series"]
    assert s[s.series_id == "s3"]["as_of_date"].min() == WEEKS[S3_FIRST + 4]


def test_store_labels_basis_and_is_rerunnable(fx):
    con, reg = fx
    fr = build_backfill(con, reg, since=WEEKS[0], min_weeks=1)
    meta = {"code_version": "t", "basis": BASIS}
    now = dt.datetime(2026, 12, 11, 12, 0, 0)
    for _ in range(2):  # twice: the second run replaces, never appends
        store(con, fr, meta, now)
        assert con.execute("SELECT count(*) FROM backfill_budget").fetchone()[0] == N
        assert con.execute("SELECT DISTINCT basis FROM backfill_budget").fetchall() == [(BASIS,)]
        assert con.execute("SELECT DISTINCT basis FROM backfill_series").fetchall() == [(BASIS,)]
        assert con.execute("SELECT DISTINCT basis FROM backfill_module").fetchall() == [(BASIS,)]
    assert con.execute("SELECT count(*) FROM backfill_run").fetchone()[0] == 1


DB = REPO_ROOT / "data" / "warehouse.duckdb"


@pytest.mark.skipif(not DB.exists(), reason="data/warehouse.duckdb absent (git-ignored local file)")
def test_live_weeks_equal_backfill_rows():
    try:
        con = duckdb.connect(str(DB), read_only=True)
    except duckdb.IOException:
        pytest.skip("warehouse locked by another process")
    try:
        have = con.execute("SELECT count(*) FROM information_schema.tables "
                           "WHERE table_name = 'backfill_budget'").fetchone()[0]
        if not have:
            pytest.skip("backfill not yet run (python -I -m ipos.history.backfill)")
        rows = con.execute(
            """
            SELECT a.as_of_date, a.risk_budget_0_100, b.scaled_risk_budget,
                   a.confidence_0_100, b.overall_confidence, a.regime_label, b.regime_label
            FROM agg_regime a LEFT JOIN backfill_budget b USING (as_of_date)
            ORDER BY 1
            """
        ).fetchall()
    finally:
        con.close()
    assert rows, "no live weeks stored"
    for wk, live, bf, lconf, bconf, llab, blab in rows:
        assert bf is not None, f"live week {wk} missing from backfill"
        assert abs(live - bf) < 1e-4, (wk, live, bf)
        assert abs(lconf - bconf) < 1e-4, (wk, lconf, bconf)
        assert llab == blab, (wk, llab, blab)
