"""Inbox-drop path: PDFs / markdown / text become stored, text-extracted documents."""

from __future__ import annotations

import json
from pathlib import Path

from ipos.evidence.document_store import (
    discover_documents,
    format_report,
    ingest_inbox_documents,
    received_date_from_name,
)
from ipos.evidence.ingest import discover_research_inbox
from tests.pdf_helper import make_pdf


def _inbox(tmp_path: Path) -> tuple[Path, Path]:
    inbox = tmp_path / "inbox"
    (inbox / "attachments").mkdir(parents=True)
    return inbox, tmp_path / "store"


def test_pdf_in_attachments_is_stored_with_text_and_metadata(tmp_path):
    inbox, store = _inbox(tmp_path)
    long_text = "Fed Zinserhoehung " * 40
    make_pdf(inbox / "attachments" / "2026-11-29_Markt-Bericht.pdf", [long_text, "", "Seite drei"])

    report = ingest_inbox_documents(inbox, store)

    assert (report.found, report.new, report.already_stored, report.skipped_count) == (1, 1, 0, 0)
    meta_files = list(store.glob("*.meta.json"))
    txt_files = list(store.glob("*.txt"))
    assert len(meta_files) == 1 and len(txt_files) == 1
    meta = json.loads(meta_files[0].read_text(encoding="utf-8"))
    assert meta["kind"] == "pdf"
    assert meta["pages"] == 3
    assert meta["received_date"] == "2026-11-29" and meta["received_date_source"] == "file_name"
    assert len(meta["sha256"]) == 64
    assert meta["chars"] == len(txt_files[0].read_text(encoding="utf-8"))
    # page 2 has no text, page 3 is short: both reported as low-text pages
    assert meta["image_only_pages"] == [2, 3]
    text = txt_files[0].read_text(encoding="utf-8")
    assert "[[page 1]]" in text and "Fed Zinserhoehung" in text and "[[page 3]]" in text
    assert (store / "index.json").exists()


def test_rerun_is_idempotent_by_sha256(tmp_path):
    inbox, store = _inbox(tmp_path)
    make_pdf(inbox / "attachments" / "a.pdf", ["x" * 400])
    first = ingest_inbox_documents(inbox, store)
    second = ingest_inbox_documents(inbox, store)
    assert first.new == 1
    assert (second.new, second.already_stored) == (0, 1)
    assert len(list(store.glob("*.txt"))) == 1

    # same bytes under a new name: still no duplicate
    (inbox / "b.pdf").write_bytes((inbox / "attachments" / "a.pdf").read_bytes())
    third = ingest_inbox_documents(inbox, store)
    assert (third.new, third.already_stored) == (0, 2)
    assert len(list(store.glob("*.txt"))) == 1


def test_markdown_and_text_are_stored(tmp_path):
    inbox, store = _inbox(tmp_path)
    (inbox / "20261207_200438_Chartzeit_Eilmeldung.md").write_text(
        '---\nreceived_at: "2026-12-07T20:00:00+01:00"\n---\n\n# Titel\n\nText', encoding="utf-8"
    )
    (inbox / "notiz.txt").write_text("Eine Notiz", encoding="utf-8")
    report = ingest_inbox_documents(inbox, store)
    assert report.new == 2
    metas = {json.loads(p.read_text(encoding="utf-8"))["file_name"]: json.loads(p.read_text(encoding="utf-8"))
             for p in store.glob("*.meta.json")}
    assert metas["20261207_200438_Chartzeit_Eilmeldung.md"]["received_date"] == "2026-12-07"
    assert metas["notiz.txt"]["kind"] == "txt" and metas["notiz.txt"]["pages"] is None


def test_skips_are_named_never_silent(tmp_path):
    inbox, store = _inbox(tmp_path)
    make_pdf(inbox / "scan.pdf", ["", ""])  # no text on any page
    (inbox / "broken.pdf").write_bytes(b"this is not a pdf")
    (inbox / "empty.txt").write_bytes(b"   \n")
    (inbox / "sheet.xlsx").write_bytes(b"PK\x03\x04 fake")
    report = ingest_inbox_documents(inbox, store)
    assert report.new == 0 and report.skipped_count == 4
    reasons = " | ".join(s["reason"] for s in report.skipped)
    assert "no extractable text" in reasons
    assert "unreadable PDF" in reasons
    assert "empty file" in reasons
    assert "unsupported type .xlsx" in reasons
    out = format_report(report)
    assert "4 skipped" in out and "SKIPPED: " in out
    assert not list(store.glob("*.txt"))


def test_excluded_folders_and_json_drops_are_not_documents(tmp_path):
    inbox, store = _inbox(tmp_path)
    (inbox / ".ingested").mkdir()
    (inbox / "raw").mkdir()
    (inbox / ".ingested" / "x.md").write_text("receipt", encoding="utf-8")
    (inbox / "raw" / "mail.eml").write_bytes(b"From: x")
    (inbox / "drop.json").write_text("{}", encoding="utf-8")
    (inbox / ".hidden.md").write_text("hidden", encoding="utf-8")
    assert discover_documents(inbox) == []


def test_existing_json_discovery_is_unchanged_for_pdfs(tmp_path):
    inbox, _ = _inbox(tmp_path)
    make_pdf(inbox / "a.pdf", ["text"])
    (inbox / "drop.json").write_text("{}", encoding="utf-8")
    assert [p.name for p in discover_research_inbox(inbox)] == ["drop.json"]


def test_inbox_drop_does_not_touch_register(tmp_path, monkeypatch):
    # no WatchItem / register import is needed; the report is the only output besides the store
    inbox, store = _inbox(tmp_path)
    make_pdf(inbox / "a.pdf", ["y" * 400])
    ingest_inbox_documents(inbox, store)
    assert not (tmp_path / "action_watch_register.json").exists()
    names = sorted(p.name for p in store.iterdir())
    assert len(names) == 3 and "index.json" in names


def test_received_date_from_name():
    assert received_date_from_name("2026-11-29_Markt-Bericht.pdf") == "2026-11-29"
    assert received_date_from_name("20261207_200438_x.md") == "2026-12-07"
    assert received_date_from_name("report.pdf") is None
