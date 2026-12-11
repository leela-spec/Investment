"""Tests for ipos.history.trends (Machine A trend page): state rule, direction rule, stale flag, missing sector table,
backfill/live marker, research expiry, and one full page build over a tiny fixture warehouse."""

from __future__ import annotations

import datetime as dt
import json

import duckdb
import pandas as pd
import pytest

from ipos.history import trends as tr

N = 30
LAST = pd.Timestamp("2026-12-04")
WEEKS = [LAST - pd.Timedelta(days=7 * (N - 1 - i)) for i in range(N)]
# Commodities: flat 50, then climbs to 72 over the last 14 weeks (favorable, improving)
COMM = [50.0] * 16 + [50 + (i - 15) * 22 / 14 for i in range(16, N)]
# Credit: 41 (neutral) until the last week, then 38 (unfavorable): a state flip this week
CREDIT = [41.0] * (N - 1) + [38.0]
# Liquidity: only seed inputs
LIQ = [55.0] * N


def _fixture_db(path, with_sectors: bool = False, drop_backfill: bool = False):
    con = duckdb.connect(str(path))
    con.execute("create table dim_series(series_id varchar, name varchar, unit varchar, source_type varchar, source_locator varchar,"
                " higher_is_better boolean, frequency varchar)")
    con.executemany("insert into dim_series values (?,?,?,?,?,?,?)", [
        ("COPPER", "Copper", "usd", "stooq", "hg.f", True, "D"),
        ("HY_OAS", "High yield spread", "pct", "fred", "BAML", False, "D"),
        ("LIQ1", "Liquidity seed", "usd", "fred", "X", True, "W")])
    # placeholder lineage: LIQ1 has a synthetic fixture vintage and a real vintage that copies it
    con.execute("create table fact_observation(series_id varchar, obs_date date, value double, vintage_id varchar)")
    con.executemany("insert into fact_observation values (?,?,?,?)", [
        ("LIQ1", "2026-11-27", 1.0, "synthetic@x"), ("LIQ1", "2026-11-27", 1.0, "real@y"),
        ("COPPER", "2026-11-27", 1.0, "synthetic@x"), ("COPPER", "2026-11-27", 9.0, "real@y")])
    if not drop_backfill:
        con.execute("create table backfill_budget(as_of_date date, base_risk_budget double, overall_confidence double,"
                    " contrib_Commodities double, contrib_Credit double, contrib_Liquidity double, regime_label varchar,"
                    " regime_confidence double, risk_scaler double, scaled_risk_budget double)")
        con.execute("create table backfill_module(as_of_date date, module_id varchar, module_score double, module_confidence double)")
        con.execute("create table backfill_series(as_of_date date, series_id varchar, module_id varchar, value double, obs_date date,"
                    " score double, confidence double, stale boolean)")
        for i, w in enumerate(WEEKS):
            d = w.date()
            base = 50 + (COMM[i] - 50) / 3 + (CREDIT[i] - 50) / 3 + (LIQ[i] - 50) / 3
            con.execute("insert into backfill_budget values (?,?,?,?,?,?,?,?,?,?)",
                        [d, base, 80.0, (COMM[i] - 50) / 3, (CREDIT[i] - 50) / 3, (LIQ[i] - 50) / 3, "CHOPPY" if i < 20 else "TRENDY", 60.0,
                         0.5 if i < 20 else 1.0, base * (0.5 if i < 20 else 1.0)])
            for mid, sc in (("Commodities", COMM[i]), ("Credit", CREDIT[i]), ("Liquidity", LIQ[i])):
                con.execute("insert into backfill_module values (?,?,?,?)", [d, mid, sc, 80.0])
            con.execute("insert into backfill_series values (?,?,?,?,?,?,?,?)", [d, "COPPER", "Commodities", 4.0 + i / 10, d, COMM[i], 80.0, False])
            # HY_OAS: last observation is old for a daily series -> stale in the newest week
            con.execute("insert into backfill_series values (?,?,?,?,?,?,?,?)",
                        [d, "HY_OAS", "Credit", 3.0, (pd.Timestamp("2026-10-01") if i == N - 1 else w).date(), CREDIT[i], 70.0, False])
            con.execute("insert into backfill_series values (?,?,?,?,?,?,?,?)", [d, "LIQ1", "Liquidity", 1.0, d, LIQ[i], 50.0, False])
        # live-run weeks: the last two weeks exist in agg_regime / agg_module
        con.execute("create table agg_regime(as_of_date date, risk_budget_0_100 double, confidence_0_100 double, regime_label varchar,"
                    " risk_scaler double, params_json varchar, regime_confidence double)")
        con.execute("create table agg_module(as_of_date date, module_id varchar, module_score double)")
        for w in WEEKS[-2:]:
            con.execute("insert into agg_regime values (?,?,?,?,?,?,?)", [w.date(), 33.0, 70.0, "TRENDY", 1.0, json.dumps({"base_risk_budget": 33.0}), 61.0])
            con.execute("insert into agg_module values (?,?,?)", [w.date(), "Commodities", COMM[-1]])
    if with_sectors:
        con.execute("create table sector_dim(sector_id varchar, source_type varchar, ticker varchar, benchmark_id varchar, status varchar,"
                    " stale boolean, error varchar, weeks int, last_week date)")
        con.execute("create table sector_weekly(sector_id varchar, week_end date, rs double, score double, state varchar)")
        con.execute("create view v_sector_latest as select 'XLK' sector_id, date '2026-12-04' week_end, 105.0 rs, 3.0 score, 'favorable' state,"
                    " 'improving' direction, 'neutral' state_prev, 'stable' direction_prev, 4 weeks_in_state, 'US Technology' as name, 'us_sector' grp,"
                    " 'US' region, 'TECHNOLOGY_AI' clusters, 'neutral' state_4w_ago, 'unfavorable' state_13w_ago, 0.05 mom13, 0.06 mom26,"
                    " 1.0 z13, 1.1 z26, 0.02 pct_vs_ma40, 80.0 rs_pctl")
        con.execute("insert into sector_dim values ('XLK','yahoo','XLK','SPY','ok',false,null,100,'2026-12-04')")
        for i, w in enumerate(WEEKS):
            con.execute("insert into sector_weekly values ('XLK',?,?,?,?)", [w.date(), 100 + i / 6, 3.0, "favorable"])
    con.close()


