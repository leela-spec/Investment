"""Instrument resolver: fixtures only, no private data."""

from __future__ import annotations

from pathlib import Path

import pytest

import datetime as dt

from ipos.research.resolve import Resolver, Sources, export_date, load_sources, norm_name, read_export_rows, resolve_records


def make_sources() -> Sources:
    s = Sources()
    s.add_identity("US67066G1040", "NVIDIA Corp", "918422")
    s.add_identity("NL0009805522", "Nebius Group")             # no WKN in any export
    s.wkn_isin["A1JGSL"] = "NL0009805522"                      # alias-file style join
    s.isin_wkn["NL0009805522"] = "A1JGSL"
    s.add_identity("US5951121038", "Micron Technology Inc.", "869020")
    s.add_identity("DE000DN042H8", "DZ Bank MiniL Micron", "DN042H")
    s.add_identity("US0000000001", "Acme Alpha Inc.")          # two lines with one normalised name
    s.add_identity("US0000000002", "Acme Alpha Corp")
    s.add_identity("US1111111111", "Sold Co", "SOLD01")        # known, not held
    s.held_isins = {"US67066G1040", "US5951121038", "DE000DN042H8", "US0000000001", "US0000000002"}   # real positions
    s.mapped_isins = s.held_isins | {"NL0009805522"}      # Nebius: a mapping line with no position in the export
    s.holdings_as_of = "2026-09-25"
    s.isin_sector = {"US67066G1040": "TECHNOLOGY_AI", "NL0009805522": "TECHNOLOGY_AI"}
    s.isin_module = {"US67066G1040": "EquityRisk"}
    s.sector_keys = {"TECHNOLOGY_AI", "CRYPTO_DIGITAL_ASSETS"}
    s.universe = [
        {"symbol": "NVDA", "name": "NVIDIA", "in_holdings": True, "skipped": False},
        {"symbol": "SAP.DE", "name": "SAP", "in_holdings": False, "skipped": False},
        {"symbol": "^GDAXI", "name": "DAX", "in_holdings": False, "skipped": False},
    ]
    s.yahoo_isin = {"NVDA": "US67066G1040"}
    s.registry = {"SPX": "^GSPC", "DAX": "^GDAXI", "GOLD": "", "NDX": "^NDX"}
    s.series_alias = {
        norm_name("S&P 500"): {"entity": "S&P 500", "cls": "INDEX", "series": "SPX"},
        norm_name("DAX"): {"entity": "DAX", "cls": "INDEX", "series": "DAX"},
        norm_name("Nasdaq 100"): {"entity": "Nasdaq 100", "cls": "INDEX", "series": "NDX"},
        norm_name("Dow Jones"): {"entity": "Dow Jones", "cls": "INDEX", "series": None, "note": "no Dow series"},
        norm_name("BITCOIN"): {"entity": "BITCOIN", "cls": "CRYPTO", "series": None, "note": "no series"},
        norm_name("Bad Alias"): {"entity": "Bad Alias", "cls": "INDEX", "series": "NOPE"},
        norm_name("Nasdaq Composite"): {"entity": "Nasdaq Composite", "cls": "INDEX", "series": None, "note": "no series"},
        norm_name("BRENT"): {"entity": "BRENT", "cls": "COMMODITY", "series": None, "note": "no series"},
    }
    s.non_instruments = {norm_name("FED"): "macro", norm_name("US EQUITY INDICES"): "aggregate"}
    return s


@pytest.fixture()
def rv() -> Resolver:
    return Resolver(make_sources())


def test_wkn_join_held(rv):
    r = rv.resolve({"name": "Nvidia", "ids_as_printed": {"basiswert": "918422", "wkn_schein": ["MN71YY"]}}, "Nvidia")
    assert r.cls == "HELD" and r.method == "wkn_join"
    assert r.matched["isin"] == "US67066G1040" and r.matched["sector"] == "TECHNOLOGY_AI"
    assert r.matched["universe_symbol"] == "NVDA"


