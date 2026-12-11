"""Machine A history layer (MA-03): unit tests on a tiny in-memory DuckDB and a
parity test against the real warehouse (read-only)."""

from __future__ import annotations

import datetime as dt
import math

import duckdb
import pytest

from ipos.aggregate.modules import _tilt
from ipos.config.load import REPO_ROOT, load_registry
from ipos.config.models import ModuleDef, Registry, ScoringDefaults, Weights
from ipos.history.build import (
    DOCUMENTED_PLACEHOLDERS,
    budget_history,
    detect_placeholder_history,
    detect_placeholder_series,
    module_history,
    parity,
    regime_history,
    series_history,
)

N_WEEKS = 15
START = dt.date(2026, 1, 2)  # a Friday
WEEKS = [START + dt.timedelta(days=7 * i) for i in range(N_WEEKS)]
WEIGHTS_A = {"s1": 0.75, "s2": 0.25}
RB = {"A": 0.6, "B": 0.4}


def _score(series: str, i: int) -> float:
    if series == "s3":
        return 20.0 + 5.0 * i  # reaches 90 in the last week
    return {"s1": 40.0, "s2": 70.0}[series] + 3.0 * i


def _conf(series: str, i: int) -> float:
    return {"s1": 80.0, "s2": 60.0, "s3": 90.0}[series] - i


@pytest.fixture()
def fx():
    con = duckdb.connect(":memory:")
    con.execute("CREATE TABLE dim_series (series_id VARCHAR, module_id VARCHAR, enabled BOOLEAN)")
    con.execute("CREATE TABLE fact_score (series_id VARCHAR, as_of_date DATE, score_0_100 DOUBLE, "
                "confidence_0_100 DOUBLE, stale BOOLEAN)")
    con.execute("CREATE TABLE fact_weekly (series_id VARCHAR, as_of_date DATE, value DOUBLE)")
    con.execute("CREATE TABLE fact_ohlc (series_id VARCHAR, obs_date DATE, high DOUBLE, low DOUBLE, "
                "close DOUBLE, vintage_id VARCHAR)")
    for sid, mod in [("s1", "A"), ("s2", "A"), ("s3", "B"), ("sx", "B")]:
        con.execute("INSERT INTO dim_series VALUES (?, ?, ?)", [sid, mod, sid != "sx"])  # sx disabled
    for i, wk in enumerate(WEEKS):
        for sid in ("s1", "s2", "s3"):
            con.execute("INSERT INTO fact_score VALUES (?, ?, ?, ?, FALSE)",
                        [sid, wk, _score(sid, i), _conf(sid, i)])
        con.execute("INSERT INTO fact_weekly VALUES ('SPX', ?, ?)", [wk, 4000.0 + 10 * i + (i % 3) * 7])
    # an incomplete extra week (s3 missing) must be excluded
    extra = WEEKS[-1] + dt.timedelta(days=7)
    for sid in ("s1", "s2"):
        con.execute("INSERT INTO fact_score VALUES (?, ?, 50, 50, FALSE)", [sid, extra])
    reg = Registry(
        entries=[],
        modules={"A": ModuleDef(module_id="A", name="A", stance_dim="equity"),
                 "B": ModuleDef(module_id="B", name="B", stance_dim="usd")},
        weights=Weights(module_indicator_weights={"A": WEIGHTS_A, "B": {"s3": 1.0}},
                        risk_budget_weights=RB),
        defaults=ScoringDefaults(),
    )
    yield con, reg
    con.close()


PH = {"s2"}  # s2 is the placeholder in the fixture


def test_series_history_weeks_and_flags(fx):
    con, reg = fx
    sh = series_history(con, reg, PH)
    assert len(sh) == N_WEEKS * 3  # incomplete week and disabled series excluded
    assert sh["as_of_date"].nunique() == N_WEEKS
    s2 = sh[sh.series_id == "s2"]
    assert set(s2.data_state) == {"placeholder"} and set(s2.data_basis) == {"placeholder"}
    assert set(sh[sh.series_id != "s2"].data_state) == {"live"}
    w = sh[(sh.as_of_date == WEEKS[0]) & (sh.series_id == "s1")].weight_in_module.iloc[0]
    assert w == pytest.approx(0.75)


