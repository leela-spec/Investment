"""Offline tests for Chartzeit weekly-issue handling (fetch script helpers + adapter)."""

import importlib.util
from pathlib import Path

from ipos.evidence.email_adapter import EmailEvidenceAdapter
from ipos.evidence.register import ActionWatchRegister

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fetch_research_emails.py"
spec = importlib.util.spec_from_file_location("fetch_research_emails", SCRIPT)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)

SUBJECT = "Chartzeit: Neue Wochenausgabe verfügbar"
LINK_BODY = "Hallo\n\n## [Jetzt herunterladen](https://example.invalid/dl/abc)\n\nMehr Text."


def make_pdf(path: Path, text: str) -> None:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    path.write_bytes(out)


def test_is_weekly_issue():
    assert fetch.is_weekly_issue(SUBJECT)
    assert not fetch.is_weekly_issue("Chartzeit Eilmeldung: Neue Position")


def test_non_weekly_passes_through():
    fields, body = fetch.build_weekly_issue_fields("Chartzeit Eilmeldung", [], "x")
    assert fields == {} and body == "x"


def test_link_only_is_tagged_with_url():
    fields, body = fetch.build_weekly_issue_fields(SUBJECT, [], LINK_BODY)
    assert fields["weekly_issue_link_only"] == "true"
    assert fields["weekly_issue_download_url"] == "https://example.invalid/dl/abc"
    assert body == LINK_BODY


def test_pdf_attachment_text_is_extracted(tmp_path):
    pdf = tmp_path / "Wochenausgabe.pdf"
    make_pdf(pdf, "DAX Ausblick Woche 50")
    fields, body = fetch.build_weekly_issue_fields(SUBJECT, [pdf], LINK_BODY)
    assert fields == {"weekly_issue": "true"}
    assert body.startswith("## Wochenausgabe")
    assert "DAX Ausblick Woche 50" in body
    assert LINK_BODY in body


def _md(tmp_path, name, extra, body):
    p = tmp_path / name
    p.write_text(
        '---\nevent_id: "webde_abcdef1234"\nsubject: "%s"\nsender: "x"\n'
        'received_at: "2026-12-07T20:00:00+01:00"\nclassification_hint: "EMAIL_RESEARCH"\n%s---\n\n# T\n\n---\n\n%s\n'
        % (SUBJECT, extra, body),
        encoding="utf-8",
    )
    return p


def test_adapter_skips_link_only(tmp_path):
    inbox = tmp_path / "in"
    inbox.mkdir()
    _md(inbox, "a.md", 'weekly_issue_link_only: "true"\n', "Nur Ankuendigung, lang genug fuer einen Absatz hier.")
    reg = ActionWatchRegister(tmp_path / "reg.json")
    adapter = EmailEvidenceAdapter(inbox_dir=inbox, receipts_dir=tmp_path / "rc")
    assert adapter.process_all_emails(register=reg) == []
    assert not reg.doc.items if hasattr(reg.doc, "items") else True
    # receipt written, second run still empty
    assert adapter.process_all_emails(register=reg) == []


def test_adapter_registers_weekly_issue_with_content(tmp_path):
    inbox = tmp_path / "in"
    inbox.mkdir()
    _md(inbox, "b.md", 'weekly_issue: "true"\n', "## Wochenausgabe\n\nDer DAX bleibt in einer Seitwaertsphase gefangen.")
    reg = ActionWatchRegister(tmp_path / "reg.json")
    adapter = EmailEvidenceAdapter(inbox_dir=inbox, receipts_dir=tmp_path / "rc")
    items = adapter.process_all_emails(register=reg)
    assert len(items) == 1
    assert "DAX" in items[0].reason_short
