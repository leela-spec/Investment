"""Research document store: every research document becomes stored, extracted text.

Inputs: PDF / markdown / text files in data/inbox/research/ (and attachments/), and
PDF attachments or mail bodies handed over by scripts/fetch_research_emails.py.

Output (git-ignored, under data/research_documents/):
  <received>_<slug>_<sha12>.txt        extracted text, pages marked "[[page N]]"
  <received>_<slug>_<sha12>.meta.json  path, sha256, kind, pages, chars, image-only pages, received date
  index.json                           sha256 -> stored file names (idempotency key)

Deterministic: no LLM, no network. This module creates NO register rows and NO WatchItems;
the stored document is the product, the extraction step reads it from here.
Every run returns a DocumentRunReport that names what was stored, what was already
stored and what was skipped with the reason: no silent zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from ipos.config.load import REPO_ROOT
from ipos.evidence.document_adapter import extract_pdf

DEFAULT_INBOX = REPO_ROOT / "data" / "inbox" / "research"
DEFAULT_STORE = REPO_ROOT / "data" / "research_documents"

PDF_SUFFIXES = (".pdf",)
TEXT_SUFFIXES = (".md", ".txt")
# Handled by the existing JSON/YAML drop path (ipos.evidence.ingest); not documents.
DROP_SUFFIXES = (".json", ".yaml", ".yml")
# Pages with fewer characters than this are reported as image-only / header-only pages.
LOW_TEXT_THRESHOLD = 300
# Folders inside the inbox that never hold documents: receipts, raw mail copies.
EXCLUDED_DIRS = (".ingested", "raw")


@dataclass
class DocumentRunReport:
    """What one run found, stored and skipped."""

    found: int = 0
    new: int = 0
    already_stored: int = 0
    skipped: list[dict[str, str]] = field(default_factory=list)
    stored: list[dict[str, Any]] = field(default_factory=list)

    @property
    def skipped_count(self) -> int:
        return len(self.skipped)

    def skipped_by_reason(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for item in self.skipped:
            out[item["reason"]] = out.get(item["reason"], 0) + 1
        return out

    def merge(self, other: "DocumentRunReport") -> None:
        self.found += other.found
        self.new += other.new
        self.already_stored += other.already_stored
        self.skipped.extend(other.skipped)
        self.stored.extend(other.stored)

    def summary(self) -> dict[str, Any]:
        return {
            "found": self.found,
            "new": self.new,
            "already_stored": self.already_stored,
            "skipped": self.skipped_count,
            "skipped_by_reason": self.skipped_by_reason(),
        }

    def line(self) -> str:
        text = (
            f"documents: {self.found} found, {self.new} stored, "
            f"{self.already_stored} already stored, {self.skipped_count} skipped"
        )
        if self.skipped:
            reasons = ", ".join(f"{n} {r}" for r, n in sorted(self.skipped_by_reason().items()))
            text += f" ({reasons})"
        return text


def _slug(name: str, max_length: int = 40) -> str:
    stem = Path(name).stem
    clean = re.sub(r"[^\w\-]+", "_", stem, flags=re.UNICODE).strip("_")
    return (clean or "document")[:max_length]


_DATE_PATTERNS = (
    re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)"),
    re.compile(r"(?<!\d)(\d{4})(\d{2})(\d{2})(?!\d)"),
)


def received_date_from_name(name: str) -> str | None:
    """Leading date in a file name (2026-11-29_x.pdf or 20261129_x.pdf), ISO format, else None."""
    for pat in _DATE_PATTERNS:
        m = pat.match(name) or pat.search(name[:20])
        if m:
            try:
                return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
            except ValueError:
                continue
    return None


def _received_date(path: Path, explicit: str | None, frontmatter_text: str = "") -> tuple[str, str]:
    """(ISO date, source of the date)."""
    if explicit:
        return explicit[:10], "mail_header"
    named = received_date_from_name(path.name)
    if named:
        return named, "file_name"
    m = re.search(r'^received_at:\s*"?(\d{4}-\d{2}-\d{2})', frontmatter_text, re.M)
    if m:
        return m.group(1), "frontmatter"
    return dt.datetime.fromtimestamp(path.stat().st_mtime).date().isoformat(), "file_mtime"


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _load_index(store: Path) -> dict[str, Any]:
    index_file = store / "index.json"
    if index_file.exists():
        try:
            return json.loads(index_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    return {}


def _save_index(store: Path, index: dict[str, Any]) -> None:
    store.mkdir(parents=True, exist_ok=True)
    tmp = store / "index.json.tmp"
    tmp.write_text(json.dumps(index, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(store / "index.json")


def _write_document(
    store: Path,
    index: dict[str, Any],
    *,
    sha256: str,
    source: Path,
    kind: str,
    text: str,
    received: str,
    received_from: str,
    pages: int | None,
    image_only_pages: list[int],
    page_chars: list[int] | None,
    origin: dict[str, Any] | None,
) -> dict[str, Any]:
    store.mkdir(parents=True, exist_ok=True)
    base = f"{received}_{_slug(source.name)}_{sha256[:12]}"
    txt_file = store / f"{base}.txt"
    meta_file = store / f"{base}.meta.json"
    meta: dict[str, Any] = {
        "source_path": _rel(source),
        "file_name": source.name,
        "sha256": sha256,
        "kind": kind,
        "pages": pages,
        "chars": len(text),
        "image_only_pages": image_only_pages,
        "low_text_threshold_chars": LOW_TEXT_THRESHOLD,
        "page_chars": page_chars,
        "received_date": received,
        "received_date_source": received_from,
        "stored_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "text_file": _rel(txt_file),
    }
    if origin:
        meta["origin"] = origin
    txt_file.write_text(text, encoding="utf-8")
    meta_file.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    index[sha256] = {"text_file": txt_file.name, "meta_file": meta_file.name, "source_path": meta["source_path"]}
    return meta


def store_document(
    path: Path,
    *,
    store_dir: Path | None = None,
    received: str | None = None,
    origin: dict[str, Any] | None = None,
    index: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Store one file. Returns (status, info); status is "new", "already_stored" or "skipped".

    info carries `meta` for new/already_stored, or `reason` for skipped.
    Pass `index` to batch many files into one index write (caller saves it);
    without it the index is loaded and saved here.
    """
    store = store_dir or DEFAULT_STORE
    own_index = index is None
    idx = _load_index(store) if own_index else index
    suffix = path.suffix.lower()

    try:
        raw = path.read_bytes()
    except OSError as exc:
        return "skipped", {"reason": f"unreadable file ({exc.__class__.__name__})"}
    if not raw.strip():
        return "skipped", {"reason": "empty file"}
    sha = hashlib.sha256(raw).hexdigest()

    if sha in idx:
        meta_file = store / idx[sha].get("meta_file", "")
        meta: dict[str, Any] = {}
        if meta_file.is_file():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except ValueError:
                meta = {}
        return "already_stored", {"meta": meta or {"sha256": sha, "source_path": idx[sha].get("source_path")}}

    if suffix in PDF_SUFFIXES:
        try:
            doc = extract_pdf(path)
        except Exception as exc:  # pypdf raises many types on damaged files
            return "skipped", {"reason": f"unreadable PDF ({exc.__class__.__name__})"}
        page_chars = [len(p.text.strip()) for p in doc.pages]
        total = sum(page_chars)
        if total == 0:
            return "skipped", {
                "reason": f"no extractable text (image-only PDF, {len(doc.pages)} pages)"
            }
        image_only = [p.page_number for p, n in zip(doc.pages, page_chars) if n < LOW_TEXT_THRESHOLD]
        text = "\n\n".join(f"[[page {p.page_number}]]\n{p.text.strip()}" for p in doc.pages)
        rec, rec_from = _received_date(path, received)
        meta = _write_document(
            store, idx, sha256=doc.sha256, source=path, kind="pdf", text=text,
            received=rec, received_from=rec_from, pages=len(doc.pages),
            image_only_pages=image_only, page_chars=page_chars, origin=origin,
        )
    elif suffix in TEXT_SUFFIXES:
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            return "skipped", {"reason": "empty file"}
        rec, rec_from = _received_date(path, received, text[:600])
        meta = _write_document(
            store, idx, sha256=sha, source=path, kind=suffix[1:], text=text,
            received=rec, received_from=rec_from, pages=None,
            image_only_pages=[], page_chars=None, origin=origin,
        )
    else:
        return "skipped", {"reason": f"unsupported type {suffix or '(none)'}"}

    if own_index:
        _save_index(store, idx)
    return "new", {"meta": meta}


