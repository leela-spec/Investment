---
type: Runbook
id: IPOS-MACHINE-C-EXTRACTION-RUNNER
title: "Research extraction runner: stored document to records"
status: current
as_of: 2026-12-11
---

# Research extraction runner

**Bottom line:** `scripts/run_research_extraction.py` turns each stored research document (`data/research_documents/`) into records in the v2 format (`data/private/machine-c/records/<date>-<slug>/`) and then runs the loader chain. Code does the chunking, the tables, the levels and every check. The language step (reading the prose chunks) is done by **an agent**: a Sonnet session started by the orchestrator. No Claude token and no `claude -p` from a scheduled task (owner ruling 2026-12-11). `--backend cli` keeps the `claude -p` route as an optional, off-by-default backend. Nothing is invented to fill a gap: a document waits as `awaiting_llm` (or `pending`) until the language step has run.

## Agent mode: what the orchestrator does when a new document arrives

1. The intake task stores the document; the scheduled job runs `scripts\run_research_extraction.py --pending`. Code extractors run and `<records folder>\llm_tasks.json` is written (status `awaiting_llm`; a document without prose chunks is finished at once).
2. The orchestrator starts a Sonnet agent with the records folder path. The agent reads `llm_tasks.json` (`instructions`, `schema`, one `prompt` per task) and writes `llm_results.json` beside it, with `language_step` = agent, session id, date. Quotes verbatim, no invented numbers, no ISO dates.
3. The agent (or the orchestrator) runs `scripts\run_research_extraction.py --ingest-llm <records folder>\llm_results.json`: same gate, resolver and loader chain; `extraction.json` stores who did the language step.
4. Failures stay visible: a rejected item goes to `rejected.json` with the reason; an unanswered task makes the status `partial` (still pending); a document is never published half-read as done.
5. Proof (Markt-Bericht, 2026-12-11): 7 tasks, 100 items written in 219 seconds by one agent, 142 records (44 from code, 98 from the language step), 0 rejected, 127 of 127 hand-built v2 records found, shared loader 295 of 295 verified.

## Run

```powershell
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --pending --dry-run   # what would run, and why
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --pending             # code step + llm_tasks.json for every unfinished document
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --ingest-llm <folder>\llm_results.json
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --document 4ef87e016362 --records-name test-run --loader-out C:\temp\agg
.venv\Scripts\python.exe -I scripts\run_research_extraction.py --backend cli --pending  # optional: language step through claude -p
```

Exit codes: 0 ok (including `awaiting_llm`), 2 a document is pending because the cli backend or `--no-llm` left prose unread, 1 error. A document counts as processed when any records folder cites it (path or sha256 in a locator, or `source_doc` in `extraction.json`), so the hand-built route folders (R1, R2, R3, first-pass and v2 Markt-Bericht) are not run again.

## Pipeline (package `ipos/research/extract/`)

| Step | Module | What it does |
|---|---|---|
| Load | `docs.py` | reads the store (text with `[[page N]]`, meta, `index.json`); pending = no records folder with `highlights.json`, or `extraction.json` status pending/failed |
| Chunk and route | `chunker.py` | letterhead lines removed by repetition; headings by rule (`ZUM <INDEX>:`, `<NAME> (LONG) \| BASISWERT`, ALL-CAPS sections, short title lines in prose sections); kind and extractors per chunk; legal, ads, TOC, image-only pages dropped with a reason; fallback to page chunks (PDF) or blocks (text) |
| Code extractors | `regex_extract.py` | index levels and trend lines, position pages (ids as printed, product table, levels, analyst targets), dated events, author-position disclosure |
| Sonnet | `prose.py` | batches of prose chunks (about 9.000 characters), `claude -p --model sonnet --tools "" --safe-mode`, JSON against a schema; the model copies quotes and phrases, never writes dates or numbers |
| Gate | `gate.py` | exact quote slice, `verify_pdf_quote` (PDF) or markdown line locator, 30 words, horizon/condition/magnitude found in the chunk, every level text found in the chunk and parsed by code, instrument id found in the chunk, dates by `dates.py`; failures go to `rejected.json` with the reason |
| Output | `pipeline.py`, `landing.py` | `highlights.json`, `landing.json`, `resolved.json` (instrument resolver, `ipos/research/resolve.py`), `chunks.json`, `rejected.json`, `extraction.json`; then `aggregate.py`, `trace_page.py`, `build_page.py` |

## Optional backend `--backend cli`: Sonnet access

Off by default. The extraction will run on a server, unattended; interactive sign-in (`claude auth login`) is a laptop convenience only. If this backend is ever used, give it a credential in the environment of the job:

- `CLAUDE_CODE_OAUTH_TOKEN`: long-lived token from `claude setup-token` (subscription), created once on any machine. The script also reads this key (and `ANTHROPIC_API_KEY`) from the git-ignored repo `.env`, only those two keys, and passes them to the `claude` subprocess through its environment; the value is never printed or put on a command line.
- `ANTHROPIC_API_KEY`: API billing; the runner then adds `--bare` (no CLAUDE.md, no hooks).
- Checked 2026-12-11 on the owner's laptop: `claude auth status` shows `loggedIn: false` (OAuth expired) in a clean environment and inside the desktop session, so a live Sonnet run did not happen. The same code path is covered by tests with a fake runner.

## Measured so far

- Code only, Markt-Bericht: 42 chunks, 55 records, 0 rejected, 2,6 seconds; finds 42 of the 127 hand-built v2 records (macro and sector 0).
- Agent mode, Markt-Bericht (`records/2026-11-29-markt-bericht-agent`): 7 tasks over 31 chunks, 100 items written in 219 seconds, 142 records, 0 rejected. Against the hand-built v2 set: 127 found, 0 missed, 14 extra, every kind covered (event 17 found, index 25, macro 27, sector 17, single stock 40, other 1; all 8 proposed types). The shared loader (all record folders, owner page rebuilt) accepts 295 of 295 records. Caveat: the agent that did the language step also wrote the hand-built set, so this is not an independent measurement; a fresh agent will differ.
- Cost: the language step runs inside a Sonnet agent session of the orchestrator; no API spend is measured by the runner.
