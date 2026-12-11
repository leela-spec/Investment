"""Machine A rules history (MA-08): classification and weekly summary on a
synthetic AdvisorState; 2026-12-04 counts against the real warehouse (read-only)."""

from __future__ import annotations

import duckdb
import pandas as pd
import pytest

from ipos.advisor.rule_engine import RULES, AdvisorState, advise
from ipos.config.load import REPO_ROOT, load_registry
from ipos.history.build import WAREHOUSE, detect_placeholder_series
from ipos.history.rules import (
    classify,
    count_results,
    evaluate_state,
    is_data_gap,
    load_rule_map,
    placeholder_only_modules,
    reads_placeholder,
    rule_hits_history,
    rules_weekly,
    stored_week_state,
)

PLACEHOLDERS = {"HY_OAS", "NFCI"}


def _state() -> AdvisorState:
    return AdvisorState(
        as_of="2026-01-02",
        module_scores={"EquityRisk": 70.0},
        module_confidence={"EquityRisk": 80.0},
        module_spread={"EquityRisk": 10.0},
        indicator_scores={"SPX": 60.0},
        indicator_values={"SPX": 5000.0},
        regime="TRENDY",
        regime_confidence=70.0,
    )


def test_classify():
    assert classify(None) == "not_evaluable"
    assert classify(True) == "fired"
    assert classify(False) == "false"


def test_reads_placeholder():
    assert reads_placeholder(["SPX", "HY_OAS"], PLACEHOLDERS)
    assert not reads_placeholder(["SPX", "module:Credit"], PLACEHOLDERS)
    assert not reads_placeholder([], PLACEHOLDERS)


def test_reads_placeholder_module_token_of_placeholder_only_module():
    """RM-12: a module token of a placeholder-only module counts as reading placeholder data."""
    pm = frozenset({"Credit"})
    assert reads_placeholder(["SPX", "module:Credit"], PLACEHOLDERS, pm)
    assert reads_placeholder(["module_spread:Credit"], PLACEHOLDERS, pm)
    assert not reads_placeholder(["SPX", "module:EquityRisk"], PLACEHOLDERS, pm)
    assert not reads_placeholder(["module:Credit"], PLACEHOLDERS)  # no placeholder-only module given
    assert reads_placeholder(["HY_OAS"], PLACEHOLDERS, pm)  # direct series still counts


def test_placeholder_only_modules_derived_from_latest_week():
    mh = pd.DataFrame([
        dict(as_of_date="2026-01-02", module_id="A", n_live=0),
        dict(as_of_date="2026-01-02", module_id="B", n_live=2),
        dict(as_of_date="2026-01-09", module_id="A", n_live=1),   # A went live
        dict(as_of_date="2026-01-09", module_id="B", n_live=0),   # B has no live member now
        dict(as_of_date="2026-01-09", module_id="C", n_live=0)])
    assert placeholder_only_modules(mh) == frozenset({"B", "C"})
    assert placeholder_only_modules(mh.iloc[0:0]) == frozenset()


def test_is_data_gap_and_r092():
    assert is_data_gap("Positioning data stale/unavailable this week")
    assert is_data_gap("Feed UNAVAILABLE")
    assert not is_data_gap("Broad equity trend supportive")
    gaps = [r.rule_id for r in RULES if is_data_gap(r.name)]
    assert "R092" in gaps and gaps == ["R092"]  # derived from the names; R092 is the only one today


def test_evaluate_state_synthetic():
    rm = {"R001": {"bucket": "C", "inputs": ["SPX", "module:EquityRisk"]},
          "R002": {"bucket": "C", "inputs": ["module:EquityRisk"]},
          "R003": {"bucket": "A", "inputs": ["HY_OAS"]}}
    rows = {r["rule_id"]: r for r in evaluate_state(_state(), rm, PLACEHOLDERS)}
    assert rows["R092"]["is_data_gap"] is True and rows["R001"]["is_data_gap"] is False
    # a placeholder-only module makes the module-token rules placeholder readers
    rows_pm = {r["rule_id"]: r for r in evaluate_state(_state(), rm, PLACEHOLDERS, frozenset({"EquityRisk"}))}
    assert rows_pm["R001"]["reads_placeholder"] is True and rows_pm["R002"]["reads_placeholder"] is True
    assert len(rows) == len(RULES) == 126
    assert rows["R001"]["result"] == "fired"          # EquityRisk 70 >= 65, SPX scored
    assert rows["R001"]["severity"] == "low"
    assert rows["R001"]["bucket"] == "C" and rows["R001"]["reads_placeholder"] is False
    assert rows["R002"]["result"] == "false"          # 70 > 35
    assert rows["R003"]["result"] == "not_evaluable"  # VIXCLS score missing
    assert rows["R003"]["reads_placeholder"] is True   # flag comes from the map input HY_OAS, not from the result
    # same verdict as the engine itself
    v = advise(_state())
    n_f, n_x, n_n = count_results(list(rows.values()))
    assert n_f == len(v.fired_rules) and n_n == len(v.skipped_rules)
    assert n_f + n_x + n_n == 126


def test_rules_weekly_summary():
    def row(wk, rid, res, ph, gap=False):
        return dict(as_of_date=wk, rule_id=rid, result=res, severity="low",
                    rulebook="X", bucket="C", reads_placeholder=ph, is_data_gap=gap)
    df = pd.DataFrame([
        row("2026-01-02", "R010", "fired", False),
        row("2026-01-02", "R002", "fired", True),
        row("2026-01-02", "R003", "false", False),
        row("2026-01-02", "R004", "not_evaluable", False),
        row("2026-01-09", "R002", "false", True),
        row("2026-01-09", "R003", "not_evaluable", False),
        row("2026-01-02", "R092", "fired", False, True),   # data gap: fired, not a market hit
        row("2026-01-09", "R092", "fired", False, True),
    ])
    w = rules_weekly(df).set_index("as_of_date")
    a = w.loc["2026-01-02"]
    assert (a.n_fired, a.n_false, a.n_not_evaluable, a.n_fired_live_only, a.n_data_gap) == (3, 1, 1, 1, 1)
    assert a.fired_rule_ids == "R002;R010;R092"
    b = w.loc["2026-01-09"]
    assert (b.n_fired, b.n_false, b.n_not_evaluable, b.n_fired_live_only, b.n_data_gap) == (1, 1, 1, 0, 1)
    assert b.fired_rule_ids == "R092"


def test_rule_map_covers_all_rules():
    rm = load_rule_map()
    assert {r.rule_id for r in RULES} == set(rm)


@pytest.mark.skipif(not WAREHOUSE.exists(), reason="warehouse not present")
def test_warehouse_2026_12_04_counts():
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    try:
        ph, _ = detect_placeholder_series(con)
        stored = evaluate_state(stored_week_state(con, "2026-12-04"), load_rule_map(), ph)
        # 2026-12-11: stored week recomputed from live FRED data (was (9, 38, 79) on seed data)
        assert count_results(stored) == (13, 34, 79)
        hits = rule_hits_history(con, load_registry(), REPO_ROOT / "data" / "exports" / "machine-a" / "history")
    finally:
        con.close()
    wk = hits[hits["as_of_date"] == "2026-12-04"]
    assert count_results(wk.to_dict("records")) == (13, 34, 79)
    assert sorted(wk.loc[wk["result"] == "fired", "rule_id"]) == sorted(
        r["rule_id"] for r in stored if r["result"] == "fired")
    assert hits["as_of_date"].nunique() >= 157  # complete 22-series weeks (was 240 while seed data filled HY/IG)