def _records(tmp_path, today: dt.date):
    d = tmp_path / "records" / "f1"
    d.mkdir(parents=True)
    hl = [dict(id="R1", direction="up", expires_at=None), dict(id="R2", direction="down", expires_at="2026-01-01"),
          dict(id="R3", direction="down", expires_at="2027-03-01"), dict(id="R4", direction="up", expires_at=None)]
    (d / "highlights.json").write_text(json.dumps(hl), encoding="utf-8")
    rr = [dict(record_id=x, entity="Nvidia", **{"class": "HELD"}, matched={"sector": "TECHNOLOGY_AI"}) for x in ("R1", "R2", "R3")]
    rr.append(dict(record_id="R4", entity="DAX", **{"class": "INDEX"}, matched={}))
    (d / "resolved.json").write_text(json.dumps(dict(records=rr)), encoding="utf-8")
    return tmp_path / "records"


# ---------------------------------------------------------------- rules

@pytest.mark.parametrize("score,live,expected", [
    (60.0, True, "favorable"), (59.99, True, "neutral"), (40.0, True, "unfavorable"), (40.01, True, "neutral"),
    (75.0, False, "nodata"), (float("nan"), True, "nodata"), (None, True, "nodata")])
def test_state_rule(score, live, expected):
    assert tr.state_of(score, live) == expected


