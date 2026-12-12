"""Research block in the weekly report and the Machine B holdings view.

Display only: these tests pin that notes are filtered (expired hidden and
counted), that the html and markdown twins show the same facts, that a missing
markers file says why, and that the Machine B page leaves every decision number
alone."""

from __future__ import annotations

import datetime as dt
import json

from ipos.export.report import render_report
from ipos.export.research_block import build_research_block
from ipos.export.snapshot import build_snapshot
from ipos.portfolio.research_view import render as render_machine_b
from ipos.report.html import render_html
from ipos.warehouse.db import connect

AS_OF = dt.date(2026, 12, 11)
SRC = "data/inbox/research/attachments/doc.pdf"


def _m(mid, kind, tid, label, *, score=70, status="active", exp="2026-12-27", held=None,
       group=None, quote="plain quote", page=3, rec="R1", said="2026-11-29"):
    m = {"marker_id": mid, "record_id": rec, "source_path": SRC, "source_title": "Test Report",
         "said_on": said, "effective_expires_at": exp, "expires_at": None, "status": status,
         "target_kind": kind, "target_id": tid, "target_label": label, "highlight_type": "x",
         "direction": "up", "score": score, "strength": "mild", "claim_by": "author",
         "claim": "claim text", "quote": quote, "locator": {"path": SRC, "page": page}}
    if kind == "stock":
        m.update({"held": bool(held), "stock_group": group or ("HELD" if held else "CANDIDATE"),
                  "ticker": "TST" if held else None})
    return m


def _write(tmp_path, markers, consensus=None, markers_as_of="2026-12-11", folders=()):
    p = tmp_path / "research_markers.json"
    p.write_text(json.dumps({"as_of": markers_as_of, "generated_at": "t", "folders": list(folders),
                             "markers": markers, "consensus": consensus or []}), encoding="utf-8")
    return p


def _markers(day=AS_OF):
    live = (day + dt.timedelta(days=30)).isoformat()
    dead = (day - dt.timedelta(days=10)).isoformat()
    said = (day - dt.timedelta(days=7)).isoformat()
    return [
        _m("H1|a", "stock", "US0000000001", "Heldco", held=True, score=70, quote="heldco is strong",
           exp=live, said=said),
        _m("H2|a", "stock", "US0000000001", "Heldco", held=True, score=30, quote="heldco old view",
           exp=dead, said=said, rec="R2"),                   # expired against the report date
        _m("C1|a", "stock", "name:candco", "Candco", score=70, quote="candco breakout", rec="R3",
           exp=live, said=said),
        _m("M1|a", "module", "EquityRisk", "Equity risk", score=90, quote="module note", rec="R4",
           exp=live, said=said),
        _m("U1|a", "module", "FX", "FX", score=50, status="no_date", exp=None, rec="R5", said=said),
    ]


def _cons():
    return [{"target_kind": "stock", "target_id": "US0000000001", "n_active": 1, "n_sources": 1,
             "mean": 70.0, "min": 70.0, "max": 70.0, "aligned": "none"},
            {"target_kind": "stock", "target_id": "name:candco", "n_active": 1, "n_sources": 1,
             "mean": 70.0, "min": 70.0, "max": 70.0, "aligned": "none"},
            {"target_kind": "module", "target_id": "EquityRisk", "n_active": 1, "n_sources": 1,
             "mean": 90.0, "min": 90.0, "max": 90.0, "aligned": "none"}]


def test_block_filters_expired_and_counts_them(tmp_path):
    b = build_research_block(AS_OF, _write(tmp_path, _markers(), _cons()))
    assert b["status"] == "loaded"
    assert b["counts"]["active"] == 3 and b["counts"]["expired"] == 1 and b["counts"]["undated"] == 1
    held = b["held"][0]
    assert held["n_active"] == 1 and held["n_expired"] == 1
    assert [n["quote"] for n in held["notes"]] == ["heldco is strong"]      # expired note not shown
    assert held["consensus"]["label"] == "single source"
    assert b["candidates"][0]["names"][0]["name"] == "Candco"
    assert b["modules"][0]["module"] == "EquityRisk" and b["modules"][0]["n_active"] == 1
    assert b["by_instrument"]["US0000000001"]["n_active"] == 1
    assert held["notes"][0]["link"].endswith("doc.pdf#page=3")


def test_marker_marked_active_is_rechecked_against_the_report_date(tmp_path):
    later = dt.date(2027, 3, 15)                                  # past every expiry in the file
    b = build_research_block(later, _write(tmp_path, _markers(), _cons()))
    assert b["counts"]["active"] == 0 and b["counts"]["expired"] == 4
    assert b["held"][0]["n_active"] == 0 and b["held"][0]["notes"] == []
    assert b["stale_note"]                                        # markers as_of differs from report date


