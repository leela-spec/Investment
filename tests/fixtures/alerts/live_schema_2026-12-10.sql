--
-- PostgreSQL database dump
--


-- Dumped from database version 16.15 (Debian 16.15-1.pgdg12+2)
-- Dumped by pg_dump version 16.15 (Debian 16.15-1.pgdg12+2)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: public; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA public;


--
-- Name: SCHEMA public; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA public IS 'standard public schema';


--
-- Name: events_guard_update(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.events_guard_update() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: bars; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bars (
    symbol text NOT NULL,
    "interval" text NOT NULL,
    ts_utc timestamp with time zone NOT NULL,
    session_date date NOT NULL,
    open numeric NOT NULL,
    high numeric NOT NULL,
    low numeric NOT NULL,
    close numeric NOT NULL,
    volume bigint NOT NULL,
    complete boolean NOT NULL,
    fetched_at timestamp with time zone NOT NULL,
    source text DEFAULT 'yfinance'::text NOT NULL,
    CONSTRAINT bars_interval_check CHECK (("interval" = ANY (ARRAY['1d'::text, '1h'::text]))),
    CONSTRAINT bars_source_check CHECK ((source = 'yfinance'::text))
);


--
-- Name: digests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.digests (
    digest_id text NOT NULL,
    run_id uuid NOT NULL,
    part_no integer NOT NULL,
    part_count integer NOT NULL,
    event_count integer NOT NULL,
    char_count integer NOT NULL,
    sent_at timestamp with time zone NOT NULL,
    CONSTRAINT digests_char_count_check CHECK ((char_count >= 0)),
    CONSTRAINT digests_check CHECK ((part_count >= part_no)),
    CONSTRAINT digests_digest_id_check CHECK ((digest_id <> ''::text)),
    CONSTRAINT digests_event_count_check CHECK ((event_count >= 0)),
    CONSTRAINT digests_part_no_check CHECK ((part_no >= 1))
);


--
-- Name: events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.events (
    event_id text NOT NULL,
    family text NOT NULL,
    symbol text,
    subject_id text NOT NULL,
    state_from text,
    state_to text NOT NULL,
    observed_at timestamp with time zone NOT NULL,
    price numeric,
    level numeric,
    context jsonb DEFAULT '{}'::jsonb NOT NULL,
    text text NOT NULL,
    source_ref text NOT NULL,
    run_id uuid NOT NULL,
    digest_id text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    purged_at timestamp with time zone,
    CONSTRAINT events_check CHECK (((family = 'SYSTEM'::text) = (symbol IS NULL))),
    CONSTRAINT events_event_id_check CHECK ((event_id ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT events_family_check CHECK ((family = ANY (ARRAY['CHART_LINE'::text, 'SYMBOL_RULE'::text, 'SYSTEM'::text]))),
    CONSTRAINT events_source_ref_check CHECK ((source_ref <> ''::text)),
    CONSTRAINT events_state_to_check CHECK ((state_to <> ''::text)),
    CONSTRAINT events_subject_id_check CHECK ((subject_id <> ''::text)),
    CONSTRAINT events_text_check CHECK ((text !~ '[\r\n]'::text))
);


--
-- Name: line_state; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.line_state (
    line_id integer NOT NULL,
    symbol text NOT NULL,
    state text NOT NULL,
    side text,
    geometry_hash text NOT NULL,
    level numeric,
    last_bar_ts timestamp with time zone NOT NULL,
    state_changed_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    fib_level numeric,
    CONSTRAINT line_state_check CHECK (((side IS NOT NULL) = (state = ANY (ARRAY['APPROACHING'::text, 'TOUCHED'::text])))),
    CONSTRAINT line_state_side_check CHECK ((side = ANY (ARRAY['ABOVE'::text, 'BELOW'::text]))),
    CONSTRAINT line_state_state_check CHECK ((state = ANY (ARRAY['CLEAR_ABOVE'::text, 'CLEAR_BELOW'::text, 'APPROACHING'::text, 'TOUCHED'::text, 'CROSSED_UP'::text, 'CROSSED_DOWN'::text])))
);


--
-- Name: lines; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.lines (
    line_id integer NOT NULL,
    symbol text NOT NULL,
    kind text NOT NULL,
    p1_time_utc timestamp with time zone NOT NULL,
    p1_price numeric NOT NULL,
    p2_time_utc timestamp with time zone,
    p2_price numeric,
    extension text NOT NULL,
    timeframe text NOT NULL,
    layout text NOT NULL,
    label text,
    color text,
    geometry_hash text NOT NULL,
    source_sha text NOT NULL,
    read_at timestamp with time zone NOT NULL,
    first_seen_at timestamp with time zone NOT NULL,
    removed_at timestamp with time zone,
    level numeric,
    CONSTRAINT lines_extension_check CHECK ((extension = ANY (ARRAY['FLAT_ALL'::text, 'FLAT_FROM_P1'::text, 'SLOPED_ALL'::text]))),
    CONSTRAINT lines_geometry_hash_check CHECK ((geometry_hash ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT lines_kind_check CHECK ((kind = ANY (ARRAY['hline'::text, 'hray'::text, 'trend'::text, 'ray'::text, 'extended'::text, 'fib'::text, 'fibext'::text]))),
    CONSTRAINT lines_level_check CHECK (((kind = ANY (ARRAY['fib'::text, 'fibext'::text])) = (level IS NOT NULL))),
    CONSTRAINT lines_p2_check CHECK ((((kind = ANY (ARRAY['hline'::text, 'hray'::text, 'fib'::text, 'fibext'::text])) AND (p2_time_utc IS NULL) AND (p2_price IS NULL)) OR ((kind <> ALL (ARRAY['hline'::text, 'hray'::text, 'fib'::text, 'fibext'::text])) AND (p2_time_utc IS NOT NULL) AND (p2_price IS NOT NULL)))),
    CONSTRAINT lines_source_sha_check CHECK ((source_sha ~ '^[0-9a-f]{40}$'::text))
);


--
-- Name: rule_state; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rule_state (
    symbol text NOT NULL,
    rule_id text NOT NULL,
    state text NOT NULL,
    state_since date NOT NULL,
    last_session_date date NOT NULL,
    inputs jsonb DEFAULT '{}'::jsonb NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    run_id uuid NOT NULL,
    CONSTRAINT rule_state_rule_id_check CHECK ((rule_id = ANY (ARRAY['RULE-MA200'::text, 'RULE-MA50-200'::text, 'RULE-STOCH-ZONE'::text, 'RULE-RSI-WEEKLY'::text, 'RULE-MA200-SLOPE'::text, 'RULE-MA200-WHIPSAW'::text, 'RULE-MA-CONTRACTION'::text, 'RULE-STOCH-CROSS'::text, 'RULE-LIQ-ADTV'::text, 'RULE-LIQ-PRICE'::text, 'RULE-DD-SYMBOL'::text, 'RULE-SYM-ATR-ACCEL'::text, 'RULE-SYM-OVERLAP'::text, 'RULE-TREND-STRUCT'::text, 'RULE-TREND-BREAK'::text, 'RULE-SYM-RETRACE'::text, 'RULE-VOL-BREAKOUT'::text, 'RULE-VOL-IMPULSE'::text, 'RULE-TRL-RELHILO'::text, 'RULE-TRL-DON14'::text, 'RULE-TRL-DON10'::text, 'RULE-TRL-POLICY'::text, 'RULE-TREND-ALIGN'::text, 'RULE-TREND-CORRECTION'::text, 'RULE-MKT-REGIME'::text, 'RULE-MKT-CX-TRENDY-RETRACE'::text, 'RULE-MKT-CX-MOM-OVERLAP'::text, 'RULE-CX-RALLY-BELOW-MA200'::text, 'RULE-CX-MA-VS-STRUCTURE'::text, 'RULE-CX-CONTRACTION-CHOP'::text, 'RULE-CX-OSC-TRENDLESS'::text, 'RULE-CX-STOCH-VS-POWER'::text, 'RULE-CX-VOL-TRENDLESS'::text, 'RULE-CX-VOL-CHOPPY'::text, 'RULE-CX-VOL-MOMENTUM-WEAK'::text, 'RULE-CX-RESUME-CHOPPY'::text, 'RULE-CX-LIQ-SIGNAL'::text]))),
    CONSTRAINT rule_state_state_check CHECK ((state <> ''::text))
);


--
-- Name: runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.runs (
    run_id uuid NOT NULL,
    job text NOT NULL,
    scheduled_for timestamp with time zone,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone,
    terminal_state text NOT NULL,
    exchanges_due text[],
    rules_ran boolean,
    symbols_total integer,
    symbols_stale integer,
    events_written jsonb,
    digest_parts_sent integer,
    step_results jsonb,
    failure_ids text[],
    error_summary text,
    build_ref text,
    CONSTRAINT runs_job_check CHECK ((job = ANY (ARRAY['hourly'::text, 'heartbeat'::text, 'startup'::text]))),
    CONSTRAINT runs_terminal_state_check CHECK ((terminal_state = ANY (ARRAY['RUNNING'::text, 'SENT'::text, 'SENT_DRY_RUN'::text, 'SUPPRESSED'::text, 'DEGRADED'::text, 'SKIPPED'::text])))
);


--
-- Name: bars bars_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bars
    ADD CONSTRAINT bars_pkey PRIMARY KEY (symbol, "interval", ts_utc);


--
-- Name: digests digests_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.digests
    ADD CONSTRAINT digests_pkey PRIMARY KEY (digest_id);


--
-- Name: events events_event_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_event_id_key UNIQUE (event_id);


--
-- Name: rule_state rule_state_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rule_state
    ADD CONSTRAINT rule_state_pkey PRIMARY KEY (symbol, rule_id);


--
-- Name: runs runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.runs
    ADD CONSTRAINT runs_pkey PRIMARY KEY (run_id);


--
-- Name: events_symbol_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX events_symbol_idx ON public.events USING btree (symbol, observed_at);


--
-- Name: events_unsent_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX events_unsent_idx ON public.events USING btree (observed_at, event_id) WHERE (digest_id IS NULL);


--
-- Name: line_state_identity_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX line_state_identity_idx ON public.line_state USING btree (line_id, COALESCE(fib_level, 'NaN'::numeric));


--
-- Name: lines_active_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX lines_active_idx ON public.lines USING btree (symbol) WHERE (removed_at IS NULL);


--
-- Name: lines_identity_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX lines_identity_idx ON public.lines USING btree (line_id, COALESCE(level, 'NaN'::numeric));


--
-- Name: runs_job_sched_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX runs_job_sched_idx ON public.runs USING btree (job, scheduled_for);


--
-- Name: runs_running_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX runs_running_idx ON public.runs USING btree (started_at) WHERE (terminal_state = 'RUNNING'::text);


--
-- Name: events events_guard_update; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER events_guard_update BEFORE UPDATE ON public.events FOR EACH ROW EXECUTE FUNCTION public.events_guard_update();


--
-- PostgreSQL database dump complete
--