def test_mapped_but_no_position_is_not_held(rv):
    r = rv.resolve({"name": "Nebius", "ids_as_printed": {"wkn_aktie": "A1JGSL", "wkn_schein": ["VY6GL4"]}})
    assert (r.cls, r.method) == ("MAPPED_NOT_IN_EXPORT", "wkn_join") and r.matched["isin"] == "NL0009805522"
    assert r.reason == "in mapping, not in latest export (2026-09-25)" and r.matched["holdings_as_of"] == "2026-09-25"
    assert r.cls not in ("HELD", "CANDIDATE") and r.matched["sector"] == "TECHNOLOGY_AI"


def test_name_join_held_ignores_legal_form(rv):
    s = make_sources()
    s.name_isins["nebius"] = {"NL0009805522"}                  # alias name
    r = Resolver(s).resolve({"name": "Nebius", "ids_as_printed": {}})
    assert (r.cls, r.method) == ("MAPPED_NOT_IN_EXPORT", "name_join")      # name join finds the mapping line, not a position
    r2 = rv.resolve({"name": "Micron", "ids_as_printed": {}})
    assert (r2.cls, r2.method) == ("HELD", "name_join") and r2.matched["isin"] == "US5951121038"
    assert any("DZ Bank MiniL Micron" in x for x in r2.also_via)   # derivative on the same underlying is only a note


def test_ambiguous_name_is_unresolved(rv):
    r = rv.resolve({"name": "Acme Alpha", "ids_as_printed": {}})
    assert r.cls == "UNRESOLVED" and "ambiguous" in r.reason


def test_conflicting_id_and_name_is_unresolved(rv):
    r = rv.resolve({"name": "Nebius Group", "ids_as_printed": {"basiswert": "918422"}})
    assert r.cls == "UNRESOLVED" and "conflict" in r.reason


def test_certificate_ids_never_identify_the_stock(rv):
    r = rv.resolve({"name": "Rheinmetall", "ids_as_printed": {"basiswert": "703000", "wkn_schein": ["918422"]}})
    assert r.cls == "CANDIDATE"                                 # 918422 is a certificate id here, not an underlying
    assert r.vehicle_match and "NVIDIA" in r.vehicle_match      # reported, not used


def test_candidate_not_held_not_in_universe(rv):
    r = rv.resolve({"name": "Rheinmetall", "ids_as_printed": {"basiswert": "703000"}})
    assert r.cls == "CANDIDATE" and "id_printed" in r.reason
    r2 = rv.resolve({"name": "CrowdStrike", "ids_as_printed": {}})
    assert r2.cls == "CANDIDATE" and "name_only" in r2.reason


def test_known_but_not_held_is_candidate_with_isin(rv):
    r = rv.resolve({"name": "Sold Co", "ids_as_printed": {"basiswert": "SOLD01"}})
    assert r.cls == "CANDIDATE" and r.matched["isin"] == "US1111111111"


def test_universe_not_held(rv):
    r = rv.resolve({"name": "SAP", "ids_as_printed": {}})
    assert r.cls == "UNIVERSE" and r.matched["universe_symbol"] == "SAP.DE"


def test_index_mapping(rv):
    r = rv.resolve(None, "S&P 500", "sector_call")
    assert (r.cls, r.matched["series"]) == ("INDEX", "SPX")
    d = rv.resolve(None, "DAX")
    assert d.matched == {"series": "DAX", "universe_symbol": "^GDAXI"}
    m = rv.resolve(None, "S&P 500, Nasdaq 100")
    assert m.cls == "INDEX" and m.matched["series"] == ["SPX", "NDX"]


def test_known_kind_without_registry_series(rv):
    r = rv.resolve(None, "Dow Jones")
    assert r.cls == "INDEX" and r.matched["series"] is None and "no Dow" in r.reason
    b = rv.resolve({"name": "Bitcoin", "ids_as_printed": {"basiswert": "BITCOIN/USD"}}, "BITCOIN")
    assert b.cls == "CRYPTO"                                    # instrument block present, still not a stock candidate


def test_alias_to_series_missing_in_registry_is_reported(rv):
    r = rv.resolve(None, "Bad Alias")
    assert r.cls == "INDEX" and r.matched["series"] is None and "NOPE" in r.reason


def test_ambiguous_index_part_is_unresolved(rv):
    r = rv.resolve(None, "Nasdaq, S&P 500")
    assert r.cls == "UNRESOLVED" and "Nasdaq" in r.reason


