---
type: TestRun
id: IPOS-MACHINE-C-TEST-MARKT-BERICHT
title: "Machine C end-to-end test with one real PDF (Chartzeit Markt-Bericht 2026-11-29)"
status: current
as_of: 2026-12-11
---

# Machine C test run: Chartzeit Markt-Bericht 2026-11-29

**Bottom line:** Arrival of the PDF works. Everything after it does not reach the operator: the existing ingest never sees a PDF, the dissect step is a hand-run stand-in (it works well), and the report, dashboard and research page show nothing from this document today. No code was patched; this measures today's pipeline. Input: `C:\Users\gehma\OneDrive\Desktop\2026-11-29_Markt-Bericht.pdf` (3,050,935 bytes, sha256 `4ef87e01...f38`), copied (not moved) to `data/inbox/research/attachments/` (git-ignored).

## Stage status

| Stage | Status | Evidence |
|---|---|---|
| 1 ARRIVE: copy into intake folder | WORKED | `cp -n` to `data/inbox/research/attachments/2026-11-29_Markt-Bericht.pdf`; `git check-ignore` confirms `/data/` ignored |
| 1 text extraction (`extract_pdf`, `document_adapter.py:34`) | WORKED, 1.75 s | 33 pages, 75,325 chars; text on 33/33 pages; pages 28 (279 chars) and 30 (227 chars) are header only (image pages); 128 embedded images, all charts unreadable |
| 1 mail-intake function (`fetch_research_emails.py:213 extract_pdf_text`) | WORKED, 1.06 s | 75,389 chars. But `build_weekly_issue_fields` (`:225`) extracts PDF text only if the subject contains "wochenausgabe" (`:208-210`); subject "Chartzeit Markt-Bericht 29.11.2026" gave body 16 chars, no PDF text |
| 2 EXISTING INGEST: discovery | BROKE | `discover_research_inbox()` on the real inbox returns 1 file (a Karakeep json), PDF found: False. Filter `ipos/evidence/ingest.py:105` accepts only .json/.yaml/.yml |
| 2 `ingest_all_pending_evidence(inbox_dir=scratch)` with the PDF | BROKE (silent) | `files_discovered 0, claims 0, watches 0, errors []`, 0.03 s; no warning that a PDF was ignored |
| 2 simulated mail path (weekly-issue subject + PDF, `EmailEvidenceAdapter` on scratch) | WORKED but worthless | 1 item `WATCH-CHARTZEIT-testmb00-MACRO`, topic `MACRO_MARKET_OUTLOOK`, rationale = letterhead and table-of-contents text (`email_adapter.py:114-128` takes the first 2 paragraphs). Real register hash unchanged |
| 3 DISSECT: 8 records, quote gate by code | WORKED (stand-in) | `verify_pdf_quote` page-grounds 8/8 after re-quote; first pass 2 of 8 dropped (25 %) |
| 3 number resolution (`aggregate.py resolve()`) | WORKED for 5 of 8 | see table; 3 records have only FEED MISSING |
| 3 full `aggregate.py --records <this folder>` | BROKE | `UnicodeDecodeError` at `aggregate.py:270 md_index`, called from `verify` `:327`: every non-segment locator is read as UTF-8 markdown; no PDF branch |
| 4 SHOW: report / dashboard / research page | NOT BUILT | see below |
| Contract PDF locator | NOT BUILT | `CONTRACT.md:36` defines only `line` and `segment_id`; I added `page`, `start_char`, `end_char`, `sha256` |

Timings: extract 1.75 s; quote verify plus record write 2.35 s whole script; ingest 0.03 s.

## Records (`data/private/machine-c/records/2026-11-29-markt-bericht/`, git-ignored)

Files: `highlights.json` (8 records, all contract fields present), `landing.json` (43 landings: 17 EXISTS, 3 UNUSED, 23 BUILD), `R-MB.md`.

