RUN-02: apply verified corrections and owner-pending defaults to the chart-alert specs. Minimal exact edits only.

FILES YOU MAY EDIT (nothing else)
/mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/{price-feed.md, line-source.md, line-evaluator.md, rule-evaluator.md, operations.md, digest-sender.md, LEDGER.md}
Plus write the report /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-02.md.

RULES
- Edit with small exact replacements (sed -i or a short Python replace that asserts the old text occurs exactly once). Never rewrite or regenerate a file. Keep every ID; add new IDs only where a work item says so, continuing the existing numbering.
- Keep the spec style: EARS lines with MUST / MUST NOT and a [P0]-[P3] tier; facts only; no history inside specs.
- For each work item, read only the cited line range first (sed -n 'A,Bp'). Do not read whole files.
- Do not touch thresholds or rules a work item does not name.

SOURCES (read only the row of the cited claim)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/E1_verification_V1.md (claims C01-C18)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/E1_verification_V2.md (claims C19-C35)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md section "Defaults pending owner review" (DF1-DF14)

WORK ITEMS
W1 C01 -> line-source.md: add the failure "TickView stopped: the -wal/-shm files are deleted and a read-only open fails with `unable to open database file`". Map it to F-LINES-04 (not F-LINES-02). The mount is the directory, not the file.
W2 C04 -> line-evaluator.md R-LINEEVAL-03 and F-LINEEVAL-02:
- An anchor outside the stored bar range gets index `(n-1) + (anchor_time - last_bar_time)/86400` (mirror at the left edge), as TickView draws it.
- F-LINEEVAL-02 applies only to anchors inside the range that are not a session.
W3 C06 -> line-source.md R-LINES-20 and section 10: the tickview image installs from a constraints file produced by `uv pip compile` (pins transitive versions).
W4 C07 -> price-feed.md R-PRICE-08, F-PRICE-02, F-PRICE-03: name the all-NaN column test for a failed symbol; remove any reliance on a `_ERRORS` attribute.
W5 C08 -> price-feed.md F-PRICE-01 and its VERIFY line: on HTTP 429 yfinance returns an empty frame and logs the error. PRICE treats a zero-row frame as failure and captures the yfinance logger.
W6 C09 -> price-feed.md R-PRICE-09 and section 3: after each batched `1h` download, convert timestamps to UTC; derive bar end as start + 1 h, clipped to the calendar close; derive `session_date` from the exchange calendar, not from wall-clock.
W7 C14 -> rule-evaluator.md R-RULES-07: weekly bar = sessions grouped by ISO week (`to_period("W-SUN")`); last session of the week = group maximum; completed weeks only (DF3). operations.md R-OPS-03: state the calendar end bound if it uses a week lookup.
W8 C18 -> operations.md (run-time open item near line 225): close it. One run has a 20-minute limit; record the one-CPU worst case from the V1 row.
W9 C20 -> price-feed.md R-PRICE-03: keep "MUST NOT pass a custom Session"; replace the reason with V2's alternative wording.
W10 C22 -> price-feed.md section 8: `data_delay_allowance` at least 20 minutes; note that the NYSE equities row is absent from Yahoo's delay table.
W11 C24 -> line-source.md:153 and the `hray` row note: V2's alternative wording; keep `FLAT_FROM_P1`.
W12 C30 -> operations.md R-OPS-04: use `pg_try_advisory_lock` with client keepalives in the connection string (`keepalives_idle`, `keepalives_interval`).
W13 C31 -> operations.md near line 215: the WSL keep-alive artifact must be located and tested after a host reboot (cite the V2 row's Docker and WSL sources).
W14 C32 -> digest-sender.md near line 151: limit confirmed at 4,096 characters after entity parsing; the 3,900 split stays.
W15 DF1-DF14 -> apply each default to the spec that owns it, as a `DEFAULT (owner review pending, ASSUMPTIONS DF<n>)` note on the affected requirement or open item. Close the matching OPEN items:
- rule-evaluator: DF1-DF4.
- line-source and line-evaluator: DF5-DF7.
- price-feed and operations: DF8, DF9.
- operations: DF10, DF11, DF13.
- price-feed: DF12.
- digest-sender: DF14, a dry-run mode that writes the message file and sends nothing while `TELEGRAM_BOT_TOKEN` is empty.
W16 LEDGER.md: add one dated row: "2026-12-09 verification V1 + V2: 35 claims checked, 27 verified, 5 contradicted (C04, C09, C14, C20, C24), 3 unverifiable (C12, C21, C23); applied by RUN-02".

REPORT (runs-out/RUN-02.md)
One line per work item: done / skipped, file:line changed. Then a list of any work item you could not apply cleanly, and why.

Reply with one line: RUN-02 OK <done>/<16>.
