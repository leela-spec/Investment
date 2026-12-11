"""Mail path with a fake IMAP server: PDFs of any research mail become stored documents;
the run reports matched / new / already ingested / skipped(reason). No network."""

from __future__ import annotations

import email
import importlib.util
import imaplib
import json
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path

import pytest

from ipos.evidence.document_store import DocumentRunReport
from tests.pdf_helper import make_pdf

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fetch_research_emails.py"
spec = importlib.util.spec_from_file_location("fetch_research_emails_mail", SCRIPT)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)

APPROVED = "myonvista@mail1.onvista.de"


def build_mail(subject, sender, msg_id, days_old=1, pdf_bytes=None, pdf_name="Bericht.pdf", body="Hallo Welt"):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["Message-ID"] = msg_id
    msg["Date"] = format_datetime(datetime.now(timezone.utc) - timedelta(days=days_old))
    msg.set_content(body)
    if pdf_bytes is not None:
        msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=pdf_name)
    return msg.as_bytes()


class FakeIMAP:
    """Stands in for imaplib.IMAP4_SSL; serves `FakeIMAP.mails` (list of raw bytes)."""

    mails: list[bytes] = []
    last_search: tuple = ()
    full_fetches: int = 0

    def __init__(self, *a, **k):
        pass

    def login(self, u, p):
        return "OK", []

    def select(self, folder, readonly=True):
        return "OK", [b"1"]

    def search(self, charset, *criteria):
        FakeIMAP.last_search = criteria
        ids = b" ".join(str(i + 1).encode() for i in range(len(self.mails)))
        return "OK", [ids]

    def fetch(self, mid, what):
        raw = self.mails[int(mid) - 1]
        if "HEADER" in what:
            m = email.message_from_bytes(raw)
            hdr = "".join(f"{k}: {m[k]}\r\n" for k in ("Subject", "From", "Date", "Message-ID")).encode()
            return "OK", [(b"1 (BODY[HEADER])", hdr)]
        FakeIMAP.full_fetches += 1
        return "OK", [(b"1 (BODY[])", raw)]

    def logout(self):
        return "BYE", []


@pytest.fixture
def env(tmp_path, monkeypatch):
    inbox = tmp_path / "inbox"
    monkeypatch.setattr(fetch, "INBOX_DIR", inbox)
    monkeypatch.setattr(fetch, "ATTACHMENTS_DIR", inbox / "attachments")
    monkeypatch.setattr(fetch, "RAW_EML_DIR", inbox / "raw")
    monkeypatch.setattr(fetch, "RECEIPTS_DIR", inbox / ".ingested")
    monkeypatch.setattr(fetch, "RECEIPT_FILE", inbox / ".ingested" / "email_receipts.json")
    monkeypatch.setattr(fetch, "DOCUMENT_STORE_DIR", tmp_path / "store")
    monkeypatch.setattr(fetch, "EXPORTS_DIR", tmp_path / "exports")
    (tmp_path / "exports").mkdir()
    monkeypatch.setattr(imaplib, "IMAP4_SSL", FakeIMAP)
    monkeypatch.setattr(fetch.WebDeEmailFetcher, "bridge_to_register", lambda self, files: None)
    FakeIMAP.mails = []
    return tmp_path


def run(days=7, **kw):
    f = fetch.WebDeEmailFetcher(username="u", password="p")
    files = f.fetch_research_emails(days_lookback=days, **kw)
    return f.report, files


def pdf(tmp_path, name, pages):
    return make_pdf(tmp_path / name, pages).read_bytes()


def test_pdf_on_non_weekly_mail_is_stored_as_text(env):
    data = pdf(env, "m.pdf", ["Markt Bericht Fed Zinserhoehung " * 20])
    FakeIMAP.mails = [build_mail("Chartzeit Markt-Bericht 29.11.2026", APPROVED, "<a@x>", pdf_bytes=data)]
    report, files = run()
    assert (report.matched, report.new, report.pdfs_seen, report.documents_new) == (1, 1, 1, 1)
    txts = list((env / "store").glob("*.txt"))
    assert len(txts) == 1 and "Fed Zinserhoehung" in txts[0].read_text(encoding="utf-8")
    md = files[0].read_text(encoding="utf-8")
    assert "document_text_refs:" in md and txts[0].name in md.replace("\\", "/")
    # received date comes from the mail header, not the file mtime
    meta = json.loads(next((env / "store").glob("*.meta.json")).read_text(encoding="utf-8"))
    assert meta["received_date_source"] == "mail_header"
    assert meta["origin"]["mail_subject"].startswith("Chartzeit Markt-Bericht")