| ID | Type | Claim in short | Quote ok | Page | Resolved by code / FEED MISSING |
|---|---|---|---|---|---|
| H1 | rates_path | Fed hike 25 bp on 9 Dec "nahezu sicher" | y | 4 | FOMC 2026-12-09, duration stance -0.44; FEED MISSING fresh DFF (stale), futures/OIS. Expired at ingest |
| H2 | rates_path | US 10y 4,93 Prozent, +8 bp (Fri 27 Nov) | y (re-quoted) | 4 | DGS10 5.08; +0.15 pp vs source, not same-day |
| H3 | rates_path | 2y yield 4,70 Prozent | y | 4 | FEED MISSING DGS2 |
| H4 | inflation | PCE 3,8 Prozent, core 3,3 | y | 3 | FEED MISSING PCE/CPI |
| H5 | growth_recession | Q3 GDP 4,3 Prozent annualised | y | 3 | growth stance +0.15, GrowthRisk 57.5 |
| H6 | sector_call | S&P 500 200-day line 7.354 | y | 8 | SPX 7297.07: -56.93 pts (-0.774 %) below |
| H7 | sector_call | Technology to lead, buy dips to early Dec | y (+condition y) | 8 | equity stance +0.42; FEED MISSING tech sector series |
| H8 | dated_risk_event | Govt funding ends 11 Dec | y (re-quoted) | 12 | FEED MISSING calendar entry; expires today |

Quote gate: 8 proposed, 2 dropped on first pass ("Pro zent", "Übe rgangsfinanzierung": PDF text splits words, my clean quotes were not verbatim), both re-quoted byte-exact and passed. An LLM extractor that repairs such splits will lose about a quarter of its records. All 8 `said_on` 2026-11-29, `ingested_on` 2026-12-11; expiry set only for H1 and H8 (stated day). Source text is untrusted; no instructions found in it. Analyst's own positions (pages 19-29) deliberately excluded.

## Stage 4: what the operator sees today from this document

- (a) Weekly report: nothing. `ipos/report/html.py:748` and `ipos/export/report.py:143` render only register rows; no route writes records into the register (the `A8`/`P_WATCH` landings are "EXISTS" as containers only). Best case via mail with the weekly-issue subject: one generic WATCH row with letterhead text and the mail file path as evidence. The `P_HIGHLIGHT` block does not exist. Indicators table and Events panel carry no source numbers.
- (b) Dashboard: nothing. `ipos/history/research.py:219,243` counts only top-level `*.md` and `*.json` in the inbox; run to scratch: 4 research items (3 e-mail, 1 document), PDF not counted. Panel P6 shows ids and dates only, never content.
- (c) Research page: nothing. `AGG/aggregate.py` and `build_page.py` read fixed or passed folders; no loader reads `data/private/machine-c/records/`; with `--records` pointed here it crashes (above).

## Breaks (path:line)

1. `ipos/evidence/ingest.py:105` PDF never discovered; silent zero result (no error row).
2. `scripts/fetch_research_emails.py:208-210,225-246` PDF text read only for "wochenausgabe" subjects; other PDF attachments are saved and ignored.
3. `ipos/evidence/email_adapter.py:114-128` thesis = first two paragraphs; with a PDF body it stores letterhead text as rationale.
4. `orchestration/machine-c-runs/runs-out/AGG/aggregate.py:270,327` no PDF locator branch; crash.
5. `orchestration/machine-c-runs/CONTRACT.md:36` no PDF locator form.
6. `ipos/evidence/document_adapter.py:49` whitespace-only matching; PDF word splits make verbatim quoting fragile.
7. Staleness: issue is 12 days old at ingest; the 9 Dec FOMC (H1) already passed, snapshot 2026-12-04 predates it; DFF stale.

## Three most valuable fixes for the operator

1. Make intake accept PDFs end to end: discover PDFs in `attachments/`, extract text for any research mail, and emit a visible "N PDF(s) ignored" line instead of a silent zero (breaks 1-3). Without this no later stage ever runs.
2. Add the PDF locator (`page`, `sha256`) to the contract and the loader/verifier (`verify_pdf_quote`), and point the loader at `data/private/machine-c/records/` (breaks 4-5). The 8 records here are ready to load.
3. Build the `P_HIGHLIGHT` block with expiry and FEED MISSING visible, and add the cheap feeds this document proves are missing: DGS2 (candidate already in `configs/registry_120.yaml:291`), a PCE/CPI series, and owner-dated calendar entries (11 Dec funding deadline).