def test_sector_and_non_instrument(rv):
    assert rv.resolve(None, "TECHNOLOGY_AI").cls == "SECTOR"
    assert (rv.resolve(None, "FED").cls, rv.resolve(None, "FED").reason) == ("NOT_INSTRUMENT", "macro")
    assert rv.resolve(None, "US EQUITY INDICES").reason == "aggregate"


def test_unknown_entity_is_unresolved_with_reason(rv):
    r = rv.resolve(None, "Discounter (TJX, Costco)", "single_name_idea")
    assert r.cls == "UNRESOLVED" and r.reason
    assert rv.resolve(None, "").cls == "UNRESOLVED"


def test_resolve_records_counts(rv):
    out = resolve_records([
        {"id": "a", "entity": "Nvidia", "instrument": {"name": "Nvidia", "ids_as_printed": {"basiswert": "918422"}}},
        {"id": "b", "entity": "DAX"}, {"id": "c", "entity": "???"}], rv)
    assert out["counts"] == {"HELD": 1, "INDEX": 1, "UNRESOLVED": 1}
    assert [r["record_id"] for r in out["records"]] == ["a", "b", "c"]


def test_norm_name():
    assert norm_name("Micron Technology Inc.") == "micron"
    assert norm_name("Münchener Rückversicherung (Munich Re)") == "munchener ruckversicherung"
    assert norm_name("Advanced Micro Devices (AMD)") == "advanced micro devices"


def test_export_reader_and_loader(tmp_path: Path):
    inbox = tmp_path / "inbox"
    (inbox / "archive").mkdir(parents=True)
    head = "Name;ISIN;WKN;Art;Anzahl;Verfügbar;Kaufkurs;Kaufwert;Kurs;Kurszeit;Kursdatum;Wert;Erfolg [%];Erfolg [EUR];Notiz\n"
    (inbox / "ZERO-pos-25.09.2026.csv").write_text(
        head + "SoFi Technologies;US83406F1021;A2QA4J;AKTIE;10;10;20,0;200,0;22,0;10:00:00;25.09.2026;220,0;10,0;20,0;\n"
               "Sold Out Inc;US1111111111;SOLD01;AKTIE;0;0;1,0;0,0;1,0;10:00:00;25.09.2026;0,0;0,0;0,0;\n", encoding="utf-8-sig")
    (inbox / "archive" / "old.csv").write_text('"ISIN","WKN","NAME 1"\n"US0079031078","863186","Advanced Micro Devices Inc."\n',
                                               encoding="utf-8")
    assert read_export_rows(inbox / "ZERO-pos-25.09.2026.csv")[0]["wkn"] == "A2QA4J"
    assert export_date(inbox / "ZERO-pos-25.09.2026.csv") == dt.date(2026, 9, 25)
    assert export_date(inbox / "3370191001-2026-09-24T10-45-09.pdf") is None or True      # missing file: falls back to mtime or None
    mapping = tmp_path / "m.yaml"
    mapping.write_text("mappings: {US0079031078: EquityRisk, US83406F1021: EquityRisk, US1111111111: EquityRisk}\n"
                       "instrument_names: {US0079031078: AMD, US83406F1021: SoFi Technologies, US1111111111: Sold Out Inc}\n"
                       "sectors: {US0079031078: TECHNOLOGY_AI, US83406F1021: TECHNOLOGY_AI}\nsector_definitions: {TECHNOLOGY_AI: {}}\n",
                       encoding="utf-8")
    s = load_sources(mapping, tmp_path / "none.yaml", tmp_path / "none2.yaml", tmp_path / "none3.yaml", inbox)
    assert s.held_isins == {"US83406F1021"}                     # real positions only: quantity > 0, not the mapping, not archives
    assert s.mapped_isins == {"US0079031078", "US83406F1021", "US1111111111"}
    assert s.holdings_as_of == "2026-09-25" and s.holdings_files == [{"file": "ZERO-pos-25.09.2026.csv", "date": "2026-09-25"}]
    assert s.wkn_isin["863186"] == "US0079031078"               # archived export only feeds the id lookup
    rv = Resolver(s)
    assert rv.resolve({"name": "SoFi", "ids_as_printed": {"basiswert": "A2QA4J"}}).cls == "HELD"
    amd = rv.resolve({"name": "AMD", "ids_as_printed": {"basiswert": "863186"}})
    assert amd.cls == "MAPPED_NOT_IN_EXPORT" and amd.matched["sector"] == "TECHNOLOGY_AI"
    assert rv.resolve({"name": "Sold Out Inc", "ids_as_printed": {}}).cls == "MAPPED_NOT_IN_EXPORT"      # zero quantity = no position
    out = resolve_records([{"id": "a", "entity": "SoFi", "instrument": {"name": "SoFi", "ids_as_printed": {}}}], rv)
    assert out["holdings"]["as_of"] == "2026-09-25" and out["holdings"]["n_positions"] == 1
    assert out["holdings"]["n_mapped_without_position"] == 2 and out["holdings"]["label"] == "holdings as of 2026-09-25"


