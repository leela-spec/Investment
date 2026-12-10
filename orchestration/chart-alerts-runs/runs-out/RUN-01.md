# RUN-01 report: critical-path step O1 (owner setup), prepared, not executed

Nothing was run: no SQL, no Docker command, no written script. The only checks were `bash -n` (syntax) on the setup script and a read-only YAML parse of the universe file.

## (a) Files written

| File | Lines |
|---|---|
| `orchestration/chart-alerts-runs/setup/setup-priv-ipos-alerts.sh` | 60 |
| `orchestration/chart-alerts-runs/setup/ipos-alerts.env.example` | 23 |
| `configs/alert_universe.yaml` | 185 |
| `orchestration/chart-alerts-runs/runs-out/RUN-01.md` | this file |

Setup script: structure and statements follow `leela-op178/setup-priv-roles.sh` (abort guard, `openssl rand -hex 24`, append to `ki-basis-shared/.env`, `docker exec -i ki-basis-shared-postgres psql -U postgres -v ON_ERROR_STOP=1` heredoc, closing role and database listing). It creates `priv_ipos_alerts_app` (LOGIN, CONNECTION LIMIT 10), database `priv_ipos_alerts` owned by it, REVOKE CONNECT FROM PUBLIC, GRANT CONNECT to the role. The header gives the run command, the changes, the connection budget (180 + 10 = 190 of 200) and the DROP statements for undo. The script never echoes the password.

Env example keys: `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (optional), `TICKVIEW_DATA_DIR`. The first eight come from `operations.md` section 8 and `digest-sender.md` section 2 / R-DIGEST-10. `TICKVIEW_DATA_DIR` comes from `line-source.md` R-LINES-23 (compose sets it; not a secret). No other spec file names an env key (`rg -n "env"` over the other six chart-alert specs).

Universe: 26 entries (3 trial + 23 holdings), YAML parses, 26 unique symbols, calendars only XNAS/XNYS/XETR, 23 entries carry `needs_owner_check: true`. No amount, size, cash or order field.

## (b) Holdings found, with source

Only one repo source lists instruments: `configs/portfolio_mapping.yaml` (ISIN keys at lines 34-86, names at `instrument_names`). It records the operator's two broker exports (finanzen.net Zero CSV, Smartbroker Depotuebersicht PDF), populated 2026-07-27.
Other sources checked:
- `data/inbox/ZERO-pos-25.09.2026.csv` and `data/inbox/archive/portfolio_smartbroker.csv` (2026-09-24): ISIN, WKN and broker name only; they hold no Yahoo ticker. The ISINs match the mapping file.
- `data/exports/snapshots/2026-12-04/snapshot.json` (`portfolio`): module weights only, no instrument list; `report.md:51` says the portfolio CSV is 70 days old.
- Smartbroker PDF `data/inbox/3370191001-2026-09-25T15-15-35.459Z.pdf`: not parsed (`pdftotext` is not installed in WSL, and no parser output file exists). Its rows reached the mapping file at lines 75-86.
- `implementation-runs/E02/.../INDEPENDENT_ORACLE.yaml:7` lists SAP.DE and SPY as a disposable test fixture, not holdings; SAP.DE is `in_holdings: false`.

Entries given a ticker (ISIN, mapping line): NVDA (US67066G1040, :45); AMD (:43); MU (:63); PANW (:64); SOFI (:46); PLUG (:65); TEM (:66); KC (:62); CMPS (:60); IREN (:34); LITE (:77); NBIS (:80); KPTI (:61); BE (:76); PBR (:86); KNTK (:85); NVO (:81); BMNR (:44); ALV.DE (:75); MUV2.DE (:79); MUX.DE (:78); KTA.DE (:52); DR0.DE (:84); 4GLD.DE (:82).
Unmapped (comment block in the YAML): 3 Canadian or unidentifiable listings, 10 ETPs/ETFs/CVR/bankrupt names, 10 leveraged or structured products.

## (c) Entries needing an owner check

All 23 with `needs_owner_check: true`: AMD, MU, PANW, SOFI, PLUG, TEM, KC, CMPS, IREN, LITE, NBIS, KPTI, BE, PBR, KNTK, NVO, BMNR, ALV.DE, MUV2.DE, MUX.DE, KTA.DE, DR0.DE, 4GLD.DE.
Why: the repo holds ISINs and names, never Yahoo tickers, so every ticker and its exchange calendar was inferred from the name. Specific doubts:
- NVO: the holding is the Danish share (DK0062498333); the entry is the US ADR, a different line, and XCSE is not an allowed calendar.
- BMNR: NYSE American listing mapped to XNYS.
- KPTI: ISIN says "New" shares; the ticker may have changed.
- NVDA is not flagged: ticker read from `tests/test_macro_decision.py:22` and the specs. SAP.DE and ^GDAXI are not flagged: given by the task and `configs/registry.yaml:298`.

## (d) Spec points that conflict with, or are open against, the house pattern

1. **Connection limit.** `operations.md` section 10 leaves the role limit OPEN. The task fixes 10. The sum of existing limits is 180 of 200, so 190 after this role. No conflict, but little headroom (10 connections) for any later tenant.
2. **Script is not reusable as is.** `setup-priv-roles.sh` guards on `PRIV_FIREFLY_PW` and hard-codes three apps (`C3 §2`). The new script guards on `PRIV_IPOS_ALERTS_PW` and is separate, as the task required; the two scripts do not share a guard.
3. **Password appended before SQL.** The house script appends first, then runs SQL. If the SQL fails, the guard blocks a rerun until the owner removes the env line and drops the objects. The new script documents this in its header; it keeps the house order.
4. **`needs_owner_check` is not a `UniverseEntry` field.** `price-feed.md` section 2 defines four fields, and R-PRICE-02 aborts on an entry that fails validation. If PRICE rejects unknown keys, the draft file will abort a run. The owner deletes the key after checking each entry (header of the YAML says so). The spec does not state whether extra keys are rejected.
5. **No YAML wrapper defined.** `price-feed.md` does not say whether the file is a bare list or a mapping. The draft uses a top-level `universe:` list. PRICE must agree.
6. **Indices.** `price-feed.md` has no index type; only `Bar.volume` notes "index: may be 0". ^GDAXI is a normal entry with calendar XETR.
7. **DB_PASSWORD copy step.** The generated password sits in `ki-basis-shared/.env` as `PRIV_IPOS_ALERTS_PW`; the compose env uses `DB_PASSWORD`. The owner copies the value by hand (no script does it). `operations.md` step 2 says "write it straight into the env file"; the house pattern writes it to the shared `.env` instead. The two differ.
8. **Env file location.** `operations.md` requires `ipos-alerts.env` outside the Git work tree. This repo's `setup/` folder now holds only the `.example`; `git check-ignore` found no ignore rule for it, which is correct for an example file.

## (e) Command the owner runs in WSL

```
bash /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/setup/setup-priv-ipos-alerts.sh
```

Expected output: the two listings (`priv_ipos_alerts_app (limit 10)` among the roles; `priv_ipos_alerts owner=priv_ipos_alerts_app` among the databases). A second run aborts with exit 1 and a message, which is correct.
