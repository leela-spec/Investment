"""Tests for ipos.history.trends (Machine A trend page): state rule, direction rule, stale flag, missing sector table,
backfill/live marker, research expiry, and one full page build over a tiny fixture warehouse."""

from __future__ import annotations

import datetime as dt
import json
import re

import duckdb
import pandas as pd
import pytest

from ipos.history import markers as mkr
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
        con.execute("create table sector_weekly(sector_id varchar, week_end date, rs double, close double, score double, state varchar)")
        con.execute("insert into sector_dim values ('DJI','yahoo','^DJI',null,'ok',false,null,100,'2026-12-04')")
        con.execute("create view v_sector_latest as select 'XLK' sector_id, date '2026-12-04' week_end, 105.0 rs, 3.0 score, 'favorable' state,"
                    " 'improving' direction, 'neutral' state_prev, 'stable' direction_prev, 4 weeks_in_state, 'US Technology' as name, 'us_sector' grp,"
                    " 'US' region, 'TECHNOLOGY_AI' clusters, 'neutral' state_4w_ago, 'unfavorable' state_13w_ago, 0.05 mom13, 0.06 mom26,"
                    " 1.0 z13, 1.1 z26, 0.02 pct_vs_ma40, 80.0 rs_pctl"
                    " union all select 'DJI', date '2026-12-04', null, 0.0, 'neutral', 'stable', 'neutral', 'stable', 2, 'Dow Jones', 'market_index',"
                    " 'US', null, 'neutral', 'neutral', null, null, null, null, null, null")
        con.execute("insert into sector_dim values ('XLK','yahoo','XLK','SPY','ok',false,null,100,'2026-12-04')")
        for i, w in enumerate(WEEKS):
            con.execute("insert into sector_weekly values ('XLK',?,?,?,?,?)", [w.date(), 100 + i / 6, 50.0, 3.0, "favorable"])
            con.execute("insert into sector_weekly values ('DJI',?,null,?,?,?)", [w.date(), 30000 + 10 * i, 0.0, "neutral"])
    con.close()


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
    page = tr.load_section(tmp_path / "nohist", db, None, tmp_path, today=dt.date(2026, 12, 5))["body"]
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
    flip = next(i for i in ch if i["kind"] == "flip" and "Credit" in i["text"])
    assert "Neutral → Unfavorable" in flip["text"] and "(41 → 38)" in flip["text"] and "week of 2026-12-04" in flip["text"] and not flip["up"]
    assert "State changes this week" in tr.changes_html(ch) and "▼" in tr.changes_html(ch)
    # no sector table in this fixture: honest empty state, no rows
    assert "not built yet" in page and 'id="t-x-' not in page
    # every tile links to a detail section that exists
    for anchor in ("t-m-Commodities", "t-s-COPPER", "t-d-budget", "t-d-regime"):
        assert f'href="#{anchor}"' in page and f'id="{anchor}"' in page


