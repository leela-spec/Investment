-- 0001_init: the chart-alerts schema as it stood on 2026-12-10 (Postgres database priv_ipos_alerts, DB6), applied once by
-- the migration runner (ipos/alerts/migrate.py). It stays idempotent so a database that predates schema_migrations
-- (a live database created from the old schema.sql) upgrades through it.
-- bars:   owned by PRICE  (price-feed.md section 3).
-- lines:  owned by LINES  (line-source.md section 3).
-- line_state: owned by LINEEVAL (line-evaluator.md section 3).
-- events:     owned by EVENTS (event-store.md section 3), final.
-- runs:    owned by OPS    (operations.md section 3, RunRecord).
-- digests: owned by DIGEST (digest-sender.md section 3).
-- rule_state: owned by RULES (rule-evaluator.md section 3), final.
-- No order, position-size or cash column anywhere (owner rule 2026-12-09).

CREATE TABLE IF NOT EXISTS bars (
    symbol       text        NOT NULL,
    "interval"   text        NOT NULL CHECK ("interval" IN ('1d', '1h')),
    ts_utc       timestamptz NOT NULL,
    session_date date        NOT NULL,
    open         numeric     NOT NULL,
    high         numeric     NOT NULL,
    low          numeric     NOT NULL,
    close        numeric     NOT NULL,
    volume       bigint      NOT NULL,
    complete     boolean     NOT NULL,
    fetched_at   timestamptz NOT NULL,
    source       text        NOT NULL DEFAULT 'yfinance' CHECK (source = 'yfinance'),
    PRIMARY KEY (symbol, "interval", ts_utc)
);

CREATE TABLE IF NOT EXISTS lines (
    line_id        integer     NOT NULL,
    symbol         text        NOT NULL,
    kind           text        NOT NULL,
    p1_time_utc    timestamptz NOT NULL,
    p1_price       numeric     NOT NULL,
    p2_time_utc    timestamptz,
    p2_price       numeric,
    extension      text        NOT NULL CHECK (extension IN ('FLAT_ALL', 'FLAT_FROM_P1', 'SLOPED_ALL')),
    timeframe      text        NOT NULL,
    layout         text        NOT NULL,
    label          text,
    color          text,
    geometry_hash  text        NOT NULL CHECK (geometry_hash ~ '^[0-9a-f]{64}$'),
    source_sha     text        NOT NULL CHECK (source_sha ~ '^[0-9a-f]{40}$'),
    read_at        timestamptz NOT NULL,
    first_seen_at  timestamptz NOT NULL,
    removed_at     timestamptz,
    level          numeric
);
-- RUN-09b (RL-17..RL-20): a line is identified by (line_id, level). `level` is the Fibonacci ratio of a fib/fibext
-- sub-line, NULL for every other kind, so existing rows stay valid. Idempotent migration of databases that still have
-- the line_id primary key and the five-kind CHECKs: add the column, build the new identity, then drop the old ones.
ALTER TABLE lines ADD COLUMN IF NOT EXISTS level numeric;
CREATE UNIQUE INDEX IF NOT EXISTS lines_identity_idx ON lines (line_id, (COALESCE(level, 'NaN'::numeric)));
ALTER TABLE lines DROP CONSTRAINT IF EXISTS lines_pkey;
ALTER TABLE lines DROP CONSTRAINT IF EXISTS lines_kind_check;
ALTER TABLE lines ADD CONSTRAINT lines_kind_check
    CHECK (kind IN ('hline', 'hray', 'trend', 'ray', 'extended', 'fib', 'fibext'));
ALTER TABLE lines DROP CONSTRAINT IF EXISTS lines_check;
ALTER TABLE lines DROP CONSTRAINT IF EXISTS lines_p2_check;
ALTER TABLE lines ADD CONSTRAINT lines_p2_check
    CHECK ((kind IN ('hline', 'hray', 'fib', 'fibext') AND p2_time_utc IS NULL AND p2_price IS NULL)
        OR (kind NOT IN ('hline', 'hray', 'fib', 'fibext') AND p2_time_utc IS NOT NULL AND p2_price IS NOT NULL));
ALTER TABLE lines DROP CONSTRAINT IF EXISTS lines_level_check;
ALTER TABLE lines ADD CONSTRAINT lines_level_check CHECK ((kind IN ('fib', 'fibext')) = (level IS NOT NULL));
CREATE INDEX IF NOT EXISTS lines_active_idx ON lines (symbol) WHERE removed_at IS NULL;

-- line_state (line-evaluator.md section 3). One row per Line; no foreign key (LINES owns `lines`).
CREATE TABLE IF NOT EXISTS line_state (
    line_id          integer     NOT NULL,
    symbol           text        NOT NULL,
    state            text        NOT NULL CHECK (state IN ('CLEAR_ABOVE', 'CLEAR_BELOW', 'APPROACHING', 'TOUCHED',
                                                           'CROSSED_UP', 'CROSSED_DOWN')),
    side             text        CHECK (side IN ('ABOVE', 'BELOW')),
    geometry_hash    text        NOT NULL,
    level            numeric,
    last_bar_ts      timestamptz NOT NULL,
    state_changed_at timestamptz NOT NULL,
    updated_at       timestamptz NOT NULL,
    CHECK ((side IS NOT NULL) = (state IN ('APPROACHING', 'TOUCHED')))
);
-- RUN-09b: state identity (line_id, fib_level); `level` above stays the line value (price) as before.
ALTER TABLE line_state ADD COLUMN IF NOT EXISTS fib_level numeric;
CREATE UNIQUE INDEX IF NOT EXISTS line_state_identity_idx ON line_state (line_id, (COALESCE(fib_level, 'NaN'::numeric)));
ALTER TABLE line_state DROP CONSTRAINT IF EXISTS line_state_pkey;

