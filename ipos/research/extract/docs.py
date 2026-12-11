"""Stored research documents (data/research_documents/, written by ipos.evidence.document_store)."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import unicodedata

from ipos.config.load import REPO_ROOT

STORE = REPO_ROOT / "data" / "research_documents"
RECORDS_ROOT = REPO_ROOT / "data" / "private" / "machine-c" / "records"
PAGE_MARK = re.compile(r"^\[\[page (\d+)\]\]\s*$", re.M)


@dataclass
class StoredDoc:
    doc_id: str                    # stem of the meta file: <received>_<slug>_<sha12>
    sha256: str
    kind: str                      # "pdf" | "md" | "txt"
    source_path: str               # repo-relative path of the original (locator path)
    file_name: str
    received_date: str             # ISO
    pages: list[tuple[int, str]]   # (page number, text); text documents have one page numbered 1
    image_only_pages: list[int] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    @property
    def slug(self) -> str:
        return make_slug(self.file_name, self.received_date)

    @property
    def records_name(self) -> str:
        return f"{self.received_date}-{self.slug}"

    @property
    def id_prefix(self) -> str:
        return f"RX-{self.sha256[:6]}"


def make_slug(file_name: str, received: str = "") -> str:
    stem = Path(file_name).stem
    stem = re.sub(r"^\d{4}-?\d{2}-?\d{2}([_\- ]?\d{6})?[_\- ]*", "", stem)  # leading date (and time)
    stem = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return (slug or "document")[:48]


def split_pages(text: str) -> list[tuple[int, str]]:
    """Text with '[[page N]]' markers -> [(N, text)]; text without markers is one page."""
    marks = list(PAGE_MARK.finditer(text))
    if not marks:
        return [(1, text)]
    pages = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        pages.append((int(m.group(1)), text[m.end():end].lstrip("\n")))
    return pages


def _load_index(store: Path) -> dict:
    f = store / "index.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def list_doc_ids(store: Path = STORE) -> list[str]:
    return sorted(Path(v["meta_file"]).name[: -len(".meta.json")] for v in _load_index(store).values())


def load_document(ref: str, store: Path = STORE, root: Path = REPO_ROOT) -> StoredDoc:
    """ref: doc id (meta file stem), a sha256 prefix (>= 8 hex), or a text/meta file name."""
    ref = Path(ref).name
    for suffix in (".meta.json", ".txt"):
        if ref.endswith(suffix):
            ref = ref[: -len(suffix)]
    ids = list_doc_ids(store)
    hits = [i for i in ids if i == ref] or [i for i in ids if i.endswith("_" + ref[:12]) and len(ref) >= 8] or \
           [i for i in ids if ref and ref in i]
    if len(hits) != 1:
        raise LookupError(f"document reference {ref!r} matches {len(hits)} stored documents")
    meta = json.loads((store / f"{hits[0]}.meta.json").read_text(encoding="utf-8"))
    text_path = store / f"{hits[0]}.txt"
    pages = split_pages(text_path.read_text(encoding="utf-8"))
    return StoredDoc(doc_id=hits[0], sha256=meta["sha256"], kind=meta["kind"], source_path=meta["source_path"],
                     file_name=meta["file_name"], received_date=meta["received_date"], pages=pages,
                     image_only_pages=list(meta.get("image_only_pages") or []), meta=meta)


def records_dir_for(doc: StoredDoc, records_root: Path = RECORDS_ROOT) -> Path:
    return records_root / doc.records_name


ROUTE_FOLDERS = [REPO_ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R1",
                 REPO_ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R2",
                 REPO_ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "R3"]


def processed_sources(records_root: Path = RECORDS_ROOT, route_folders: list[Path] | None = None) -> dict[str, str]:
    """Documents that already have records, whatever folder name they live under.
    key = source path or sha256 -> folder name. Read from each folder's highlights.json locators (path, sha256) and from
    extraction.json `source_doc`. Covers the hand-built route folders (R1, R2, R3) and the first-pass and v2 Markt-Bericht folders."""
    folders = list(ROUTE_FOLDERS if route_folders is None else route_folders)
    folders += sorted(p for p in records_root.glob("*") if p.is_dir())
    out: dict[str, str] = {}
    for f in folders:
        hf, ef = f / "highlights.json", f / "extraction.json"
        if ef.exists():
            try:
                st = json.loads(ef.read_text(encoding="utf-8"))
            except ValueError:
                st = {}
            if st.get("status") in ("pending", "failed", "awaiting_llm", "partial"):
                continue                                  # an unfinished extraction does not count as processed
            src = st.get("source_doc") or {}
            for k in (src.get("sha256"), src.get("path")):
                if k:
                    out.setdefault(k, f.name)
        if hf.exists():
            try:
                recs = json.loads(hf.read_text(encoding="utf-8"))
            except ValueError:
                continue
            for r in recs:
                loc = r.get("locator") or {}
                for k in (loc.get("path"), loc.get("sha256")):
                    if k:
                        out.setdefault(k, f.name)
    return out


def extraction_state(doc: StoredDoc, records_root: Path = RECORDS_ROOT, processed: dict[str, str] | None = None) -> str:
    """'done' (records exist: own folder with highlights.json and no pending marker, or any folder whose records cite this document),
    'pending' (the marker says so) or 'none'."""
    folder = records_dir_for(doc, records_root)
    marker = folder / "extraction.json"
    if marker.exists():
        try:
            status = json.loads(marker.read_text(encoding="utf-8")).get("status")
        except ValueError:
            status = None
        if status in ("pending", "failed", "awaiting_llm", "partial"):
            return "pending"
    if (folder / "highlights.json").exists():
        return "done"
    done = processed_sources(records_root) if processed is None else processed
    if doc.sha256 in done or doc.source_path in done:
        return "done"
    return "none"


def pending_documents(store: Path = STORE, records_root: Path = RECORDS_ROOT) -> list[str]:
    out = []
    done = processed_sources(records_root)
    for doc_id in list_doc_ids(store):
        doc = load_document(doc_id, store)
        if extraction_state(doc, records_root, done) != "done":
            out.append(doc_id)
    return out