def discover_documents(inbox_dir: Path | None = None) -> list[Path]:
    """PDF / md / txt files under the inbox (recursive), excluding receipts, raw mail and dotfiles.

    Unsupported types (anything but PDF/md/txt/json/yaml) are listed too, so the
    run can report them as skipped instead of ignoring them.
    """
    base = inbox_dir or DEFAULT_INBOX
    found: list[Path] = []
    if not base.exists():
        return found
    for p in base.glob("**/*"):
        if not p.is_file() or p.name.startswith("."):
            continue
        rel_parts = p.relative_to(base).parts[:-1]
        if any(part in EXCLUDED_DIRS or part.startswith(".") for part in rel_parts):
            continue
        if p.suffix.lower() in DROP_SUFFIXES:
            continue  # JSON/YAML drops belong to the existing drop path
        found.append(p)
    return sorted(found)


def ingest_inbox_documents(
    inbox_dir: Path | None = None, store_dir: Path | None = None
) -> DocumentRunReport:
    """Store every document in the inbox; idempotent by sha256."""
    store = store_dir or DEFAULT_STORE
    report = DocumentRunReport()
    index = _load_index(store)
    for path in discover_documents(inbox_dir):
        report.found += 1
        status, info = store_document(path, store_dir=store, index=index)
        if status == "new":
            report.new += 1
            report.stored.append(info["meta"])
        elif status == "already_stored":
            report.already_stored += 1
        else:
            report.skipped.append({"path": _rel(path), "reason": info["reason"]})
    if report.new:
        _save_index(store, index)
    return report


def format_report(report: DocumentRunReport) -> str:
    """Multi-line operator-readable report."""
    lines = [report.line()]
    for meta in report.stored:
        pages = f"{meta['pages']} pages, " if meta.get("pages") else ""
        low = meta.get("image_only_pages") or []
        low_txt = f", {len(low)} image-only/low-text pages {low}" if low else ""
        lines.append(
            f"  stored: {meta['file_name']} -> {meta['text_file']} "
            f"({pages}{meta['chars']} chars{low_txt}, received {meta['received_date']})"
        )
    for item in report.skipped:
        lines.append(f"  SKIPPED: {item['path']}: {item['reason']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(
        prog="python -m ipos.evidence.document_store",
        description="Store PDFs/markdown/text from the research inbox as extracted text documents.",
    )
    p.add_argument("--inbox", help="Inbox directory (default: data/inbox/research)")
    p.add_argument("--store", help="Store directory (default: data/research_documents)")
    args = p.parse_args(argv)
    report = ingest_inbox_documents(
        Path(args.inbox) if args.inbox else None, Path(args.store) if args.store else None
    )
    print(format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
