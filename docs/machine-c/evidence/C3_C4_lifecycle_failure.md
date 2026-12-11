# C3 and C4: Machine C lifecycle (expiry) and silent failure

Evidence date 2026-12-10. Repo read-only (git status afterwards: only the pre-existing ` M scripts/run_pipeline_automated.ps1`). Scratch files: `...\machine_c\c4\` (demo.py, valid.json, v_*.json).

---

# C3: Expiry

**Bottom line**
1. Nothing in the code ever moves a note from OPEN to EXPIRED, RESOLVED or TRIGGERED. The status machine exists but only the unit test calls it.
2. WATCH notes can carry a number ("threshold") but no code ever compares it with market data, so no WATCH can become TRIGGERED either.
3. Today both ACTION notes (about a year old) stay OPEN forever and keep the report's "Active Research Alerts" at 2 until someone edits the file by hand.

## Findings table

| # | Claim | Artifact (path:line) | Command run + short raw output excerpt | Verdict | Plain words |
|---|---|---|---|---|---|
| 1 | `transition_status` is defined but has no production caller | ipos/evidence/register.py:151 | `grep -rn transition_status . --include=*.py --include=*.ps1 --include=*.sh --include=*.yaml --include=*.md --exclude-dir=.venv --exclude-dir=__pycache__ --exclude-dir=05_blueprint --exclude-dir=orchestration` -> hits only: HANDOVER_VERIFY...md:39, ipos/evidence/register.py:151, tests/test_evidence_claims.py:180,184,190 | VERIFIED | The retire-a-note function exists; only a test ever calls it. |
| 2 | No other code writes a status | ipos/evidence/register.py:85 (QUARANTINED by injection filter), :163 (inside transition_status) | `grep -rnE "\.status\s*=\|\[.status.\]\s*=" ipos scripts` -> only register.py:85 and :163 touch WatchItem status (rest are unrelated: config/load, run.py result.status, telegram) | VERIFIED | The only automatic status change is "quarantine bad text". Nothing expires or resolves. |
| 3 | No expiry/ttl/valid_until field or logic in schema, config, scripts, pipeline | ipos/evidence/schemas.py:59-72 | `grep -rniE "expire\|ttl\|valid_until\|expires_at" scripts configs ipos/evidence ipos/portfolio ipos/run.py ipos/report` -> only register.py:8,9,10,28,29 (docstring + ALLOWED_TRANSITIONS) | VERIFIED | WatchItem fields are item_id, item_class, instrument_or_topic, action_or_condition, reason_short, linked_claim_ids, evidence_refs, status, created_at, invalidation_metric, target_threshold. No expiry date, no review-by date. |
| 4 | Scheduled scripts do not touch the register | scripts/run_pipeline_automated.ps1:75, scripts/run_weekly_cron.sh | `grep -nE "ipos\|python" scripts/run_pipeline_automated.ps1 scripts/run_weekly_cron.sh` -> only run `python -X utf8 -m ipos.cli weekly` (and a python locator) | VERIFIED | The 30-minute email task and weekly task only fetch and run the pipeline; no cleanup step. (Uncommitted edit in run_pipeline_automated.ps1 is pre-existing; not mine.) |
| 5 | Weekly stage list has no lifecycle stage | ipos/run.py:174-370 | `grep -nE "_log_stage\(con, run_id, aod," ipos/run.py` -> stages: pull, export, canonical, rows, regime, modules, portfolio, evidence_ingest (199), macro_decision (251), action_matrix (291), order_staging (309), written, forecast, contradictions, export | VERIFIED | No "expire" stage. |
| 6 | What the evidence stage does with the register | ipos/run.py:179-197, ipos/evidence/ingest.py:299-307 | read: `ingest_all_pending_evidence()` -> `reg.upsert_item(watch_item)` with `status="QUARANTINED" if malicious else "OPEN"` (ingest.py:299) | VERIFIED | It only adds notes (OPEN) or replaces same-ID notes; it never closes any. A re-run with the same item_id would overwrite a closed status back to OPEN (upsert replaces the whole item, register.py:78-81). |
| 7 | WATCH `target_threshold` is stored but never evaluated | schemas.py:71; register.py:110,124; ingest.py:266,302; email_adapter.py:247,274 | `grep -rniE "threshold" ipos/evidence ipos/portfolio/decision.py ipos/report/html.py` -> threshold only written/stored; decision.py:183 "threshold" is the 50% confidence gate, unrelated | VERIFIED | The number is saved and never compared to a price or indicator. Nothing can flip WATCH to TRIGGERED. |
| 8 | A WATCH has zero effect on the decision | ipos/portfolio/decision.py:147-161 | read: filter is `status == OPEN and item_class == ACTION`; ipos/fixture_acceptance.py:279 asserts `load_open_register_actions() == []` when only WATCH exists | VERIFIED | WATCH is display-only (shown in report via snapshot.py:435). |
| 9 | TRIGGERED/EXPIRED are rendered in the report but never produced | ipos/report/html.py:770,781; register.py:177-178 | read: html pills colour TRIGGERED; `get_active_items` returns OPEN or TRIGGERED | VERIFIED | The report is ready to show TRIGGERED; nothing ever sets it. Note: the decision gate counts only OPEN, so a TRIGGERED ACTION would drop out of the gate while still displayed as active. |
| 10 | Age of the two ACTION notes | data/action_watch_register.json | see C1 packet (email dates 2025-11-27 / 2025-12-03 per handover; not re-verified here) | UNVERIFIABLE (outside C3 scope) | Left to C1. |

## Where an expiry step would logically go (described only, nothing implemented)
- Mechanism already exists: `ActionWatchRegister.transition_status` (ipos/evidence/register.py:151-171) and state table `ALLOWED_TRANSITIONS` (register.py:27-33) which already permits OPEN -> EXPIRED.
- Candidate hook A: a new method on `ActionWatchRegister` (same file, next to `get_active_items` at :176) that walks `self.doc.items` and calls `transition_status(item_id, "EXPIRED")` for items past a rule.
- Candidate hook B (when it runs): inside the `evidence_ingest` stage block, ipos/run.py:179-197, after `ingest_all_pending_evidence()` and before the `macro_decision` stage (run.py ~251) so the decision reads the already-expired register. Weekly cadence only (the 30-min email task only fetches).
- Candidate hook C: read-time filter in `load_open_register_actions` (decision.py:147-161) that ignores notes older than N days without changing the file.
- Data gap: `WatchItem` (schemas.py:59-72) has only `created_at` as a date; an explicit expiry or review-by field would need a schema addition (pydantic default keeps old JSON loadable).
- Overwrite hazard to remember: `upsert_item` (register.py:73-83) replaces an existing item with the same ID wholesale, including status; ingest builds items with status OPEN (ingest.py:299), so a re-ingested note can reopen a closed one.

## Handover drift (C3)
- Handover cites the grep as `grep -rn transition_status ipos scripts`; I ran it wider (whole repo minus venv/pycache/05_blueprint/orchestration). Same result, plus the test file at tests/test_evidence_claims.py:180-190 (the handover said "only its definition and docs"; the test calls are a fourth category).
- Handover says schema at `schemas.py:59-78`; WatchItem is 59-72, RegisterDocument 75-78. Consistent.
- Handover lists no mention that TRIGGERED notes would fall out of the decision gate (only OPEN counts) while still being shown as active (finding 9). New observation, not drift.

## Open questions for the owner (do not decide policy)
1. How long should an ACTION alert stay alive: a fixed number of days from its source date, a number of days from when it was registered, until you close it by hand, or until a condition happens? Which number?
2. Should the life differ for WATCH and ACTION notes? For BITCOINUSD and EURUSD trade ideas of ~12 months old, should they be expired immediately once a rule exists, or reviewed by you first?
3. When a note expires, should it vanish from the report, or show as EXPIRED for a while?
4. Who closes a note: automatically on schedule, or only by a command you run (manual close) after the report warns "N alerts older than X days"?
5. Should WATCH notes with a threshold ever turn TRIGGERED (this needs live market data comparison, a new feature), or stay as reading notes?
6. If a TRIGGERED ACTION should still count at the decision gate, that is a policy choice: today only OPEN counts.
7. Should the weekly run, the 30-minute task, or a separate manual command be where closing happens?

## Commands log (C3)
```
cd /c/GitDev/Investment
grep -rn "transition_status" --include=*.py --include=*.ps1 --include=*.sh --include=*.yaml --include=*.md . --exclude-dir=.venv --exclude-dir=__pycache__ --exclude-dir=05_blueprint --exclude-dir=orchestration
grep -rnE "\.status\s*=|\[.status.\]\s*=|\"status\": *\"(EXPIRED|RESOLVED|TRIGGERED)" ipos scripts --include=*.py --include=*.ps1 --include=*.sh
grep -rniE "expire|ttl|valid_until|expires_at" scripts configs ipos/evidence ipos/portfolio ipos/run.py ipos/report --include=*.ps1 --include=*.sh --include=*.yaml --include=*.py
grep -rniE "threshold" ipos/evidence ipos/portfolio/decision.py ipos/report/html.py
grep -nE "_log_stage\(con, run_id, aod, \"" ipos/run.py
grep -nE "ipos|python|pipeline" scripts/run_pipeline_automated.ps1 scripts/run_weekly_cron.sh
sed -n 1,40p ipos/evidence/register.py ; sed -n 100,200p ipos/evidence/register.py ; sed -n 50,90p ipos/evidence/schemas.py ; sed -n 170,200p ipos/run.py ; sed -n 255,320p ipos/evidence/ingest.py
```
(Tool-based Grep over *.py/*.ps1/*.sh/*.yaml/*.json for `transition_status|expire|expires_at|valid_until|ttl|EXPIRED|RESOLVED|TRIGGERED` additionally showed only: tests, register.py/schemas.py/html.py, 05_blueprint research docs, a third-party alerts example under 05_blueprint/research/2026-12-07-chart-level-alerting (out of scope, separate chart-alerts system) and orchestration run logs.)

---

# C4: The silent failure

**Bottom line**
1. Confirmed by running it on copies: a damaged register file (cut off, wrong shape, bad byte, empty) makes the decision code report zero alerts with the gate showing "PASS" and not one log line.
2. Worse, a second place has the same habit on the writing side: opening a damaged file gives an empty register, and the next new note saved overwrites the file, so the old notes are destroyed (demonstrated on a copy: 7 notes became 1).
3. The report cannot tell "file unreadable" from "no alerts": both show Active Research Alerts 0 and gate PASS.

## 1. Verbatim: ipos/portfolio/decision.py:147-161
```python
    def load_open_register_actions(self) -> list[dict[str, Any]]:
        """Load open ACTION items from data/action_watch_register.json."""
        if not self.register_path.exists():
            return []
        try:
            data = json.loads(self.register_path.read_text(encoding="utf-8"))
            items = data.get("items") or []
            return [
                it for it in items
                if str(it.get("status")).upper() == "OPEN"
                and str(it.get("item_class") or it.get("class")).upper() == "ACTION"
            ]

        except Exception:
            return []
