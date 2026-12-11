---
type: Runbook
id: IPOS-MACHINE-C-DOCUMENT-INTAKE
title: "Research document intake: every mail, attachment and dropped file becomes stored text"
status: current
as_of: 2026-12-11
---

# Research document intake

Every research document that reaches IPOS becomes a text file the extraction step can read, and each run says what it took and what it skipped.

| Door | What happens |
|---|---|
| Drop a PDF, `.md` or `.txt` into `data/inbox/research/` or `attachments/` | `ipos/evidence/document_store.py` extracts the text (`extract_pdf`) and stores it. Runs every 30 minutes inside `scripts/fetch_research_emails.py`, and in `ipos-ingest-evidence`. |
| Mail with a PDF attachment | Any research mail (Chartzeit subject, or an approved sender in `configs/research_sources.yaml` with a PDF), not only weekly issues. The PDF text is stored; the mail `.md` gets `document_text_refs`. |

Store (git-ignored): `data/research_documents/`
- `<received>_<name>_<sha12>.txt` text, pages marked `[[page N]]`
- `<received>_<name>_<sha12>.meta.json` source path, sha256, kind, pages, chars, `image_only_pages` (under 300 chars), received date and where it came from
- `index.json` sha256 key: the same bytes are never stored twice

This step creates no register rows and no WatchItems. The stored document is the product.

Skips are named, never silent: `no extractable text (image-only PDF)`, `unreadable PDF`, `empty file`, `unsupported type .xlsx`. Mail skips: `older than N days`, `approved sender, not research (no Chartzeit subject, no PDF)`, fetch failures.

Report line (log and CLI): `N matched, N new, N already ingested, N skipped (reason)` plus `PDFs seen N: N stored as text, N already stored, N skipped`.
`data/exports/email_fetch_status.json` keeps its old keys and adds `mail`, `inbox_documents`, `documents_stored`, `documents_skipped` and `note` (a plain sentence when PDFs were seen but none stored).

Commands (normal PowerShell in `C:\GitDev\Investment`):

```powershell
# store what is already in the inbox, no mail connection
.venv\Scripts\python.exe -I -m ipos.evidence.document_store
# one live mail check (7 days)
.venv\Scripts\python.exe scripts\fetch_research_emails.py
# one-time backfill
.venv\Scripts\python.exe scripts\fetch_research_emails.py --days 60
```
