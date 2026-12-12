"""Tests for ipos.export.index_page (start page): verdict sentence, data ages, greyed missing pages, relative links, versions page."""

from __future__ import annotations

import datetime as dt
import json

import duckdb

from ipos.export import index_page as ip

TODAY = dt.date(2026, 12, 12)


def _db(path):
    con = duckdb.connect(str(path))
    con.execute("create table agg_regime(as_of_date date, regime_label varchar, risk_budget_0_100 double)")
    con.execute("insert into agg_regime values ('2026-12-04','CHOPPY',27.0), ('2026-12-11','CHOPPY',21.4)")
    con.execute("create table agg_module(as_of_date date, module_id varchar, module_score double)")
    rows = [("Commodities", 69), ("Credit", 8), ("EquityRisk", 66), ("FX", 17), ("Fundamentals", 53), ("GrowthRisk", 58), ("Liquidity", 50), ("RatesLiquidity", 22)]
    con.executemany("insert into agg_module values ('2026-12-11', ?, ?)", rows)
    con.execute("insert into agg_module values ('2026-12-04', 'FX', 90)")  # an older week must not count
    con.execute("create table run_log(run_id varchar, finished_at timestamp)")
    con.execute("insert into run_log values ('2026-12-11', '2026-12-12 08:45:00')")
    con.close()


def _markers(path):
    mk = [dict(record_id="R1", said_on="2026-11-29", source_id="a"), dict(record_id="R2", said_on="2026-12-03", source_id="b")]
    path.write_text(json.dumps(dict(generated_at="2026-12-12T09:00:00", counts=dict(records=2), sources=[{"source_id": "a"}, {"source_id": "b"}],
                                    holdings=dict(as_of="2026-09-25", n_positions=32), markers=mk)), encoding="utf-8")


def _world(tmp_path):
    ex = tmp_path / "exports"
    (ex / "machine-a").mkdir(parents=True)
    (ex / "machine-a" / "dashboard.html").write_text("x", encoding="utf-8")
    (ex / "latest.html").write_text("x", encoding="utf-8")
    (ex / "versions" / "v2").mkdir(parents=True)
    (ex / "versions" / "v2" / "dashboard.html").write_text("x", encoding="utf-8")
    rec = tmp_path / "records" / "docA"
    rec.mkdir(parents=True)
    (rec / "trace.html").write_text("x", encoding="utf-8")
    db, mk = tmp_path / "w.duckdb", tmp_path / "m.json"
    _db(db)
    _markers(mk)
    return ex, db, mk


def test_verdict_sentence_from_newest_week(tmp_path):
    _, db, _ = _world(tmp_path)
    mf = ip.market_facts(db)
    assert mf["week"] == dt.date(2026, 12, 11) and mf["run_finished"] == dt.date(2026, 12, 12)
    s = ip.verdict(mf)
    assert s == "CHOPPY, usable risk budget 21 of 100; 2 of 8 macro areas favorable, 3 unfavorable (weakest: Credit 8)."


def test_verdict_without_a_run():
    assert ip.verdict(ip.market_facts(None)) == "No market run found yet."


def test_ages_in_days_and_warnings(tmp_path):
    ex, db, mk = _world(tmp_path)
    rf = ip.research_facts(mk)
    assert (rf["markers"], rf["sources"], rf["records"], rf["newest_doc"]) == (2, 2, 2, "2026-12-03")
    assert ip.age_days(rf["holdings_asof"], TODAY) == 78 and ip.age_days(rf["newest_doc"], TODAY) == 9
    pages = ip.find_pages(ex, tmp_path / "records", tmp_path / "missing_research.html")
    page = ip.render_index(ip.market_facts(db), rf, pages, ex / "index.html", TODAY, "t", ex)
    assert "78 days" in page and "OLD: more than 14 days" in page          # holdings export is old -> colour and word
    assert "Last market run" in page and "0 days" in page and "OLD: more than 9" not in page
    assert "2 days" not in page.split("Last market run")[1].split("Holdings export")[0]


