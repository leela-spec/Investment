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
from ipos.research.extract.prose import (SCHEMA, SYSTEM, ClaudeCliRunner, LlmUnavailable, build_prompt, extract_prose, item_to_candidate,
                                         make_batches)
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


def _regex_candidates(doc, layout) -> list[dict]:
    cands: list[dict] = []
    for c in layout.chunks:
        cands += run_regex(c, doc.received_date)
    return cands


def finalize(doc, layout, cands: list[dict], status: dict, *, folder: Path, ingested_on: str, llm_rejected: list[dict] | None = None,
             log=print) -> dict:
    """gate -> landings -> resolver -> files. Shared by the claude-CLI path and the agent path (--ingest-llm)."""
    snap_events, snap_ids = _snapshot()
    records, metas, rejected = gate(dedupe(cands), layout, doc, snap_events, snap_ids, ingested_on)
    rejected = (llm_rejected or []) + rejected
    landings = make_landings(records, metas)
    status.update({"source_doc": {"doc_id": doc.doc_id, "sha256": doc.sha256, "path": doc.source_path}, "ingested_on": ingested_on,
                   "doc_id": doc.doc_id, "sha256": doc.sha256})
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


def run_document(ref: str, *, store: Path = D.STORE, records_root: Path = D.RECORDS_ROOT, runner=None, use_llm: bool = True,
                 records_name: str | None = None, ingested_on: str | None = None, log=print, max_cost_usd: float = 3.0) -> dict:
    """Optional backend: the language step through `claude -p` (off by default; the default is agent mode, see prepare_document)."""
    t0 = time.time()
    doc = D.load_document(ref, store)
    ingested_on = ingested_on or dt.date.today().isoformat()
    layout = build_layout(doc)
    log(f"{doc.doc_id}: {len(doc.pages)} page(s), {len(layout.chunks)} chunks ({layout.strategy})")
    cands = _regex_candidates(doc, layout)
    n_regex = len(cands)
    status = {"status": "done", "reason": None, "language_step": {"mode": "none"}}
    llm_calls: list[dict] = []
    llm_rejected: list[dict] = []
    llm_chunks = [c for c in layout.chunks if "llm" in c.extractors]
    if llm_chunks and use_llm:
        runner = runner or ClaudeCliRunner()
        try:
            runner.preflight()
            lc, llm_rejected, llm_calls = extract_prose(llm_chunks, runner, doc.file_name, doc.received_date, log)
            read = {c.id for c in llm_chunks}
            cands = [c for c in cands if not (c.get("rule") == "event" and c["chunk"] in read)] + lc
            status["language_step"] = {"mode": "claude_cli", "model": getattr(runner, "model", None), "date": dt.date.today().isoformat()}
            spent = sum(c["cost_usd"] for c in llm_calls)
            if spent > max_cost_usd:
                log(f"warning: Sonnet spend ${spent:.2f} above the cap ${max_cost_usd:.2f}")
        except LlmUnavailable as ex:
            status = {"status": "pending", "reason": f"{ex.kind}: {ex.reason}", "language_step": {"mode": "claude_cli", "error": ex.kind}}
            log(f"extraction pending: {ex.reason}")
    elif llm_chunks:
        status = {"status": "pending", "reason": "llm disabled (--no-llm): prose chunks not read", "language_step": {"mode": "none"}}
    status.update({"seconds": round(time.time() - t0, 1), "regex_candidates": n_regex, "llm_calls": llm_calls,
                   "llm_cost_usd": round(sum(c["cost_usd"] for c in llm_calls), 4),
                   "llm_seconds": round(sum(c["seconds"] for c in llm_calls), 1), "llm_chunks": [c.id for c in llm_chunks]})
    folder = records_root / (records_name or doc.records_name)
    return finalize(doc, layout, cands, status, folder=folder, ingested_on=ingested_on, llm_rejected=llm_rejected, log=log)