```
Constructor (decision.py:129-132): `MacroPortfolioDecisionEngine(mapping_path=None, register_path=None)`; `self.register_path = register_path or REGISTER_PATH` (REGISTER_PATH = decision.py:28). I pointed `register_path` at each scratch copy.

## 2. Demonstration (scratch copies only; real register untouched)
Script: `...\machine_c\c4\demo.py`, run with `.venv\Scripts\python.exe -I`, logging root at DEBUG with a capture handler, warnings set to "always". For each copy: call `load_open_register_actions()`, then `evaluate_gating(...)` (regime RISK_ON, confidence 80, no contradictions) to read the gate. Raw output:

| Variant (copy) | Return of load_open_register_actions | register_action_gate | active_open_actions count | Log lines captured (DEBUG) |
|---|---|---|---|---|
| valid | 2 items: ACTION-CHARTZEIT-0e3f4541-BITCOINUSD, ACTION-CHARTZEIT-543fa7ef-EURUSD | ACTIVE_ALERTS | 2 | 0 |
| truncated (first half of bytes) | [] | PASS | 0 | 0 |
| top-level JSON list `[...]` (`.get` AttributeError) | [] | PASS | 0 | 0 |
| `"items": "oops"` (string) | [] | PASS | 0 | 0 |
| `"items": {"a":1}` (dict) | [] | PASS | 0 | 0 |
| non-UTF8 bytes `\xff\xfe` inserted | [] | PASS | 0 | 0 |
| empty file (0 bytes) | [] | PASS | 0 | 0 |
| file missing | [] (decision.py:149-150, separate early return) | n/a | n/a | n/a |

Raw printed lines (excerpt): `valid -> len=2 ... gate=ACTIVE_ALERTS count=2 | log_lines=0 []` and `truncated -> len=0 ids=[] | gate=PASS count=0 | log_lines=0 []` (same pattern for all other damaged variants). No exception raised for any variant. VERDICT row below.

Second silent catch-all (writer side), also demonstrated on a scratch copy:
- ipos/evidence/register.py:43-59 `_load_or_create`: `except Exception:` returns an empty `RegisterDocument` (comment: "create fresh document").
- save() (register.py:61-68) then overwrites the file. Demo: truncated copy of the 7-note register -> `ActionWatchRegister(p)` loads 0 items -> `add_watch("WATCH-SCRATCH",...)` -> file on disk now has 1 item (original 7). Output: `writer: items loaded from corrupted file: 0` / `writer: after one add_watch, file has 1 items (original had 7)`.
- Consequence: a damaged register is not merely invisible to the decision; the next ingest run that registers any note (ingest.py:299-307 `reg.upsert_item`) would erase the rest. No backup file is made (save() writes `.tmp` then replaces, register.py:61-68).

## 3. Downstream trace
- Gate: decision.py:175 `open_actions = self.load_open_register_actions()`; decision.py:214-218 `if open_actions: register_action_gate = "ACTIVE_ALERTS" ... else: "PASS"`. Verdict dataclass has only two values for this field (decision.py:42 comment `"PASS" | "ACTIVE_ALERTS"`); no UNREADABLE/UNKNOWN state exists.
- Count: decision.py:59 `"active_open_actions_count": len(self.active_open_actions)` -> 0. Rendered at ipos/export/report.py:79 and ipos/report/html.py:459 as "Active Research Alerts: 0".
- Sector tags: `compute_sector_tilts` receives `open_actions` ([]), so `active_register_items` is [] everywhere and no 0.80 penalty is applied (decision.py:271-300, 340-345 region).
- Snapshot key `action_watch_register`: built separately in ipos/export/snapshot.py:430-441 with its own `except Exception: pass`; a corrupted file gives an empty doc via register.py:52 so `active_items` is empty and the key is simply absent. No error field.
- The weekly log stage for the decision (ipos/run.py:251-254) prints only confidence_gate and allow_adds.
- Distinction check: `grep -rniE "unreadable|register.*(corrupt|fail)" ipos --include=*.py` (excluding ipos/alerts) -> no relevant hits. No test covers a corrupted register: `grep -n corrupt tests/test_macro_decision.py tests/test_fixture_acceptance.py` -> none.
- Net: the report does NOT distinguish "register unreadable" from "no alerts".

## Findings table (C4)

| # | Claim | Artifact | Command + raw output | Verdict | Plain words |
|---|---|---|---|---|---|
| 1 | decision.py:147-161 is a bare catch-all returning [] | ipos/decision.py:147-161 (verbatim above) | `sed -n 120,175p ipos/portfolio/decision.py` | VERIFIED | Matches handover's "except Exception: return []" (now at line 160, as stated). |
| 2 | Corrupted file yields [] with gate PASS and no log | demo.py | `.venv\Scripts\python.exe -I ...\c4\demo.py` -> 6 damaged variants all `len=0 ... gate=PASS count=0 | log_lines=0` | VERIFIED | A broken file looks exactly like "no alerts". |
| 3 | Valid file yields the two ACTION notes | demo.py | `valid -> len=2 ids=[...BITCOINUSD, ...EURUSD] gate=ACTIVE_ALERTS` | VERIFIED | Baseline matches handover. |
| 4 | Report cannot tell unreadable from none | decision.py:42,214-218; report.py:79; html.py:459 | grep above | VERIFIED | Same "0 / PASS" either way. |
| 5 | Writer has same catch-all and would overwrite damaged file | register.py:43-59,61-68 | demo: `writer: items loaded from corrupted file: 0` / `after one add_watch, file has 1 items (original had 7)` | VERIFIED (new finding, not in handover) | A corrupted register is silently wiped by the next ingest. |

## Handover drift (C4)
- Handover frames the problem as read-side only (`decision.py:160`). Observed: three catch-alls, two of which hide the same corruption: decision.py:160, register.py:52 (writer, with data-loss path), snapshot.py:440-441 (key silently dropped). Also decision.py:140 silently empties taxonomies if the mapping YAML fails (outside the handover's question, same pattern).
- Line numbers 147-161 and 160 are exact; no drift there.

## Options the handover names, with the exact span each would touch (no decision made)
- **Fix now (log and fail loudly, small isolated patch):** touches decision.py:147-161 only (replace `except Exception: return []` by logging an error/warning with the path and exception, and either re-raise or return a distinguishable state). Extending to the data-loss path would also touch register.py:52-58 (and ideally a backup before save at register.py:61-68), and the gate's two-value enum at decision.py:42/214-218 plus the two report templates (report.py:79, html.py:459) if "register unreadable" should be shown. Tests would be new (none exist for corruption). The handover scopes the patch to "log and fail loudly, small isolated patch", i.e. the first span only.
- **Defer:** no file change; record the risk in the handover/state; the data-loss path in register.py stays.
- **Accept:** no change; owner accepts that a damaged register looks like "no alerts" and may be overwritten.

## Open questions for the owner
1. Fix now, defer, or accept the silent catch-all in decision.py:160?
2. If fix now: when the register is unreadable should the weekly run stop with an error, or continue and show a red "REGISTER UNREADABLE" line in the report (a third gate state)?
3. Should the same loudness apply to the writer side (register.py:52), where a damaged file is silently replaced by an empty one on the next save? Should a backup copy be kept before each save?
4. Should that wider fix be treated as a separate item from the decision.py patch the handover describes?

## Commands log (C4)
```
cd /c/GitDev/Investment
sed -n 120,175p ipos/portfolio/decision.py
sed -n 36,100p ipos/evidence/register.py
sed -n 176,260p ipos/portfolio/decision.py ; sed -n 262,300p ipos/portfolio/decision.py ; sed -n 340,400p ipos/portfolio/decision.py
sed -n 425,450p ipos/export/snapshot.py
grep -rn "active_open_actions_count\|register_action_gate\|load_open_register_actions\|active_register_items" ipos --include=*.py
grep -rniE "unreadable|register.*(corrupt|fail)" ipos --include=*.py
grep -n corrupt tests/test_macro_decision.py tests/test_fixture_acceptance.py
cp data/action_watch_register.json <packet>/c4/valid.json       # read of real file only
C:\GitDev\Investment\.venv\Scripts\python.exe -I <packet>\c4\demo.py     # packet = ...\scratchpad\machine_c
git status --short     # -> only " M scripts/run_pipeline_automated.ps1" (pre-existing)
```
Packet = C:\Users\gehma\AppData\Local\Temp\claude\5380db6ccb48ef4d\051a1b89-edad-4cdb-8313-a27602af20ac\scratchpad\machine_c
