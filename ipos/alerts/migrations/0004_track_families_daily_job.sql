-- 0004 (indicator-and-macro-tracking.md W1): TRACK widens three CHECK constraints (`events_check` is the Postgres name of the table-level symbol CHECK).
--  * events.family gains INDICATOR_RULE and MACRO_RULE (section 3.4);
--  * events.symbol is NULL exactly for SYSTEM and MACRO_RULE events (a macro rule belongs to no symbol);
--  * runs.job gains `daily` (R-TRACK-26).
-- rule_state.rule_id needs no change: 0002 dropped that CHECK, ids are validated in code (rules/store.py), which now also
-- accepts IND-SCORE-BAND. Existing rows satisfy every widened constraint; no data changes.
ALTER TABLE events DROP CONSTRAINT IF EXISTS events_family_check;
ALTER TABLE events ADD CONSTRAINT events_family_check
    CHECK (family IN ('CHART_LINE', 'SYMBOL_RULE', 'INDICATOR_RULE', 'MACRO_RULE', 'SYSTEM'));
ALTER TABLE events DROP CONSTRAINT IF EXISTS events_check;
ALTER TABLE events ADD CONSTRAINT events_check
    CHECK ((family IN ('SYSTEM', 'MACRO_RULE')) = (symbol IS NULL));
ALTER TABLE runs DROP CONSTRAINT IF EXISTS runs_job_check;
ALTER TABLE runs ADD CONSTRAINT runs_job_check CHECK (job IN ('hourly', 'heartbeat', 'startup', 'daily'));
