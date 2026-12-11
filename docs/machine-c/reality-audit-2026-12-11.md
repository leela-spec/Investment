# Machine C audit, 2026-12-11 (read-only; no mail contents, codes or amounts below)

Bottom line: Machine C is a design plus a hand-launched 3-source demonstration. Not one line of `ipos/` or `scripts/` reads a highlight record (`grep -rniE "highlight_type|P_HIGHLIGHT|highlights\.json" ipos scripts tests configs` returned 0 hits). The only research the operator sees in the weekly run is the old Action/Watch register panel: 7 notes, of which 2 are year-old trade ideas and 4 are demo/test notes. The handover's counts all reproduce; its "16 records with a working landing" does not mean what it sounds like (see C1).

## A. What the operator can open RIGHT NOW

| Path | Modified | Shows | Real or demo |
|---|---|---|---|
| `data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/research_flow.html` (178 KB, offline, 0 scripts, 0 external refs) | 2026-12-10 22:23 | Flow, landing matrix 18 records x 21 slots, policy-rate conflict view, "Dashboard view (proposed)", Machine B today vs proposed, ranked gaps | Quotes and numbers are real: I re-checked 18/18 quotes against the 3 source files and 18/26 resolved numbers directly against `data/exports/snapshots/2026-12-04/snapshot.json` (the other 8 are modules/events; I re-read them with the right keys, all equal). The "proposed" views are mock-ups. Records were extracted once by Goose (LLM), not by a recurring job. |
| `orchestration/machine-c-runs/runs-out/RUN-04/panel.html` | 2026-12-10 19:48 | Pilot panel, 5 records from one article, "proposed, not live" | real numbers, pilot |
| `data/private/machine-c/docs/machine-c/overview.html` | 2026-12-10 16:11 | Guide page rendered from a spec | design text only |
| `data/exports/latest.html` = `snapshots/2026-12-04/report.html` | 2026-12-05 09:54 | Weekly report; panel "Active Research Theses & Watch Register" (report.md:186) lists 7 items | 2 real ACTION notes from one newsletter (received 2025-11-27 and 2025-12-03), 1 WATCH from the 2025-12-07 weekly-issue announcement (no research content), 3 hand-made IMF WATCH notes (2026-09-26), 1 fixture note (2026-09-29) |
| `data/exports/machine-a/dashboard.html` (8.4 MB, 2026-12-11 11:11) panel P6 | | counts of research items arriving/open by week (metadata only, `ipos/history/research.py`) | real counts (7 open), no highlight content |

Evidence commands: quote check = my read-only python (normalised substring of each `quote` in the source named by `locator.path`) gave `R1 5/5, R2 7/7, R3 6/6`. Recount of landings from the three `landing.json`: 90 = EXISTS 38 / UNUSED 3 / BUILD 49, 21 slots, 28 landings carry 20 distinct decisions; expiry 8 expired / 10 no date / 0 active. All equal `aggregate.json counts`. Latest weekly run: `data/exports/automation_status.json` last_run 2026-12-05T08:54Z, OK, no AI narration in that snapshot (`'interpretation' in snapshot` = False).

## B. Chain table