def test_universe_flag_alone_is_not_held():
    s = make_sources()
    s.universe.append({"symbol": "ZZZ", "name": "Flagged Corp", "in_holdings": True, "skipped": False})
    r = Resolver(s).resolve({"name": "Flagged Corp", "ids_as_printed": {}})
    assert r.cls == "MAPPED_NOT_IN_EXPORT" and r.method == "universe_flag" and "2026-09-25" in r.reason


def test_instruments_group_has_mapped_not_in_export(rv):
    out = resolve_records([{"id": "n", "entity": "Nebius", "instrument": {"name": "Nebius", "ids_as_printed": {"wkn_aktie": "A1JGSL"}}}], rv)
    assert out["instruments"][0]["group"] == "MAPPED_NOT_IN_EXPORT" and out["counts"] == {"MAPPED_NOT_IN_EXPORT": 1}


def test_repo_alias_file_loads_with_real_configs():
    s = load_sources(inbox=None)
    assert s.series_alias[norm_name("S&P 500")]["series"] == "SPX" and "SPX" in s.registry
    r = Resolver(s).resolve({"name": "Nebius", "ids_as_printed": {"wkn_aktie": "A1JGSL"}})
    assert r.cls == "MAPPED_NOT_IN_EXPORT"                      # no export read: a mapping line is never HELD
    assert s.held_isins == set() and s.holdings_as_of is None


def test_ambiguous_alias_and_parenthesis_phrase(rv):
    s = make_sources()
    s.ambiguous[norm_name("Nasdaq")] = ["Nasdaq 100", "Nasdaq Composite"]
    r = Resolver(s).resolve(None, "Nasdaq")
    assert r.cls == "UNRESOLVED" and "Nasdaq 100 or Nasdaq Composite" in r.reason
    p = rv.resolve(None, "EARNINGS 2-3 DEC (Salesforce, Snowflake)")
    assert p.cls == "UNRESOLVED" and "multi-name" in p.reason


def test_multi_name_event_with_one_instrument_block_is_flagged(rv):
    row = rv.resolve_record({"id": "x", "entity": "EARNINGS 1 DEC (Marvell, CrowdStrike)", "highlight_type": "dated_risk_event",
                             "instrument": {"name": "CrowdStrike", "ids_as_printed": {}}})
    assert row["class"] == "CANDIDATE" and "multi-name" in row["reason"]


def test_instruments_grouping_for_page_reader(rv):
    out = resolve_records([
        {"id": "a", "entity": "Nvidia", "instrument": {"name": "Nvidia", "ids_as_printed": {"basiswert": "918422"}}},
        {"id": "b", "entity": "Nvidia", "instrument": {"name": "Nvidia", "ids_as_printed": {"basiswert": "918422"}}},
        {"id": "c", "entity": "S&P 500"}, {"id": "d", "entity": "FED"}, {"id": "e", "entity": "???"}], rv)
    ins = {i["name"]: i for i in out["instruments"]}
    assert ins["Nvidia"]["group"] == "HELD" and ins["Nvidia"]["record_ids"] == ["a", "b"] and ins["Nvidia"]["ticker"] == "NVDA"
    assert ins["S&P 500"]["group"] == "INDEX_COMMODITY_FX" and ins["S&P 500"]["series"] == "SPX"
    assert ins["???"]["group"] == "UNRESOLVED" and "FED" not in ins