@pytest.mark.parametrize("delta,thresh,expected", [
    (6.0, 6.0, "improving"), (5.9, 6.0, "stable"), (-6.0, 6.0, "worsening"), (-5.9, 6.0, "stable"), (float("nan"), 6.0, "na"), (None, 6.0, "na")])
def test_direction_rule(delta, thresh, expected):
    assert tr.direction_of(delta, thresh) == expected


def test_stale_flag_by_frequency():
    asof = pd.Timestamp("2026-12-04")
    assert tr.obs_stale(pd.Timestamp("2026-10-01"), asof, "D")
    assert not tr.obs_stale(pd.Timestamp("2026-11-30"), asof, "D")
    assert not tr.obs_stale(pd.Timestamp("2026-10-10"), asof, "M")  # 55 days, monthly limit 62
    assert tr.obs_stale(pd.Timestamp("2026-09-01"), asof, "M")
    assert not tr.obs_stale(None, asof, "D")


def test_budget_state_uses_own_history():
    hist = pd.Series(range(0, 101))
    assert tr.budget_state(80, hist)[0] == "favorable"
    assert tr.budget_state(20, hist)[0] == "unfavorable"
    assert tr.budget_state(50, hist)[0] == "neutral"


def test_week_origins_stored_vs_marker():
    weeks = WEEKS[-3:]
    o = tr.week_origins(weeks, None, {"2026-12-04"})
    assert [o[w.strftime("%Y-%m-%d")] for w in weeks] == ["backfill", "backfill", "live"]
    assert set(tr.week_origins(weeks, None, None).values()) == {"unknown"}
    frame = pd.DataFrame({"as_of_date": weeks, "origin": ["backfill", "live", "live"]})
    o = tr.week_origins(weeks, frame, {"2026-11-20"})  # a marker column wins over the stored set
    assert [o[w.strftime("%Y-%m-%d")] for w in weeks] == ["backfill", "live", "live"]


def test_run_length_and_thin():
    assert tr.run_length(["A", "B", "B", "B"]) == ("B", 3)
    cls = ["bf"] * 500 + ["live"] * 10
    ix = tr.thin(cls, 100)
    assert ix[-1] == 509 and 499 in ix and 500 in ix and len(ix) < 200


# ---------------------------------------------------------------- page over the fixture warehouse