| Link | Status | Evidence |
|---|---|---|
| Arrive: WEB.DE e-mail (30-min task) | WORKING as a poller, delivers nothing | `logs/email_fetch/email_fetch_2026-12-11.log`: runs at 17:30, 18:00, 18:30, "Found 548 matching ... 0 new ... 548 skipped". Every day 2026-11-28 to 2026-12-11 sums to 0 ingested. `data/exports/email_fetch_status.json` 2026-12-11T17:30Z success, new_ingested 0 |
| Arrive: what ever came in | 3 mails total, received 2025-11-27/12-03/12-07, ingested 2026-11-05 | `data/inbox/research/.ingested/email_receipts.json` (3 mail receipts). 545 of 548 matching mails were never ingested (lookback 7 days, `scripts/fetch_research_emails.py:562,377-379`); their content is unknown (inference: older newsletter issues) |
| Arrive: other routes (Karakeep drop, transcripts, `Sources/`) | MANUAL / fixture only | 1 Karakeep fixture drop (2026-09-29); `Sources/` articles and 8 transcripts are not read by code (RUN-01 inventory 13 of 23 never read) |
| Arrive: `research_sources.yaml` enforced | MISSING | only 1 source entry (WEB.DE chartzeit); `fetch_research_emails.py:325` searches subject word only; `approved_senders`/`approved_topics` unused by the fetcher |
| Dissect: highlight extraction (LLM) | DESIGN-ONLY (demo ran once via Goose) | `orchestration/machine-c-runs/runs-out/R1,R2` + private `R3`: 18 records; no recurring job, no code in `ipos/` |
| Dissect: quote check, number resolve | BUILT, one-off scripts | `runs-out/AGG/aggregate.py` (hard-codes snapshot `2026-12-04` at :16 and TODAY 2026-12-10 at :19; reads R3 from the old path so it fails until R3 is copied back); `RUN-04/verify_quotes.py` |
| Dissect: today's real dissector | WORKING but crude | `ipos/evidence/email_adapter.py` regex trade box -> 1 register note per mail; one note per mail with raw instrument label (:226-229), stop price in `target_threshold` (:258) |
| Present: owner page | WORKING (static, hand-built from a one-off aggregate) | A above. Not produced by any scheduled step |
| Present: weekly report | WORKING for old register only | `ipos/export/report.py:143-153`, `ipos/report/html.py:748`; `P_HIGHLIGHT` does not exist (0 hits in `latest.html`) |
| Land: Machine A A8 (snapshot copy), A11 (narration) | WORKING for register notes only | `ipos/export/snapshot.py:430-441`; `ipos/ai/bundle.py:86-100` puts the whole snapshot (incl. register text) in the prompt |
| Land: A1 threshold | BUILT-BROKEN (container, no reader) | fields `ipos/evidence/schemas.py:70-71`; `grep target_threshold ipos scripts` shows only writers (`email_adapter.py:258,285`, `ingest.py:266,302`, `register.py:110`) |
| Land: A2, A3, A4, A6, A10, P_HIGHLIGHT, B5, B8 | MISSING (design only) | `register.py:151 transition_status` has no production caller; `ipos/forecast.py:91` scores IPOS's own tilts only |
| Land: A7 (contradiction rule) | BUILT mechanism, helper MISSING | `ipos/aggregate/contradictions.py:31` whitelist has no register function |
| Land: A9 calendar | WORKING, stale | `configs/calendar.yaml:35-38` FOMC list ends 2026-12-09; no earnings dates |
| Land: Machine B B2/B3/B7 | WORKING but fires for none of today's notes | `ipos/portfolio/decision.py:147-161,213-218,269-295,352-356`; I replayed the keyword mapper on the 7 register items: 0 of the 2 ACTION notes map to a sector (1 WATCH does, but only OPEN ACTION reaches the 0.80 factor), so no sector tilt changes |
| Land: the 18 records anywhere | MISSING | `grep -c "Elephant|Koch|R1-H|R2-H|R3-H" data/action_watch_register.json` = 0; none of the 18 records is in the register, report or snapshot |

## C. Claims that do NOT hold (or hold only in a narrow sense)

