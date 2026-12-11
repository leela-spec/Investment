#!/usr/bin/env python3
"""Automated WEB.DE Research Email Ingestion (WF-07 / RI-01 / RI-04).

Connects to WEB.DE IMAP over SSL (Port 993), discovers approved research
emails (e.g., Onvista Chartzeit Trading-Ideen, Investment-Ideen, Marktbericht),
converts them into clean Markdown (.md) with structured frontmatter, extracts
attachments, and records receipts for zero-duplicate idempotency.

Governing Axioms:
1. Privacy First: Credentials are read exclusively from local .env; never logged or committed.
2. Idempotency: Duplicate runs never produce duplicate .md files (checked via Message-ID & SHA256).
3. Non-Destructive: Uses PEEK by default so email server state is unaffected unless instructed.
4. Clean Markdown: Preserves structured headings, analyst trade setups, bullet points, and links.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import email
from email.header import decode_header
from email.utils import parsedate_to_datetime
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

from bs4 import BeautifulSoup
from dotenv import load_dotenv

# Path resolutions
REPO_ROOT = Path(__file__).resolve().parent.parent
INBOX_DIR = REPO_ROOT / "data" / "inbox" / "research"
ATTACHMENTS_DIR = INBOX_DIR / "attachments"
RAW_EML_DIR = INBOX_DIR / "raw"
RECEIPTS_DIR = INBOX_DIR / ".ingested"
RECEIPT_FILE = RECEIPTS_DIR / "email_receipts.json"
LOGS_DIR = REPO_ROOT / "logs" / "email_fetch"
EXPORTS_DIR = REPO_ROOT / "data" / "exports"

DOCUMENT_STORE_DIR = REPO_ROOT / "data" / "research_documents"

LOGS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from ipos.evidence.document_store import (  # noqa: E402
    DocumentRunReport,
    format_report,
    ingest_inbox_documents,
    store_document,
)


def repo_rel(path: Path) -> str:
    """Repo-relative POSIX path; absolute POSIX path when outside the repo (tests, temp dirs)."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")

date_str = datetime.now().strftime("%Y-%m-%d")
LOG_FILE = LOGS_DIR / f"email_fetch_{date_str}.log"

