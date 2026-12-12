"""Research markers: scoring, mapping, consensus, outcome. Fixtures only (tiny duckdb in tmp_path)."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from ipos.research import markers as mk
from ipos.research.resolve import Resolver
from tests.test_research_resolve import make_sources

CFG = mk.load_config()
D = dt.date


def rec(**kw):
    base = {"id": "T-1", "highlight_type": "rates_path", "entity": "FED", "direction": "up", "stated_confidence": None,
            "condition": None, "quote": "q", "locator": {"path": "doc/Markt-Bericht.pdf", "page": 4}, "said_on": "2026-11-29",
            "ingested_on": "2026-12-11", "expires_at": None, "why_it_matters": "Fed hike expected.", "claim_by": "author"}
    base.update(kw)
    return base


@pytest.fixture()
def wh(tmp_path: Path) -> mk.Warehouse:
    import duckdb
    p = tmp_path / "w.duckdb"
    c = duckdb.connect(str(p))
    c.execute("create table fact_score(series_id varchar, as_of_date date, score_0_100 double)")
    c.execute("create table agg_module(module_id varchar, as_of_date date, module_score double)")
    c.execute("create table cluster_weekly(cluster_id varchar, week_end date, score_mean double)")
    c.execute("create table sector_weekly(sector_id varchar, week_end date, rs double, close double)")
    c.execute("insert into fact_score values ('DFF','2026-10-30',60),('DFF','2026-11-27',60),('DFF','2026-12-11',40),"
              "('EURUSD','2026-10-30',40),('EURUSD','2026-12-11',52)")
    c.execute("insert into agg_module values ('RatesLiquidity','2026-11-27',50),('RatesLiquidity','2026-12-11',30)")
    c.execute("insert into cluster_weekly values ('TECHNOLOGY_AI','2026-11-27',2.0),('TECHNOLOGY_AI','2026-12-11',1.0)")
    c.execute("insert into sector_weekly values ('SMH','2026-11-27',100,1),('SMH','2026-12-11',90,1),"
              "('DJI','2026-11-27',50,100),('DJI','2026-12-11',50,96)")
    c.close()
    return mk.Warehouse(p)


@pytest.fixture()
def labels() -> mk.Labels:
    return mk.Labels()


def build(records, wh, as_of=D(2026, 12, 11), labels=None):
    return mk.build_markers(records, Resolver(make_sources()), CFG, labels or mk.Labels(), wh, as_of)


def test_scale_polarity_owner_example_liquidity_is_red_10(wh):
    out = build([rec(stated_confidence="nahezu sicher")], wh)
    liq = next(m for m in out["markers"] if m["target_id"] == "Liquidity")
    assert liq["score"] == 10 and liq["target_kind"] == "module" and "polarity -1" in liq["score_reason"]
    assert {m["target_id"] for m in out["markers"]} == {"DFF", "RatesLiquidity", "Liquidity"}


def test_score_rules(wh):
    assert mk.score_marker("up", -1, rec(), CFG)[0] == 30
    assert mk.score_marker("down", -1, rec(), CFG)[0] == 70
    assert mk.score_marker("up", 1, rec(stated_confidence="extrem"), CFG)[0] == 90
    assert mk.score_marker("up", 1, rec(stated_confidence="extrem", condition="if x"), CFG)[0] == 70   # condition caps strength
    assert mk.score_marker("relative", 1, rec(), CFG)[0] == 50
    assert mk.score_marker("neutral", -1, rec(), CFG)[0] == 50


def test_stock_index_cluster_targets(wh):
    stock = rec(id="S", highlight_type="single_name_idea", entity="Nvidia", direction="up",
                instrument={"name": "Nvidia", "ids_as_printed": {"basiswert": "918422"}})
    idx = rec(id="I", highlight_type="sector_call", entity="S&P 500", direction="down")
    sec = rec(id="C", highlight_type="sector_call", entity="TECHNOLOGY_AI", direction="up", why_it_matters="Semiconductors lead.")
    out = build([stock, idx, sec], wh)
    got = {(m["record_id"], m["target_kind"], m["target_id"]): m for m in out["markers"]}
    s = got[("S", "stock", "US67066G1040")]
    assert s["stock_group"] == "HELD" and s["held"] and s["ticker"] == "NVDA" and s["score"] == 70
    assert got[("I", "index", "SPX")]["score"] == 30 and ("I", "module", "EquityRisk") in got
    assert ("C", "cluster", "TECHNOLOGY_AI") in got and ("C", "sector", "SMH") in got


def test_unmapped_with_reason(wh):
    out = build([rec(id="U1", highlight_type="sector_call", entity="Zzz Unknown Thing")], wh)
    assert out["markers"] == []
    assert "no rule" in out["unmapped"][0]["reason"] and out["unmapped"][0]["record_id"] == "U1"


def test_market_lines_for_dow_nasdaq_composite_and_brent(wh):
    out = build([rec(id="D", highlight_type="sector_call", entity="Dow Jones", direction="up"),
                 rec(id="N", highlight_type="sector_call", entity="Nasdaq Composite", direction="down"),
                 rec(id="B", highlight_type="fx_commodity", entity="BRENT", direction="up")], wh)
    got = {(m["record_id"], m["target_kind"], m["target_id"]): m for m in out["markers"]}
    assert got[("D", "market", "DJI")]["score"] == 70 and got[("D", "market", "DJI")]["target_label"] == "Dow Jones Industrial Average"
    assert got[("N", "market", "IXIC")]["score"] == 30 and ("D", "module", "EquityRisk") in got
    assert got[("B", "market", "BRENT")]["score"] == 70 and ("B", "module", "Commodities") in got
    assert out["unmapped"] == []


def test_partial_multi_part_entity_maps_what_resolves(wh):
    out = build([rec(id="P", highlight_type="sector_call", entity="Nasdaq, S&P 500", direction="down")], wh)
    assert {(m["target_kind"], m["target_id"]) for m in out["markers"]} == {("index", "SPX"), ("module", "EquityRisk")}
    assert out["partial"][0]["record_id"] == "P" and "Nasdaq" in out["partial"][0]["reason"]


def test_discounter_and_duration_bonds_rules(wh):
    out = build([rec(id="X", highlight_type="sector_call", entity="Discounter (TJX, Costco)", direction="up"),
                 rec(id="Y", highlight_type="sector_call", entity="short-to-mid-duration bonds (with cash)", direction="relative")], wh)
    got = {(m["record_id"], m["target_kind"], m["target_id"]): m for m in out["markers"]}
    assert got[("X", "sector", "XRT")]["score"] == 70 and got[("Y", "module", "RatesLiquidity")]["score"] == 50
    assert out["unmapped"] == []


def test_dated_events_get_event_target_and_affected_lines(wh):
    fomc = rec(id="E1", highlight_type="dated_risk_event", entity="FED", direction="neutral", expires_at="2026-12-09",
               horizon="Fed-Sitzung am 9. Dezember")
    funding = rec(id="E2", highlight_type="dated_risk_event", entity="US", direction="down", expires_at=None,
                  horizon="am 11. Dezember", said_on="2026-11-29")
    tariffs = rec(id="E3", highlight_type="dated_risk_event", entity="US TARIFFS", direction="down", expires_at="2027-01-25")
    out = build([fomc, funding, tariffs], wh)
    got = {(m["record_id"], m["target_kind"], m["target_id"]): m for m in out["markers"]}
    ev = got[("E1", "event", "fed@2026-12-09")]
    assert ev["event_date"] == "2026-12-09" and ev["event_date_basis"] == "expires_at" and ev["status"] == "expired"
    assert {(a["kind"], a["id"]) for a in ev["affects"]} == {("series", "DFF"), ("module", "RatesLiquidity")}
    assert ("E1", "series", "DFF") in got and got[("E1", "series", "DFF")]["event_date"] == "2026-12-09"
    f = got[("E2", "event", "us@2026-12-11")]                           # date read from the horizon text, year from said_on
    assert f["event_date_basis"] == "horizon_parsed" and f["score"] == 30 and ("E2", "index", "SPX") in got
    t = got[("E3", "event", "us-tariffs@2027-01-25")]                  # already has a module line: no extra affected-line markers
    assert [(a["kind"], a["id"]) for a in t["affects"]] == [("module", "EquityRisk")] and ("E3", "module", "EquityRisk") in got
    assert t["outcome"]["label"] == "not_scoreable"
    assert out["unmapped"] == []


def test_event_date_parser():
    assert mk.event_date(rec(expires_at="2026-12-02"))[0] == D(2026, 12, 2)
    assert mk.event_date(rec(expires_at=None, horizon="am 1. und 2. Dezember", said_on="2026-11-29")) == (D(2026, 12, 1), "horizon_parsed")
    assert mk.event_date(rec(expires_at=None, horizon="Dec 11", said_on="2026-11-29"))[0] == D(2026, 12, 11)
    assert mk.event_date(rec(expires_at=None, horizon="am Dienstag", entity="EARNINGS 1 DEC (Marvell)", said_on="2026-11-29"))[0] == D(2026, 12, 1)
    assert mk.event_date(rec(expires_at=None, horizon="am Dienstag", entity="FED"))[0] is None


def test_market_outcome_uses_price_change(wh):
    up = build([rec(id="M1", highlight_type="sector_call", entity="Dow Jones", direction="up", expires_at="2026-12-11")], wh)["markers"]
    dji = next(m for m in up if m["target_kind"] == "market")
    assert dji["outcome"]["label"] == "wrong" and dji["outcome"]["unit"] == "% price change"      # claim up, DJI fell 100 -> 96
    assert dji["outcome"]["delta"] == -4.0
    down = build([rec(id="M2", highlight_type="sector_call", entity="Dow Jones", direction="down", expires_at="2026-12-11")], wh)["markers"]
    assert next(m for m in down if m["target_kind"] == "market")["outcome"]["label"] == "right"


def test_status_and_dates(wh):
    out = build([rec(id="A"), rec(id="B", said_on="2025-12-03"), rec(id="C", said_on=None), rec(id="D", expires_at="2026-12-09")], wh)
    st = {m["record_id"]: m for m in out["markers"] if m["target_id"] == "DFF"}
    assert st["A"]["status"] == "active" and st["A"]["expiry_basis"] == "default_28d" and st["A"]["effective_expires_at"] == "2026-12-27"
    assert st["B"]["status"] == "expired"
    assert st["C"]["status"] == "no_date" and st["C"]["date_basis"] == "ingested_on" and st["C"]["chart_date"] == "2026-12-11"
    assert st["D"]["status"] == "expired" and st["D"]["expiry_basis"] == "stated"


def test_consensus_rule():
    def m(i, score, status="active", src="a"):
        return {"marker_id": f"m{i}", "target_kind": "module", "target_id": "Liquidity", "target_label": "L", "score": score,
                "status": status, "source_id": src, "source_path": src, "source_title": src}
    c = mk.consensus([m(1, 10, src="a"), m(2, 30, src="b")], CFG)[0]
    assert (c["aligned"], c["n_markers"], c["n_sources"], c["mean"], c["min"], c["max"]) == ("unfavorable", 2, 2, 20.0, 10, 30)
    # one document = one voice: three markers of one source never align with themselves
    one = mk.consensus([m(1, 10), m(2, 10), m(3, 20)], CFG)[0]
    assert (one["aligned"], one["n_markers"], one["n_sources"], one["single_source"]) == ("none", 3, 1, True)
    assert one["voices"] == [{"source_id": "a", "source_title": "a", "n_markers": 3, "score": 13.3}]
    # the voice of a document is the mean of its markers: (10 + 70) / 2 = 40 with a second source at 30 -> still unfavorable
    two = mk.consensus([m(1, 10), m(2, 70), m(3, 30, src="b")], CFG)[0]
    assert two["aligned"] == "unfavorable" and two["n_sources"] == 2 and two["marker_min"] == 10 and two["marker_max"] == 70
    assert mk.consensus([m(1, 10, src="a")], CFG)[0]["aligned"] == "none"
    assert mk.consensus([m(1, 10, src="a"), m(2, 70, src="b")], CFG)[0]["aligned"] == "mixed"
    assert mk.consensus([m(1, 70, src="a"), m(2, 90, src="b")], CFG)[0]["aligned"] == "favorable"
    assert mk.consensus([m(1, 10, src="a"), m(2, 20, status="expired", src="b")], CFG)[0]["aligned"] == "none"   # expired not counted
    assert mk.consensus([m(1, 10, src="a"), m(2, 50, src="b")], CFG)[0]["aligned"] == "mixed"                     # neutral breaks agreement


def test_outcome_right_wrong_pending_not_scoreable(wh):
    # Fed hike (up, polarity -1 on DFF, score 30 = unfavorable). DFF score fell 60 -> 40: right.
    right = build([rec(id="R", expires_at="2026-12-11")], wh)["markers"]
    assert next(m for m in right if m["target_id"] == "DFF")["outcome"]["label"] == "right"
    o = next(m for m in right if m["target_id"] == "DFF")["outcome"]
    assert (o["start_value"], o["end_value"], o["delta"]) == (60.0, 40.0, -20.0)
    # Fed cut (down -> favorable 70) but DFF score fell: wrong.
    wrong = build([rec(id="W", direction="down", expires_at="2026-12-11")], wh)["markers"]
    assert next(m for m in wrong if m["target_id"] == "DFF")["outcome"]["label"] == "wrong"
    # Horizon not reached: pending.
    pend = build([rec(id="P", expires_at="2027-03-01")], wh)["markers"]
    assert pend[0]["outcome"]["label"] == "pending"
    # Neutral claim, no said_on, stock, no history: not scoreable with a reason.
    ns = build([rec(id="N1", direction="neutral", expires_at="2026-12-11"), rec(id="N2", said_on=None, expires_at="2026-12-11"),
                rec(id="N3", expires_at="2026-12-11", entity="Rheinmetall", highlight_type="single_name_idea",
                    instrument={"name": "Rheinmetall", "ids_as_printed": {"basiswert": "703000"}})], wh)["markers"]
    assert all(m["outcome"]["label"] == "not_scoreable" and m["outcome"]["reason"] for m in ns)


def test_outcome_module_cluster_sector_and_threshold(wh):
    r = rec(id="M", expires_at="2026-12-11")
    mod = next(m for m in build([r], wh)["markers"] if m["target_id"] == "RatesLiquidity")
    assert mod["outcome"]["label"] == "right" and mod["outcome"]["delta"] == -20.0
    cl = build([rec(id="C", highlight_type="sector_call", entity="TECHNOLOGY_AI", direction="down", expires_at="2026-12-11",
                    why_it_matters="Semiconductors weak.")], wh)["markers"]
    by = {m["target_kind"]: m for m in cl}
    assert by["cluster"]["outcome"]["label"] == "right"          # unfavorable claim, cluster score 2.0 -> 1.0
    assert by["sector"]["outcome"]["label"] == "right" and by["sector"]["outcome"]["unit"].startswith("%")
    small = build([rec(id="E", expires_at="2026-12-11", entity="EUR/USD", highlight_type="fx_commodity", direction="up")], wh)["markers"]
    e = next(m for m in small if m["target_id"] == "EURUSD")      # 40 -> 52 only on other dates; 2026-11-27 has no EURUSD value
    assert e["outcome"]["label"] == "not_scoreable"


def test_missing_warehouse_is_reported(tmp_path):
    w = mk.Warehouse(tmp_path / "nope.duckdb")
    out = mk.build_markers([rec(expires_at="2026-12-11")], Resolver(make_sources()), CFG, mk.Labels(), w, D(2026, 12, 11))
    assert out["markers"][0]["outcome"]["label"] == "not_scoreable" and "warehouse unavailable" in out["markers"][0]["outcome"]["reason"]


def _folder(root: Path, name: str, rows, done=None):
    d = root / name
    d.mkdir()
    (d / "highlights.json").write_text(json.dumps(rows), encoding="utf-8")
    if done is not None:
        (d / "extraction.json").write_text(json.dumps({"status": done}), encoding="utf-8")
    return d


def test_one_canonical_folder_per_document(tmp_path: Path):
    sha = "ab" * 32
    loc = {"path": "doc/Markt-Bericht.pdf", "page": 1, "sha256": sha}
    a = _folder(tmp_path, "a-first", [rec(id="OLD-1", locator=loc)])
    b = _folder(tmp_path, "b-hand", [rec(id="MID-1", locator=loc), rec(id="MID-2", locator=loc, quote="two")])
    c = _folder(tmp_path, "c-agent", [rec(id="NEW-1", locator=loc, quote="three")], done="done")
    other = _folder(tmp_path, "R1", [rec(id="R1-H1", locator={"path": "Sources/Elephant.md", "line": 3}, quote="elsewhere")])
    recs, info = mk.load_records([a, b, c, other], repo=tmp_path)
    assert sorted(r["id"] for r in recs) == ["NEW-1", "R1-H1"]                  # runner output (status done) wins; R1 is another document
    assert info["superseded_folders"] == ["a-first", "b-hand"] and info["dropped_records"] == 3
    doc = next(d for d in info["documents"] if d["source_id"] == sha)
    assert doc["canonical_folder"] == "c-agent" and doc["superseded_folders"] == ["a-first", "b-hand"]
    # an explicit CANONICAL.json entry overrides the automatic choice
    recs2, info2 = mk.load_records([a, b, c], repo=tmp_path, canonical={sha: {"canonical": "b-hand"}})
    assert sorted(r["id"] for r in recs2) == ["MID-1", "MID-2"] and info2["superseded_folders"] == ["a-first", "c-agent"]
    # without extraction.json the last folder by name is canonical
    recs3, _ = mk.load_records([a, b], repo=tmp_path)
    assert sorted(r["id"] for r in recs3) == ["MID-1", "MID-2"]


def test_load_canonical_file(tmp_path: Path):
    (tmp_path / "CANONICAL.json").write_text(json.dumps({"documents": {"k": {"canonical": "x"}}}), encoding="utf-8")
    assert mk.load_canonical(tmp_path) == {"k": {"canonical": "x"}}
    assert mk.load_canonical(tmp_path / "missing") == {}


def test_run_writes_file_with_schema(tmp_path: Path, wh):
    d = tmp_path / "rec"
    d.mkdir()
    (d / "highlights.json").write_text(json.dumps([rec(id="X1", stated_confidence="nahezu sicher"), rec(id="X2", said_on="2026-12-01", quote="other words")]), encoding="utf-8")
    (d / "trace.html").write_text("x", encoding="utf-8")
    out = tmp_path / "m.json"
    doc = mk.run(out, D(2026, 12, 11), [d], resolver=Resolver(make_sources()), warehouse=tmp_path / "w.duckdb")
    on_disk = json.loads(out.read_text(encoding="utf-8"))
    assert on_disk["schema_version"] == "1.2" and on_disk["counts"]["markers"] == len(doc["markers"]) == 6
    m0 = on_disk["markers"][0]
    for key in ("marker_id", "record_id", "source_title", "said_on", "ingested_on", "expires_at", "status", "target_kind", "target_id",
                "target_label", "claim", "score", "score_reason", "claim_by", "quote", "locator", "trace_link", "outcome", "chart_date"):
        assert key in m0
    assert m0["source_title"] == "Chartzeit Markt-Bericht 2026-11-29" and m0["trace_link"].endswith("trace.html#rec-X1")
    cons = {(c["target_kind"], c["target_id"]): c for c in on_disk["consensus"]}
    liq = cons[("module", "Liquidity")]
    assert (liq["n_markers"], liq["n_sources"], liq["aligned"], liq["single_source"]) == (2, 1, "none", True)   # one document: no agreement
    assert on_disk["counts"]["sources"] == 1 and on_disk["sources"][0]["canonical_folder"] == "rec"
    assert m0["source_id"] == "doc/Markt-Bericht.pdf"
    assert Path(out).parent.exists() and on_disk["scale"].startswith("0-100")


def test_repo_config_targets_exist_in_repo_configs(labels):
    for rule in CFG["rules"]:
        for t in rule["targets"]:
            assert labels.get(t["kind"], t["id"]), f"{rule['id']}: {t['kind']} {t['id']} not found in configs"
    for cls, ts in CFG["class_targets"].items():
        for t in ts:
            if t.get("id"):
                assert labels.get(t["kind"], t["id"]), f"{cls}: {t['kind']} {t['id']} not found"


def test_sentiment_is_contrarian_and_valuation_is_unscored(wh):
    fear = rec(id="F", highlight_type="growth_recession", entity="US EQUITIES", direction="down", proposed_type="sentiment_reading",
               stated_confidence="extremen Angst")
    out = build([fear], wh)["markers"]
    assert [(m["target_id"], m["score"]) for m in out] == [("EquityRisk", 90)]        # fear = bullish bias (playbook), polarity -1
    plain = build([rec(id="G", highlight_type="growth_recession", entity="US EQUITIES", direction="down")], wh)["markers"]
    assert [(m["target_id"], m["score"]) for m in plain] == [("EquityRisk", 30)]
    val = build([rec(id="V", highlight_type="sector_call", entity="S&P 500", direction="down", proposed_type="valuation_reading")], wh)["markers"]
    assert {m["score"] for m in val} == {50} and "valuation" in val[0]["score_reason"]


def test_fixture_sources_are_excluded_everywhere(tmp_path: Path, wh):
    real = {"path": "data/inbox/research/attachments/Markt-Bericht.pdf", "page": 1}
    fix = {"path": "implementation-runs/fixture-acceptance/20260929/drops/markus-koch.json", "segment_id": 3}
    tst = {"path": "tests/fixtures/sample.md", "line": 2}
    d1 = _folder(tmp_path, "real", [rec(id="OK-1", locator=real)])
    d2 = _folder(tmp_path, "R2", [rec(id="FX-1", locator=fix, quote="a"), rec(id="FX-2", locator=fix, quote="b")])
    d3 = _folder(tmp_path, "T", [rec(id="T-1", locator=tst, quote="c")])
    recs, info = mk.load_records([d1, d2, d3], repo=tmp_path, exclude=CFG["exclude_sources"])
    assert [r["id"] for r in recs] == ["OK-1"] and len(info["documents"]) == 1
    assert {e["source_path"] for e in info["excluded"]} == {fix["path"], tst["path"]}
    assert all(e["reason"] and e["n_records"] >= 1 for e in info["excluded"])
    assert mk.excluded_reason(r"C:\GitDev\Investment\tests\x.json", CFG["exclude_sources"]) == "test folder path (tests/)"
    assert mk.excluded_reason("Sources/The Elephant In The Room.md", CFG["exclude_sources"]) is None
    assert mk.excluded_reason("data/inbox/research/latests/x.md", CFG["exclude_sources"]) is None        # 'latests' is not 'tests/'
    out = tmp_path / "m.json"
    doc = mk.run(out, D(2026, 12, 11), [d1, d2, d3], resolver=Resolver(make_sources()), warehouse=tmp_path / "w.duckdb")
    assert {m["source_path"] for m in doc["markers"]} == {real["path"]}
    assert doc["counts"]["sources"] == 1 and doc["counts"]["sources_excluded"] == 2 and doc["counts"]["records_excluded"] == 3
    assert len(doc["excluded"]) == 2 and all(c["n_sources"] == 1 for c in doc["consensus"])


def test_outcome_codes_and_scoreable_dates(wh):
    ms = build([rec(id="P", expires_at="2027-03-01"), rec(id="N", direction="neutral", expires_at="2026-12-11"),
                rec(id="U", said_on=None, expires_at="2026-12-11"), rec(id="R", expires_at="2026-12-11"),
                rec(id="S", expires_at="2026-12-11", entity="Rheinmetall", highlight_type="single_name_idea",
                    instrument={"name": "Rheinmetall", "ids_as_printed": {"basiswert": "703000"}})], wh)["markers"]
    by = {(m["record_id"], m["target_id"]): m["outcome"] for m in ms}
    pend = by[("P", "DFF")]
    assert (pend["label"], pend["reason_code"], pend["scoreable_on"]) == ("pending", "review_date_not_reached", "2027-03-01")
    assert (by[("N", "DFF")]["label"], by[("N", "DFF")]["reason_code"], by[("N", "DFF")]["scoreable_on"]) == ("not_scoreable", "neutral_claim", None)
    assert by[("U", "DFF")]["reason_code"] == "no_said_on" and by[("S", next(k[1] for k in by if k[0] == "S"))]["reason_code"] == "no_price_feed"
    done = by[("R", "DFF")]
    assert (done["label"], done["reason_code"]) == ("right", "scored") and done["scoreable_on"] is None
    assert all("reason_code" in o and "scoreable_on" in o for o in by.values())


def test_outcome_summary_is_honest():
    def m(label, code="x", on=None):
        return {"outcome": {"label": label, "reason_code": code, "scoreable_on": on}}
    s = mk.outcome_summary([m("pending", on="2027-01-10"), m("pending", on="2027-01-10"), m("pending", on="2026-12-27"),
                            m("not_scoreable", "neutral_claim"), m("not_scoreable", "no_price_feed"), m("not_scoreable", "no_price_feed")])
    assert s["nothing_scored_yet"] is True and s["scored"] == 0 and s["next_scoreable_on"] == "2026-12-27"
    assert s["pending_by_scoreable_on"] == {"2026-12-27": 1, "2027-01-10": 2}
    assert s["not_scoreable_by_reason"] == {"neutral_claim": 1, "no_price_feed": 2}
    assert mk.outcome_summary([m("right"), m("wrong")])["nothing_scored_yet"] is False
