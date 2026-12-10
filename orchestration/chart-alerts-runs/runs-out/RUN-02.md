# RUN-02 report

Spec dir: `05_blueprint/specs/chart-alerts/`. Line numbers are after the edits.

- W1 done: `line-source.md:100` (F-LINES-04 row: stopped writer, `-wal`/`-shm` deleted, `unable to open database file`, mapped here not to F-LINES-02); `line-source.md:153` (section 10: verified-while-running, stopped failure, directory mount, `immutable=1` only while stopped).
- W2 done: `line-evaluator.md:22` (R-LINEEVAL-03 out-of-range index formula, left-edge mirror, F-LINEEVAL-02 only for in-range non-session anchors); `line-evaluator.md:107` (F-LINEEVAL-02 condition); the section-10 OPEN on beyond-last-bar anchors is deleted; `line-source.md:163` pointer replaces the matching OPEN.
- W3 done: `line-source.md:36` (R-LINES-20 constraints file from `uv pip compile`); `line-source.md:157` (pip VERIFY now VERIFIED, V1 C06 result).
- W4 done: `price-feed.md:27` (R-PRICE-08), `:82` (F-PRICE-02), `:83` (F-PRICE-03): all-NaN column test. `_ERRORS` occurs in no spec (`grep -n '_ERRORS' *.md` prints nothing), so nothing needed removal.
- W5 done: `price-feed.md:81` (F-PRICE-01), `:138` (VERIFY line now VERIFIED): empty frame on 429, zero-row frame is failure, `yfinance` logger captured.
- W6 done: `price-feed.md:28` (R-PRICE-09 UTC conversion, bar end, `session_date`), `:58` (`ts_utc` row), `:59` (`session_date` row).
- W7 done: `rule-evaluator.md:26` (R-RULES-07 ISO-week grouping, `to_period("W-SUN")`, group maximum, completed weeks); `rule-evaluator.md:151` (calendar VERIFY now VERIFIED, no week lookup); `operations.md:22` (R-OPS-03 calendar `end` bound); `operations.md:214` (calendar VERIFY updated).
- W8 done: `operations.md:177` (Run time limit 20 min and one-CPU worst case 500 s per download, 1000 s for both); "run time limit" removed from the OPEN on healthcheck, resource limits (now `operations.md:226`).
- W9 done: `price-feed.md:22` (R-PRICE-03 keeps the MUST NOT, new reason).
- W10 done: `price-feed.md:124` (`data_delay_allowance` at least 20 minutes; NYSE equities row absent from Yahoo's table).
- W11 done: `line-source.md:155` (section 10 hray wording) and `line-source.md:86` (hray row note); `FLAT_FROM_P1` kept.
- W12 done: `operations.md:23` (R-OPS-04 `pg_try_advisory_lock`, `keepalives_idle`, `keepalives_interval`); `operations.md:176` (Run lock row); `operations.md:215` (lock VERIFY now VERIFIED).
- W13 done: `operations.md:216` (keep-alive artifact must be located and tested after a host reboot; Docker and WSL doc URLs cited; kept as OPEN).
- W14 done: `digest-sender.md:139` (limit row), `digest-sender.md:151` (limit confirmed; unit documented as "characters"; 3,900 split stays).
- W15 done: DEFAULT notes with `owner review pending, ASSUMPTIONS DF<n>`:
  - DF1-DF4 `rule-evaluator.md:153-156` (DF3 also in R-RULES-07, line 26); matching OPEN items replaced.
  - DF5 `line-source.md:89` and `:161`, `line-evaluator.md:75`; DF6 `line-evaluator.md:165`; DF7 `line-evaluator.md:166-167`; matching OPEN items replaced.
  - DF8 `price-feed.md:75,123`, `operations.md:175,222`; DF9 `price-feed.md:144`, `operations.md:27`.
  - DF10 `operations.md:33,128,223`; DF11 `operations.md:224`; DF13 `operations.md:189`.
  - DF12 `price-feed.md:46`.
  - DF14 `digest-sender.md:31` (dry-run file `data/exports/alert-digests/<UTC time>.md`, `DRY_RUN`, no send while token empty).
- W16 done: `LEDGER.md:71` (dated row added to Measured findings).

## Not applied cleanly / points for the owner

1. DF8 vs price-feed.md section 3 constraint: DF8 says "older than 90 minutes" is stale, but the existing constraint requires `max_age_1h` below 90 minutes (test 7 treats a 90-minute lag as stale). I wrote "a lag of 90 minutes or more is stale" and set no numeric `max_age_1h`. Confirm the exact constant.
2. DF5 vs the `SLOPED_ALL` row: DF5 gives `trend` and `ray` no level left of `p1`, while the table says `SLOPED_ALL` is unclamped in every session. The DEFAULT states that it governs where they differ; the `extension` enum and the evaluator formula table were not changed.
3. DF11 names only the compose file. The OPEN on Dockerfile and backup script location stays open.
4. DF10 closes backup frequency and retention only. Restore test and the F-OPS-08 failure signal stay OPEN.
5. W8: the V1 row says retries could approach 40 minutes in a double-timeout case, above the 20-minute limit. I recorded only the 1000 s worst case, as the work item asked.
6. W7: R-OPS-03 uses no week lookup; the calendar `end` bound was added because the same calendar default end affects its session checks.
7. Left untouched: price-feed.md VERIFY lines for column layout and `1h` timestamps (V1 C07, C09 verified them, but no work item closes those lines).
8. DF14: an empty token now means dry run, not F-DIGEST-02. F-OPS-07 (missing env key name) is unchanged.