def test_page_from_fixture_warehouse(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    out = tr.build_trends(tmp_path / "nohist", db, tmp_path / "trends.html", None, today=dt.date(2026, 12, 5))
    page = out.read_text(encoding="utf-8")
    # headline: live-run value laid over the recomputed one, regime and budget
    assert "TRENDY" in page and "33.0" in page
    # explicit rule and legend
    assert "proposed, not decided" in page and "Favorable at 60 or above" in page
    # Commodities: favorable, improving over 13 weeks
    frames = tr.load_frames_warehouse(db)
    assert frames["stored"] == {"2026-11-27", "2026-12-04"}
    wh = tr.load_warehouse(db, LAST)
    origins = tr.week_origins(list(frames["budget"]["as_of_date"]), None, frames["stored"])
    mods, series = tr.build_entities(frames, wh, origins)
    by = {m["label"]: m for m in mods}
    assert by["Commodities"]["state"] == "favorable" and by["Commodities"]["dir13"] == "improving"
    assert by["Commodities"]["dir4"] == "improving"  # 72 vs 65.7: +6.3 >= 6
    assert by["Credit"]["state"] == "unfavorable" and by["Credit"]["state_prev"] == "neutral"
    assert by["Liquidity"]["state"] == "nodata" and "all inputs are seed data" in by["Liquidity"]["flags"]
    sb = {s["label"]: s for s in series}
    assert sb["HY_OAS"]["live"] is False and "stale" in sb["HY_OAS"]["flags"] and sb["HY_OAS"]["state"] == "nodata"
    assert sb["LIQ1"]["extra"]["placeholder"] and sb["LIQ1"]["classes"] == ["ph"] * N
    assert sb["COPPER"]["classes"].count("live") == 2 and sb["COPPER"]["classes"].count("bf") == N - 2
    # what changed lists the Credit flip
    hd = tr.build_headline(frames, mods, series, origins)
    ch = tr.what_changed(hd, mods + series)
    assert any("Credit" in i["text"] and "unfavorable" in i["text"] for i in ch if i["kind"] == "flip")
    # no sector table in this fixture: honest empty state, no rows
    assert "not built yet" in page and 'id="x-' not in page
    # every tile links to a detail section that exists
    for anchor in ("m-Commodities", "s-COPPER", "d-budget", "d-regime"):
        assert f'href="#{anchor}"' in page and f'id="{anchor}"' in page


def test_stale_page_banner(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    page = tr.build_trends(tmp_path / "nohist", db, tmp_path / "t.html", None, today=dt.date(2026, 12, 30)).read_text(encoding="utf-8")
    assert "Stale page" in page


def test_sector_rows_when_table_exists(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db, with_sectors=True)
    page = tr.build_trends(tmp_path / "nohist", db, tmp_path / "t.html", None, today=dt.date(2026, 12, 5)).read_text(encoding="utf-8")
    assert 'id="x-XLK"' in page and "US Technology" in page and "1 favorable" in page
    ents, note = tr.load_sector_entities(db)
    assert ents[0]["state"] == "favorable" and ents[0]["state_prev"] == "neutral" and note == ""
    assert "improving" in ents[0]["cell4"] and "improving" in ents[0]["cell13"]


def test_missing_sector_table_gives_empty_state(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    ents, note = tr.load_sector_entities(db)
    assert ents == [] and "not built yet" in note
    assert tr.load_sector_entities(None)[0] == []


def test_csv_fallback_without_backfill_tables(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db, drop_backfill=True)
    assert tr.load_frames_warehouse(db) is None
    h = tmp_path / "hist"
    h.mkdir()
    pd.DataFrame({"as_of_date": WEEKS, "base_risk_budget": 50.0, "overall_confidence": 80.0, "contrib_Commodities": 0.0}).to_csv(h / "budget_history.csv", index=False)
    pd.DataFrame({"as_of_date": WEEKS, "regime_label": "CHOPPY", "regime_confidence": 50.0, "risk_scaler": 0.5, "base_risk_budget": 50.0,
                  "scaled_risk_budget": 25.0}).to_csv(h / "regime_history.csv", index=False)
    pd.DataFrame({"as_of_date": WEEKS, "module_id": "Commodities", "module_score": COMM, "n_series": 1, "n_live": 1,
                  "placeholder_weight_share": 0.0, "live_only_score": float("nan")}).to_csv(h / "module_history.csv", index=False)
    pd.DataFrame({"as_of_date": WEEKS, "series_id": "COPPER", "score": COMM, "stale": False, "module_id": "Commodities",
                  "weight_in_module": 1.0, "data_basis": "real"}).to_csv(h / "series_history.csv", index=False)
    page = tr.build_trends(h, db, tmp_path / "t.html", None, today=dt.date(2026, 12, 5)).read_text(encoding="utf-8")
    assert "Commodities" in page and "Favorable" in page


# ---------------------------------------------------------------- research pressure

def test_research_pressure_respects_expiry(tmp_path):
    root = _records(tmp_path, dt.date(2026, 12, 5))
    rp = tr.load_research_pressure(root, dt.date(2026, 12, 5))
    g = rp["groups"]["sector TECHNOLOGY_AI"]
    assert g["total"] == 2 and g["up"] == 1 and g["down"] == 1 and g["undated"] == 1  # R2 expired and left out
    assert rp["groups"]["index DAX"]["up"] == 1
    assert tr.load_research_pressure(tmp_path / "missing", dt.date(2026, 12, 5)) is None