def test_data_state_is_per_week_and_flips_at_first_real_observation(fx):
    """m1: a placeholder series is live only from the first week with a real observation
    after its fixture end; every earlier week stays placeholder."""
    con, reg = fx
    flip = WEEKS[9]
    sh = series_history(con, reg, {"s2": flip})
    s2 = sh[sh.series_id == "s2"].set_index("as_of_date")
    assert set(s2.loc[s2.index < flip, "data_state"]) == {"placeholder"}
    assert set(s2.loc[s2.index < flip, "data_basis"]) == {"placeholder"}
    assert set(s2.loc[s2.index >= flip, "data_state"]) == {"live"}
    assert set(s2.loc[s2.index >= flip, "data_basis"]) == {"real"}
    assert set(sh[sh.series_id != "s2"].data_state) == {"live"}
    # a real observation dated mid-week flips the week that contains it (next Friday)
    sh2 = series_history(con, reg, {"s2": flip - dt.timedelta(days=2)})
    assert sh2[(sh2.series_id == "s2") & (sh2.as_of_date == WEEKS[8])].data_state.iloc[0] == "placeholder"
    assert sh2[(sh2.series_id == "s2") & (sh2.as_of_date == flip)].data_state.iloc[0] == "live"
    # a plain set keeps the constant behaviour; None means placeholder in every week
    assert set(series_history(con, reg, {"s2"}).query("series_id == 's2'").data_state) == {"placeholder"}
    assert set(series_history(con, reg, {"s2": None}).query("series_id == 's2'").data_state) == {"placeholder"}
    # module counts follow the per-week state
    mh = module_history(con, reg, {"s2": flip})
    a = mh[mh.module_id == "A"].set_index("as_of_date")
    assert a.loc[WEEKS[8], "n_live"] == 1 and a.loc[WEEKS[8], "placeholder_weight_share"] == pytest.approx(0.25)
    assert a.loc[flip, "n_live"] == 2 and a.loc[flip, "placeholder_weight_share"] == 0.0


def test_n_live_counts_only_positive_weight_members(fx):
    """m2: a live member with weight 0 does not count as live."""
    con, reg = fx
    reg0 = reg.model_copy(update={"weights": Weights(
        module_indicator_weights={"A": {"s1": 1.0, "s2": 0.0}, "B": {"s3": 1.0}},
        risk_budget_weights=RB)})
    mh = module_history(con, reg0, set())  # nothing is a placeholder
    a = mh[mh.module_id == "A"]
    assert a.n_series.eq(2).all() and a.n_live.eq(1).all()
    assert a.live_only_score.iloc[3] == pytest.approx(_score("s1", 3))
    # all live members weigh 0 -> the module has no live member at all
    reg00 = reg.model_copy(update={"weights": Weights(
        module_indicator_weights={"A": {"s1": 0.0, "s2": 1.0}, "B": {"s3": 1.0}},
        risk_budget_weights=RB)})
    a2 = module_history(con, reg00, {"s2"})
    a2 = a2[a2.module_id == "A"]
    assert a2.n_live.eq(0).all() and a2.live_only_score.isna().all()


