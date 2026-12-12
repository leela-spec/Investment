"""Weekly report tells the truth at the top (v3 W1, issues S1-S4).

S1 like-for-like weekly change, S2 regime age from history, S3 holdings age beside
every ticket and decision block, S4 cluster verdicts labelled by rule."""

from __future__ import annotations

import datetime as dt
import json

import duckdb

import ipos.export.snapshot as snap_mod
from ipos.export.report import render_report
from ipos.export.report_facts import cluster_rows, holdings_age
from ipos.export.snapshot import build_snapshot
from ipos.report.html import render_html
from ipos.warehouse.db import connect


def _backfill(con, rows):
    """rows: (date, base, label, {module: contribution})"""
    con.execute("CREATE TABLE IF NOT EXISTS agg_regime (as_of_date DATE, params_json VARCHAR)")
    con.execute("CREATE TABLE IF NOT EXISTS agg_module (as_of_date DATE, module_id VARCHAR, module_score DOUBLE)")
    con.execute("CREATE OR REPLACE TABLE backfill_budget (as_of_date DATE, base_risk_budget DOUBLE, "
                "regime_label VARCHAR, contrib_Credit DOUBLE, contrib_FX DOUBLE)")
    for day, base, label, c in rows:
        con.execute("INSERT INTO backfill_budget VALUES (?, ?, ?, ?, ?)",
                    [day, base, label, c.get("Credit"), c.get("FX")])


def test_weekly_change_is_recomputed_like_for_like_and_names_a_differing_stored_snapshot(tmp_path, monkeypatch):
    con = duckdb.connect(":memory:")
    day, prev = dt.date(2026, 12, 11), dt.date(2026, 12, 4)
    _backfill(con, [(prev, 44.5, "CHOPPY", {"Credit": -4.5, "FX": -3.9}),
                    (day, 42.8, "CHOPPY", {"Credit": -5.5, "FX": -4.6})])
    # the previously STORED snapshot was built from older (seed) inputs
    stored = tmp_path / prev.isoformat()
    stored.mkdir()
    (stored / "snapshot.json").write_text(json.dumps({"regime": {"base_risk_budget": 53.8}}))
    monkeypatch.setattr(snap_mod, "EXPORTS_DIR", tmp_path)
    out = snap_mod._budget_attribution(con, day)
    assert out["basis"] == "backfill_budget"
    assert (out["base_from"], out["base_to"]) == (44.5, 42.8) and out["delta"] == -1.7
    assert round(sum(c["contribution"] for c in out["contributions"]), 6) == out["delta"]
    assert any("53.8" in n and "not used" in n for n in out["notes"])
    # the headline is NOT the stale snapshot's -11 points
    assert abs(out["delta"]) < 3


def test_no_note_when_the_stored_snapshot_agrees(tmp_path, monkeypatch):
    con = duckdb.connect(":memory:")
    day, prev = dt.date(2026, 12, 11), dt.date(2026, 12, 4)
    _backfill(con, [(prev, 44.5, "CHOPPY", {}), (day, 42.8, "CHOPPY", {})])
    (tmp_path / prev.isoformat()).mkdir()
    (tmp_path / prev.isoformat() / "snapshot.json").write_text(json.dumps({"regime": {"base_risk_budget": 44.5}}))
    monkeypatch.setattr(snap_mod, "EXPORTS_DIR", tmp_path)
    assert "notes" not in snap_mod._budget_attribution(con, day)


def test_regime_age_comes_from_the_history_not_from_snapshot_rows():
    con = duckdb.connect(":memory:")
    start = dt.date(2026, 8, 14)
    rows = [(start + dt.timedelta(weeks=i), 40.0, "UNCERTAIN" if i < 2 else "CHOPPY", {}) for i in range(18)]
    _backfill(con, rows)
    run = snap_mod._regime_run(con, rows[-1][0])
    assert run["label"] == "CHOPPY" and run["weeks"] == 16
    assert run["since"] == (start + dt.timedelta(weeks=2)).isoformat() and run["previous_label"] == "UNCERTAIN"


def test_holdings_age_levels_and_wording():
    def snap(days):
        return {"as_of": "2026-12-11", "portfolio": {"freshness": {"age_days": days, "stale": days > 30}}}
    assert holdings_age({"as_of": "2026-12-11"}) is None
    old = holdings_age(snap(77))
    assert old["level"] == "stale" and old["date"] == "2026-09-25"
    assert old["text"].startswith("holdings as of 2026-09-25 (77 days)")
    assert holdings_age(snap(30))["level"] == "aging" and holdings_age(snap(10))["level"] == "ok"


