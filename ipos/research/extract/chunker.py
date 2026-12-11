"""Chunk a stored document by the report's own structure and classify every chunk (the router).

Deterministic, no network. One chunk = one heading's section. Heading rules (generalised from the Markt-Bericht golden set):
  ZUM <INDEX>:                         index chart analysis
  <NAME> (LONG|SHORT) | BASISWERT ...  open position page (new order under a WATCHLIST section)
  ALL-CAPS lines                       section headings, classified by keyword
  short title lines in prose sections  sub-headings
Unknown layouts (fewer than 3 headings in a PDF of 4+ pages) fall back to one chunk per page; markdown falls back to blocks.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import re

from ipos.research.extract.docs import StoredDoc


def norm(s: str) -> str:
    return " ".join(s.split())


def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


@dataclass
class Chunk:
    id: str
    title: str
    kind: str                 # macro | index | single_stock | sector | commodity_fx | event | education | advertising | other
    sub_kind: str
    start: int
    end: int
    pages: list[int]
    chars_by_page: dict[int, int]
    text: str
    extractors: list[str] = field(default_factory=list)   # subset of: regex, llm
    dropped_reason: str | None = None

    @property
    def actionable(self) -> bool:
        return self.dropped_reason is None


@dataclass
class Layout:
    chunks: list[Chunk]
    G: str                                  # whitespace-normalised body text, furniture removed
    page_offsets: dict[int, int]
    page_text: dict[int, str]
    furniture_chars: dict[int, int]
    strategy: str                           # "headings" | "pages" | "blocks"


_POS_HEAD = re.compile(r"^([A-ZÄÖÜ][A-ZÄÖÜ0-9 .&\-]+?)\s*\((LONG|SHORT)\)\s*\|\s*(?:BASISWERT|WKN)", re.I)
_INDEX_HEAD = re.compile(r"^ZUM ([A-ZÄÖÜ0-9&. \-]+):$")
_LEADER = re.compile(r"\.{5,}")
_LABELS = {"PRODUKTINFORMATIONEN", "HINWEIS", "QUELLE"}

# keyword on an ALL-CAPS heading -> (kind, sub_kind, extractors, dropped reason)
_SECTIONS = [
    (r"^INHALTSVERZEICHNIS", "other", "toc", [], "Table of contents; navigation only."),
    (r"^IMPRESSUM", "other", "legal", [], "Imprint."),
    (r"^(WICHTIGE INFORMATIONEN|RISIKOHINWEIS)", "other", "legal", [], "Legal boilerplate."),
    (r"^DISCLAIMER", "advertising", "disclaimer", [], "Legal boilerplate; the publisher calls the format an advertising message."),
    (r"^TIPPS ZUR", "advertising", "broker_referral", [], "Education plus broker referral advertising; no market claim."),
    (r"^OFFENLEGUNG", "other", "disclosure", ["regex"], None),
    (r"^GESCHLOSSENE POSITIONEN", "single_stock", "closed_positions", [], "No change statement or image-only table."),
    (r"^DEPOT AKTUELL", "single_stock", "depot_table_image", [], "Depot table is an image; needs OCR or vision, no text to dissect."),
    (r"^WATCHLIST", "single_stock", "watchlist_section", ["llm"], None),
    (r"^KOMMENTARE ZU", "single_stock", "positions_section", ["llm"], None),
    (r"^STATISTIK UND SAISONALIT", "index", "seasonality", ["llm"], None),
    (r"^DIE KOMMENDE WOCHE", "event", "calendar", ["regex", "llm"], None),
    (r"^SEKTOREN UND INDIZES", "sector", "sector_table", [], "Performance facts only: no forward claim; IPOS has no sector series."),
    (r"^CHART DER WOCHE", "sector", "chart_of_week", ["llm"], None),
]
_STUBS = re.compile(r"^(CHARTZEIT|MARKT|DIE M[ÄA]RKTE|ANLAGE)", re.I)
_END = ".!?:\"”“)"
_QUIET = {"toc", "legal", "disclaimer", "broker_referral", "disclosure"}


def _furniture(page_lines: dict[int, list[str]], npages: int) -> set[str]:
    if npages < 4:
        return set()
    count: Counter = Counter()
    for lines in page_lines.values():
        for t in {norm(x) for x in lines if x.strip()}:
            count[t] += 1
    thresh = max(3, int(0.4 * npages))
    return {t for t, n in count.items() if n >= thresh}


def _is_allcaps_heading(t: str) -> bool:
    letters = [c for c in t if c.isalpha()]
    if len(letters) < 8 or "|" in t or _LEADER.search(t):
        return False
    if t != t.upper() or len(t.split()) > 12 or len(t) > 90:
        return False
    words = t.split()
    if sum(1 for w in words if w.rstrip(":.,").replace("-", "").isalpha()) < 0.6 * len(words):
        return False
    return words[0].rstrip(":").upper() not in _LABELS and not t.startswith("[")


def build_layout(doc: StoredDoc) -> Layout:
    page_lines = {n: text.splitlines() for n, text in doc.pages}
    fur = _furniture(page_lines, len(doc.pages)) if doc.kind == "pdf" else set()
    lines: list[dict] = []          # kept lines with global offsets
    G_parts: list[str] = []
    pos = 0
    page_off, page_txt, fur_chars = {}, {}, {}
    for n, raw_lines in page_lines.items():
        kept, fc = [], 0
        for ln in raw_lines:
            t = norm(ln)
            if not t:
                continue
            if t in fur or (doc.kind == "pdf" and re.fullmatch(r"\d{1,3}", t)):
                fc += len(t)
                continue
            kept.append(t)
        fur_chars[n] = fc
        page_off[n] = pos + (1 if G_parts and kept else 0)
        for t in kept:
            if G_parts:
                pos += 1
            lines.append({"page": n, "text": t, "off": pos})
            G_parts.append(t)
            pos += len(t)
        page_txt[n] = " ".join(kept)
    G = " ".join(G_parts)

    heads = _find_headings(lines, doc)
    strategy = "headings"
    if doc.kind == "pdf" and len(doc.pages) >= 4 and len([h for h in heads if h["kind"] != "stub"]) < 3:
        heads, strategy = _page_heads(lines, doc), "pages"
    elif doc.kind != "pdf" and len(heads) < 2:
        heads, strategy = _block_heads(lines), "blocks"
    chunks = _cut(heads, lines, G, page_off, page_txt, doc, strategy)
    return Layout(chunks=chunks, G=G, page_offsets=page_off, page_text=page_txt, furniture_chars=fur_chars, strategy=strategy)


def _find_headings(lines: list[dict], doc: StoredDoc) -> list[dict]:
    heads: list[dict] = []
    section = None            # current all-caps section sub_kind
    medians: dict[int, int] = {}
    for n in {ln["page"] for ln in lines}:
        ls = sorted(len(x["text"]) for x in lines if x["page"] == n)
        medians[n] = ls[len(ls) // 2] if ls else 0
    for i, ln in enumerate(lines):
        t = ln["text"]
        if doc.kind != "pdf":
            m = re.match(r"^#{1,4}\s+(.+)$", t)
            if m:
                heads.append({"line": i, "title": m.group(1).strip(), "kind": "prose", "section": None})
            continue
        if _LEADER.search(t):
            continue
        m = _INDEX_HEAD.match(t)
        if m:
            heads.append({"line": i, "title": t, "kind": "index", "section": section})
            section = "index_section"
            continue
        m = _POS_HEAD.match(t)
        if m:
            heads.append({"line": i, "title": t, "kind": "position", "section": section})
            continue
        if _is_allcaps_heading(t):
            sec = next((s for s in _SECTIONS if re.match(s[0], t)), None)
            if sec is None and section in _QUIET and not _STUBS.match(t):
                continue
            if sec:
                section = sec[2]
                heads.append({"line": i, "title": t, "kind": "section", "section": section})
            elif _STUBS.match(t):
                section = None
                heads.append({"line": i, "title": t, "kind": "stub", "section": section})
            else:
                section = "prose_section"
                heads.append({"line": i, "title": t, "kind": "section", "section": section})
            continue
        if section in ("calendar", "seasonality", "prose_section", "chart_of_week", None) and _is_sub_heading(lines, i, medians):
            heads.append({"line": i, "title": t, "kind": "sub", "section": section})
    return heads


def _is_sub_heading(lines: list[dict], i: int, medians: dict[int, int]) -> bool:
    t = lines[i]["text"]
    if not (3 <= len(t) <= 70) or len(t.split()) > 9 or not t[0].isupper() or t[-1] in ",;:." or "|" in t:
        return False
    if t.startswith(("Quelle", "Hinweis", "[")) or re.match(r"^\d", t) or medians.get(lines[i]["page"], 0) < 80:
        return False
    if i + 1 >= len(lines) or len(lines[i + 1]["text"]) < 45 or lines[i + 1]["page"] != lines[i]["page"] and False:
        return False
    prev = lines[i - 1]["text"] if i else ""
    return (not prev) or prev[-1] in _END or _is_allcaps_heading(prev)


def _page_heads(lines: list[dict], doc: StoredDoc) -> list[dict]:
    firsts = {}
    for i, ln in enumerate(lines):
        firsts.setdefault(ln["page"], i)
    return [{"line": i, "title": f"Page {n}", "kind": "page", "section": None} for n, i in sorted(firsts.items())]


def _block_heads(lines: list[dict]) -> list[dict]:
    heads, size = [], 0
    for i, ln in enumerate(lines):
        if i == 0 or size >= 3500:
            heads.append({"line": i, "title": f"Block {len(heads) + 1}", "kind": "block", "section": None})
            size = 0
        size += len(ln["text"]) + 1
    return heads


def _classify(head: dict, text: str, doc: StoredDoc, section_ctx: str | None, pages: list[int]) -> tuple[str, str, list[str], str | None]:
    title = head["title"]
    k = head["kind"]
    if k == "index":
        return "index", "chart_analysis", ["regex", "llm"], None
    if k == "position":
        sub = "new_order" if section_ctx == "watchlist_section" else "open_position"
        return "single_stock", sub, ["regex", "llm"], None
    if k == "stub":
        if len(text) >= 300:
            return "macro", "prose", ["llm"], None
        return "other", "heading_stub", [], "Heading only; no body."
    if k in ("page", "block"):
        img = [p for p in pages if p in doc.image_only_pages]
        if img and len(text) < 300:
            return "other", "image_page", [], "Image-only page: no text to dissect."
        return "macro", "unclassified_layout", ["llm"], None
    for pat, kind, sub, ex, why in _SECTIONS:
        if re.match(pat, title):
            if sub in ("watchlist_section", "positions_section"):
                return kind, sub, ex, None
            return kind, sub, ex, why
    if section_ctx in ("calendar", "seasonality"):
        sub = section_ctx
        return ("event" if sub == "calendar" else "index"), sub, (["regex", "llm"] if sub == "calendar" else ["llm"]), None
    if section_ctx == "chart_of_week":
        return "sector", "chart_of_week", ["llm"], None
    return "macro", "prose", ["llm"], None


def _cut(heads: list[dict], lines: list[dict], G: str, page_off, page_txt, doc: StoredDoc, strategy: str) -> list[Chunk]:
    if not lines:
        return []
    if not heads or heads[0]["line"] > 0:
        heads = [{"line": 0, "title": "Preamble", "kind": "stub" if strategy == "headings" else "block", "section": None}] + heads
    raw = []
    for k, h in enumerate(heads):
        s = lines[h["line"]]["off"]
        e = lines[heads[k + 1]["line"]]["off"] if k + 1 < len(heads) else len(G)
        raw.append({"head": h, "start": s, "end": e})
    # merge a heading-only section into the position heading that follows it
    merged = []
    for k, r in enumerate(raw):
        body = G[r["start"]:r["end"]]
        nxt = raw[k + 1]["head"]["kind"] if k + 1 < len(raw) else None
        if r["head"]["kind"] == "section" and len(body) - len(r["head"]["title"]) < 40 and nxt == "position" \
                and re.match(r"^(WATCHLIST|KOMMENTARE ZU)", r["head"]["title"]):
            raw[k + 1]["start"] = r["start"]
            raw[k + 1]["section_title"] = r["head"]["title"]
            continue
        merged.append(r)
    chunks, section_ctx = [], None
    for k, r in enumerate(merged, 1):
        h = r["head"]
        text = G[r["start"]:r["end"]].strip()
        if h["kind"] == "section":
            section_ctx = h["section"]
        if h["kind"] == "position" and r.get("section_title"):
            section_ctx = next((s[2] for s in _SECTIONS if re.match(s[0], r["section_title"])), section_ctx)
        pages = [p for p in sorted(page_off) if page_off[p] < r["end"] and page_off[p] + len(page_txt[p]) > r["start"]
                 and G[max(r["start"], page_off[p]):min(r["end"], page_off[p] + len(page_txt[p]))].strip()]
        by_page = {p: len(G[max(r["start"], page_off[p]):min(r["end"], page_off[p] + len(page_txt[p]))].strip()) for p in pages}
        kind, sub, ex, why = _classify(h, text, doc, section_ctx, pages)
        if why is None and len(text) < 120 and sub not in ("new_order", "open_position", "chart_analysis"):
            ex, why = [], "Too short to carry a claim."
        title = h["title"] if not r.get("section_title") else f"{r['section_title']} / {h['title']}"
        chunks.append(Chunk(id=f"C{k:02d}", title=title, kind=kind, sub_kind=sub, start=r["start"], end=r["end"], pages=pages,
                            chars_by_page=by_page, text=text, extractors=[] if why else ex, dropped_reason=why))
    return chunks