def test_module_score_tilt_and_live_only(fx):
    con, reg = fx
    mh = module_history(con, reg, PH)
    assert len(mh) == N_WEEKS * 2
    for i, wk in enumerate(WEEKS):
        a = mh[(mh.as_of_date == wk) & (mh.module_id == "A")].iloc[0]
        exp = 0.75 * _score("s1", i) + 0.25 * _score("s2", i)
        assert a.module_score == pytest.approx(exp)
        assert a.module_confidence == pytest.approx(0.75 * _conf("s1", i) + 0.25 * _conf("s2", i))
        assert a.tilt == pytest.approx(_tilt(exp))
        assert a.placeholder_weight_share == pytest.approx(0.25)
        assert a.live_only_score == pytest.approx(_score("s1", i))  # only s1 is live
        b = mh[(mh.as_of_date == wk) & (mh.module_id == "B")].iloc[0]
        assert b.placeholder_weight_share == 0.0
        assert b.live_only_score == pytest.approx(_score("s3", i))
    b_last = mh[(mh.as_of_date == WEEKS[-1]) & (mh.module_id == "B")].iloc[0]
    assert b_last.module_score == pytest.approx(90.0) and b_last.tilt == pytest.approx(0.8)


def test_tilt_clamps():
    assert _tilt(120.0) == 1.0 and _tilt(-20.0) == -1.0 and _tilt(50.0) == 0.0


def test_live_only_nan_when_all_placeholder(fx):
    con, reg = fx
    mh = module_history(con, reg, {"s1", "s2"})
    a = mh[mh.module_id == "A"]
    assert a.live_only_score.isna().all()
    assert (a.placeholder_weight_share - 1.0).abs().max() < 1e-12
    bh = budget_history(con, reg, {"s1", "s2"})
    # only module B is live -> live-only budget is B's score alone
    assert bh.n_live_modules.eq(1).all()
    assert bh.live_only_budget.iloc[3] == pytest.approx(_score("s3", 3))


def test_change_4w_and_12w(fx):
    con, reg = fx
    mh = module_history(con, reg, PH)
    a = mh[mh.module_id == "A"].set_index("as_of_date")
    for i in range(N_WEEKS):
        wk = WEEKS[i]
        if i < 4:
            assert math.isnan(a.loc[wk, "change_4w"])
        else:
            assert a.loc[wk, "change_4w"] == pytest.approx(
                a.loc[wk, "module_score"] - a.loc[WEEKS[i - 4], "module_score"])
        if i < 12:
            assert math.isnan(a.loc[wk, "change_12w"])
        else:
            assert a.loc[wk, "change_12w"] == pytest.approx(
                a.loc[wk, "module_score"] - a.loc[WEEKS[i - 12], "module_score"])
    assert a.loc[WEEKS[6], "change_4w"] == pytest.approx(12.0)  # slope 3 pts/week


def test_budget_contributions_sum_to_base_minus_50(fx):
    con, reg = fx
    bh = budget_history(con, reg, PH)
    assert len(bh) == N_WEEKS
    for i, r in enumerate(bh.itertuples()):
        ma = 0.75 * _score("s1", i) + 0.25 * _score("s2", i)
        mb = _score("s3", i)
        base = 0.6 * ma + 0.4 * mb
        assert r.base_risk_budget == pytest.approx(base)
        assert r.contrib_A + r.contrib_B == pytest.approx(base - 50.0)
        assert r.contrib_A == pytest.approx(0.6 * (ma - 50.0))
        assert r.dispersion == pytest.approx(
            math.sqrt(0.6 * (ma - base) ** 2 + 0.4 * (mb - base) ** 2))
        assert r.overall_confidence == pytest.approx(
            0.6 * (0.75 * _conf("s1", i) + 0.25 * _conf("s2", i)) + 0.4 * _conf("s3", i))
    assert math.isnan(bh.change_1w.iloc[0]) and math.isnan(bh.change_4w.iloc[3])
    assert bh.change_1w.iloc[5] == pytest.approx(
        bh.base_risk_budget.iloc[5] - bh.base_risk_budget.iloc[4])
    assert bh.change_4w.iloc[9] == pytest.approx(
        bh.base_risk_budget.iloc[9] - bh.base_risk_budget.iloc[5])


def test_regime_history_rows_and_scaling(fx):
    con, reg = fx
    rh = regime_history(con, reg, PH)
    assert len(rh) == N_WEEKS
    assert (rh.scaled_risk_budget - rh.base_risk_budget * rh.risk_scaler).abs().max() < 1e-9
    early = rh[rh.as_of_date < WEEKS[7]]  # fewer than MIN_WEEKS=8 weekly closes
    assert set(early.regime_label) == {"UNCERTAIN"} and set(early.risk_scaler) == {0.4}