def test_levels_with_basis_come_from_the_folder_highlights(tmp_path):
    folder = tmp_path / "rec"
    folder.mkdir()
    (folder / "highlights.json").write_text(json.dumps([{"id": "R1", "levels": [
        {"kind": "target", "value": 55.0, "value_text": "55,00", "unit": "EUR", "basis": "certificate"}]}]))
    b = build_research_block(AS_OF, _write(tmp_path, _markers(), _cons(), folders=[str(folder)]))
    note = b["held"][0]["notes"][0]
    assert note["levels_text"] == "target 55,00 EUR (certificate)"


def test_missing_and_unreadable_markers_say_why(tmp_path):
    b = build_research_block(AS_OF, tmp_path / "nope.json")
    assert b["status"] == "missing" and "nope.json" in b["reason"]
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert build_research_block(AS_OF, bad)["status"] == "missing"


def _render_both(populated_db, as_of, research):
    db, reg = populated_db
    with connect(db, read_only=True) as con:
        snap = build_snapshot(con, reg, as_of)
        if research is not None:
            snap["research"] = research
        return render_html(con, snap, as_of), render_report(snap)


def test_html_and_markdown_show_the_same_research_facts(populated_db, as_of, tmp_path):
    block = build_research_block(as_of, _write(tmp_path, _markers(as_of), _cons(), as_of.isoformat()))
    html, md = _render_both(populated_db, as_of, block)
    for needle in ("Heldco", "heldco is strong", "Candco", "candco breakout", "Test Report",
                   "EquityRisk", "module note", "1 expired hidden", "single source", "doc.pdf#page=3"):
        assert needle in html, f"html lacks {needle!r}"
        assert needle in md, f"markdown lacks {needle!r}"
    assert "heldco old view" not in html and "heldco old view" not in md       # expired is hidden
    assert "Research notes" in html and "## Research notes" in md
    assert "nothing here moves a weight" in html and "nothing here moves a weight" in md


def test_empty_state_names_the_reason_in_both_formats(populated_db, as_of, tmp_path):
    block = build_research_block(as_of, tmp_path / "absent.json")
    html, md = _render_both(populated_db, as_of, block)
    assert "No research loaded" in html and "No research loaded" in md
    assert "absent.json" in html and "absent.json" in md


def test_snapshot_without_research_block_says_so(populated_db, as_of):
    html, md = _render_both(populated_db, as_of, None)
    assert "No research loaded" in html and "No research loaded" in md


def test_machine_b_page_adds_research_and_leaves_decisions_alone(tmp_path):
    block = build_research_block(AS_OF, _write(tmp_path, _markers(), _cons()))
    item = {"instrument": "US0000000001", "name": "Heldco", "action": "HOLD", "current_value_eur": 1000.0,
            "current_weight_pct": 5.0, "target_weight_pct": 4.2}
    other = {"instrument": "US0000000002", "name": "Otherco", "action": "TRIM", "current_value_eur": 500.0,
             "current_weight_pct": 2.5, "target_weight_pct": 1.1}
    snap = {"as_of": "2026-12-11", "action_matrix": {"items": [other, item]}}
    page = render_machine_b(snap, block)
    assert "1 note" in page and "heldco is strong" in page and "no research" in page
    assert "4.2%" in page and "1.1%" in page and "HOLD" in page and "TRIM" in page
    assert page.index("Heldco") < page.index("Otherco")          # holdings with research first
    assert render_machine_b(snap, build_research_block(AS_OF, tmp_path / "x.json")).count("No research loaded") == 1


def test_mapped_not_in_export_is_neither_held_nor_candidate(populated_db, as_of, tmp_path):
    day = as_of
    mk = _markers(day) + [
        _m("N1|a", "stock", "NL0000000002", "Mapco", group="MAPPED_NOT_IN_EXPORT", quote="mapco view",
           exp=(day + dt.timedelta(days=30)).isoformat(), said=(day - dt.timedelta(days=7)).isoformat(), rec="R9")]
    p = _write(tmp_path, mk, _cons(), day.isoformat())
    data = json.loads(p.read_text(encoding="utf-8"))
    data["holdings"] = {"as_of": "2026-09-25", "n_positions": 32}
    p.write_text(json.dumps(data), encoding="utf-8")
    b = build_research_block(day, p)
    assert [r["name"] for r in b["mapped"]] == ["Mapco"] and b["holdings_as_of"] == "2026-09-25"
    assert "Mapco" not in [r["name"] for r in b["held"]]
    assert "Mapco" not in [n["name"] for d in b["candidates"] for n in d["names"]]
    html, md = _render_both(populated_db, as_of, b)
    for needle in ("In mapping, not in latest export", "Mapco", "mapco view", "2026-09-25"):
        assert needle in html and needle in md, needle