# Rotate old logs (> 14 days)
try:
    existing_logs = sorted(LOGS_DIR.glob("email_fetch_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_log in existing_logs[14:]:
        old_log.unlink(missing_ok=True)
except Exception:
    pass

logger = logging.getLogger("ipos.email_fetcher")
logger.setLevel(logging.INFO)

# Formatter
log_formatter = logging.Formatter(
    fmt="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

# Stream handler (stdout)
stream_handler = logging.StreamHandler(sys.stdout)
stream_handler.setFormatter(log_formatter)
logger.addHandler(stream_handler)

# File handler (daily log)
file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
file_handler.setFormatter(log_formatter)
logger.addHandler(file_handler)


def decode_mime_header(header_value: Optional[str]) -> str:
    """Safely decode RFC 2047 MIME-encoded headers into a clean Unicode string."""
    if not header_value:
        return ""
    decoded_fragments: List[str] = []
    for part, enc in decode_header(header_value):
        if isinstance(part, bytes):
            # Fallback chain for German and international email headers
            text = None
            for test_enc in [enc, "utf-8", "iso-8859-1", "windows-1252"]:
                if not test_enc:
                    continue
                try:
                    text = part.decode(test_enc)
                    break
                except (UnicodeDecodeError, LookupError):
                    continue
            if text is None:
                text = part.decode("utf-8", errors="replace")
            decoded_fragments.append(text)
        else:
            decoded_fragments.append(str(part))
    return "".join(decoded_fragments).strip()


def safe_decode_payload(payload_bytes: bytes, charset: Optional[str]) -> str:
    """Decode raw email payload bytes into clean string trying multiple charsets."""
    for enc in [charset, "utf-8", "iso-8859-1", "windows-1252"]:
        if not enc:
            continue
        try:
            return payload_bytes.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return payload_bytes.decode("utf-8", errors="replace")


def sanitize_filename(name: str, max_length: int = 60) -> str:
    """Sanitize strings for Windows filenames (removes / \\ : * ? \" < > |)."""
    clean = re.sub(r'[\\/*?:"<>|]', "", name)
    clean = re.sub(r"\s+", "_", clean).strip("_")
    if not clean:
        clean = "research_item"
    return clean[:max_length]


def html_to_clean_markdown(html_content: str) -> Tuple[str, List[str]]:
    """Convert email HTML to clean readable Markdown and extract all embedded URLs."""
    soup = BeautifulSoup(html_content, "html.parser")
    urls: List[str] = []
    seen_urls: Set[str] = set()

    # Decompose scripts, styles, tracker pixels, and hidden boilerplates
    for tag in soup(["script", "style", "meta", "link", "noscript", "iframe"]):
        tag.decompose()

    # Convert hyperlinks
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        text = a.get_text(strip=True)
        if href and not href.startswith("mailto:") and not href.startswith("javascript:"):
            if href not in seen_urls:
                seen_urls.add(href)
                urls.append(href)
            if text:
                a.replace_with(f"[{text}]({href})")
            else:
                a.replace_with(f"[{href}]({href})")

    # Convert bold / strong
    for tag in ["b", "strong"]:
        for el in soup.find_all(tag):
            t = el.get_text(strip=True)
            if t:
                el.replace_with(f"**{t}**")

    # Convert headers
    for h in ["h1", "h2", "h3", "h4"]:
        level = "#" * int(h[1])
        for el in soup.find_all(h):
            t = el.get_text(strip=True)
            if t:
                el.replace_with(f"\n\n{level} {t}\n\n")

    # Convert lists
    for li in soup.find_all("li"):
        t = li.get_text(strip=True)
        if t:
            li.replace_with(f"\n- {t}")

    # Process paragraphs and line breaks
    for br in soup.find_all("br"):
        br.replace_with("\n")

    for p in soup.find_all("p"):
        t = p.get_text(strip=True)
        if t:
            p.replace_with(f"\n\n{t}\n\n")

    # Extract cleaned text
    lines = [line.strip() for line in soup.get_text().splitlines()]
    clean_lines: List[str] = []
    prev_blank = False
    for line in lines:
        if not line:
            if not prev_blank:
                clean_lines.append("")
                prev_blank = True
        else:
            clean_lines.append(line)
            prev_blank = False

    markdown_body = "\n".join(clean_lines).strip()
    return markdown_body, urls


def determine_classification_hint(subject: str, body: str) -> str:
    """Classify the research email into standard IPOS classification hints."""
    combined = (subject + " " + body[:1000]).lower()
    trade_triggers = [
        "transaktion", "neue position", "kauf", "verkauf", "nachkauf",
        "trade", "setup", "trading-idee", "investment-idee", "zielkurs",
        "stoppkurs", "stop-loss", "teilverkauf", "rollieren"
    ]
    if any(trigger in combined for trigger in trade_triggers):
        return "EMAIL_ANALYST_SIGNAL"
    return "EMAIL_RESEARCH"


def is_weekly_issue(subject: str) -> bool:
    """True for the Chartzeit weekly issue mail ('Neue Wochenausgabe')."""
    return "wochenausgabe" in subject.lower()


def extract_pdf_text(pdf_path: Path, max_chars: int = 200_000) -> str:
    """Deterministic text extraction from a PDF with pypdf (no LLM, no network)."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        text = "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
        return text.strip()[:max_chars]
    except Exception as e:
        logger.warning(f"PDF text extraction failed for {pdf_path.name}: {e}")
        return ""


def build_weekly_issue_fields(
    subject: str, attachment_paths: List[Path], body_md: str
) -> Tuple[Dict[str, str], str]:
    """Return (extra frontmatter, body) for weekly-issue mails.

    PDF attachment with text -> weekly_issue "true", extracted text leads the body.
    No usable attachment -> weekly_issue_link_only "true" plus the download link
    (never fetched: the issue sits behind the my-onvista login).
    Other mails pass through unchanged.
    """
    if not is_weekly_issue(subject):
        return {}, body_md
    for att in attachment_paths:
        if att.suffix.lower() == ".pdf":
            text = extract_pdf_text(att)
            if text:
                return (
                    {"weekly_issue": "true"},
                    f"## Wochenausgabe (Text aus {att.name})\n\n{text}\n\n---\n\n{body_md}",
                )
    link = re.search(r"\[Jetzt herunterladen\]\((https?://[^)\s]+)\)", body_md)
    fields = {"weekly_issue_link_only": "true"}
    if link:
        fields["weekly_issue_download_url"] = link.group(1)
    return fields, body_md


SOURCES_CONFIG = REPO_ROOT / "configs" / "research_sources.yaml"
SEARCH_SUBJECT = "Chartzeit"
_IMAP_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load_approved_senders(config_path: Path = SOURCES_CONFIG) -> List[str]:
    """Approved sender strings of the web_de_email sources in configs/research_sources.yaml."""
    try:
        import yaml
        data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except Exception as e:
        logger.warning(f"Could not read approved senders from {config_path}: {e}")
        return []
    senders: List[str] = []
    for src in data.get("sources", []) or []:
        if src.get("source_class") == "web_de_email":
            senders.extend(str(s).strip() for s in (src.get("approved_senders") or []) if str(s).strip())
    return list(dict.fromkeys(senders))


def sender_is_approved(from_header: str, approved: List[str]) -> bool:
    low = from_header.lower()
    return any(s.lower() in low for s in approved)


def subject_matches_topic(subject: str, config_path: Path = SOURCES_CONFIG) -> bool:
    """True when the subject contains an approved topic of a web_de_email source."""
    try:
        import yaml
        data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except Exception:
        return False
    low = subject.lower()
    for src in data.get("sources", []) or []:
        if src.get("source_class") == "web_de_email":
            if any(str(t).lower() in low for t in (src.get("approved_topics") or [])):
                return True
    return False


def build_imap_search(senders: List[str], since: Optional[datetime]) -> List[str]:
    """IMAP SEARCH criteria: (SUBJECT "Chartzeit" OR FROM approved sender) [AND SINCE date]."""
    terms = [("SUBJECT", SEARCH_SUBJECT)] + [("FROM", s) for s in senders]
    criteria: List[str] = []
    # IMAP OR is binary prefix: OR a OR b c means a OR (b OR c)
    for key, value in terms[:-1]:
        criteria += ["OR", key, f'"{value}"']
    criteria += [terms[-1][0], f'"{terms[-1][1]}"']
    if since is not None:
        criteria += ["SINCE", f"{since.day:02d}-{_IMAP_MONTHS[since.month - 1]}-{since.year}"]
    return criteria


def safe_attachment_name(name: str, max_stem: int = 60) -> str:
    """Sanitize an attachment name but never lose the extension (a long name must stay '.pdf')."""
    suffix = Path(name).suffix
    stem = sanitize_filename(Path(name).stem, max_length=max_stem)
    ext = re.sub(r"[^A-Za-z0-9.]", "", suffix)[:8]
    return f"{stem}{ext}"


def write_attachment(directory: Path, prefix: str, name: str, payload: bytes) -> Path:
    """Write an attachment; a same-name file with different bytes gets a sha suffix (no overwrite)."""
    path = directory / f"{prefix}_{safe_attachment_name(name)}"
    if path.exists() and path.read_bytes() != payload:
        digest = hashlib.sha256(payload).hexdigest()[:8]
        path = path.with_name(f"{path.stem}_{digest}{path.suffix}")
    if not path.exists():
        path.write_bytes(payload)
    return path


class FetchReport:
    """Counts of one mail run: matched, new, already ingested, skipped by reason, PDFs and documents."""

    def __init__(self) -> None:
        self.matched = 0
        self.new = 0
        self.already_ingested = 0
        self.skipped: Dict[str, int] = {}
        self.pdfs_seen = 0
        self.documents_new = 0
        self.documents_already_stored = 0
        self.document_skips: List[Dict[str, str]] = []

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1

    @property
    def skipped_total(self) -> int:
        return sum(self.skipped.values())

    def line(self) -> str:
        text = f"{self.matched} matched, {self.new} new, {self.already_ingested} already ingested, {self.skipped_total} skipped"
        if self.skipped:
            text += " (" + ", ".join(f"{n} {r}" for r, n in sorted(self.skipped.items())) + ")"
        return text

    def documents_line(self) -> str:
        text = (
            f"PDFs seen {self.pdfs_seen}: {self.documents_new} stored as text, "
            f"{self.documents_already_stored} already stored, {len(self.document_skips)} skipped"
        )
        if self.document_skips:
            text += " (" + "; ".join(f"{d['name']}: {d['reason']}" for d in self.document_skips) + ")"
        return text

    def note(self) -> str:
        """One sentence that explains a run that saw PDFs but stored none."""
        if self.pdfs_seen and not self.documents_new:
            if self.documents_already_stored and not self.document_skips:
                return f"{self.pdfs_seen} PDF(s) seen, all already stored"
            reasons = "; ".join(f"{d['name']}: {d['reason']}" for d in self.document_skips) or "see log"
            return f"{self.pdfs_seen} PDF(s) seen, 0 newly stored ({reasons})"
        if not self.matched:
            return "no mail matched the search"
        if not self.new:
            return "mails matched but none new: " + self.line()
        return ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "matched": self.matched,
            "new": self.new,
            "already_ingested": self.already_ingested,
            "skipped": self.skipped,
            "skipped_total": self.skipped_total,
            "pdfs_seen": self.pdfs_seen,
            "documents_stored": self.documents_new,
            "documents_already_stored": self.documents_already_stored,
            "documents_skipped": len(self.document_skips),
            "documents_skipped_detail": self.document_skips,
            "note": self.note(),
        }


def load_receipts() -> Dict[str, Any]:
    """Load the JSON receipt registry of previously ingested message IDs."""
    if RECEIPT_FILE.exists():
        try:
            return json.loads(RECEIPT_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Error reading receipt file {RECEIPT_FILE}: {e}")
            return {}
    return {}


def save_receipts(receipts: Dict[str, Any]) -> None:
    """Persist the JSON receipt registry idempotently."""
    RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = RECEIPT_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(receipts, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp_path.replace(RECEIPT_FILE)


class WebDeEmailFetcher:
    """Fetches research emails from WEB.DE and saves them as Markdown."""

    def __init__(
        self,
        username: Optional[str] = None,
        password: Optional[str] = None,
        server: str = "imap.web.de",
        port: int = 993,
        folder: str = "INBOX",
    ):
        load_dotenv(REPO_ROOT / ".env")
        self.username = username or os.getenv("WEBDE_USERNAME")
        self.password = password or os.getenv("WEBDE_PASSWORD")
        self.server = server
        self.port = port
        self.folder = folder

        if not self.username or not self.password:
            raise ValueError(
                "Missing WEBDE_USERNAME or WEBDE_PASSWORD in environment / .env file."
            )

        INBOX_DIR.mkdir(parents=True, exist_ok=True)
        ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)
        RAW_EML_DIR.mkdir(parents=True, exist_ok=True)
        RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)

    def fetch_research_emails(
        self,
        limit: Optional[int] = None,
        days_lookback: Optional[int] = None,
        all_matches: bool = False,
        mark_seen: bool = False,
    ) -> List[Path]:
        """Execute the fetch and conversion process."""
        import imaplib

        receipts = load_receipts()
        ingested_files: List[Path] = []
        report = self.report = FetchReport()

        logger.info(f"Connecting to {self.server}:{self.port} (SSL)...")
        mail = imaplib.IMAP4_SSL(self.server, self.port)
        try:
            res_code, _ = mail.login(self.username, self.password)
            if res_code != "OK":
                raise RuntimeError(f"IMAP login failed with code: {res_code}")
            logger.info("IMAP Login successful.")

            select_res, _ = mail.select(self.folder, readonly=not mark_seen)
            if select_res != "OK":
                raise RuntimeError(f"Failed to select folder {self.folder}")

            # Search: SUBJECT "Chartzeit" OR any approved sender (configs/research_sources.yaml),
            # narrowed server-side to the lookback window when one is given.
            approved = load_approved_senders()
            since = None
            if days_lookback is not None and not all_matches and limit is None:
                since = datetime.now(timezone.utc) - timedelta(days=days_lookback + 1)
            criteria = build_imap_search(approved, since)
            status, data = mail.search(None, *criteria)
            if status != "OK" or not data[0]:
                logger.info(f"Summary: {report.line()}")
                logger.info("No matching emails found.")
                return []

            message_ids = data[0].split()
            report.matched = len(message_ids)
            logger.info(
                f"Found {report.matched} matching emails (SUBJECT '{SEARCH_SUBJECT}' or "
                f"{len(approved)} approved senders"
                + (f", since {since.date()}" if since else "") + ")."
            )

            # Determine slice
            if not all_matches and limit is not None:
                target_ids = message_ids[-limit:]
            elif not all_matches and days_lookback is not None:
                # We can inspect dates
                target_ids = message_ids
            else:
                target_ids = message_ids

            if len(target_ids) < len(message_ids):
                for _ in range(len(message_ids) - len(target_ids)):
                    report.skip("beyond --limit")

            for mid in target_ids:
                # 1. Fetch headers first to check idempotency without downloading whole payload
                status, hdr_data = mail.fetch(
                    mid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE MESSAGE-ID)])"
                )
                if status != "OK" or not hdr_data:
                    report.skip("header fetch failed")
                    continue

                raw_header_part = hdr_data[0][1] if isinstance(hdr_data[0], tuple) else b""
                hdr_msg = email.message_from_bytes(raw_header_part)

                msg_id_header = hdr_msg.get("Message-ID", "").strip()
                subject_header = decode_mime_header(hdr_msg.get("Subject", ""))
                from_header = decode_mime_header(hdr_msg.get("From", ""))
                date_header = hdr_msg.get("Date", "")

                # Idempotency Key
                idempotency_key = msg_id_header or f"{from_header}_{date_header}_{subject_header}"
                sha_id = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()[:16]

                if sha_id in receipts or (msg_id_header and msg_id_header in receipts):
                    report.already_ingested += 1
                    continue

                # Parse date
                try:
                    dt_obj = parsedate_to_datetime(date_header)
                except Exception:
                    dt_obj = datetime.now(timezone.utc)

                # Check lookback filter if specified
                if days_lookback is not None and not all_matches:
                    age_days = (datetime.now(timezone.utc) - dt_obj.astimezone(timezone.utc)).total_seconds() / 86400.0
                    if age_days > days_lookback:
                        report.skip(f"older than {days_lookback} days")
                        continue

                # Admission: Chartzeit subject, or approved sender (checked again below for PDF/topic)
                subject_is_chartzeit = SEARCH_SUBJECT.lower() in subject_header.lower()
                approved_sender = sender_is_approved(from_header, approved)
                if not subject_is_chartzeit and not approved_sender:
                    # The server search can return more than asked (found 2026-12-11: private
                    # invoice PDFs). Never download or save such mail.
                    report.skip("not a Chartzeit subject and not an approved sender (server returned it)")
                    continue

                # 2. Fetch full message
                fetch_cmd = "(RFC822)" if mark_seen else "(BODY.PEEK[])"
                status, full_data = mail.fetch(mid, fetch_cmd)
                if status != "OK" or not full_data:
                    report.skip("message fetch failed")
                    continue

                raw_bytes = full_data[0][1] if isinstance(full_data[0], tuple) else b""
                msg = email.message_from_bytes(raw_bytes)

                # Extract bodies and attachments
                plain_text = ""
                html_text = ""
                attachment_refs: List[str] = []
                attachment_paths: List[Path] = []
                pending_attachments: List[Tuple[str, bytes]] = []  # written only after admission

                if msg.is_multipart():
                    for part in msg.walk():
                        content_type = part.get_content_type()
                        content_disposition = str(part.get("Content-Disposition", ""))
                        filename = part.get_filename()

                        if (
                            filename
                            or "attachment" in content_disposition.lower()
                            or content_type == "application/pdf"
                        ):
                            decoded_filename = decode_mime_header(filename) or f"attachment_{sha_id}"
                            if content_type == "application/pdf" and not Path(decoded_filename).suffix:
                                decoded_filename += ".pdf"
                            payload = part.get_payload(decode=True)
                            if payload:
                                pending_attachments.append((decoded_filename, payload))
                        elif content_type == "text/plain" and not plain_text:
                            payload = part.get_payload(decode=True)
                            if payload:
                                plain_text = safe_decode_payload(payload, part.get_content_charset())
                        elif content_type == "text/html" and not html_text:
                            payload = part.get_payload(decode=True)
                            if payload:
                                html_text = safe_decode_payload(payload, part.get_content_charset())
                else:
                    content_type = msg.get_content_type()
                    payload = msg.get_payload(decode=True)
                    if payload:
                        if content_type == "text/plain":
                            plain_text = safe_decode_payload(payload, msg.get_content_charset())
                        elif content_type == "text/html":
                            html_text = safe_decode_payload(payload, msg.get_content_charset())

                # Convert body
                if html_text:
                    body_md, extracted_urls = html_to_clean_markdown(html_text)
                elif plain_text:
                    body_md = plain_text
                    url_pattern = re.compile(r"https?://[^\s<>\"'()]+")
                    extracted_urls = list(dict.fromkeys(url_pattern.findall(plain_text)))
                else:
                    body_md = "(No body text extracted)"
                    extracted_urls = []

                # Admission: Chartzeit subject, or approved sender with a PDF or an approved topic
                has_pdf = any(Path(n).suffix.lower() == ".pdf" for n, _ in pending_attachments)
                if not subject_is_chartzeit and not (
                    approved_sender and (has_pdf or subject_matches_topic(subject_header))
                ):
                    report.skip("approved sender, not research (no Chartzeit subject, no PDF)")
                    continue

                # Admitted: now (and only now) save attachments to disk
                for att_name, att_payload in pending_attachments:
                    att_path = write_attachment(
                        ATTACHMENTS_DIR, dt_obj.strftime("%Y%m%d"), att_name, att_payload
                    )
                    attachment_refs.append(repo_rel(att_path))
                    attachment_paths.append(att_path)

                # Every PDF attachment becomes a stored text document (not only weekly issues)
                document_refs: List[str] = []
                for att in attachment_paths:
                    if att.suffix.lower() != ".pdf":
                        continue
                    report.pdfs_seen += 1
                    doc_status, doc_info = store_document(
                        att,
                        store_dir=DOCUMENT_STORE_DIR,
                        received=dt_obj.date().isoformat(),
                        origin={"mail_subject": subject_header, "mail_sender": from_header,
                                "message_id": msg_id_header},
                    )
                    if doc_status == "skipped":
                        report.document_skips.append({"name": att.name, "reason": doc_info["reason"]})
                        logger.warning(f"PDF not stored as text: {att.name}: {doc_info['reason']}")
                        continue
                    if doc_status == "new":
                        report.documents_new += 1
                    else:
                        report.documents_already_stored += 1
                    document_refs.append(doc_info["meta"].get("text_file", ""))

                # Weekly issue: extract PDF text, or tag link-only mails
                weekly_fields, body_md = build_weekly_issue_fields(subject_header, attachment_paths, body_md)

                # Preserve raw EML
                eml_filename = f"{dt_obj.strftime('%Y%m%d_%H%M%S')}_{sha_id}.eml"
                eml_path = RAW_EML_DIR / eml_filename
                eml_path.write_bytes(raw_bytes)

                # Classify
                classification_hint = (
                    "EMAIL_RESEARCH" if weekly_fields
                    else determine_classification_hint(subject_header, body_md)
                )
                received_iso = dt_obj.isoformat()
                ingested_iso = datetime.now(timezone.utc).isoformat()

                # Generate Markdown with Frontmatter
                target_slug = sanitize_filename(subject_header, max_length=40)
                md_filename = f"{dt_obj.strftime('%Y%m%d_%H%M%S')}_{target_slug}.md"
                md_path = INBOX_DIR / md_filename

                frontmatter = {
                    "event_id": f"webde_{sha_id}",
                    "source": "web_de_email",
                    "source_message_id": msg_id_header,
                    "sender": from_header,
                    "subject": subject_header,
                    "received_at": received_iso,
                    "classification_hint": classification_hint,
                    "ingested_at": ingested_iso,
                    "raw_eml": repo_rel(eml_path),
                    "attachment_refs": attachment_refs,
                    "document_text_refs": document_refs,
                    "urls": extracted_urls[:20],  # keep top 20 relevant URLs
                    **weekly_fields,
                }

                yaml_header = "---\n"
                for k, v in frontmatter.items():
                    if isinstance(v, list):
                        if not v:
                            yaml_header += f"{k}: []\n"
                        else:
                            yaml_header += f"{k}:\n"
                            for item in v:
                                yaml_header += f"  - \"{item}\"\n"
                    elif v is None:
                        yaml_header += f"{k}: null\n"
                    else:
                        yaml_header += f"{k}: \"{v}\"\n"
                yaml_header += "---\n\n"

                md_full_content = (
                    f"{yaml_header}"
                    f"# {subject_header}\n\n"
                    f"- **Datum:** {received_iso}\n"
                    f"- **Absender:** {from_header}\n"
                    f"- **Klassifizierung:** `{classification_hint}`\n"
                )
                if attachment_refs:
                    md_full_content += "- **Anhänge:**\n"
                    for att in attachment_refs:
                        md_full_content += f"  - [{Path(att).name}]({att})\n"
                md_full_content += f"\n---\n\n{body_md}\n"

                md_path.write_text(md_full_content, encoding="utf-8")
                ingested_files.append(md_path)

                # Record receipt
                receipts[sha_id] = {
                    "message_id": msg_id_header,
                    "subject": subject_header,
                    "received_at": received_iso,
                    "md_file": repo_rel(md_path),
                    "ingested_at": ingested_iso,
                }
                if msg_id_header:
                    receipts[msg_id_header] = sha_id

                report.new += 1
                logger.info(f"Ingested: [{classification_hint}] {subject_header} -> {md_path.name}")

            # Save updated receipts
            save_receipts(receipts)
            logger.info(f"Summary: {report.line()}.")
            logger.info(f"Documents: {report.documents_line()}.")

            self.bridge_to_register(ingested_files)

            return ingested_files

        finally:
            try:
                mail.logout()
            except Exception:
                pass


    def bridge_to_register(self, ingested_files: List[Path]) -> None:
        """Bridge emails to the ActionWatchRegister (as before this change)."""
        try:
            from ipos.evidence.email_adapter import EmailEvidenceAdapter
            adapter = EmailEvidenceAdapter()
            reg_items = adapter.process_all_emails()
            if reg_items:
                logger.info(f"Auto-registered {len(reg_items)} items into ActionWatchRegister.")
        except Exception as e:
            logger.warning(f"Could not adapt email research into ActionWatchRegister: {e}")


def build_status_record(
    *, end_time: datetime, start_time: datetime, success: bool, exit_code: int,
    mail_report: Optional[FetchReport], inbox_report: Optional[DocumentRunReport],
    error: str = "",
) -> Dict[str, Any]:
    """The email_fetch_status.json content: old keys kept, counts of stored and skipped documents added."""
    record: Dict[str, Any] = {
        "timestamp": end_time.isoformat(),
        "success": success,
        "exit_code": exit_code,
        "duration_seconds": round((end_time - start_time).total_seconds(), 2),
        "log_file": repo_rel(LOG_FILE),
        "new_ingested": mail_report.new if mail_report else 0,
    }
    if error:
        record["error"] = error
    if mail_report is not None:
        record["mail"] = mail_report.to_dict()
    else:
        record["mail"] = None
    if inbox_report is not None:
        record["inbox_documents"] = inbox_report.summary()
        record["inbox_documents"]["skipped_detail"] = inbox_report.skipped
    docs_stored = (mail_report.documents_new if mail_report else 0) + (inbox_report.new if inbox_report else 0)
    docs_skipped = (len(mail_report.document_skips) if mail_report else 0) + (
        inbox_report.skipped_count if inbox_report else 0
    )
    record["documents_stored"] = docs_stored
    record["documents_skipped"] = docs_skipped
    notes: List[str] = []
    if mail_report is not None and mail_report.note():
        notes.append("mail: " + mail_report.note())
    if mail_report is None:
        notes.append("mail: fetch did not run or failed" + (f" ({error})" if error else ""))
    if inbox_report is not None and inbox_report.skipped:
        notes.append("inbox: " + inbox_report.line())
    record["note"] = " | ".join(notes)
    return record


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch research emails from WEB.DE as Markdown.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of emails to fetch.")
    parser.add_argument("--days", type=int, default=None, help="Only fetch emails from the last N days (default 7).")
    parser.add_argument("--all", action="store_true", help="Fetch all historical matching emails.")
    parser.add_argument("--mark-seen", action="store_true", help="Mark fetched emails as seen on server.")
    parser.add_argument("--no-mail", action="store_true", help="Skip IMAP; only store documents already in the inbox.")
    args = parser.parse_args(argv)

    start_time = datetime.now(timezone.utc)
    success = False
    exit_code = 0
    mail_report: Optional[FetchReport] = None
    inbox_report: Optional[DocumentRunReport] = None
    error = ""

    if not args.no_mail:
        try:
            fetcher = WebDeEmailFetcher()
            days = args.days if (args.days or args.limit or args.all) else 7

            fetcher.fetch_research_emails(
                limit=args.limit,
                days_lookback=days if not args.all else None,
                all_matches=args.all,
                mark_seen=args.mark_seen,
            )
            mail_report = fetcher.report
            success = True
        except Exception as e:
            logger.exception(f"Fatal error during research email fetch: {e}")
            error = f"{e.__class__.__name__}: {e}"
            exit_code = 1
    else:
        success = True

    # Inbox drop: PDFs / markdown / text already in data/inbox/research (also runs if IMAP failed)
    try:
        inbox_report = ingest_inbox_documents(INBOX_DIR, DOCUMENT_STORE_DIR)
        for line in format_report(inbox_report).splitlines():
            (logger.warning if "SKIPPED" in line else logger.info)(f"Inbox {line}")
    except Exception as e:
        logger.exception(f"Inbox document storage failed: {e}")
        exit_code = exit_code or 1
        success = False
        error = error or f"inbox documents: {e.__class__.__name__}: {e}"

    status_record = build_status_record(
        end_time=datetime.now(timezone.utc), start_time=start_time, success=success,
        exit_code=exit_code, mail_report=mail_report, inbox_report=inbox_report, error=error,
    )
    try:
        (EXPORTS_DIR / "email_fetch_status.json").write_text(
            json.dumps(status_record, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception as e:
        logger.warning(f"Could not write status json: {e}")
    if status_record.get("note"):
        logger.info(f"Status: {status_record['note']}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
