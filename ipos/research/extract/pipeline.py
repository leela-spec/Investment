"""Orchestration: stored document -> chunks -> candidates (code + Sonnet) -> gate -> records, landings, chunks.json -> loader chain."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from collections import Counter

from ipos.config.load import REPO_ROOT
from ipos.research.extract import docs as D
from ipos.research.extract.chunker import Layout, build_layout, nospace
from ipos.research.extract.gate import dedupe, gate
from ipos.research.extract.landing import known_flags, make_landings
from ipos.research.extract.prose import ClaudeCliRunner, LlmUnavailable, extract_prose
from ipos.research.extract.regex_extract import run_regex

AGG_DIR = REPO_ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "AGG"
PRIV_RUNS = REPO_ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out"
SNAP_ROOT = REPO_ROOT / "data" / "exports" / "snapshots"


def _snapshot() -> tuple[dict[str, str], set[str]]:
    snaps = sorted(SNAP_ROOT.glob("*/snapshot.json"))
    if not snaps:
        return {}, set()
    s = json.loads(snaps[-1].read_text(encoding="utf-8"))
    return {e["name"]: e["date"] for e in s.get("events", [])}, {i["id"] for i in s.get("indicators", [])}


def chunk_warnings(chunk) -> list[str]:
    """Date conflict inside one chunk: a valuation date in the table differs from the date in the commentary."""
    out = []
    table = re.findall(r"Bewertungstag\s+(\d{2}\.\d{2}\.\d{4})", chunk.text)
    text = re.findall(r"bis zum (\d{2}\.\d{2}\.\d{4})", chunk.text)
    if table and text and set(table) != set(text):
        out.append(f"date conflict: table valuation date {table[0]} vs text {text[0]}")
    if re.search(r"\b\w+ (?:könnte|kann) also um rund \d+ ?%\s*$", chunk.text) or re.search(r"um rund \d+ ?%\s+PRODUKTINFORMATIONEN", chunk.text):
        out.append("text appears cut off mid-sentence (page layout)")
    return out


def _chunks_json(doc, layout: Layout, records: list[dict], rejected: list[dict], status: dict) -> dict:
    by_chunk: dict[str, list[str]] = {}
    for r in records:
        by_chunk.setdefault(r["chunk_id"], []).append(r["id"])
    rej_by = Counter(x["chunk"] for x in rejected)
    chunks = []
    for c in layout.chunks:
        chunks.append({"id": c.id, "title": c.title, "kind": c.kind, "sub_kind": c.sub_kind, "actionable": c.actionable,
                       "extractors": c.extractors, "dropped_reason": c.dropped_reason, "pages": c.pages, "chars_by_page": c.chars_by_page,
                       "chars": len(c.text), "span": [c.start, c.end], "records": by_chunk.get(c.id, []),
                       "rejected": rej_by.get(c.id, 0), "warnings": chunk_warnings(c)})
    ledger = []
    for n, _ in doc.pages:
        cs = [c for c in layout.chunks if n in c.pages]
        ledger.append({"page": n, "body_chars": len(layout.page_text.get(n, "")), "furniture_chars": layout.furniture_chars.get(n, 0),
                       "image_only": n in doc.image_only_pages, "chunks": [c.id for c in cs],
                       "records": sum(1 for r in records if (r["locator"].get("page") or 1) == n)})
    act = [c for c in layout.chunks if c.actionable]
    instruments = {r["instrument"]["name"]: r["instrument"]["ids_as_printed"] for r in records if r["instrument"]}
    return {"document": {"doc_id": doc.doc_id, "path": doc.source_path, "sha256": doc.sha256, "pages": len(doc.pages), "kind": doc.kind,
                         "issue_date": doc.received_date, "body_chars": len(layout.G), "strategy": layout.strategy},
            "counts": {"chunks": len(layout.chunks), "actionable_chunks": len(act), "dropped_chunks": len(layout.chunks) - len(act),
                       "chunks_with_records": sum(1 for c in act if by_chunk.get(c.id)), "records": len(records),
                       "records_by_kind": dict(Counter(next(c.kind for c in layout.chunks if c.id == r["chunk_id"]) for r in records)),
                       "records_by_proposed_type": dict(Counter(r["proposed_type"] or "(native 7)" for r in records)),
                       "records_by_extractor": dict(Counter(r["extractor"] for r in records)), "rejected": len(rejected)},
            "status": status, "chunks": chunks, "page_ledger": ledger,
            "instruments": [{"name": n, "ids_as_printed": ids, "known_to_ipos": known_flags(n)} for n, ids in instruments.items()]}


def run_document(ref: str, *, store: Path = D.STORE, records_root: Path = D.RECORDS_ROOT, runner=None, use_llm: bool = True,
                 records_name: str | None = None, ingested_on: str | None = None, log=print, max_cost_usd: float = 3.0) -> dict:
    t0 = time.time()
    doc = D.load_document(ref, store)
    ingested_on = ingested_on or dt.date.today().isoformat()
    layout = build_layout(doc)
    snap_events, snap_ids = _snapshot()
    log(f"{doc.doc_id}: {len(doc.pages)} page(s), {len(layout.chunks)} chunks ({layout.strategy})")

    cands: list[dict] = []
    for c in layout.chunks:
        cands += run_regex(c, doc.received_date)
    n_regex = len(cands)

    status = {"status": "done", "reason": None}
    llm_calls: list[dict] = []
    llm_rejected: list[dict] = []
    llm_chunks = [c for c in layout.chunks if "llm" in c.extractors]
    if llm_chunks and use_llm:
        runner = runner or ClaudeCliRunner()
        try:
            runner.preflight()
            lc, llm_rejected, llm_calls = extract_prose(llm_chunks, runner, doc.file_name, doc.received_date, log)
            cands += lc
            spent = sum(c["cost_usd"] for c in llm_calls)
            if spent > max_cost_usd:
                log(f"warning: Sonnet spend ${spent:.2f} above the cap ${max_cost_usd:.2f}")
        except LlmUnavailable as ex:
            status = {"status": "pending", "reason": f"{ex.kind}: {ex.reason}"}
            log(f"extraction pending: {ex.reason}")
    elif llm_chunks:
        status = {"status": "pending", "reason": "llm disabled (--no-llm): prose chunks not read"}

    records, metas, rejected = gate(dedupe(cands), layout, doc, snap_events, snap_ids, ingested_on)
    rejected = llm_rejected + rejected
    landings = make_landings(records, metas)
    status.update({"source_doc": {"doc_id": doc.doc_id, "sha256": doc.sha256, "path": doc.source_path},
                   "ingested_on": ingested_on, "seconds": round(time.time() - t0, 1), "regex_candidates": n_regex,
                   "llm_calls": llm_calls, "llm_cost_usd": round(sum(c["cost_usd"] for c in llm_calls), 4),
                   "llm_seconds": round(sum(c["seconds"] for c in llm_calls), 1),
                   "llm_chunks": [c.id for c in llm_chunks], "doc_id": doc.doc_id, "sha256": doc.sha256})

    folder = records_root / (records_name or doc.records_name)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "highlights.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "landing.json").write_text(json.dumps(landings, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "rejected.json").write_text(json.dumps(rejected, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        from ipos.research.resolve import resolve_records
        resolved = resolve_records(records)
        (folder / "resolved.json").write_text(json.dumps(resolved, ensure_ascii=False, indent=2), encoding="utf-8")
        status["resolved_counts"] = resolved["counts"]
    except Exception as ex:  # noqa: BLE001 - the resolver is a reader aid; its failure must not lose the records
        status["resolved_error"] = f"{type(ex).__name__}: {ex}"
        log(f"warning: instrument resolver failed: {status['resolved_error']}")
    (folder / "chunks.json").write_text(json.dumps(_chunks_json(doc, layout, records, rejected, status), ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "extraction.json").write_text(json.dumps(status | {"records": len(records), "landings": len(landings), "rejected": len(rejected)},
                                                       ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"{doc.doc_id}: {len(records)} records, {len(landings)} landings, {len(rejected)} rejected, status {status['status']} -> {folder}")
    return {"doc": doc, "folder": folder, "status": status, "records": records, "rejected": rejected, "landings": landings, "layout": layout}


# ------------------------------------------------------------------ loader chain (CONTRACT.md, last section)
def record_folders(records_root: Path = D.RECORDS_ROOT) -> list[Path]:
    base = [AGG_DIR.parent / "R1", AGG_DIR.parent / "R2", PRIV_RUNS / "R3"]
    found = sorted(p for p in records_root.glob("*") if (p / "highlights.json").is_file() and (p / "landing.json").is_file())
    return [p for p in base if (p / "highlights.json").is_file()] + found


def run_loader(folders: list[Path], target: Path, *, today: str, out: Path | None = None, log=print) -> dict:
    """aggregate.py (all folders), trace_page.py (the new folder), build_page.py. Returns exit codes."""
    py = [sys.executable, "-I"]
    cmd = py + [str(AGG_DIR / "aggregate.py")]
    for f in folders:
        cmd += ["--records", str(f)]
    cmd += ["--today", today]
    if out:
        cmd += ["--out", str(out)]
    res = {}
    for name, c in (("aggregate", cmd),
                    ("trace", py + [str(AGG_DIR / "trace_page.py"), "--records", str(target)] + (["--aggregate", str(out / "aggregate.json")] if out else [])),
                    ("build_page", py + [str(AGG_DIR / "build_page.py")] + (["--in", str(out), "--out", str(out)] if out else []))):
        p = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(REPO_ROOT))
        res[name] = p.returncode
        tail = (p.stdout.strip().splitlines() or p.stderr.strip().splitlines() or [""])[-1]
        log(f"loader {name}: exit {p.returncode} {tail[:140]}")
        if p.returncode != 0:
            res[name + "_error"] = (p.stderr or p.stdout)[-600:]
            break
    return res