def _decision_snapshot(base, as_of):
    sa = {"sector_id": "ENERGY_COMMODITIES", "display_name": "Energy & Commodities", "current_value_eur": 1000.0,
          "current_weight_pct": 50.0, "macro_tilt_multiplier": 1.43, "headwind_tailwind": "TAILWIND",
          "target_weight_pct": 8.0, "target_value_eur": 300.0, "delta_weight_pct": -18.0,
          "active_register_items": [], "rationale": "r"}
    base["portfolio"] = {"freshness": {"age_days": 77, "stale": True}, "total_value_eur": 2000.0, "modules": {},
                         "unmapped": [],
                         "reconciliation": {"status": "STALE_MAPPING", "n_in_export": 3, "n_in_matrix": 3,
                                            "n_mapped_not_in_export": 1, "inbox_total_eur": 2000.0,
                                            "snapshot_total_eur": 2000.0, "inbox_changed_since_snapshot": False,
                                            "note": "Check the broker.", "in_export_not_in_matrix": [],
                                            "in_export_no_module": [], "in_export_no_sector": [],
                                            "mapped_not_in_export": [{"name": "Oldco", "instrument": "XS0000000001"}]}}
    base["action_matrix"] = {
        "summary": {"total_value_eur": 2000.0, "regime_label": "CHOPPY", "risk_scaler": 0.5, "risk_budget": 21.0,
                    "target_cash_weight_pct": 78.0, "target_cash_value_eur": 1500.0, "gated_adds_count": 0,
                    "macro_decision": {"macro_confidence": 84.0, "gating": {"confidence_gate": "PASS", "allow_adds": True,
                                                                           "active_open_actions_count": 0},
                                       "sector_allocations": [sa]}},
        "items": []}
    base["cluster_trend"] = {"week_end": as_of.isoformat(), "clusters": {
        "ENERGY_COMMODITIES": {"state": "unfavorable", "direction": "worsening", "score_mean": -1.0,
                               "n_favorable": 1, "n_unfavorable": 4}}}
    base["regime_run"] = {"label": "CHOPPY", "weeks": 16, "since": "2026-08-28", "previous_label": "UNCERTAIN",
                          "source": "backfill_budget"}
    return base


def test_cluster_rows_use_the_dashboard_words():
    rows = cluster_rows({"cluster_trend": {"clusters": {"A": {"state": "favorable", "direction": "improving"},
                                                         "B": {"state": "unfavorable", "direction": "worsening"}}}})
    assert rows["A"]["word"] == "Favorable" and rows["A"]["arrow"] == "↑"
    assert rows["B"]["word"] == "Unfavorable" and rows["B"]["css"] == "unfavorable"


def test_html_and_markdown_label_both_cluster_verdicts_and_show_age_everywhere(populated_db, as_of):
    db, reg = populated_db
    with connect(db, read_only=True) as con:
        snap = _decision_snapshot(build_snapshot(con, reg, as_of), as_of)
        # holdings freshness is relative to the snapshot date; keep the example at 77 days
        html = render_html(con, snap, as_of)
    md = render_report(snap)
    age = "(77 days)"
    day = (as_of - dt.timedelta(days=77)).isoformat()
    for text in (html, md):
        assert f"holdings as of {day} {age}" in text
        assert "Macro tilt" in text and "Price trend" in text
        assert "TAILWIND" in text and "Unfavorable" in text           # both verdicts, same row
        assert "STALE MAPPING" in text and "Oldco" in text            # reconciliation block
        assert "unchanged for 16 weeks" in text and "2026-08-28" in text
    # a ticket / decision / action block each carry the age line
    assert html.count(f"holdings as of {day}") >= 3
    assert md.count(f"holdings as of {day}") >= 3
    assert 'class="trend trend-unfavorable"' in html
    assert 'class="banner warn"' in html


def test_dead_localhost_link_is_not_rendered(populated_db, as_of):
    db, reg = populated_db
    url = "http://127.0.0.1:3000/dashboard/preview/bookmark-1#t=67.5"
    with connect(db, read_only=True) as con:
        snap = build_snapshot(con, reg, as_of)
        snap["action_watch_register"] = {"active_watches": [{
            "item_id": "W1", "item_class": "WATCH", "instrument_or_topic": "T", "action_or_condition": "m",
            "status": "OPEN", "reason_short": "r", "evidence_refs": [url]}], "active_actions": []}
        html = render_html(con, snap, as_of)
    assert "127.0.0.1:3000" not in html
    assert "bookmark-1" in html


def test_tables_scroll_inside_their_own_box(populated_db, as_of):
    db, reg = populated_db
    with connect(db, read_only=True) as con:
        html = render_html(con, build_snapshot(con, reg, as_of), as_of)
    assert html.count("<table") == html.count('<div class="tscroll"><table')
    assert '../../index.html' in html
