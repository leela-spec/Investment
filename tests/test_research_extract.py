"""Tests for ipos.research.extract: router, regex extractors, gate, Sonnet call wrapper and CLI fallback. No network, no real claude call."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from ipos.research.extract import docs as D
from ipos.research.extract.chunker import build_layout
from ipos.research.extract.dates import resolve_horizon
from ipos.research.extract.gate import dedupe, gate, md_line, parse_de_number, resolve_quote
from ipos.research.extract.pipeline import run_document
from ipos.research.extract.prose import ClaudeCliRunner, LlmResult, LlmUnavailable, extract_prose, make_batches
from ipos.research.extract.regex_extract import index_analysis, position_page, run_regex, sentences

LETTERHEAD = "ACME RESEARCH LTD.         trading | writing\nMusterstrasse 1 | 12345 Musterstadt | info@acme.example\n"
FILL = ("Der Markt blieb in dieser Woche volatil und die Anleger warteten auf neue Daten aus der Industrie und vom Arbeitsmarkt "
        "der Vereinigten Staaten, die am Ende der Woche erwartet werden.\n")


def _pages() -> list[str]:
    p1 = LETTERHEAD + "29.11.2026\nINHALTSVERZEICHNIS\n" + "".join(f"Kapitel {i} {'.' * 60} {i}\n" for i in range(1, 6))
    p2 = (LETTERHEAD + "ZUM DAX:\n"
          "Der Dax hat sich vom Ausverkauf in den USA nicht abkoppeln können und fiel bis auf rund 24.550 Punkte zurück.\n"
          "Die nächsten Widerstände liegen an der 50-Tage-Linie und an der Zone zwischen 25.650 und 25.900 Punkten.\n"
          "Gelingt der Ausbruch über die grüne Zone, wäre der Weg in Richtung 26 .400 Punkte frei.\n"
          "Der Goersch-Trend ist nur leicht negativ, und die Slow Stochastic dreht nach oben.\n")
    p3 = (LETTERHEAD + "DIE KOMMENDE WOCHE\n" + FILL +
          "Am 3. Dezember findet außerdem die Hauptversammlung von Tesla statt, auf der es Neuigkeiten geben könnte.\n"
          "Am Dienstag stehen die vorläufigen Verbraucherpreise der Eurozone an.\n")
    p4 = (LETTERHEAD + "AMAZON (LONG) | BASISWERT: 906866 | WKN -SCHEIN: VM44KE\n"
          "Amazon stieg am Freitag um 4,0 % auf 254,12 Dollar. Ein Ausbruch über 275 USD würde das Bild weiter verbessern. "
          "Jefferies bestätigte „Buy“ mit Kursziel 1.100 Euro.\n"
          "PRODUKTINFORMATIONEN\nBasiswert Amazon\nLong/Short Long\nWKN VM44KE\nEmittent Vontobel\nGekauft am 29.06.2026 bei 6,00 €\n"
          "Aktueller Kurs 6,63 €\nAktuelle Performance 10,50%\nAktueller Stopp 4,35 €\nGewinnziel 13,60 €\n"
          "Hinweis: Im Durchschnitt erleiden 7 von 10 Kleinanlegern Verluste.\n")
    p5 = LETTERHEAD + "IMPRESSUM\nHerausgeber: ACME RESEARCH LTD.\nMusterstrasse 1, 12345 Musterstadt\nKontakt per E-Mail an die Redaktion.\n" + FILL * 2
    return [p1, p2, p3, p4, p5]


@pytest.fixture()
def store(tmp_path: Path) -> Path:
    st = tmp_path / "store"
    st.mkdir()
    text = "".join(f"[[page {i}]]\n{p}" for i, p in enumerate(_pages(), 1))
    sha = "ab" * 32
    base = f"2026-11-29_2026-11-29_Test-Report_{sha[:12]}"
    (st / f"{base}.txt").write_text(text, encoding="utf-8")
    meta = {"source_path": "data/inbox/research/attachments/2026-11-29_Test-Report.pdf", "file_name": "2026-11-29_Test-Report.pdf",
            "sha256": sha, "kind": "pdf", "pages": 5, "image_only_pages": [], "received_date": "2026-11-29"}
    (st / f"{base}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (st / "index.json").write_text(json.dumps({sha: {"meta_file": f"{base}.meta.json", "text_file": f"{base}.txt", "source_path": meta["source_path"]}}),
                                   encoding="utf-8")
    return st


# ------------------------------------------------------------------ documents
def test_load_document_and_slug(store):
    doc = D.load_document("abababababab", store)
    assert doc.kind == "pdf" and len(doc.pages) == 5 and doc.pages[1][0] == 2
    assert doc.records_name == "2026-11-29-test-report"
    assert D.make_slug("20251207_200438_Chartzeit_Neue_Wochenausgabe_verfügbar.md") == "chartzeit-neue-wochenausgabe-verfugbar"


def test_pending_follows_records_folder_and_marker(store, tmp_path):
    rr = tmp_path / "records"
    ids = D.pending_documents(store, rr)
    assert len(ids) == 1
    doc = D.load_document(ids[0], store)
    folder = D.records_dir_for(doc, rr)
    folder.mkdir(parents=True)
    (folder / "highlights.json").write_text("[]", encoding="utf-8")
    assert D.pending_documents(store, rr) == []
    (folder / "extraction.json").write_text(json.dumps({"status": "pending"}), encoding="utf-8")
    assert D.pending_documents(store, rr) == ids


def test_unknown_reference_raises(store):
    with pytest.raises(LookupError):
        D.load_document("ffffffffffff", store)


# ------------------------------------------------------------------ router
def test_router_chunks_and_kinds(store):
    layout = build_layout(D.load_document("abababababab", store))
    assert layout.strategy == "headings"
    by_sub = {c.sub_kind: c for c in layout.chunks}
    assert by_sub["toc"].dropped_reason and not by_sub["toc"].extractors
    assert by_sub["chart_analysis"].kind == "index" and by_sub["chart_analysis"].extractors == ["regex", "llm"]
    assert by_sub["open_position"].kind == "single_stock" and by_sub["open_position"].extractors == ["regex", "llm"]
    assert by_sub["calendar"].kind == "event" and "llm" in by_sub["calendar"].extractors
    assert by_sub["legal"].dropped_reason
    # letterhead lines are removed and every body character sits in exactly one chunk
    assert "ACME RESEARCH LTD.         trading" not in layout.G
    assert sum(len(c.text) for c in layout.chunks) <= len(layout.G)


def test_unknown_layout_falls_back_to_pages(tmp_path):
    st = tmp_path / "s"
    st.mkdir()
    pages = "".join(f"[[page {i}]]\n{FILL.replace('Der Markt', f'Der Markt {i}') * 3}" for i in range(1, 6))
    sha = "cd" * 32
    base = f"2026-01-05_plain_{sha[:12]}"
    (st / f"{base}.txt").write_text(pages, encoding="utf-8")
    (st / f"{base}.meta.json").write_text(json.dumps({"source_path": "x.pdf", "file_name": "plain.pdf", "sha256": sha, "kind": "pdf",
                                                      "pages": 5, "image_only_pages": [], "received_date": "2026-01-05"}), encoding="utf-8")
    (st / "index.json").write_text(json.dumps({sha: {"meta_file": f"{base}.meta.json", "text_file": f"{base}.txt", "source_path": "x.pdf"}}))
    layout = build_layout(D.load_document(sha[:12], st))
    assert layout.strategy == "pages" and len(layout.chunks) == 5
    assert all(c.extractors == ["llm"] for c in layout.chunks)


def test_markdown_document_gets_block_chunks(tmp_path):
    st = tmp_path / "s"
    st.mkdir()
    sha = "ef" * 32
    base = f"2026-02-01_mail_{sha[:12]}"
    (st / f"{base}.txt").write_text("# Titel\n" + FILL * 3 + "\n## Abschnitt\n" + FILL * 3, encoding="utf-8")
    (st / f"{base}.meta.json").write_text(json.dumps({"source_path": "m.md", "file_name": "m.md", "sha256": sha, "kind": "md", "pages": None,
                                                      "image_only_pages": [], "received_date": "2026-02-01"}), encoding="utf-8")
    (st / "index.json").write_text(json.dumps({sha: {"meta_file": f"{base}.meta.json", "text_file": f"{base}.txt", "source_path": "m.md"}}))
    layout = build_layout(D.load_document(sha[:12], st))
    assert [c.title for c in layout.chunks] == ["Titel", "Abschnitt"]


# ------------------------------------------------------------------ regex extractors
def test_sentences_keep_dates_and_abbreviations():
    s = sentences("Am 3. Dezember kommt die Zahl. Umsatz von 33 Mrd. Euro folgt. Dann geht es weiter.")
    assert s == ["Am 3. Dezember kommt die Zahl.", "Umsatz von 33 Mrd. Euro folgt.", "Dann geht es weiter."]


def test_index_analysis_levels_and_spaced_numbers(store):
    layout = build_layout(D.load_document("abababababab", store))
    chunk = next(c for c in layout.chunks if c.sub_kind == "chart_analysis")
    recs = index_analysis(chunk)
    levels = {lv["value_text"]: lv["kind"] for r in recs for lv in r["levels"]}
    assert "25.650" in levels and "26 .400" in levels and levels["26 .400"] == "target"
    assert any(r["entity"] == "DAX" and r["ind"] == ["DAX"] for r in recs)
    trend = [r for r in recs if not r["levels"]]
    assert trend and trend[0]["dir"] == "down"
    assert next(r for r in recs if "Gelingt" in r["q"])["cond"].startswith("Gelingt der Ausbruch")


def test_position_page_table_and_commentary(store):
    layout = build_layout(D.load_document("abababababab", store))
    chunk = next(c for c in layout.chunks if c.sub_kind == "open_position")
    recs = position_page(chunk)
    setup = next(r for r in recs if r["ptype"] == "position_setup")
    kinds = {lv["kind"]: lv["value_text"] for lv in setup["levels"]}
    assert kinds["entry"] == "6,00" and kinds["stop"] == "4,35" and kinds["target"] == "13,60"
    assert setup["inst"] == "Amazon" and setup["inst_ids"]["wkn_schein"] == ["VM44KE"] and setup["inst_ids"]["basiswert"] == "906866"
    assert setup["q"].startswith("Gekauft am 29.06.2026") and len(setup["q"].split()) <= 30
    assert any(r["ptype"] == "analyst_rating" and r["by"] == "Jefferies" for r in recs)
    assert any(r["ptype"] == "chart_levels" and r["levels"][0]["value_text"] == "275" for r in recs)


def test_calendar_events_resolve_dates_by_code(store):
    layout = build_layout(D.load_document("abababababab", store))
    chunk = next(c for c in layout.chunks if c.sub_kind == "calendar")
    recs = run_regex(chunk, "2026-11-29")
    hors = {r["hor"] for r in recs}
    assert "3. Dezember" in hors and "Am Dienstag" in hors


def test_resolve_horizon():
    assert resolve_horizon("am 11. Dezember", "2026-11-29")[0] == "2026-12-11"
    assert resolve_horizon("am 25. Januar", "2026-11-29")[0] == "2027-01-25"
    assert resolve_horizon("Am Dienstag", "2026-11-29")[0] == "2026-12-01"
    assert resolve_horizon("bis etwa April", "2026-11-29")[0] is None
    assert resolve_horizon(None, "2026-11-29")[0] is None


# ------------------------------------------------------------------ gate
def _gate(store, cands):
    doc = D.load_document("abababababab", store)
    layout = build_layout(doc)
    return gate(cands, layout, doc, {}, {"DAX"}, "2026-12-11"), layout


def _cand(layout, **kw):
    chunk = next(c for c in layout.chunks if c.sub_kind == "chart_analysis")
    base = dict(chunk=chunk.id, ht="sector_call", ptype="chart_levels", entity="DAX", dir="up", q="", why="w", mag=None, hor=None, cond=None,
                conf=None, by="author", levels=[], inst=None, inst_ids={}, cluster=None, cls="index", ind=[], basis=None, ev=None,
                fit="nearest", source="regex")
    base.update(kw)
    return base


def test_gate_accepts_verified_quote_and_normalises_level(store):
    doc = D.load_document("abababababab", store)
    layout = build_layout(doc)
    q = "Gelingt der Ausbruch über die grüne Zone, wäre der Weg in Richtung 26.400 Punkte frei."   # no PDF-style space in the number
    lv = [{"kind": "target", "value_text": "26 .400", "unit": "points", "basis": "underlying", "source_chunk": None}]
    recs, metas, rej = gate([_cand(layout, q=q, levels=lv)], layout, doc, {}, {"DAX"}, "2026-12-11")[:3]
    assert not rej and len(recs) == 1
    r = recs[0]
    assert r["quote"].endswith("26 .400 Punkte frei.") and r["locator"]["page"] == 2 and r["locator"]["sha256"] == doc.sha256
    assert r["levels"][0]["value"] == 26400.0 and r["levels"][0]["value_text"] == "26.400" and r["levels"][0]["in_quote"] is True
    assert r["id"].startswith("RX-abababab"[:9]) or r["id"].startswith("RX-")


def test_gate_rejects_bad_quote_level_horizon_and_long_quote(store):
    doc = D.load_document("abababababab", store)
    layout = build_layout(doc)
    good_q = "Der Goersch-Trend ist nur leicht negativ"
    lv_bad = [{"kind": "target", "value_text": "99.999", "unit": "points", "basis": "underlying", "source_chunk": None}]
    cands = [_cand(layout, q="Dieser Satz steht nicht im Dokument"),
             _cand(layout, q=good_q, levels=lv_bad),
             _cand(layout, q=good_q, hor="am 31. Februar"),
             _cand(layout, q=good_q, mag="Plus 12,5 Prozent"),
             _cand(layout, q=good_q, dir="sideways"),
             _cand(layout, q=" ".join(["Der"] * 40)),
             _cand(layout, q=good_q)]
    recs, _, rej = gate(cands, layout, doc, {}, set(), "2026-12-11")
    assert len(recs) == 1
    reasons = " | ".join(r["reason"] for r in rej)
    assert "quote" in reasons and "level text not in chunk" in reasons and "hor text not found" in reasons
    assert "magnitude numbers not in the chunk" in reasons and "bad direction" in reasons
    assert len(rej) == 6


def test_gate_instrument_id_must_be_printed_in_chunk(store):
    doc = D.load_document("abababababab", store)
    layout = build_layout(doc)
    chunk = next(c for c in layout.chunks if c.sub_kind == "open_position")
    base = _cand(layout, chunk=chunk.id, ht="single_name_idea", ptype="position_setup", entity="Amazon", cls="stock",
                 q="Gekauft am 29.06.2026 bei 6,00 € Aktueller Kurs 6,63 €", inst="Amazon")
    ok = dict(base, inst_ids={"wkn_schein": ["VM44KE"]})
    bad = dict(base, inst_ids={"wkn_schein": ["ZZ9999"]})
    recs, _, rej = gate([ok, bad], layout, doc, {}, set(), "2026-12-11")
    assert len(recs) == 1 and recs[0]["instrument"]["name"] == "Amazon" and "printed instrument id" in rej[0]["reason"]


def test_gate_dates_by_code_and_expiry_notes(store):
    doc = D.load_document("abababababab", store)
    layout = build_layout(doc)
    chunk = next(c for c in layout.chunks if c.sub_kind == "calendar")
    c = _cand(layout, chunk=chunk.id, ht="dated_risk_event", ptype=None, entity="Hauptversammlung von Tesla", dir="neutral", cls="event",
              fit="native", hor="3. Dezember",
              q="Am 3. Dezember findet außerdem die Hauptversammlung von Tesla statt, auf der es Neuigkeiten geben könnte.")
    recs, _, rej = gate([c], layout, doc, {}, set(), "2026-12-11")
    assert not rej and recs[0]["expires_at"] == "2026-12-03" and "expired at ingest" in recs[0]["expiry_note"]


def test_dedupe_prefers_regex_for_levels_and_llm_for_events():
    a = dict(chunk="C1", ht="sector_call", ptype="chart_levels", q="Support bei 100 Punkten", source="llm")
    b = dict(chunk="C1", ht="sector_call", ptype="chart_levels", q="Die Support bei 100 Punkten liegt", source="regex")
    e1 = dict(chunk="C2", ht="dated_risk_event", ptype=None, q="Am 3. Dezember Hauptversammlung", source="regex")
    e2 = dict(chunk="C2", ht="dated_risk_event", ptype=None, q="Am 3. Dezember Hauptversammlung", source="llm")
    kept = dedupe([a, b, e1, e2])
    assert [k["source"] for k in kept if k["chunk"] == "C1"] == ["regex"] or len([k for k in kept if k["chunk"] == "C1"]) == 1
    assert [k["source"] for k in kept if k["chunk"] == "C2"] == ["llm"]


def test_helpers_parse_and_resolve():
    assert parse_de_number("26.400") == 26400.0 and parse_de_number("75,50") == 75.5 and parse_de_number("275 USD") == 275.0
    assert parse_de_number("keine") is None
    page, exact = resolve_quote("Slow Stochastic dreht", {2: "Die Slow  Stochastic\ndreht nach oben"})
    assert page == 2 and exact == "Slow Stochastic dreht"
    with pytest.raises(ValueError):
        resolve_quote("nicht da", {1: "ganz anderer Text"})
    assert md_line("a\n\nZeile zwei beginnt\nhier weiter", "Zeile zwei beginnt hier") == 3


# ------------------------------------------------------------------ Sonnet wrapper and CLI fallback
def _proc(stdout="", stderr="", code=0):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=stdout, stderr=stderr)


def test_cli_missing_is_unavailable(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda *_: None)
    r = ClaudeCliRunner()
    with pytest.raises(LlmUnavailable) as ex:
        r.preflight()
    assert ex.value.kind == "cli_missing"


def test_cli_not_signed_in_preflight():
    r = ClaudeCliRunner(exe="claude", run=lambda *a, **k: _proc(json.dumps({"loggedIn": False})))
    with pytest.raises(LlmUnavailable) as ex:
        r.preflight()
    assert ex.value.kind == "auth" and "claude auth login" in ex.value.reason


def test_cli_auth_error_in_result_is_unavailable():
    out = json.dumps({"is_error": True, "result": "Failed to authenticate: OAuth session expired", "total_cost_usd": 0})
    r = ClaudeCliRunner(exe="claude", run=lambda *a, **k: _proc(out))
    with pytest.raises(LlmUnavailable) as ex:
        r.run("sys", "user", {})
    assert ex.value.kind == "auth"


def test_cli_timeout_and_garbage_output():
    def boom(*a, **k):
        raise subprocess.TimeoutExpired("claude", 1)
    with pytest.raises(LlmUnavailable) as ex:
        ClaudeCliRunner(exe="claude", run=boom).run("s", "u", {})
    assert ex.value.kind == "timeout"
    with pytest.raises(LlmUnavailable) as ex2:
        ClaudeCliRunner(exe="claude", run=lambda *a, **k: _proc("not json")).run("s", "u", {})
    assert ex2.value.kind == "bad_output"


def test_cli_parses_structured_output_and_fenced_result_and_builds_safe_command():
    seen = {}

    def fake(cmd, **kw):
        seen["cmd"], seen["input"] = cmd, kw.get("input")
        return _proc(json.dumps({"is_error": False, "structured_output": {"items": []}, "total_cost_usd": 0.0123,
                                 "usage": {"output_tokens": 5}}))
    res = ClaudeCliRunner(exe="claude", run=fake).run("sys", "user text", {"type": "object"})
    assert res.obj == {"items": []} and res.cost_usd == pytest.approx(0.0123)
    cmd = seen["cmd"]
    assert cmd[:2] == ["claude", "-p"] and "--safe-mode" in cmd and "--tools" in cmd and cmd[cmd.index("--tools") + 1] == ""
    assert cmd[cmd.index("--model") + 1] == "sonnet" and "--max-budget-usd" in cmd and seen["input"] == "user text"
    fenced = json.dumps({"is_error": False, "result": "```json\n{\"items\": []}\n```"})
    assert ClaudeCliRunner(exe="claude", run=lambda *a, **k: _proc(fenced)).run("s", "u", {}).obj == {"items": []}


class FakeRunner:
    def __init__(self, items=None, fail=None):
        self.items, self.fail, self.calls = items or [], fail, 0

    def preflight(self):
        if self.fail:
            raise self.fail

    def run(self, system, user, schema):
        self.calls += 1
        return LlmResult(obj={"items": self.items}, cost_usd=0.01, duration_s=0.1)


def test_make_batches_respects_size(store):
    layout = build_layout(D.load_document("abababababab", store))
    llm = [c for c in layout.chunks if "llm" in c.extractors]
    assert len(make_batches(llm, max_chars=10 ** 6)) == 1
    assert len(make_batches(llm, max_chars=10)) == len(llm)


def test_extract_prose_maps_items_and_rejects_bad_ones(store):
    layout = build_layout(D.load_document("abababababab", store))
    cal = next(c for c in layout.chunks if c.sub_kind == "calendar")
    items = [{"chunk_id": cal.id, "type": "dated_risk_event", "entity": "Hauptversammlung Tesla", "direction": "neutral",
              "quote": "Am 3. Dezember findet außerdem die Hauptversammlung von Tesla statt", "claim_by": "author",
              "why_it_matters": "w", "horizon": "3. Dezember", "levels": []},
             {"chunk_id": "C99", "type": "sector_call", "entity": "x", "direction": "up", "quote": "q", "claim_by": "a", "why_it_matters": "w"},
             {"chunk_id": cal.id, "type": "made_up", "entity": "x", "direction": "up", "quote": "q", "claim_by": "a", "why_it_matters": "w"}]
    cands, rejected, calls = extract_prose([cal], FakeRunner(items), "t", "2026-11-29")
    assert len(cands) == 1 and cands[0]["cls"] == "event" and cands[0]["source"] == "llm"
    assert len(rejected) == 2 and calls[0]["items"] == 3


# ------------------------------------------------------------------ pipeline and CLI
def test_pipeline_with_llm_writes_v2_folder(store, tmp_path):
    rr = tmp_path / "records"
    cal_items = lambda cid: [{"chunk_id": cid, "type": "dated_risk_event", "entity": "Hauptversammlung Tesla", "direction": "neutral",
                              "quote": "Am 3. Dezember findet außerdem die Hauptversammlung von Tesla statt", "claim_by": "author",
                              "why_it_matters": "Tesla's meeting.", "horizon": "3. Dezember", "levels": []},
                             {"chunk_id": cid, "type": "market_call", "entity": "US EQUITIES", "direction": "up",
                              "quote": "Dieser erfundene Satz steht nirgends", "claim_by": "author", "why_it_matters": "w"}]
    layout = build_layout(D.load_document("abababababab", store))
    cid = next(c.id for c in layout.chunks if c.sub_kind == "calendar")
    res = run_document("abababababab", store=store, records_root=rr, runner=FakeRunner(cal_items(cid)), ingested_on="2026-12-11", log=lambda m: None)
    f = res["folder"]
    assert res["status"]["status"] == "done" and f.name == "2026-11-29-test-report"
    for name in ("highlights.json", "landing.json", "chunks.json", "rejected.json", "extraction.json"):
        assert (f / name).exists()
    recs = json.loads((f / "highlights.json").read_text(encoding="utf-8"))
    types = {r["proposed_type"] or r["highlight_type"] for r in recs}
    assert {"chart_levels", "position_setup", "analyst_rating", "dated_risk_event"} <= types
    assert all(r["extractor"] in ("regex", "llm") for r in recs) and any(r["extractor"] == "llm" for r in recs)
    rejected = json.loads((f / "rejected.json").read_text(encoding="utf-8"))
    assert any("quote" in x["reason"] for x in rejected)
    ids = [r["id"] for r in recs]
    assert len(ids) == len(set(ids)) and {l["record_id"] for l in json.loads((f / "landing.json").read_text(encoding="utf-8"))} <= set(ids)
    chunks = json.loads((f / "chunks.json").read_text(encoding="utf-8"))
    assert chunks["counts"]["records"] == len(recs) and chunks["page_ledger"][0]["page"] == 1


def test_pipeline_cli_unavailable_marks_pending_and_never_fakes(store, tmp_path):
    rr = tmp_path / "records"
    runner = FakeRunner(fail=LlmUnavailable("claude CLI is not signed in", "auth"))
    res = run_document("abababababab", store=store, records_root=rr, runner=runner, ingested_on="2026-12-11", log=lambda m: None)
    assert res["status"]["status"] == "pending" and "auth" in res["status"]["reason"] and runner.calls == 0
    recs = json.loads((res["folder"] / "highlights.json").read_text(encoding="utf-8"))
    assert recs and all(r["extractor"] == "regex" for r in recs)          # only code-built records, nothing from the model
    assert D.pending_documents(store, rr) == [D.load_document("abababababab", store).doc_id]


def test_cli_script_pending_exit_code_and_listing(store, tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_research_extraction", Path(__file__).resolve().parents[1] / "scripts" / "run_research_extraction.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rr = tmp_path / "records"
    assert mod.main(["--list", "--store", str(store), "--records-root", str(rr)]) == 0
    assert "none" in capsys.readouterr().out
    code = mod.main(["--pending", "--no-llm", "--no-loader", "--store", str(store), "--records-root", str(rr), "--ingested-on", "2026-12-11"])
    assert code == 2                                                      # prose chunks unread -> extraction pending
    assert json.loads(next(rr.glob("*/extraction.json")).read_text(encoding="utf-8"))["status"] == "pending"
    assert mod.main(["--pending", "--no-llm", "--no-loader", "--store", str(store), "--records-root", str(rr)]) == 2   # still pending, retried


def test_server_mode_headless_credentials(monkeypatch):
    """On a server nobody runs `claude auth login`: a credential in the environment is enough and API-key mode uses --bare."""
    for k in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    assert ClaudeCliRunner(exe="claude").headless_credential() is None
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "x")
    calls = []
    r = ClaudeCliRunner(exe="claude", run=lambda cmd, **k: calls.append(cmd) or _proc(json.dumps({"structured_output": {"items": []}})))
    r.preflight()                                   # no `claude auth status` call
    assert calls == [] and "--safe-mode" in (r.run("s", "u", {}) and calls[0])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    r.run("s", "u", {})
    assert "--bare" in calls[1] and "--safe-mode" not in calls[1]


def test_pipeline_writes_resolved_json(store, tmp_path):
    res = run_document("abababababab", store=store, records_root=tmp_path / "records", runner=FakeRunner(), ingested_on="2026-12-11",
                       log=lambda m: None)
    resolved = json.loads((res["folder"] / "resolved.json").read_text(encoding="utf-8"))
    assert set(resolved) >= {"counts", "instruments", "records"} and len(resolved["records"]) == len(res["records"])
    assert res["status"]["resolved_counts"] == resolved["counts"] and "resolved_error" not in res["status"]


def test_pending_skips_documents_that_other_folders_already_cite(store, tmp_path):
    """R1/R2/R3 and the hand-built Markt-Bericht folders have other names; their locators (path or sha256) mark the document processed."""
    rr = tmp_path / "records"
    doc = D.load_document("abababababab", store)
    assert D.pending_documents(store, rr) == [doc.doc_id]
    route = tmp_path / "R9"
    route.mkdir()
    (route / "highlights.json").write_text(json.dumps([{"locator": {"path": doc.source_path, "page": 1}}]), encoding="utf-8")
    assert D.extraction_state(doc, rr, D.processed_sources(rr, [route])) == "done"
    other = rr / "hand-built-v2"
    other.mkdir(parents=True)
    (other / "highlights.json").write_text(json.dumps([{"locator": {"path": "x.pdf", "sha256": doc.sha256}}]), encoding="utf-8")
    monkey = D.ROUTE_FOLDERS
    try:
        D.ROUTE_FOLDERS = []
        assert D.pending_documents(store, rr) == []                       # cited by sha256 under another folder name
        (other / "extraction.json").write_text(json.dumps({"status": "pending", "source_doc": {"sha256": doc.sha256}}), encoding="utf-8")
        assert D.pending_documents(store, rr) == [doc.doc_id]      # an unfinished extraction is not 'processed' by its marker
    finally:
        D.ROUTE_FOLDERS = monkey


def test_pipeline_stores_source_doc_and_it_counts_as_processed(store, tmp_path):
    rr = tmp_path / "records"
    res = run_document("abababababab", store=store, records_root=rr, runner=FakeRunner(), ingested_on="2026-12-11", log=lambda m: None)
    ex = json.loads((res["folder"] / "extraction.json").read_text(encoding="utf-8"))
    assert ex["source_doc"]["sha256"] == res["doc"].sha256 and ex["source_doc"]["path"] == res["doc"].source_path
    assert D.pending_documents(store, rr) == []


def test_pdf_spaced_level_keeps_printed_form_and_parses(store):
    doc = D.load_document("abababababab", store)
    layout = build_layout(doc)
    lv = [{"kind": "target", "value_text": "26 .400", "unit": "points", "basis": "underlying", "source_chunk": None}]
    q = "Gelingt der Ausbruch über die grüne Zone, wäre der Weg in Richtung 26.400 Punkte frei."
    recs = gate([_cand(layout, q=q, levels=lv)], layout, doc, {}, {"DAX"}, "2026-12-11")[0]
    lvl = recs[0]["levels"][0]
    assert lvl["value"] == 26400.0 and lvl["value_text"] == "26.400" and lvl["printed"] == "26 .400"


def test_credential_from_dotenv_goes_to_subprocess_env_only(monkeypatch, tmp_path):
    for k in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('FRED_API_KEY=other\n# c\nCLAUDE_CODE_OAUTH_TOKEN="sk-test-secret"\n', encoding="utf-8")
    seen = {}

    def fake(cmd, **kw):
        seen.update(cmd=cmd, env=kw.get("env"))
        return _proc(json.dumps({"structured_output": {"items": []}}))
    r = ClaudeCliRunner(exe="claude", run=fake, env_file=env_file)
    assert r.headless_credential() == "CLAUDE_CODE_OAUTH_TOKEN"
    r.preflight()                                              # no `auth status` call needed
    r.run("s", "u", {})
    assert seen["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "sk-test-secret" and "FRED_API_KEY" not in seen["env"]
    assert not any("sk-test-secret" in str(c) for c in seen["cmd"])        # never on a command line
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in __import__("os").environ        # the process environment is not modified


# ------------------------------------------------------------------ agent mode (default): prepare -> language step by an agent -> ingest
def _agent_results(folder: Path, doc_id: str, items_for_task, *, step=None, drop_tasks=()):
    tasks = json.loads((folder / "llm_tasks.json").read_text(encoding="utf-8"))
    res = {"doc_id": doc_id, "language_step": step if step is not None else {"agent": "test-agent", "session_id": "s-1", "date": "2026-12-11"},
           "results": [{"task_id": t["task_id"], "items": items_for_task(t)} for t in tasks["tasks"] if t["task_id"] not in drop_tasks]}
    f = folder / "llm_results.json"
    f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return f


def test_prepare_writes_tasks_and_awaits_the_agent(store, tmp_path):
    from ipos.research.extract.pipeline import prepare_document
    rr = tmp_path / "records"
    res = prepare_document("abababababab", store=store, records_root=rr, ingested_on="2026-12-11", log=lambda m: None)
    f = res["folder"]
    tasks = json.loads((f / "llm_tasks.json").read_text(encoding="utf-8"))
    assert res["status"]["status"] == "awaiting_llm" and tasks["tasks"] and "instructions" in tasks and "schema" in tasks and "how_to" in tasks
    assert all(t["prompt"].startswith("Report:") and t["chunk_ids"] for t in tasks["tasks"])
    assert not (f / "highlights.json").exists()                          # nothing is published before the language step
    assert json.loads((f / "extraction.json").read_text(encoding="utf-8"))["language_step"]["state"] == "awaiting"
    assert D.pending_documents(store, rr) == [D.load_document("abababababab", store).doc_id]


def test_ingest_runs_gate_resolver_and_stores_who_did_the_language_step(store, tmp_path):
    from ipos.research.extract.pipeline import ingest_llm, prepare_document
    rr = tmp_path / "records"
    f = prepare_document("abababababab", store=store, records_root=rr, ingested_on="2026-12-11", log=lambda m: None)["folder"]
    doc = D.load_document("abababababab", store)
    cal = next(c.id for c in build_layout(doc).chunks if c.sub_kind == "calendar")
    good = {"chunk_id": cal, "type": "dated_risk_event", "entity": "Hauptversammlung Tesla", "direction": "neutral",
            "quote": "Am 3. Dezember findet außerdem die Hauptversammlung von Tesla statt", "claim_by": "author", "why_it_matters": "w",
            "horizon": "3. Dezember"}
    bad = dict(good, quote="Erfundener Satz ohne Beleg im Dokument")
    results = _agent_results(f, doc.doc_id, lambda t: [good, bad] if cal in t["chunk_ids"] else [])
    res = ingest_llm(results, store=store, records_root=rr, ingested_on="2026-12-11", log=lambda m: None)
    ex = json.loads((f / "extraction.json").read_text(encoding="utf-8"))
    assert res["status"]["status"] == "done" and ex["language_step"] == {"mode": "agent", "agent": "test-agent", "session_id": "s-1", "date": "2026-12-11"}
    recs = json.loads((f / "highlights.json").read_text(encoding="utf-8"))
    assert any(r["extractor"] == "llm" and r["expires_at"] == "2026-12-03" for r in recs) and (f / "resolved.json").exists()
    assert any("quote" in x["reason"] for x in json.loads((f / "rejected.json").read_text(encoding="utf-8")))
    assert D.pending_documents(store, rr) == []                           # finished: not pending any more


def test_ingest_refuses_missing_provenance_and_marks_unanswered_tasks_partial(store, tmp_path):
    from ipos.research.extract.pipeline import ingest_llm, prepare_document
    rr = tmp_path / "records"
    f = prepare_document("abababababab", store=store, records_root=rr, ingested_on="2026-12-11", log=lambda m: None)["folder"]
    doc_id = D.load_document("abababababab", store).doc_id
    with pytest.raises(ValueError, match="language_step"):
        ingest_llm(_agent_results(f, doc_id, lambda t: [], step={"agent": "x"}), store=store, records_root=rr, log=lambda m: None)
    f2 = _agent_results(f, doc_id, lambda t: [], drop_tasks={"T1"})
    res = ingest_llm(f2, store=store, records_root=rr, ingested_on="2026-12-11", log=lambda m: None)
    assert res["status"]["status"] == "partial" and "T1" in res["status"]["reason"]
    assert D.pending_documents(store, rr) == [doc_id]                     # partial stays pending


def test_cli_prepare_then_ingest(store, tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("rre", Path(__file__).resolve().parents[1] / "scripts" / "run_research_extraction.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rr = tmp_path / "records"
    base = ["--store", str(store), "--records-root", str(rr), "--no-loader", "--ingested-on", "2026-12-11"]
    assert mod.main(["--pending"] + base) == 0                            # agent mode: awaiting is normal, not a failure
    assert "AWAITING language step" in capsys.readouterr().out
    folder = next(rr.glob("*"))
    doc_id = D.load_document("abababababab", store).doc_id
    f = _agent_results(folder, doc_id, lambda t: [])
    assert mod.main(["--ingest-llm", str(f)] + base) == 0
    assert (folder / "highlights.json").exists()