def test_placeholder_detection_falls_back_without_fixture_vintages(fx):
    con, _ = fx  # no fact_observation table at all
    ids, method = detect_placeholder_series(con)
    assert method == "documented_fallback" and ids == set(DOCUMENTED_PLACEHOLDERS)


def test_placeholder_detection_derived_from_data():
    con = duckdb.connect(":memory:")
    con.execute("CREATE TABLE fact_observation (series_id VARCHAR, obs_date DATE, value DOUBLE, "
                "vintage_id VARCHAR)")
    d0, d1, d2 = dt.date(2026, 7, 10), dt.date(2026, 7, 17), dt.date(2026, 7, 24)
    rows = []
    for sid in ("FAKE", "REAL"):
        for d, v in ((d0, 1.0), (d1, 2.0)):
            rows.append((sid, d, v, f"synthetic@{sid}@x"))
    rows += [("FAKE", d0, 1.0, "FAKE@v1"), ("FAKE", d1, 2.0, "FAKE@v1")]  # copy of fixture
    rows += [("REAL", d0, 1.5, "REAL@v1"), ("REAL", d1, 2.5, "REAL@v1"), ("REAL", d2, 3.0, "REAL@v1")]
    con.executemany("INSERT INTO fact_observation VALUES (?,?,?,?)", rows)
    ids, method = detect_placeholder_series(con)
    assert method == "derived" and ids == {"FAKE"}
    # one real observation after the fixture end: not a placeholder now, still lineage
    con.execute("INSERT INTO fact_observation VALUES ('FAKE', ?, 9.0, 'FAKE@v2')", [d2])
    ids, _ = detect_placeholder_series(con)
    hist, _ = detect_placeholder_history(con)
    assert ids == set() and hist == {"FAKE": d2}  # REAL differs inside the fixture span: live always


# ---------------------------------------------------------------- parity ---
DB = REPO_ROOT / "data" / "warehouse.duckdb"
# Weeks whose stored agg_* rows were computed from fact_score / SPX inputs that
# were later overwritten (fact_score is INSERT OR REPLACE; 2026-07-17 was run on
# synthetic market data). The arithmetic is unchanged; the stored inputs are gone.
INPUT_DRIFT_WEEKS = {"2026-07-17", "2026-09-25", "2026-10-02", "2026-11-27"}


@pytest.mark.skipif(not DB.exists(), reason="data/warehouse.duckdb absent (git-ignored local file)")
def test_parity_against_stored_weeks():
    reg = load_registry()
    con = duckdb.connect(str(DB), read_only=True)
    try:
        sh = series_history(con, reg)
        mh = module_history(con, reg, _series=sh)
        bh = budget_history(con, reg, _modules=mh)
        rh = regime_history(con, reg, _budget=bh)
        par = parity(con, mh, bh, rh)
        ids, method = detect_placeholder_series(con)
    finally:
        con.close()
    assert par["checked_weeks"] == 11
    assert ids == set(DOCUMENTED_PLACEHOLDERS) and method == "derived"
    bad_weeks = {m["week"] for m in par["mismatches"]}
    # every week outside the known input-drift set reproduces exactly
    assert bad_weeks <= INPUT_DRIFT_WEEKS, par["mismatches"]
    assert par["matched_weeks"] == par["checked_weeks"] - len(bad_weeks)
    assert par["matched_weeks"] >= 7
    # regime label and scaler match in all 11 weeks; unchanged-input modules match everywhere
    assert not [m for m in par["mismatches"] if m["column"] in ("regime_label", "risk_scaler")]
    stable = ("Credit.", "Fundamentals.", "Liquidity.")
    assert not [m for m in par["mismatches"] if m["column"].startswith(stable)]
    assert par["tolerance"] == 1e-6