def test_approved_sender_with_pdf_but_no_chartzeit_subject_is_ingested(env):
    data = pdf(env, "m.pdf", ["Analyse " * 60])
    FakeIMAP.mails = [build_mail("Ihr Wochenreport", APPROVED, "<b@x>", pdf_bytes=data)]
    report, _ = run()
    assert (report.new, report.documents_new) == (1, 1)
    assert report.skipped_total == 0


def test_approved_sender_without_pdf_or_topic_is_skipped_with_reason(env):
    FakeIMAP.mails = [build_mail("Werbung: Neues Depot", APPROVED, "<c@x>")]
    report, files = run()
    assert (report.matched, report.new, files) == (1, 0, [])
    assert report.skipped == {"approved sender, not research (no Chartzeit subject, no PDF)": 1}
    assert "1 matched, 0 new, 0 already ingested, 1 skipped (1 approved sender, not research" in report.line()


def test_search_covers_chartzeit_subject_and_approved_senders_with_since(env):
    run(days=7)
    crit = " ".join(FakeIMAP.last_search)
    assert 'SUBJECT "Chartzeit"' in crit
    assert f'FROM "{APPROVED}"' in crit and 'FROM "onvista.de"' in crit
    assert "SINCE " in crit and crit.startswith("OR ")
    run(days=7, all_matches=True)
    assert "SINCE" not in " ".join(FakeIMAP.last_search)


def test_report_counts_new_already_ingested_and_old(env):
    m_new = build_mail("Chartzeit Eilmeldung neu", APPROVED, "<n@x>", days_old=1)
    m_old = build_mail("Chartzeit Eilmeldung alt", APPROVED, "<o@x>", days_old=30)
    FakeIMAP.mails = [m_new, m_old]
    r1, _ = run()
    assert (r1.matched, r1.new, r1.already_ingested) == (2, 1, 0)
    assert r1.skipped == {"older than 7 days": 1}
    r2, files2 = run()
    assert (r2.matched, r2.new, r2.already_ingested, files2) == (2, 0, 1, [])
    r3, _ = run(days=60)  # backfill picks up the old one
    assert (r3.new, r3.already_ingested) == (1, 1)


def test_pdf_seen_but_not_stored_says_why(env):
    scan = pdf(env, "scan.pdf", ["", ""])
    FakeIMAP.mails = [build_mail("Chartzeit Markt-Bericht", APPROVED, "<s@x>", pdf_bytes=scan, pdf_name="Scan.pdf")]
    report, _ = run()
    assert (report.pdfs_seen, report.documents_new) == (1, 0)
    assert "no extractable text" in report.document_skips[0]["reason"]
    note = report.note()
    assert "1 PDF(s) seen, 0 newly stored" in note and "Scan" in note and "no extractable text" in note


def test_long_attachment_name_keeps_pdf_extension(env):
    long_name = ("Sehr langer Dateiname " * 6) + ".pdf"
    data = pdf(env, "l.pdf", ["Text " * 80])
    FakeIMAP.mails = [build_mail("Chartzeit Bericht", APPROVED, "<l@x>", pdf_bytes=data, pdf_name=long_name)]
    report, _ = run()
    assert report.documents_new == 1
    assert all(p.suffix == ".pdf" for p in (env / "inbox" / "attachments").iterdir())


def test_same_pdf_in_two_mails_is_stored_once(env):
    data = pdf(env, "m.pdf", ["Gleicher Inhalt " * 40])
    FakeIMAP.mails = [
        build_mail("Chartzeit A", APPROVED, "<1@x>", pdf_bytes=data),
        build_mail("Chartzeit B", APPROVED, "<2@x>", pdf_bytes=data),
    ]
    report, _ = run()
    assert (report.new, report.documents_new, report.documents_already_stored) == (2, 1, 1)
    assert len(list((env / "store").glob("*.txt"))) == 1


