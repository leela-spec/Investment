"""The gate: nothing becomes a record unless code can find it in the document.

Per candidate: exact quote slice of the page text (whitespace-only matching), page grounding by `verify_pdf_quote` (PDF) or the
markdown line locator (text), <= 30 words, horizon/condition/confidence/magnitude numbers found in the chunk, every level `value_text`
found in its chunk and parsed by code, an instrument id (as printed) found in the chunk. Dates come from `dates.resolve_horizon`.
Rejected candidates are kept with the reason (rejected.json); they never become records.
"""

from __future__ import annotations

import re

from ipos.evidence.document_adapter import DocumentEvidence, DocumentPage, verify_pdf_quote
from ipos.research.extract.chunker import Chunk, Layout, nospace, norm
from ipos.research.extract.dates import resolve_horizon
from ipos.research.extract.docs import StoredDoc

INGESTED_FMT = "%Y-%m-%d"
DIRECTIONS = ("up", "down", "neutral", "relative")
EVENT_KEYS = [("US Nonfarm Payrolls", r"Arbeitsmarktbericht|Nonfarm|Payroll"), ("ISM Manufacturing PMI", r"ISM"),
              ("FOMC decision", r"Fed|FOMC|Notenbank")]


def parse_de_number(vt: str) -> float | None:
    nums = re.findall(r"\d[\d.\s,]*\d|\d", vt)
    if not nums:
        return None
    s = re.sub(r"\s+", "", nums[0])
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+(,\d+)?", s):
        return float(s.replace(",", "."))
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    return None


def resolve_quote(approx: str, pages: dict[int, str]) -> tuple[int, str]:
    """Exact substring of one page's whitespace-normalised text that equals `approx` ignoring whitespace; exactly one match."""
    target = nospace(approx)
    if not target:
        raise ValueError("empty quote")
    hits = []
    for p, text in pages.items():
        n = norm(text)
        idx = [i for i, ch in enumerate(n) if not ch.isspace()]
        ns = "".join(n[i] for i in idx)
        k = ns.find(target)
        while k >= 0:
            hits.append((p, n[idx[k]: idx[k + len(target) - 1] + 1]))
            k = ns.find(target, k + 1)
    if not hits:
        raise ValueError("quote not found in the chunk's pages")
    if len({h[1] for h in hits}) > 1 or len(hits) > 1:
        # the same passage repeated is fine only if identical text on one page; otherwise ambiguous
        if len({(h[0], h[1]) for h in hits}) > 1:
            raise ValueError(f"quote is ambiguous ({len(hits)} matches)")
    return hits[0]


def md_line(text: str, exact: str) -> int | None:
    """1-based line on which the whitespace-normalised quote starts (same rule as aggregate.py md_index)."""
    parts, starts, pos = [], [], 0
    for n, ln in enumerate(text.split("\n"), 1):
        t = norm(ln)
        if not t:
            continue
        if parts:
            pos += 1
        starts.append((pos, n))
        parts.append(t)
        pos += len(t)
    full = " ".join(parts)
    off = full.find(norm(exact))
    if off < 0:
        return None
    line = None
    for st, n in starts:
        if st <= off:
            line = n
    return line


def evidence(doc: StoredDoc) -> DocumentEvidence:
    return DocumentEvidence(source_path=doc.source_path, sha256=doc.sha256, pages=[DocumentPage(n, t) for n, t in doc.pages])


def link_event(entity: str, quote: str, exp: str | None, snapshot_events: dict[str, str]) -> str | None:
    if not exp:
        return None
    for name, pat in EVENT_KEYS:
        if snapshot_events.get(name) == exp and re.search(pat, entity + " " + quote):
            return name
    return None