1. Handover section 1/6 "16 records land somewhere today", section 6 "9 reach a working check or panel", section 7 "EXISTS 38": `EXISTS` means the slot exists in code. None of the 18 records is loaded into any slot (register has 0 matches, see B last row; the pipeline has no loader). The real figure today is 0 of 18 records reach A, B or the report, except that the Chartzeit mail behind R3 is separately a register note made by the old regex path.
2. Section 9 step 7 and section 1 imply "automatic extraction" as a next step; section 4 describes "chain" in present tense ("code checks the quote ... code resolves every number"). In code these checks live only in one-off Goose-run scripts under `orchestration/machine-c-runs/runs-out/`, with a hard-coded snapshot date (`aggregate.py:16,19`).
3. Section 10 and 3.4: "`git log -1` is `2d64bf3`" and "untracked `HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md`": stale. `git log -1` is `56ab8da` (2026-12-11), the Machine A handover is now tracked (` M`), branch is `ahead 1` of origin. The Machine B handover is still untracked.
4. Section 5 row 7 status-file timestamp (11:00Z) is superseded by the live task: file now 17:30Z; the 30-minute cadence itself is confirmed by the log. The "548 matches" is constant since the first log (2026-11-28), which supports "no new matching mail for 13+ days", not "newsletter stopped a year ago".
5. Section 10 "privacy ... 0 hits": true for the new untracked files (I re-ran email/ISIN/WKN regex over the 36 non-ignored sprint files, 0 hits), but the repo is ALREADY exposing such strings in `origin/main` (see F).
6. Section 7.3 landing citation `ipos/portfolio/decision.py:314` unverified in the handover; line 314 is a sector tilt formula (equity and duration stance), not a research landing. Immaterial.
7. Re-verified as TRUE (no defect): decision.py:213-218 gate 4; :182/:186/:206 `allow_adds=False`; `register.py:43-56` silent reset on a damaged file; `snapshot.py:440-441` bare except; `fetch_research_emails.py:325,562`; `email_adapter.py:228,250,258`; `contradictions.py:31`; all slot connection points in 7.1-7.3 that I opened (`html.py:402,455,748,790`, `forecast.py:91`, `transforms/run.py:203`, `action_matrix.py:198`, `order_staging.py:44`).

## D. Owner decisions (20)

Block a VISIBLE output:
- 1 (default expiry): needed to grey out/label expired records in any new panel, and to start A3 and A10. Without it a panel can still show "no date stated" (no decision needed for that wording).
- 2 and 14 (scenario beside computed stance): needed for the "source expects / IPOS computes" block (P_HIGHLIGHT, A4).
- 13 (owner supplies dates): fills the "next event" row (P_EVENTS/A9) after 2026-12-09.
- 6, 11, 19, 20 (which stance counts as disagreeing, sign of usd): show the policy-path conflict in the Contradictions panel (A7).
- 12 and 10 (close the two 372-day-old OPEN ACTION notes / count expired actions): changes what the existing report panel and gate-4 text show next week. Fastest visible change; no code.
- 3, 5 (scorecard rules) and 8 (arming an expired level): only matter once A10/A1 exist.
Not blocking a visible output (affect numbers/gates/tickets in B or A confidence): 4, 7, 9, 15, 16, 17, 18.

## E. Next steps, ranked by operator value (research visibly in front of the operator each week)

1. Owner closes/archives the stale and demo register notes (decision 12; Q13 fixtures; the 3 hand-made IMF notes). Visible: next weekly report's research panel shows only true items. Size S. Dependency: none. Needs owner: yes (one line).
2. Find out why no new mail arrives and widen intake. Owner opens the WEB.DE mailbox (is the newsletter still delivered, under which subject?), then adjust the SUBJECT search at `fetch_research_emails.py:325` and optionally run a one-time `--all` backfill of the 545 never-read mails (needs network, owner launches). Visible: new files in `data/inbox/research/`. S to M. Dependency: owner's mailbox check. Needs owner: yes.
3. `P_HIGHLIGHT` v0 as a static, display-only weekly page/section built from a git-ignored `highlights.json` folder under `data/`, reusing `build_page.py` (make `aggregate.py` take a path and the snapshot date as arguments; today both are hard-coded). Visible: the existing owner page refreshed from the latest snapshot every week. M. Dependency: none (decision 1 not needed if "no date stated" is shown). Needs owner: layout approval.
4. Weekly extraction step: one prompt + code verifier (`verify_quotes.py` logic) that turns each NEW inbox file into records, run by the owner via `Start-Wave.ps1` or a local Sonnet agent, output git-ignored. Visible: new records on the page from step 3. M. Dependency: step 3 loader; step 2 (otherwise nothing new to extract). Needs owner: source list (Q10) and launching.
5. Owner supplies FOMC/ECB dates after 2026-12-09 into `configs/calendar.yaml` (decision 13). Visible: events panel and "next event" row. S. Dependency: none. Needs owner: yes.
6. A3 typed fields + expiry on the register item (`schemas.py:59-71`, `register.py:151`). Visible: expired notes marked EXPIRED in report.md panel. M. Dependency: decision 1, and one owner for the register file shared with Machine A Slice 1 (RM-14). Needs owner: yes.
7. Add the 2-year yield and a fresh policy rate so the "market shows" row is not FEED MISSING (A2). Visible: filled rate row. M to L. Dependency: Machine A decisions D1/E8R. Needs owner: yes.

