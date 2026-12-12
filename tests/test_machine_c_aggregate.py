"""Machine C research page loader: arguments, failure modes, regression counts."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AGG = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "AGG" / "aggregate.py"
R1 = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R1"
R2 = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R2"
R3 = ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "R3"
SNAP = ROOT / "data" / "exports" / "snapshots" / "2026-12-04" / "snapshot.json"

needs_data = pytest.mark.skipif(not (R3.is_dir() and SNAP.is_file()), reason="private R3 or snapshot absent")


def run(*args):
    return subprocess.run([sys.executable, "-I", str(AGG), *map(str, args)], capture_output=True, text=True, cwd=ROOT)


def agg(tmp_path, folders, today="2026-12-10", name="out", extra=("--include-fixtures",)):
    """Old tests count R2 (a test-fixture source), so they pass --include-fixtures; new tests pass extra=()."""
    cmd = []
    for f in folders:
        cmd += ["--records", f]
    out = tmp_path / name
    p = run(*cmd, "--snapshot", SNAP, "--today", today, "--out", out, *extra)
    return p, out / "aggregate.json"


def test_help_resolves_defaults():
    p = run("--help")
    assert p.returncode == 0
    for flag in ("--records", "--snapshot", "--today", "--out"):
        assert flag in p.stdout


def test_missing_folder_fails(tmp_path):
    p = run("--records", tmp_path / "nope", "--snapshot", SNAP, "--out", tmp_path / "o")
    assert p.returncode != 0 and "missing" in p.stderr


def test_missing_snapshot_fails(tmp_path):
    p = run("--records", R1, "--snapshot", tmp_path / "nope.json", "--out", tmp_path / "o")
    assert p.returncode != 0 and "snapshot not found" in p.stderr


@needs_data
def test_duplicate_id_fails(tmp_path):
    dup = tmp_path / "R1copy"
    shutil.copytree(R1, dup)
    p, _ = agg(tmp_path, [R1, dup])
    assert p.returncode != 0 and "duplicate record id" in p.stderr


@needs_data
def test_regression_counts(tmp_path):
    p, out = agg(tmp_path, [R1, R2, R3])
    assert p.returncode == 0, p.stderr
    c = json.loads(out.read_text(encoding="utf-8"))["counts"]
    assert c["records_total"] == 18 and c["landings_total"] == 90
    assert c["landings_by_status"] == {"EXISTS": 38, "UNUSED": 3, "BUILD": 49}
    recs = json.loads(out.read_text(encoding="utf-8"))["records"]
    st = [r["expiry_status"] for r in recs]
    assert st.count("EXPIRED") == 8 and st.count("ACTIVE") == 0 and sum(r["expires_at"] is None for r in recs) == 10


@needs_data
def test_today_changes_expiry(tmp_path):
    def active(today, name):
        p, out = agg(tmp_path, [R1, R2, R3], today=today, name=name)
        assert p.returncode == 0, p.stderr
        return sum(r.get("expiry_status") == "ACTIVE" for r in json.loads(out.read_text(encoding="utf-8"))["records"])
    assert active("2000-01-01", "early") > active("2026-12-10", "late") == 0


def _tiny_pdf(path, text):
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 100]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            None, b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    stream = f"BT /F1 12 Tf 10 50 Td ({text}) Tj ET".encode()
    objs[3] = b"<</Length %d>>\nstream\n" % len(stream) + stream + b"\nendstream"
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    path.write_bytes(out)


@needs_data
def test_pdf_locator_verified(tmp_path):
    pytest.importorskip("pypdf")
    import hashlib
    quote = "Rates stay high until March"
    pdf = tmp_path / "src.pdf"
    _tiny_pdf(pdf, quote)
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    folder = tmp_path / "R1pdf"
    shutil.copytree(R1, folder)
    hp = folder / "highlights.json"
    recs = json.loads(hp.read_text(encoding="utf-8"))
    recs[0]["quote"] = quote
    recs[0]["locator"] = {"path": str(pdf), "page": 1, "sha256": sha}
    hp.write_text(json.dumps(recs), encoding="utf-8")
    p, out = agg(tmp_path, [folder])
    assert p.returncode == 0, p.stderr
    v = json.loads(out.read_text(encoding="utf-8"))["records"][0]["verification"]
    assert v["locator_kind"] == "pdf page" and v["verified"] and v["page"] == 1
    recs[0]["locator"]["page"] = 2
    hp.write_text(json.dumps(recs), encoding="utf-8")
    p, out = agg(tmp_path, [folder], name="bad")
    v = json.loads(out.read_text(encoding="utf-8"))["records"][0]["verification"]
    assert not v["verified"]


TRACE = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "AGG" / "trace_page.py"


def test_trace_page_tiny_record(tmp_path):
    pytest.importorskip("pypdf")
    import hashlib
    quote = "Rates stay high until March"
    pdf = tmp_path / "doc.pdf"
    _tiny_pdf(pdf, quote)
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    folder = tmp_path / "tiny-doc"
    folder.mkdir()
    rec = {"id": "T-H1", "highlight_type": "rates_path", "entity": "FED", "direction": "up", "magnitude": None,
           "horizon": None, "condition": None, "stated_confidence": None, "quote": quote,
           "locator": {"path": str(pdf), "page": 1, "sha256": sha}, "said_on": "2026-01-01", "ingested_on": "2026-01-02",
           "expires_at": None, "expiry_note": None, "why_it_matters": "test"}
    land = [{"record_id": "T-H1", "slot": "A3", "lands_as": "x", "consumer": "MachineA", "next_reader": "nobody",
             "numbers_needed": [], "status": "BUILD", "owner_decision": None},
            {"record_id": "T-H1", "slot": "P_WATCH", "lands_as": "y", "consumer": "Report", "next_reader": "html.py",
             "numbers_needed": [], "status": "EXISTS", "owner_decision": None}]
    (folder / "highlights.json").write_text(json.dumps([rec]), encoding="utf-8")
    (folder / "landing.json").write_text(json.dumps(land), encoding="utf-8")
    p = subprocess.run([sys.executable, "-I", str(TRACE), "--records", str(folder), "--aggregate", str(tmp_path / "none.json")],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    html = (folder / "trace.html").read_text(encoding="utf-8")
    # the weekly-run count depends on which repo files mention the records folder, so only its shape is fixed here
    assert "1 records; 2 landings: 1 slots exist in code, 1 need building, 0 unused; loaded by the weekly run: " in html
    assert "1 of 1 verified" in html and "file:///" in html and "#page=1" in html and 'id="rec-T-H1"' in html
    txt = (folder / "extracted_text.txt").read_text(encoding="utf-8")
    assert txt.startswith("=== page 1 ===") and quote in txt
    # a wrong page makes verification fail
    rec["locator"]["page"] = 2
    (folder / "highlights.json").write_text(json.dumps([rec]), encoding="utf-8")
    p = subprocess.run([sys.executable, "-I", str(TRACE), "--records", str(folder), "--aggregate", str(tmp_path / "none.json")],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0 and "0 of 1 verified" in (folder / "trace.html").read_text(encoding="utf-8")


def test_trace_page_requires_records(tmp_path):
    p = subprocess.run([sys.executable, "-I", str(TRACE), "--records", str(tmp_path)], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode != 0 and "highlights.json" in p.stderr


# ---------------------------------------------------------------- format version 2 (contract 2a-2c)
V2_TEXT = "Citi raised the Nvidia target to 240 dollars. Support at 3.500 and stop 3.400. WKN MN71YY"


def _v2_folder(tmp_path, mutate=None, name="v2doc"):
    import hashlib
    pdf = tmp_path / f"{name}.pdf"
    _tiny_pdf(pdf, V2_TEXT)
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    quote = "Citi raised the Nvidia target to 240 dollars"
    rec = {"id": "V2-H1", "highlight_type": "single_name_idea", "entity": "Nvidia", "direction": "up", "magnitude": None,
           "horizon": None, "condition": None, "stated_confidence": None, "quote": quote,
           "locator": {"path": str(pdf), "page": 1, "sha256": sha}, "said_on": "2026-12-01", "ingested_on": "2026-12-10",
           "expires_at": None, "expiry_note": "no horizon", "why_it_matters": "test",
           "format_version": 2, "proposed_type": "analyst_rating", "type_fit": "nearest", "claim_by": "Citi",
           "levels": [{"kind": "analyst_target", "value": 240.0, "value_text": "240", "unit": "USD", "basis": "underlying",
                       "in_quote": True, "source_chunk": None},
                      {"kind": "support", "value": 3500.0, "value_text": "3.500", "unit": "USD", "basis": "underlying",
                       "in_quote": False, "source_chunk": None},
                      {"kind": "stop", "value": 3400.0, "value_text": "3.400", "unit": "EUR", "basis": "certificate",
                       "in_quote": False, "source_chunk": None}],
           "instrument": {"name": "Nvidia", "ids_as_printed": {"wkn_schein": ["MN71YY"]}}, "level_basis": "certificate_price_EUR"}
    land = [{"record_id": "V2-H1", "slot": "P_WATCH", "lands_as": "row", "consumer": "Report", "next_reader": "html.py",
             "numbers_needed": [], "status": "EXISTS", "owner_decision": None, "proposed_slot": "B10 watchlist_candidate"}]
    if mutate:
        mutate(rec, land)
    folder = tmp_path / name
    folder.mkdir()
    (folder / "highlights.json").write_text(json.dumps([rec]), encoding="utf-8")
    (folder / "landing.json").write_text(json.dumps(land), encoding="utf-8")
    return folder


@needs_data
def test_v2_record_levels_and_new_type(tmp_path):
    pytest.importorskip("pypdf")
    folder = _v2_folder(tmp_path)
    p, out = agg(tmp_path, [R1, folder])
    assert p.returncode == 0, p.stdout + p.stderr
    a = json.loads(out.read_text(encoding="utf-8"))
    c = a["counts"]
    assert c["records_by_type"]["analyst_rating"] == 1 and c["records_by_type"]["single_name_idea"] == 0
    assert c["records_by_highlight_type"]["single_name_idea"] == 1
    assert c["records_by_format_version"] == {"1": 5, "2": 1}          # R1 stays version 1
    assert c["levels_total"] == 3 and c["levels_certificate"] == 1 and c["levels_by_role"] == {"target": 1, "support": 1, "stop": 1}
    assert c["landings_by_proposed_slot"] == {"B10": 1}
    r = next(x for x in a["records"] if x["id"] == "V2-H1")
    assert r["has_certificate_levels"] and r["type"] == "analyst_rating"
    row = next(x for x in a["views"]["instruments"]["rows"] if x["name"] == "Nvidia")
    assert row["group"] == "NOT RESOLVED YET" and row["n_records"] == 1
    assert [x["role"] for x in a["records"][-1]["levels"]] == ["target", "support", "stop"]
    assert a["missing"]["proposed_slots"][0]["slot"] == "B10"


@needs_data
def test_v2_resolved_json_groups_rows(tmp_path):
    pytest.importorskip("pypdf")
    folder = _v2_folder(tmp_path)
    (folder / "resolved.json").write_text(json.dumps(
        {"instruments": [{"name": "NVIDIA", "group": "HELD", "canonical": "NVIDIA Corp", "ticker": "NVDA", "record_ids": ["V2-H1"]}]}), encoding="utf-8")
    p, out = agg(tmp_path, [folder])
    assert p.returncode == 0, p.stdout + p.stderr
    row = json.loads(out.read_text(encoding="utf-8"))["views"]["instruments"]["rows"][0]
    assert row["group"] == "HELD" and row["ticker"] == "NVDA"


@needs_data
@pytest.mark.parametrize("what,needle", [
    (lambda r, l: r["levels"][1].update(value_text="9.999", value=9999.0), "does not occur"),
    (lambda r, l: r["levels"][0].update(value=241.0), "not parsed from value_text"),
    (lambda r, l: r["instrument"]["ids_as_printed"].update(wkn_schein=["ZZ0000"]), "id as printed"),
    (lambda r, l: r.pop("level_basis"), "level_basis"),
    (lambda r, l: r.update(proposed_type="not_a_type"), "bad proposed_type"),
    (lambda r, l: r.update(format_version=3), "format_version"),
    (lambda r, l: l[0].update(proposed_slot="A99 nope"), "proposed_slot"),
])
def test_v2_validation_errors(tmp_path, what, needle):
    pytest.importorskip("pypdf")
    folder = _v2_folder(tmp_path, what)
    p, out = agg(tmp_path, [folder])
    assert p.returncode != 0 and needle in p.stdout, p.stdout + p.stderr


@needs_data
def test_trace_page_v2_record_shows_levels_and_proposed_slot(tmp_path):
    pytest.importorskip("pypdf")
    folder = _v2_folder(tmp_path)
    p = subprocess.run([sys.executable, "-I", str(TRACE), "--records", str(folder), "--aggregate", str(tmp_path / "none.json")],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    html = (folder / "trace.html").read_text(encoding="utf-8")
    assert "analyst_rating" in html and "certificate price, not the stock" in html and "Levels check" in html
    assert "Not found: <b>0</b> of 3" in html and "st-PROP" in html and "B10" in html


# ---------------------------------------------------------------- canonical folders, fixtures, plain labels (v3)
BUILD = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "AGG" / "build_page.py"


@needs_data
def test_canonical_and_fixture_folders_are_not_counted(tmp_path):
    pytest.importorskip("pypdf")
    real = _v2_folder(tmp_path, name="b-agent")
    old = _v2_folder(tmp_path, lambda r, l: r.update(id="OLD-H1") or l[0].update(record_id="OLD-H1"), name="a-first")
    # same document (same sha256) in both folders: CANONICAL.json names b-agent canonical
    sha = json.loads((real / "highlights.json").read_text(encoding="utf-8"))[0]["locator"]["sha256"]
    canon = tmp_path / "CANONICAL.json"
    canon.write_text(json.dumps({"documents": {sha: {"title": "doc", "canonical": "b-agent", "superseded": ["a-first"]}}}), encoding="utf-8")
    fx = tmp_path / "z-fixture"
    shutil.copytree(R2, fx)          # R2 sources sit in implementation-runs/fixture-acceptance
    p, out = agg(tmp_path, [old, real, fx], extra=("--canonical", canon))
    assert p.returncode == 0, p.stdout + p.stderr
    a = json.loads(out.read_text(encoding="utf-8"))
    assert a["counts"]["records_total"] == 1 and a["counts"]["sources_total"] == 1 and list(a["routes"]) == ["b-agent"]
    h = a["history"]
    assert [x["folder"] for x in h["superseded"]] == ["a-first"] and h["superseded"][0]["superseded_by"] == "b-agent"
    assert [x["folder"] for x in h["fixtures"]] == ["z-fixture"] and "fixture-acceptance" in h["fixtures"][0]["paths"][0]
    # the fixture folder is counted again only on request
    p, out = agg(tmp_path, [real, fx], name="inc", extra=("--include-fixtures",))
    assert json.loads(out.read_text(encoding="utf-8"))["counts"]["records_total"] == 1 + len(json.loads((R2 / "highlights.json").read_text(encoding="utf-8")))


@needs_data
def test_page_has_plain_labels_start_link_and_history(tmp_path):
    pytest.importorskip("pypdf")
    real = _v2_folder(tmp_path, name="b-agent")
    fx = tmp_path / "z-fixture"
    shutil.copytree(R2, fx)
    p, out = agg(tmp_path, [real, fx], extra=())
    assert p.returncode == 0, p.stdout + p.stderr
    html_dir = tmp_path / "page"
    q = subprocess.run([sys.executable, "-I", str(BUILD), "--in", str(out.parent), "--out", str(html_dir), "--start-link", "../../index.html", "--html-only"],
                       capture_output=True, text=True, cwd=ROOT)
    assert q.returncode == 0, q.stderr
    assert not (html_dir / "AGG.md").exists()
    html = (html_dir / "research_flow.html").read_text(encoding="utf-8")
    import re
    visible = re.sub(r"<title>.*?</title>", "", re.sub(r"<style.*?</style>", "", html, flags=re.S), flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    assert "aggregate.json" not in visible and "[counts" not in visible and "class=\"k\"" not in html
    assert 'title="source: aggregate.json.counts.records_total"' in html          # reference kept as a tooltip
    assert 'href="../../index.html"' in html and "Run stamp" in html
    assert "History: 0 superseded and 1 test-fixture folders, not counted" in html and "fixture-acceptance" in html