def test_stale_page_banner(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    page = tr.load_section(tmp_path / "nohist", db, None, tmp_path, today=dt.date(2026, 12, 30))["body"]
    assert "Stale data" in page


def test_sector_rows_when_table_exists(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db, with_sectors=True)
    page = tr.load_section(tmp_path / "nohist", db, None, tmp_path, today=dt.date(2026, 12, 5))["body"]
    assert 'id="t-x-XLK"' in page and "US Technology" in page and "1 favorable" in page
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
    page = tr.load_section(h, db, None, tmp_path, today=dt.date(2026, 12, 5))["body"]
    assert "Commodities" in page and "Favorable" in page




# ---------------------------------------------------------------- research markers

def _mk(i, kind, tid, score, date, record, status="active", basis="said_on", outcome="pending", trace="data/private/x/trace.html#rec-A"):
    return dict(marker_id=f"{record}|{kind}:{tid}|{i}", record_id=record, source_path="data/inbox/x.pdf", source_title="Test source " + record,
                said_on=date, chart_date=date, date_basis=basis, expires_at=None, effective_expires_at="2027-01-31", expiry_basis="stated",
                status=status, target_kind=kind, target_id=tid, target_label=tid, claim=f"claim {i}", score=score, quote="verbatim words",
                trace_link=trace, locator={"path": "data/inbox/x.pdf", "page": 4}, outcome={"label": outcome, "reason": "r"})


def _markers_file(tmp_path):
    ms = [_mk(1, "module", "Liquidity", 10, "2026-11-27", "R1"), _mk(2, "module", "Liquidity", 20, "2026-11-27", "R2"),
          _mk(3, "module", "Liquidity", 45, "2026-11-20", "R2"), _mk(4, "module", "Liquidity", 90, "2026-06-01", "R3", status="expired"),
          _mk(5, "series", "COPPER", 70, "2026-11-20", "R1", basis="ingested_on", trace=None, outcome="right"),
          _mk(6, "module", "Commodities", 80, "2026-11-20", "R4")]
    cons = [dict(target_kind="module", target_id="Liquidity", n_active=3, n_sources=2, mean=21.7, aligned="unfavorable"),
            dict(target_kind="module", target_id="Commodities", n_active=1, n_sources=1, mean=80, aligned="none")]
    f = tmp_path / "research_markers.json"
    f.write_text(json.dumps(dict(schema_version="1.0", generated_at="x", as_of="2026-12-04", counts=dict(records=4), markers=ms, consensus=cons)), encoding="utf-8")
    return f


def test_markers_absent_file_says_so_and_draws_nothing(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    body = tr.load_section(tmp_path / "nohist", db, tmp_path / "missing.json", tmp_path, today=dt.date(2026, 12, 5))["body"]
    assert "No research markers yet" in body and 'class="mkg"' not in body and 'class="mkdot"' not in body and 'class="chip' not in body


def test_markers_consensus_alert_and_expiry(tmp_path):
    mk = mkr.load(_markers_file(tmp_path), tmp_path / "out", tmp_path)
    liq = mkr.for_target(mk, {"Liquidity"}, {"module"})
    assert len(liq) == 4
    c = mkr.consensus(liq, mk["consensus"][("module", "Liquidity")])
    assert c["n"] == 3 and c["aligned"] == "unfavorable" and mkr.is_alert(c)
    own = mkr.consensus(liq)  # recomputed without the file block: the expired 90 is left out; R1 says 10, R2 says (20+45)/2 = 32.5
    assert own["n"] == 3 and own["sources"] == 2 and own["aligned"] == "unfavorable" and abs(own["mean"] - 21.25) < 1e-9
    one = mkr.consensus(mkr.for_target(mk, {"Commodities"}, {"module"}), mk["consensus"][("module", "Commodities")])
    assert not mkr.is_alert(one)  # one source is dimmed, never highlighted
    assert mkr.consensus([m for m in liq if m["status"] == "expired"]) is None
    assert mkr.color(10) != mkr.color(90) and mkr.state_of_value(40) == "unfavorable" and mkr.state_of_value(60) == "favorable"


def test_markers_links_are_relative_to_the_dashboard_folder(tmp_path):
    mk = mkr.load(_markers_file(tmp_path), tmp_path / "data" / "exports", tmp_path)
    by = {m["id"].split("|")[0] + m["tid"]: m for m in mk["markers"]}
    assert by["R1Liquidity"]["url"] == "../private/x/trace.html#rec-A"
    assert by["R1COPPER"]["url"] == "../inbox/x.pdf#page=4"  # no trace page: the source PDF at its page
    assert by["R1COPPER"]["hollow"] is True


def test_page_shows_markers_chip_alert_and_whats_changed(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    body = tr.load_section(tmp_path / "nohist", db, _markers_file(tmp_path), tmp_path / "out", today=dt.date(2026, 12, 5))["body"]
    assert "2 sources aligned unfavorable" in body                       # chip on the Liquidity row
    assert "alert al-unfavorable" in body                      # the row is highlighted
    assert "research sources aligned unfavorable on Central bank liquidity" in body    # in "what changed", plain name
    assert 'class="mkg"' in body and "claim 1" in body and 'verbatim words' in body  # marker with claim and quote in the tooltip
    assert "Where research is" in body and "markers from 4 research records" in body
    assert "right / wrong / pending" in body.lower()


def test_consensus_without_n_sources_falls_back_to_markers():
    ms = [dict(record="R1", value=10, status="active", outcome="pending"), dict(record="R2", value=20, status="active", outcome="pending")]
    c = mkr.consensus(ms, dict(n_markers=2, mean=15, aligned="unfavorable"))  # old file: no n_sources
    assert c["sources"] is None and not mkr.is_alert(c) and "2 markers" in mkr.chip_html(c) and "source" not in mkr.chip_html(c)
    c = mkr.consensus(ms, dict(n_markers=2, n_sources=2, mean=15, aligned="unfavorable"))
    assert mkr.is_alert(c) and "2 sources aligned unfavorable" in mkr.chip_html(c)


def test_market_line_has_own_group_and_uses_its_price_line(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db, with_sectors=True)
    ents, _ = tr.load_sector_entities(db)
    dji = next(e for e in ents if e["label"] == "DJI")
    assert dji["kind"] == "market" and dji["extra"]["group"] == "market_index" and dji["scores"][-1] == 30000 + 10 * (N - 1)
    assert "own price line" in dji["extra"]["benchmark"]
    body = tr.load_section(tmp_path / "nohist", db, None, tmp_path, today=dt.date(2026, 12, 5))["body"]
    assert "Market lines" in body and 'id="t-x-DJI"' in body


def test_event_markers_drawn_on_affected_lines_not_counted(tmp_path):
    ev = _mk(7, "event", "fomc@2026-11-25", 30, "2026-11-10", "R9")
    ev.update(event_date="2026-11-25", event_date_basis="expires_at", affects=[dict(kind="module", id="Liquidity"), dict(kind="market", id="DJI")])
    ev["outcome"] = dict(label="not_scoreable")
    line = _mk(8, "module", "Liquidity", 30, "2026-11-10", "R9")
    line["event_date"] = "2026-11-25"
    f = tmp_path / "m.json"
    f.write_text(json.dumps(dict(schema_version="1.1", counts={}, markers=[ev, line], consensus=[])), encoding="utf-8")
    mk = mkr.load(f, tmp_path, tmp_path)
    liq = mkr.for_target(mk, {"Liquidity"}, {"module"})
    assert len(liq) == 2 and sum(1 for m in liq if m["derived"]) == 1
    d = next(m for m in liq if m["derived"])
    assert d["date"] == "2026-11-25" and "FOMC" not in d["claim"] or "Event on 2026-11-25" in d["claim"]
    assert mkr.consensus(liq)["n"] == 1                                   # the derived copy is not a second voice
    assert len(mkr.for_target(mk, {"DJI"}, {"market"})) == 1               # an event can reach a market line
    html = mkr.where_html(mk, lambda k, t: None)
    assert "event" in html and "2 markers from" in html  # the event and the line marker; the copy drawn at the event date is not counted


def test_stock_rows_say_held_or_only_in_mapping(tmp_path):
    a = _mk(1, "stock", "name:nebius", 70, "2026-11-20", "R1")
    a.update(stock_group="MAPPED_NOT_IN_EXPORT", held=False)
    b = _mk(2, "stock", "US67066G1040", 70, "2026-11-20", "R1")
    b.update(stock_group="HELD", held=True)
    f = tmp_path / "m.json"
    f.write_text(json.dumps(dict(schema_version="1.1", counts={}, holdings=dict(as_of="2026-09-25", n_positions=32), markers=[a, b], consensus=[])), encoding="utf-8")
    html = mkr.where_html(mkr.load(f, tmp_path, tmp_path), lambda k, t: None)
    assert "in mapping, not in latest export 2026-09-25" in html and "held, holdings as of 2026-09-25" in html


# ---------------------------------------------------------------- v3: verdict, bullet bar, chip split, scorecard, rotation, holdings

def _section(tmp_path, markers=None, today=dt.date(2026, 12, 5), sectors=False):
    db = tmp_path / "w.duckdb"
    _fixture_db(db, with_sectors=sectors)
    return tr.load_section(tmp_path / "nohist", db, markers, tmp_path / "out", today=today)["body"]


def test_verdict_is_one_computed_sentence(tmp_path):
    body = _section(tmp_path)
    v = re.search(r'<p class="verdict" id="t-summary"><b>Verdict.</b> (.*?)</p>', body).group(1)
    assert v.startswith("1 favorable, 0 neutral and 1 unfavorable macro areas (1 without live data).")
    assert "Usable risk budget 33 of 100" in v and "Regime TRENDY for 10 weeks." in v and "1 state change this week." in v and "Data as of 2026-12-04." in v


def test_bullet_bar_has_now_and_ticks_for_4_and_13_weeks(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db)
    frames = tr.load_frames_warehouse(db)
    origins = tr.week_origins(list(frames["budget"]["as_of_date"]), None, frames["stored"])
    mods, _ = tr.build_entities(frames, tr.load_warehouse(db, LAST), origins)
    c = next(m for m in mods if m["label"] == "Commodities")
    svg = tr.bullet_svg(c)
    assert "4 weeks ago: 66" in svg and "13 weeks ago: 52" in svg and 'aria-label="score 72 on 0 to 100' in svg
    assert tr.bullet_svg(dict(kind="sector", score=1.0)) == ""   # sector rows have no 0-100 score


def test_chip_shows_split_n_median_and_spread_and_is_honest_about_one_source():
    one = mkr.consensus([dict(record="R1", source="Chartzeit", value=30, status="active", outcome="pending"),
                         dict(record="R1", source="Chartzeit", value=70, status="active", outcome="pending")])
    h = mkr.chip_html(one)
    assert "1 source (Chartzeit)" in h and "2 markers" in h and "consensus" not in h.replace("not a consensus", "") and "aligned" not in h
    many = mkr.consensus([dict(record="R1", source_id="a", source="A", value=10, status="active", outcome="pending"),
                          dict(record="R2", source_id="b", source="B", value=20, status="active", outcome="pending"),
                          dict(record="R3", source_id="c", source="C", value=60, status="active", outcome="pending")])
    h = mkr.chip_html(many)
    assert "3 sources, mixed" in h and "median 20" in h and "spread 50" in h and "1 favorable / 0 neutral / 2 unfavorable" in h and "<svg" in h
    al = mkr.consensus([dict(record="R1", source_id="a", source="A", value=10, status="active", outcome="pending"),
                        dict(record="R2", source_id="b", source="B", value=30, status="active", outcome="pending")])
    assert "2 sources aligned unfavorable" in mkr.chip_html(al) and mkr.is_alert(al)


def test_scorecard_has_no_hit_rate_below_n_10():
    def m(i, o):
        return dict(id=i, date="2026-11-01", label="EUR/USD", outcome=o, claim="c", outcome_reason="r", source="S", derived=False)
    mk = dict(markers=[m(i, "right") for i in range(3)] + [m(9, "pending")], outcome_summary=dict(next_scoreable_on="2026-12-27"))
    h = mkr.scorecard_html(mk)
    assert "3 scored: 3 right, 0 wrong" in h and "Hit rate is not shown: n = 3, it needs at least 10" in h and "next scoreable on 2026-12-27" in h
    mk["markers"] += [m(i, "wrong" if i % 2 else "right") for i in range(20, 30)]
    assert "Hit rate" in mkr.scorecard_html(mk) and "not shown" not in mkr.scorecard_html(mk)
    assert "Nothing has been scored yet" in mkr.scorecard_html(dict(markers=[m(1, "pending")]))


def test_rotation_points_and_plot():
    e = dict(label="TECH", id="t-c-TECH", state="neutral", scores=[0.0, 0.5, 1.0, 1.0, 2.0, 2.5, 3.0, 2.0], extra={"direction": "improving"}, disp="Tech")
    pts = tr.rotation_points(e, trail=3)
    assert pts == [(2.5, 2.5 - 0.5), (3.0, 2.0), (2.0, 1.0)]
    h = tr.rotation_html([e])
    assert "centre 0" in h and "S&P 500" in h and "STOXX Europe 600" in h and "Weakening" in h and "not trade signals" in h


def test_heat_table_groups_by_cluster_and_holdings_join(tmp_path):
    db = tmp_path / "w.duckdb"
    _fixture_db(db, with_sectors=True)
    con = duckdb.connect(str(db))
    con.execute("create table cluster_weekly(cluster_id varchar, week_end date, n_sectors int, score_mean double, n_favorable int, n_unfavorable int, state varchar, direction varchar)")
    for i, w in enumerate(WEEKS):
        con.execute("insert into cluster_weekly values ('TECHNOLOGY_AI', ?, 1, ?, 1, 0, 'favorable', 'improving')", [w.date(), 1.0 + i / 20])
    con.close()
    f = tmp_path / "m.json"
    f.write_text(json.dumps(dict(schema_version="1.2", counts={}, holdings=dict(as_of="2026-09-25", n_positions=32), consensus=[], markers=[
        dict(_mk(1, "stock", "US67066G1040", 70, "2026-11-20", "R1"), target_label="NVIDIA Corp", stock_group="HELD", held=True)])), encoding="utf-8")
    body = tr.load_section(tmp_path / "nohist", db, f, tmp_path / "out", today=dt.date(2026, 12, 5))["body"]
    assert "1 of 1 sectors favorable" in body                         # XLK sits under its cluster
    assert "Broker export of" not in body and "broker export of 2026-09-25, 71 days old" in body and "positions may have changed" in body
    assert "NVIDIA Corp" in body and "1 source" in body               # holding joined to its research chip