def test_weekly_issue_behaviour_unchanged(env):
    data = pdf(env, "w.pdf", ["DAX Ausblick Woche 50"])
    FakeIMAP.mails = [build_mail("Chartzeit: Neue Wochenausgabe verfügbar", APPROVED, "<w@x>", pdf_bytes=data)]
    _, files = run()
    md = files[0].read_text(encoding="utf-8")
    assert 'weekly_issue: "true"' in md and "## Wochenausgabe" in md and "DAX Ausblick Woche 50" in md


def test_status_record_names_documents_and_explains_zero(env):
    scan = pdf(env, "scan.pdf", [""])
    FakeIMAP.mails = [build_mail("Chartzeit Markt-Bericht", APPROVED, "<s@x>", pdf_bytes=scan, pdf_name="Scan.pdf")]
    mail_report, _ = run()
    inbox_report = DocumentRunReport(
        found=2, new=1, already_stored=0, skipped=[{"path": "x.pdf", "reason": "unreadable PDF"}]
    )
    now = datetime.now(timezone.utc)
    rec = fetch.build_status_record(
        end_time=now, start_time=now, success=True, exit_code=0,
        mail_report=mail_report, inbox_report=inbox_report,
    )
    assert rec["new_ingested"] == 1  # old key kept
    assert rec["documents_stored"] == 1 and rec["documents_skipped"] == 2
    assert rec["mail"]["pdfs_seen"] == 1 and rec["mail"]["documents_stored"] == 0
    assert "no extractable text" in rec["note"]
    assert rec["inbox_documents"]["skipped_by_reason"] == {"unreadable PDF": 1}
    # IMAP failed -> status says so instead of a silent zero
    failed = fetch.build_status_record(
        end_time=now, start_time=now, success=False, exit_code=1,
        mail_report=None, inbox_report=None, error="LoginError: bad",
    )
    assert "fetch did not run or failed" in failed["note"]


def test_main_no_mail_runs_inbox_and_writes_status(env):
    inbox = env / "inbox"
    (inbox / "attachments").mkdir(parents=True)
    make_pdf(inbox / "attachments" / "2026-11-29_Markt-Bericht.pdf", ["Seite " * 80])
    rc = fetch.main(["--no-mail"])
    assert rc == 0
    status = json.loads((env / "exports" / "email_fetch_status.json").read_text(encoding="utf-8"))
    assert status["documents_stored"] == 1 and status["inbox_documents"]["new"] == 1
    assert status["mail"] is None


def test_mail_outside_search_scope_is_never_downloaded_or_saved(env):
    """Server returned a private invoice mail (not Chartzeit, not approved): no download, no file."""
    data = pdf(env, "rg.pdf", ["Rechnung " * 60])
    FakeIMAP.mails = [build_mail("Ihre Rechnung", "billing@example.invalid", "<r@x>", pdf_bytes=data)]
    FakeIMAP.full_fetches = 0
    report, files = run()
    assert (report.matched, report.new, files) == (1, 0, [])
    assert report.skipped == {"not a Chartzeit subject and not an approved sender (server returned it)": 1}
    assert FakeIMAP.full_fetches == 0
    att_dir = env / "inbox" / "attachments"
    assert not att_dir.exists() or not any(att_dir.iterdir())
    assert not (env / "store").exists() or not any((env / "store").glob("*.txt"))


def test_skipped_approved_sender_mail_leaves_no_attachment(env):
    FakeIMAP.mails = [build_mail("Werbung", APPROVED, "<w2@x>")]
    # add a non-PDF attachment to an approved-sender promo mail
    msg = email.message_from_bytes(FakeIMAP.mails[0])
    from email.message import EmailMessage as EM
    em = EM()
    for k in ("Subject", "From", "Message-ID", "Date"):
        em[k] = msg[k]
    em.set_content("Promo")
    em.add_attachment(b"\xff\xd8jpegbytes", maintype="image", subtype="jpeg", filename="bild.jpg")
    FakeIMAP.mails = [em.as_bytes()]
    report, _ = run()
    assert report.new == 0 and report.skipped_total == 1
    att_dir = env / "inbox" / "attachments"
    assert not att_dir.exists() or not any(att_dir.iterdir())