def gate(cands: list[dict], layout: Layout, doc: StoredDoc, snapshot_events: dict[str, str], snapshot_ids: set[str],
         ingested_on: str, prefix: str | None = None) -> tuple[list[dict], list[dict], list[dict]]:
    """Returns (records, metas aligned with records, rejected)."""
    chunks = {c.id: c for c in layout.chunks}
    page_text = {n: t for n, t in doc.pages}
    ev_doc = evidence(doc) if doc.kind == "pdf" else None
    full_text = "\n".join(t for _, t in doc.pages)
    prefix = prefix or doc.id_prefix
    records, metas, rejected = [], [], []

    def reject(c: dict, why: str) -> None:
        rejected.append({"chunk": c.get("chunk"), "source": c.get("source"), "reason": why,
                         "candidate": {k: v for k, v in c.items() if k in ("ptype", "ht", "entity", "dir", "q", "hor", "cond", "mag", "levels")}})

    for c in cands:
        if c.get("reject"):
            reject(c, c["reject"])
            continue
        chunk: Chunk | None = chunks.get(c["chunk"])
        if chunk is None:
            reject(c, "unknown chunk")
            continue
        if c["dir"] not in DIRECTIONS:
            reject(c, f"bad direction {c['dir']!r}")
            continue
        try:
            page, exact = resolve_quote(c["q"], {p: page_text[p] for p in chunk.pages if p in page_text})
        except ValueError as ex:
            reject(c, f"quote: {ex}")
            continue
        words = len(exact.split())
        if words > 30:
            reject(c, f"quote has {words} words")
            continue
        loc = {"path": doc.source_path}
        if doc.kind == "pdf":
            try:
                g = verify_pdf_quote(ev_doc, exact)
            except ValueError as ex:
                reject(c, f"verify_pdf_quote: {ex}")
                continue
            if g.page_number != page:
                reject(c, f"page mismatch {g.page_number} vs {page}")
                continue
            loc.update({"page": page, "start_char": g.start_char, "end_char": g.end_char, "sha256": doc.sha256})
        else:
            line = md_line(full_text, exact)
            if line is None:
                reject(c, "markdown locator: quote not found as a line-start span")
                continue
            loc.update({"line": line})
        ctext = nospace(chunk.text)
        bad = [f for f in ("hor", "cond", "conf") if c.get(f) and nospace(c[f]) not in ctext]
        if bad:
            reject(c, f"{bad[0]} text not found in the chunk: {c[bad[0]]!r}")
            continue
        nums_bad = [t for t in re.findall(r"\d[\d.,]*\d|\d", c.get("mag") or "") if nospace(t) not in ctext]
        if nums_bad:
            reject(c, f"magnitude numbers not in the chunk: {nums_bad}")
            continue
        levels, lvl_bad = [], None
        for lv in c.get("levels") or []:
            src = chunks.get(lv.get("source_chunk") or chunk.id, chunk)
            vt = lv.get("value_text") or ""
            if not vt or nospace(vt) not in nospace(src.text):
                lvl_bad = f"level text not in chunk {src.id}: {vt!r}"
                break
            printed = vt
            vt = re.sub(r"(?<=\d)\s+(?=[.,]\d)|(?<=\d[.,])\s+(?=\d)", "", vt)   # PDF spacing inside a number: '2. 900' -> '2.900'
            val = parse_de_number(vt)
            if val is None:
                lvl_bad = f"level not parseable: {vt!r}"
                break
            levels.append({"kind": lv["kind"], "value": val, "value_text": vt, "unit": lv["unit"], "basis": lv.get("basis", "underlying"),
                           "in_quote": nospace(vt) in nospace(exact), "source_chunk": src.id})
            if printed != vt:
                levels[-1]["printed"] = printed                      # the PDF spacing as printed; value_text is whitespace-normalised
        if lvl_bad:
            reject(c, lvl_bad)
            continue
        inst = None
        ids = c.get("inst_ids") or {}
        if c.get("inst"):
            printed = [i for v in ids.values() for i in (v if isinstance(v, list) else [v])]
            if printed and not any(nospace(i).upper() in ctext.upper() for i in printed):
                reject(c, "no printed instrument id found in the chunk")
                continue
            inst = {"name": c["inst"], "ids_as_printed": ids}
        exp, note = resolve_horizon(c.get("hor"), doc.received_date) if c.get("hor") else (None, c.get("expnote") or "No horizon stated in the source.")
        if exp is None and c.get("hor"):
            note = c.get("expnote") or note
        elif exp is not None:
            if exp < ingested_on:
                note += " Before ingested_on: expired at ingest."
            elif exp == ingested_on:
                note += " Equals ingested_on: expires today."
        ev = link_event(c["entity"], exact, exp, snapshot_events) if c["ht"] == "dated_risk_event" else None
        for i in c.get("ind") or []:
            if i not in snapshot_ids:
                c["ind"] = [x for x in c["ind"] if x in snapshot_ids]
        rid = f"{prefix}-H{len(records) + 1}"
        rec = {
            "id": rid, "highlight_type": c["ht"], "entity": c["entity"], "direction": c["dir"], "magnitude": c.get("mag"),
            "horizon": c.get("hor"), "condition": c.get("cond"), "stated_confidence": c.get("conf"), "quote": exact, "locator": loc,
            "said_on": doc.received_date, "ingested_on": ingested_on, "expires_at": exp, "expiry_note": note if exp is None else note,
            "why_it_matters": c.get("why") or f"{c['entity']}: {c.get('ptype') or c['ht']} from the source.",
            "chunk_id": chunk.id, "proposed_type": c.get("ptype"), "type_fit": c.get("fit") or ("native" if not c.get("ptype") else "nearest"),
            "claim_by": c.get("by") or "author", "levels": levels, "instrument": inst,
            "level_basis": c.get("basis") or ("certificate_price_EUR" if any(l["basis"] == "certificate" for l in levels) else None),
            "extractor": c.get("source", "regex"),
        }
        if exp is not None:
            rec["expiry_note"] = note
        records.append(rec)
        metas.append({"cls": c.get("cls", "macro"), "ind": c.get("ind") or [], "cluster": c.get("cluster"), "ev": ev,
                      "known": c.get("inst")})
    return records, metas, rejected


def dedupe(cands: list[dict]) -> list[dict]:
    """Drop a candidate whose quote overlaps an already kept one on the same chunk. Events: the LLM version wins over the regex
    one; every other type: the regex version wins (code-built levels and tables are exact)."""
    def key(c):
        return nospace(c["q"])

    def overlap(a: str, b: str) -> bool:
        return bool(a and b and (a in b or b in a))

    def rank(c):
        prefer_llm = c["ht"] == "dated_risk_event"
        return 0 if (c.get("source") == "llm") == prefer_llm else 1

    ordered = sorted(cands, key=lambda c: rank(c))
    kept: list[dict] = []
    for c in ordered:
        same = [k for k in kept if k["chunk"] == c["chunk"] and overlap(key(c), key(k))]
        dup = [k for k in same if (k.get("ptype") == c.get("ptype") or k["ht"] == c["ht"])]
        if dup:
            better = [k for k in dup if k.get("source") != c.get("source") and len(c.get("levels") or []) > len(k.get("levels") or [])
                      and c["ht"] != "dated_risk_event"]
            for k in better:                       # the same passage with more levels found: keep the richer record
                kept.remove(k)
            if not better:
                continue
        kept.append(c)
    order = {id(c): i for i, c in enumerate(cands)}
    return sorted(kept, key=lambda c: order[id(c)])