## F. Uncommitted Machine C work and public-repo safety

Uncommitted (git status 2026-12-11): modified `AGENTS.md` (+2 lines: Machine B and C bullets), `PROJECT_STATE.md` (+2), `HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md` (status -> superseded, WKN redacted), `ipos/evidence/email_adapter.py` (+11, link-only weekly issue skip), `scripts/fetch_research_emails.py` (+54/-1, weekly-issue PDF text via pypdf); untracked `HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md`, `docs/machine-c/` (2 files), `05_blueprint/research/2026-12-10-machine-c-research-routes/` (README only), `orchestration/machine-c-runs/` (33 non-ignored files), `tests/test_weekly_issue_email.py`. The Machine B handover is untracked but is not Machine C. Machine C lines in the shared files (AGENTS/PROJECT_STATE) sit next to other sessions' edits: commit by hunk.

Tests: `.venv\Scripts\python.exe -I -m pytest tests/test_weekly_issue_email.py tests/test_email_adapter.py tests/test_evidence_claims.py tests/test_evidence_ingest.py -q` = 24 passed (no failures). The weekly-issue change is untested against the live mailbox, and it only matters when a weekly-issue mail arrives (none has since 2025-12-07).

Privacy checks:
- `data/private/machine-c/` and `*.goose.json`, `_*.generated.md` are git-ignored (`git check-ignore -v` confirmed all three patterns).
- Regex scan (e-mail address, ISIN shape, "WKN: xxxxxx", password/token words) over the 36 non-ignored sprint files plus the 5 touched shared files: 0 hits for address/ISIN/WKN. Word hits are harmless (`Start-Wave.ps1:9` comment, README privacy-scan text, one "token" in prose).
- `orchestration/spec-review/P0-CHECK/p0_check.json`: the single flagged string is NOT an e-mail address; it is the text of a Python decorator (`@pytest.fixture`) inside captured code (local part empty of a real name, ".fixture" suffix). Safe.
- ALREADY PUBLIC (not caused by Machine C, but relevant): `origin/main` (contains ab897b4) tracks `data/action_watch_register.json` (kept on purpose, `.gitignore:5`) with 2 instrument security codes in the two trade-idea notes; `HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md` at origin has 1; `configs/research_sources.yaml`, `HANDOVER_WEB_DE_EMAIL_INTEGRATION.md`, `tests/test_email_adapter.py` carry sender addresses (`git grep` on HEAD). The working-copy redaction of the handover does not remove it from history. AGENTS.md says "never commit ... e-mail contents" while the register commits trade-idea text; owner decision, not an agent fix.
- Residual risk in the to-be-committed public Machine C files: `runs-out/R1,R2` `highlights.json` hold short verbatim quotes (max 15 words) from a tracked article and a transcript, and one named listed company in R2-H6; confirm it is not one of the owner's holdings before commit.