-- events (event-store.md section 3). session_date is not stored: it only enters event_id.
CREATE TABLE IF NOT EXISTS events (
    event_id     text        NOT NULL UNIQUE CHECK (event_id ~ '^[0-9a-f]{64}$'),
    family       text        NOT NULL CHECK (family IN ('CHART_LINE', 'SYMBOL_RULE', 'SYSTEM')),
    symbol       text        CHECK ((family = 'SYSTEM') = (symbol IS NULL)),
    subject_id   text        NOT NULL CHECK (subject_id <> ''),
    state_from   text,
    state_to     text        NOT NULL CHECK (state_to <> ''),
    observed_at  timestamptz NOT NULL,
    price        numeric,
    level        numeric,
    context      jsonb       NOT NULL DEFAULT '{}',
    text         text        NOT NULL CHECK (text !~ E'[\\r\\n]'),
    source_ref   text        NOT NULL CHECK (source_ref <> ''),
    run_id       uuid        NOT NULL,
    digest_id    text,
    created_at   timestamptz NOT NULL DEFAULT now()
);
-- RUN-09 F3: `purge-unsent` sets purged_at; a purged event stays unsent (digest_id NULL) but is never sent.
ALTER TABLE events ADD COLUMN IF NOT EXISTS purged_at timestamptz;
CREATE INDEX IF NOT EXISTS events_unsent_idx ON events (observed_at, event_id) WHERE digest_id IS NULL;
CREATE INDEX IF NOT EXISTS events_symbol_idx ON events (symbol, observed_at);

-- R-EVENTS-08: only digest_id NULL -> value (and, RUN-09 F3, purged_at NULL -> value on an unsent row) may change.
CREATE OR REPLACE FUNCTION events_guard_update() RETURNS trigger AS $fn$
BEGIN
    IF OLD.digest_id IS NULL AND NEW.digest_id IS NOT NULL
       AND (to_jsonb(NEW) - 'digest_id') = (to_jsonb(OLD) - 'digest_id') THEN
        RETURN NEW;
    END IF;
    IF OLD.digest_id IS NULL AND NEW.digest_id IS NULL AND OLD.purged_at IS NULL AND NEW.purged_at IS NOT NULL
       AND (to_jsonb(NEW) - 'purged_at') = (to_jsonb(OLD) - 'purged_at') THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'F-EVENTS-05: events rows are immutable except digest_id NULL -> value';
END;
$fn$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS events_guard_update ON events;
CREATE TRIGGER events_guard_update BEFORE UPDATE ON events
    FOR EACH ROW EXECUTE FUNCTION events_guard_update();

-- runs (operations.md section 3, RunRecord). One row per run; terminal_state RUNNING only until finished_at is set.
CREATE TABLE IF NOT EXISTS runs (
    run_id          uuid        PRIMARY KEY,
    job             text        NOT NULL CHECK (job IN ('hourly', 'heartbeat', 'startup')),
    scheduled_for   timestamptz,
    started_at      timestamptz NOT NULL,
    finished_at     timestamptz,
    terminal_state  text        NOT NULL CHECK (terminal_state IN ('RUNNING', 'SENT', 'SENT_DRY_RUN', 'SUPPRESSED', 'DEGRADED', 'SKIPPED')),
    exchanges_due   text[],
    rules_ran       boolean,
    symbols_total   integer,
    symbols_stale   integer,
    events_written  jsonb,
    digest_parts_sent integer,
    step_results    jsonb,
    failure_ids     text[],
    error_summary   text,
    build_ref       text
);
-- RUN-09 F2: databases created before SENT_DRY_RUN existed get the widened CHECK (idempotent).
ALTER TABLE runs DROP CONSTRAINT IF EXISTS runs_terminal_state_check;
ALTER TABLE runs ADD CONSTRAINT runs_terminal_state_check
    CHECK (terminal_state IN ('RUNNING', 'SENT', 'SENT_DRY_RUN', 'SUPPRESSED', 'DEGRADED', 'SKIPPED'));
CREATE INDEX IF NOT EXISTS runs_job_sched_idx ON runs (job, scheduled_for);
CREATE INDEX IF NOT EXISTS runs_running_idx ON runs (started_at) WHERE terminal_state = 'RUNNING';

-- digests (digest-sender.md section 3). One row per message part accepted by Telegram (2xx); a dry run writes no row.
CREATE TABLE IF NOT EXISTS digests (
    digest_id    text        PRIMARY KEY CHECK (digest_id <> ''),
    run_id       uuid        NOT NULL,
    part_no      integer     NOT NULL CHECK (part_no >= 1),
    part_count   integer     NOT NULL CHECK (part_count >= part_no),
    event_count  integer     NOT NULL CHECK (event_count >= 0),
    char_count   integer     NOT NULL CHECK (char_count >= 0),
    sent_at      timestamptz NOT NULL
);

-- rule_state (rule-evaluator.md section 3). One row per (symbol, rule_id); last_session_date is the evaluation cursor.
-- No holdings, order, size or cash column (R-RULES-12).
CREATE TABLE IF NOT EXISTS rule_state (
    symbol            text        NOT NULL,
    rule_id           text        NOT NULL,
    state             text        NOT NULL CHECK (state <> ''),
    state_since       date        NOT NULL,
    last_session_date date        NOT NULL,
    inputs            jsonb       NOT NULL DEFAULT '{}',
    updated_at        timestamptz NOT NULL,
    run_id            uuid        NOT NULL,
    PRIMARY KEY (symbol, rule_id)
);