def test_old_market_run_warns(tmp_path):
    _, db, mk = _world(tmp_path)
    page = ip.render_index(ip.market_facts(db), ip.research_facts(mk), [], tmp_path / "i.html", dt.date(2026, 12, 25), "t", tmp_path)
    assert "13 days" in page and "OLD: more than 9 days" in page


def test_missing_page_is_greyed_and_existing_links_are_relative(tmp_path):
    ex, db, mk = _world(tmp_path)
    written = ip.build(ex, db, mk, tmp_path / "records", tmp_path / "missing_research.html", TODAY)
    assert {p.name for p in written} == {"index.html"} and len(written) == 3
    top = (ex / "index.html").read_text(encoding="utf-8")
    v3 = (ex / "versions" / "v3" / "index.html").read_text(encoding="utf-8")
    assert 'href="machine-a/dashboard.html"' in top and 'href="latest.html"' in top
    assert 'href="../../machine-a/dashboard.html"' in v3 and 'href="../../latest.html"' in v3   # same page, links relative to its own folder
    assert "Dashboard v3</span> <span class=\"note\">(not built yet)" in top                     # v3 dashboard not written yet: greyed, no link
    assert "Research flow</span> <span class=\"note\">(not built yet)" in top
    assert "Document trace: docA" in top and "Information only. IPOS never trades." in top and "Run stamp" in top
    assert "http" not in top.replace("</", "")  # no external URLs


def test_v3_dashboard_is_linked_once_it_exists(tmp_path):
    ex, db, mk = _world(tmp_path)
    (ex / "versions" / "v3").mkdir(parents=True)
    (ex / "versions" / "v3" / "dashboard.html").write_text("x", encoding="utf-8")
    ip.build(ex, db, mk, tmp_path / "records", tmp_path / "none.html", TODAY)
    assert 'href="versions/v3/dashboard.html"' in (ex / "index.html").read_text(encoding="utf-8")
    assert 'href="dashboard.html"' in (ex / "versions" / "v3" / "index.html").read_text(encoding="utf-8")


def test_versions_page_lists_v2_and_v3_and_links_back(tmp_path):
    ex, db, mk = _world(tmp_path)
    (ex / "versions" / "v3").mkdir(parents=True)
    (ex / "versions" / "v3" / "dashboard.html").write_text("x", encoding="utf-8")
    ip.build(ex, db, mk, tmp_path / "records", tmp_path / "none.html", TODAY)
    vp = (ex / "versions" / "index.html").read_text(encoding="utf-8")
    assert 'href="v2/dashboard.html"' in vp and 'href="v3/dashboard.html"' in vp and "frozen" in vp and 'href="../index.html"' in vp


def test_page_is_small_and_self_contained(tmp_path):
    ex, db, mk = _world(tmp_path)
    ip.build(ex, db, mk, tmp_path / "records", tmp_path / "none.html", TODAY)
    top = (ex / "index.html").read_text(encoding="utf-8")
    assert len(top) < 60_000 and "<script" not in top


def test_superseded_trace_folders_are_not_listed(tmp_path):
    ex, db, mk = _world(tmp_path)
    old = tmp_path / "records" / "docA-old"
    old.mkdir()
    (old / "trace.html").write_text("x", encoding="utf-8")
    d = json.loads(mk.read_text(encoding="utf-8"))
    d["sources"] = [dict(source_id="a", canonical_folder="docA", superseded_folders=["docA-old"])]
    mk.write_text(json.dumps(d), encoding="utf-8")
    ip.build(ex, db, mk, tmp_path / "records", tmp_path / "none.html", TODAY)
    top = (ex / "index.html").read_text(encoding="utf-8")
    assert "Document trace: docA<" in top and "docA-old" not in top
