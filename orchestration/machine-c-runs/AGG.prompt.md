AGG: aggregate routes R1, R2, R3 into ONE owner page that shows where every piece of research lands, which machine reads it, and what is missing. Code computes every number. Stay within the turn cap.

## READ
1. Contract: /mnt/c/GitDev/Investment/orchestration/machine-c-runs/CONTRACT.md (whole file).
2. Route data: /mnt/c/GitDev/Investment/orchestration/machine-c-runs/runs-out/R1/, R2/, R3/ (highlights.json, landing.json; R<n>.md bottom lines only).
3. Pilot page for style and the computed rate numbers: /mnt/c/GitDev/Investment/orchestration/machine-c-runs/runs-out/RUN-04/build_panel.py and panel.html (reuse its approach; do not edit it).
4. Real values: /mnt/c/GitDev/Investment/data/exports/snapshots/2026-12-04/snapshot.json (macro sections only: indicators, modules, overall, regime, events, macro_portfolio_decision gating fields), /mnt/c/GitDev/Investment/configs/calendar.yaml.

## DO
1. `aggregate.py` (standard library): loads all three routes, validates them against the contract (field presence, enums, slot IDs), re-verifies every quote against its source (line or transcript segment; whitespace-normalised exact match), resolves every `numbers_needed` key from the snapshot (value, date, stale flag) or keeps "FEED MISSING", and writes `aggregate.json`: records, landings, verification, resolved numbers, and these counts: records per highlight type, landings per slot, per consumer, per status. Run it. Done when: aggregate.json exists and the script prints the counts.
2. `build_page.py` + `research_flow.html`: one self-contained page (inline CSS/SVG, light and dark, works at 375 px, no external resources). Sections:
   a) Header: one-line bottom line computed from the counts (e.g. "N records from 3 sources; X land somewhere today, Y need building").
   b) Flow diagram (inline SVG): 3 sources on the left -> their records (grouped by highlight type) -> slots grouped into Machine A, Machine B, Report -> Owner. Lines coloured by status (EXISTS green, UNUSED amber, BUILD red dashed). Readable at desktop width; the SVG may scroll sideways on phones.
   c) Landing matrix: rows = records (id, type, short claim), columns = slots that are used at least once; cells show status; row tooltip or small text shows lands_as and next_reader.
   d) "Dashboard view (proposed)": for each rates/growth/event record, one comparison block: source expects | market data shows (resolved number, date, STALE badge) | IPOS computes (module score / stance) | next event date. Put R1 (hike view) and R2 (no-hike survey) side by side where they talk about the same thing: this is the conflict view.
   e) "Portfolio (Machine B): today vs proposed": per sector or instrument record, what today's code does (B2/B3/B7 status) and the owner decision it needs.
   f) "What is missing": the BUILD and FEED MISSING items, de-duplicated across routes, ranked by how many records need them; each with the slot ID.
   g) "Records by source": cards per record with quote, verified badge, expiry.
   Every number on the page must come from aggregate.json; print its source key in small text.
3. `AGG.md`: bottom line (5 plain lines), the counts, verification failures, the ranked missing list, commands log.

## WRITE
Only /mnt/c/GitDev/Investment/orchestration/machine-c-runs/runs-out/AGG/ (create it). Everything else read-only.

## REPLY
One line: `AGG OK <records> records, <landings> landings, <verified>/<records> verified, page written` or `AGG PARTIAL <reason>`.
