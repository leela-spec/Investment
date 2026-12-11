---
type: Runbook
id: IPOS-MACHINE-C-EXTRACTION-RUNNER
title: "Research extraction runner: stored document to records"
status: current
as_of: 2026-12-11
---

# Research extraction runner

**Bottom line:** `scripts/run_research_extraction.py` turns each stored research document (`data/research_documents/`) into records in the v2 format (`data/private/machine-c/records/<date>-<slug>/`) and then runs the loader chain. Code does the chunking, the tables, the levels and every check; a Sonnet call (`claude -p`) only reads the prose chunks. If Sonnet is unavailable the document is marked **extraction pending**, the chunks and the code-built records are stored, and the next run retries it. Nothing is invented to fill the gap.

## Run

```powershell
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --pending          # every stored document without finished records
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --document 4ef87e016362 --records-name test-run --loader-out C:\temp\agg
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --list
```

Exit codes: 0 done, 2 at least one document pending (Sonnet unavailable; reason in `extraction.json`), 1 error. A scheduler sees 2 as a failure, which is intended: a signed-out CLI must not stay silent.

## Pipeline (package `ipos/research/extract/`)

| Step | Module | What it does |
|---|---|---|
| Load | `docs.py` | reads the store (text with `[[page N]]`, meta, `index.json`); pending = no records folder with `highlights.json`, or `extraction.json` status pending/failed |
| Chunk and route | `chunker.py` | letterhead lines removed by repetition; headings by rule (`ZUM <INDEX>:`, `<NAME> (LONG) \| BASISWERT`, ALL-CAPS sections, short title lines in prose sections); kind and extractors per chunk; legal, ads, TOC, image-only pages dropped with a reason; fallback to page chunks (PDF) or blocks (text) |
| Code extractors | `regex_extract.py` | index levels and trend lines, position pages (ids as printed, product table, levels, analyst targets), dated events, author-position disclosure |
| Sonnet | `prose.py` | batches of prose chunks (about 9.000 characters), `claude -p --model sonnet --tools "" --safe-mode`, JSON against a schema; the model copies quotes and phrases, never writes dates or numbers |
| Gate | `gate.py` | exact quote slice, `verify_pdf_quote` (PDF) or markdown line locator, 30 words, horizon/condition/magnitude found in the chunk, every level text found in the chunk and parsed by code, instrument id found in the chunk, dates by `dates.py`; failures go to `rejected.json` with the reason |
| Output | `pipeline.py`, `landing.py` | `highlights.json`, `landing.json`, `resolved.json` (instrument resolver, `ipos/research/resolve.py`), `chunks.json`, `rejected.json`, `extraction.json`; then `aggregate.py`, `trace_page.py`, `build_page.py` |

## Sonnet access: laptop today, server later

The extraction will run on a server, unattended. Interactive sign-in (`claude auth login`) is a laptop convenience only. Use a credential in the environment of the scheduled job:

- `CLAUDE_CODE_OAUTH_TOKEN`: long-lived token from `claude setup-token` (subscription), created once on any machine. The script also reads this key (and `ANTHROPIC_API_KEY`) from the git-ignored repo `.env`, only those two keys, and passes them to the `claude` subprocess through its environment; the value is never printed or put on a command line.
- `ANTHROPIC_API_KEY`: API billing; the runner then adds `--bare` (no CLAUDE.md, no hooks).
- Checked 2026-12-11 on the owner's laptop: `claude auth status` shows `loggedIn: false` (OAuth expired) in a clean environment and inside the desktop session, so a live Sonnet run did not happen. The same code path is covered by tests with a fake runner.

## Measured so far

- Code only (no Sonnet), Markt-Bericht: 42 chunks, 55 records, 0 rejected, 2,6 seconds; finds 42 of the 127 hand-built v2 records (index 15 of 25, single stock 20 of 40, event 6 of 17, macro 0 of 27, sector 0 of 17).
- Plumbing replay (a fake runner returns the golden prose records as if Sonnet had produced them; this tests the batching, mapping and gate, not Sonnet): 137 records, 0 rejected, 124 of 127 golden found, every kind covered; the loader chain accepts 155 of 155 records. The 3 misses sit in index chunks that carry no Sonnet call.
- Sonnet prompts for this document: 7 batches, 53.180 prompt characters in total. Cost and time of live calls: not measured.
