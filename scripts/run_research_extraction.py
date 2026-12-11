r"""Machine C research extraction: stored document(s) -> records in data/private/machine-c/records/<date>-<slug>/ -> loader chain.

  .venv\Scripts\python.exe -I scripts\run_research_extraction.py --pending
  .venv\Scripts\python.exe -I scripts\run_research_extraction.py --document <id or sha prefix> [--records-name NAME] [--loader-out DIR]
  --no-llm        code extractors only; prose chunks stay unread and the document is marked 'extraction pending'
  --no-loader     skip aggregate.py / trace_page.py / build_page.py
Exit codes: 0 all done, 2 at least one document is 'extraction pending' (Sonnet unavailable, see extraction.json), 1 error.
Needs for the Sonnet step: the `claude` CLI signed in for the user who runs this (run `claude auth login` once in a normal PowerShell).
"""
import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ipos.research.extract import docs as D  # noqa: E402
from ipos.research.extract.pipeline import record_folders, run_document, run_loader  # noqa: E402
from ipos.research.extract.prose import ClaudeCliRunner  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", action="append", default=[], help="stored document id, sha256 prefix or file name (repeatable)")
    ap.add_argument("--pending", action="store_true", help="every stored document without a finished records folder")
    ap.add_argument("--list", action="store_true", help="list stored documents and their state, then exit")
    ap.add_argument("--dry-run", action="store_true", help="with --pending / --document: list what would be processed and why, change nothing")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--no-loader", action="store_true")
    ap.add_argument("--records-name", help="records folder name (single document only; default <date>-<slug>)")
    ap.add_argument("--records-root", type=Path, default=D.RECORDS_ROOT)
    ap.add_argument("--store", type=Path, default=D.STORE)
    ap.add_argument("--loader-out", type=Path, help="write the aggregate/page there instead of the shared AGG folder (proof runs)")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--max-cost-usd", type=float, default=3.0)
    ap.add_argument("--ingested-on", help="ISO date (default today)")
    a = ap.parse_args(argv)

    if a.list:
        for i in D.list_doc_ids(a.store):
            d = D.load_document(i, a.store)
            print(f"{D.extraction_state(d, a.records_root):8} {d.records_name:45} {i}")
        return 0
    ids = list(a.document)
    if a.pending:
        ids += [i for i in D.pending_documents(a.store, a.records_root) if i not in ids]
    if not ids:
        print("nothing to do (no --document and no pending documents)")
        return 0
    if a.records_name and len(ids) != 1:
        ap.error("--records-name needs exactly one document")
    if a.dry_run:
        for ref in ids:
            d = D.load_document(ref, a.store)
            print(f"would process {d.doc_id} -> {d.records_name} (state: {D.extraction_state(d, a.records_root)})")
        print(f"dry run: {len(ids)} document(s) would be processed")
        return 0
    runner = None if a.no_llm else ClaudeCliRunner(model=a.model, env_file=ROOT / ".env")
    today = a.ingested_on or dt.date.today().isoformat()
    pending, errors, last = 0, 0, None
    for ref in ids:
        try:
            res = run_document(ref, store=a.store, records_root=a.records_root, runner=runner, use_llm=not a.no_llm,
                               records_name=a.records_name, ingested_on=today, max_cost_usd=a.max_cost_usd)
        except Exception as ex:  # noqa: BLE001 - one bad document must not stop the batch
            print(f"ERROR {ref}: {type(ex).__name__}: {ex}")
            errors += 1
            continue
        last = res
        if res["status"]["status"] != "done":
            pending += 1
        if not a.no_loader:
            lr = run_loader(record_folders(a.records_root) if not a.records_name else
                            record_folders(a.records_root), res["folder"], today=today, out=a.loader_out)
            if any(v for k, v in lr.items() if not k.endswith("_error") and v):
                errors += 1
    return 1 if errors else (2 if pending else 0)


if __name__ == "__main__":
    sys.exit(main())