# ------------------------------------------------------------------ agent mode (default): prepare -> language step by an agent -> ingest
def prepare_document(ref: str, *, store: Path = D.STORE, records_root: Path = D.RECORDS_ROOT, records_name: str | None = None,
                     ingested_on: str | None = None, log=print) -> dict:
    """Run the code extractors and write llm_tasks.json for the agent doing the language step.
    A document without prose chunks is finished right here (status done)."""
    t0 = time.time()
    doc = D.load_document(ref, store)
    ingested_on = ingested_on or dt.date.today().isoformat()
    layout = build_layout(doc)
    cands = _regex_candidates(doc, layout)
    llm_chunks = [c for c in layout.chunks if "llm" in c.extractors]
    folder = records_root / (records_name or doc.records_name)
    status = {"status": "done", "reason": None, "language_step": {"mode": "none"}, "seconds": round(time.time() - t0, 1),
              "regex_candidates": len(cands), "llm_chunks": [c.id for c in llm_chunks]}
    if not llm_chunks:
        return finalize(doc, layout, cands, status, folder=folder, ingested_on=ingested_on, log=log)
    tasks = {"doc_id": doc.doc_id, "sha256": doc.sha256, "records_name": folder.name, "issue_date": doc.received_date, "title": doc.file_name,
             "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
             "how_to": ("You are the language step. For every task, read `prompt` and answer with items that follow `schema`, "
                        "obeying `instructions` exactly (verbatim quotes, no invented numbers, no ISO dates). Write llm_results.json: "
                        '{"doc_id": <doc_id>, "language_step": {"agent": <name>, "session_id": <id>, "date": <YYYY-MM-DD>}, '
                        '"results": [{"task_id": <id>, "items": [ ... ]}]} then run: '
                        "scripts/run_research_extraction.py --ingest-llm <path of llm_results.json>"),
             "instructions": SYSTEM, "schema": SCHEMA,
             "tasks": [{"task_id": f"T{n}", "chunk_ids": [c.id for c in b], "prompt": build_prompt(b, doc.file_name, doc.received_date)}
                       for n, b in enumerate(make_batches(llm_chunks), 1)]}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "llm_tasks.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
    status = {"status": "awaiting_llm", "reason": f"{len(tasks['tasks'])} task(s) in llm_tasks.json wait for the language step",
              "language_step": {"mode": "agent", "state": "awaiting"}, "seconds": status["seconds"], "regex_candidates": len(cands),
              "llm_chunks": status["llm_chunks"], "ingested_on": ingested_on, "source_doc": {"doc_id": doc.doc_id, "sha256": doc.sha256, "path": doc.source_path}}
    (folder / "chunks.json").write_text(json.dumps(_chunks_json(doc, layout, [], [], status), ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "extraction.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"{doc.doc_id}: {len(layout.chunks)} chunks, {len(cands)} code candidates, {len(tasks['tasks'])} language task(s) -> {folder / 'llm_tasks.json'}")
    return {"doc": doc, "folder": folder, "status": status, "tasks": tasks, "layout": layout}


def ingest_llm(results_path: Path, *, store: Path = D.STORE, records_root: Path = D.RECORDS_ROOT, ingested_on: str | None = None,
               log=print) -> dict:
    """Read the agent's llm_results.json, run the same gate, resolver and writer as the CLI path."""
    results_path = Path(results_path)
    res = json.loads(results_path.read_text(encoding="utf-8"))
    folder = results_path.parent
    tasks_file = folder / "llm_tasks.json"
    if not tasks_file.exists():
        raise FileNotFoundError(f"{tasks_file} not found: put llm_results.json in the records folder that holds llm_tasks.json")
    tasks = json.loads(tasks_file.read_text(encoding="utf-8"))
    if res.get("doc_id") != tasks["doc_id"]:
        raise ValueError(f"llm_results.json doc_id {res.get('doc_id')!r} does not match llm_tasks.json {tasks['doc_id']!r}")
    step = res.get("language_step") or {}
    missing_step = [k for k in ("agent", "session_id", "date") if not step.get(k)]
    if missing_step:
        raise ValueError(f"language_step lacks {missing_step}: store who did the language step (agent, session_id, date)")
    doc = D.load_document(tasks["doc_id"], store)
    ingested_on = ingested_on or dt.date.today().isoformat()
    layout = build_layout(doc)
    by_id = {c.id: c for c in layout.chunks}
    cands = _regex_candidates(doc, layout)
    n_regex = len(cands)
    answered = {r.get("task_id"): r for r in res.get("results", [])}
    unknown = [t for t in answered if t not in {x["task_id"] for x in tasks["tasks"]}]
    rejected: list[dict] = [{"source": "llm", "reason": f"unknown task_id {t!r}", "candidate": None} for t in unknown]
    n_items = 0
    for t in tasks["tasks"]:
        r = answered.get(t["task_id"])
        for it in (r or {}).get("items", []):
            n_items += 1
            c, why = item_to_candidate(it, by_id)
            if c is None:
                rejected.append({"source": "llm", "reason": why, "candidate": it})
            else:
                cands.append(c)
    answered_chunks = {c for t in tasks["tasks"] if t["task_id"] in answered for c in t["chunk_ids"]}
    # code-built event candidates are only a fallback: where the language step read the chunk, its events replace them
    cands = [c for c in cands if not (c.get("rule") == "event" and c["chunk"] in answered_chunks)]
    missing = [t["task_id"] for t in tasks["tasks"] if t["task_id"] not in answered]
    status = {"status": "done" if not missing else "partial", "reason": None if not missing else f"no answer for task(s) {missing}",
              "language_step": {"mode": "agent", "agent": step["agent"], "session_id": step["session_id"], "date": step["date"],
                                **({"seconds": step["seconds"]} if "seconds" in step else {})},
              "regex_candidates": n_regex, "llm_items": n_items, "llm_chunks": sorted({c for t in tasks["tasks"] for c in t["chunk_ids"]}),
              "llm_tasks": len(tasks["tasks"])}
    return finalize(doc, layout, cands, status, folder=folder, ingested_on=ingested_on, llm_rejected=rejected, log=log)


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
