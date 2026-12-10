"""R1 F06 (RUN-17b): versioned schema. Fresh install, upgrade from the live schema of 2026-12-10 (a real `pg_dump
--schema-only -n public` of priv_ipos_alerts taken through the app role, tests/fixtures/alerts/live_schema_2026-12-10.sql),
refusals, the advisory lock, `init-db` and `serve`. Every Postgres test runs in its own scratch schema."""

from __future__ import annotations

import argparse
import hashlib
import re
from datetime import timedelta
from pathlib import Path

import psycopg
import pytest

from ipos.alerts import cli, db, migrate, ops
from tests.alerts.test_ops import Keep, at, make_ctx  # noqa: F401

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "alerts" / "live_schema_2026-12-10.sql"
LATEST = migrate.code_version()


def restore_live_schema(conn, schema: str) -> None:
    """Load the live dump into `schema`: the dump is qualified with `public.`; the schema and search_path lines go."""
    sql = FIX.read_text(encoding="utf-8")
    sql = sql.replace("public.", f"{schema}.")
    sql = "\n".join(line for line in sql.splitlines()
                    if not line.startswith("CREATE SCHEMA") and "set_config('search_path'" not in line)
    conn.execute(sql)


def structure(conn, schema: str) -> dict:
    """Columns, constraints and indexes of the schema, with its own name removed, for a fresh-vs-upgraded comparison."""
    cols = conn.execute("SELECT table_name, column_name, data_type, is_nullable, column_default FROM information_schema."
                        "columns WHERE table_schema = %s AND table_name <> 'schema_migrations'", (schema,)).fetchall()
    cons = conn.execute("SELECT c.relname, k.conname, pg_get_constraintdef(k.oid) FROM pg_constraint k JOIN pg_class c ON "
                        "c.oid = k.conrelid JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s AND "
                        "c.relname <> 'schema_migrations'", (schema,)).fetchall()
    idx = conn.execute("SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = %s AND tablename <> "
                       "'schema_migrations'", (schema,)).fetchall()
    trg = conn.execute("SELECT event_object_table, trigger_name FROM information_schema.triggers WHERE "
                       "trigger_schema = %s", (schema,)).fetchall()
    clean = lambda rows: sorted(tuple(str(x).replace(schema, "S") for x in r) for r in rows)  # noqa: E731
    return {"columns": clean(cols), "constraints": clean(cons), "indexes": clean(idx), "triggers": clean(trg)}


SYNTHETIC_ROWS = [  # rows that exist before the upgrade (synthetic: made up for this test, not owner data)
    "INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state) VALUES "
    "(gen_random_uuid(), 'hourly', '2026-12-09 09:25+00', now(), 'SENT_DRY_RUN')",
    "INSERT INTO rule_state VALUES ('NVDA', 'RULE-CX-LIQ-SIGNAL', 'LIQUID', '2026-12-09', '2026-12-09', '{}', now(), "
    "gen_random_uuid())",
    "INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, run_id) VALUES "
    f"('{'a' * 64}', 'SYSTEM', NULL, 'OPS-HEARTBEAT', 'ALIVE', now(), 'heartbeat', 'ops', gen_random_uuid())",
    "INSERT INTO bars VALUES ('NVDA', '1d', '2026-12-09 00:00+00', '2026-12-09', 1, 2, 0.5, 1.5, 100, true, now(), 'yfinance')",
]


# --- fresh install ----------------------------------------------------------------------------------------------------------
def test_fresh_install_applies_every_migration_once_and_a_second_run_applies_nothing(pg_scratch):
    conn, _ = pg_scratch()
    assert migrate.current_version(conn) == 0
    assert migrate.migrate(conn) == list(range(1, LATEST + 1))
    assert migrate.migrate(conn) == []
    assert migrate.check_version(conn) == LATEST == 4
    rows = conn.execute("SELECT version, name, length(checksum) FROM schema_migrations ORDER BY version").fetchall()
    assert rows == [(1, "init", 64), (2, "drop_rule_id_check", 64), (3, "runs_job_scheduled_unique", 64),
                    (4, "track_families_daily_job", 64)]
    names = {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()").fetchall()}
    assert names == {"bars", "lines", "line_state", "events", "runs", "digests", "rule_state", "schema_migrations"}


def test_fresh_install_has_no_rule_id_check_and_a_unique_run_per_slot(pg_scratch):
    conn, _ = pg_scratch()
    migrate.migrate(conn)
    assert conn.execute("SELECT count(*) FROM pg_constraint WHERE conname = 'rule_state_rule_id_check' AND conrelid = 'rule_state'::regclass").fetchone()[0] == 0
    ins = ("INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state) VALUES "
           "(gen_random_uuid(), %s, %s, now(), 'SKIPPED')")
    conn.execute(ins, ("hourly", "2026-12-09 09:25+00"))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(ins, ("hourly", "2026-12-09 09:25+00"))
    conn.execute(ins, ("heartbeat", "2026-12-09 09:25+00"))  # other job, same time
    conn.execute(ins, ("startup", None))
    conn.execute(ins, ("startup", None))  # NULL slots never conflict


# --- upgrade from today's schema ------------------------------------------------------------------------------------------
def test_upgrade_from_the_live_schema_keeps_rows_and_equals_a_fresh_install(pg_scratch):
    old, old_schema = pg_scratch()
    restore_live_schema(old, old_schema)
    assert old.execute("SELECT to_regclass('schema_migrations')").fetchone()[0] is None  # today's DB has no version table
    assert old.execute("SELECT count(*) FROM pg_constraint WHERE conname = 'rule_state_rule_id_check' AND conrelid = 'rule_state'::regclass").fetchone()[0] == 1
    for sql in SYNTHETIC_ROWS:
        old.execute(sql)
    assert migrate.migrate(old) == [1, 2, 3, 4]
    assert migrate.check_version(old) == LATEST
    assert old.execute("SELECT count(*) FROM pg_constraint WHERE conname = 'rule_state_rule_id_check' AND conrelid = 'rule_state'::regclass").fetchone()[0] == 0
    counts = {t: old.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("runs", "rule_state", "events", "bars")}
    assert counts == {"runs": 1, "rule_state": 1, "events": 1, "bars": 1}  # nothing lost
    with pytest.raises(psycopg.errors.UniqueViolation):  # the new constraint guards the migrated table
        old.execute("INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state) VALUES "
                    "(gen_random_uuid(), 'hourly', '2026-12-09 09:25+00', now(), 'SKIPPED')")
    with pytest.raises(psycopg.errors.RaiseException, match="F-EVENTS-05"):  # the immutability trigger survived
        old.execute("UPDATE events SET text = 'changed'")
    fresh, fresh_schema = pg_scratch()
    migrate.migrate(fresh)
    assert structure(old, old_schema) == structure(fresh, fresh_schema)


def test_upgrade_accepts_a_rule_id_the_old_check_would_have_refused(pg_scratch):
    conn, schema = pg_scratch()
    restore_live_schema(conn, schema)
    migrate.migrate(conn)
    conn.execute("INSERT INTO rule_state VALUES ('X', 'RULE-FUTURE-WAVE', 'S', '2026-12-09', '2026-12-09', '{}', now(), "
                 "gen_random_uuid())")  # the catalogue, not the database, owns the id list (rules/store.py)


# --- refusals ---------------------------------------------------------------------------------------------------------------
def _fresh(pg_scratch):
    conn, schema = pg_scratch()
    migrate.migrate(conn)
    return conn


def test_refuses_a_database_newer_than_the_code(pg_scratch):
    conn = _fresh(pg_scratch)
    conn.execute("INSERT INTO schema_migrations (version, name, checksum) VALUES (99, 'from_the_future', 'x')")
    for call in (migrate.migrate, migrate.check_version):
        with pytest.raises(migrate.SchemaMismatch, match="newer than the code"):
            call(conn)


def test_refuses_an_older_database_in_the_read_only_check_and_names_init_db(pg_scratch):
    conn, _ = pg_scratch()
    migrate.migrate(conn, migrate.load_migrations()[:1])
    with pytest.raises(migrate.SchemaMismatch, match="init-db"):
        migrate.check_version(conn)
    assert migrate.current_version(conn) == 1  # a check never writes


def test_refuses_an_applied_migration_that_was_edited(pg_scratch):
    conn = _fresh(pg_scratch)
    conn.execute("UPDATE schema_migrations SET checksum = %s WHERE version = 2", (hashlib.sha256(b"other").hexdigest(),))
    with pytest.raises(migrate.SchemaMismatch, match="was edited"):
        migrate.migrate(conn)


def test_refuses_a_database_that_skipped_a_migration(pg_scratch):
    conn = _fresh(pg_scratch)
    conn.execute("DELETE FROM schema_migrations WHERE version = 2")
    with pytest.raises(migrate.SchemaMismatch, match="skipped"):
        migrate.migrate(conn)


def test_a_failing_migration_rolls_back_and_is_not_recorded(pg_scratch):
    conn, _ = pg_scratch()
    ms = migrate.load_migrations()[:1] + [migrate.Migration(2, "broken", "CREATE TABLE half (a int); SELECT 1/0;", "c")]
    with pytest.raises(psycopg.errors.DivisionByZero):
        migrate.migrate(conn, ms)
    assert migrate.current_version(conn) == 1
    assert conn.execute("SELECT to_regclass('half')").fetchone()[0] is None  # all of file 2 rolled back
    assert conn.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND pid = pg_backend_pid()"
                        ).fetchone()[0] == 0  # the lock is released after the failure


def test_migrations_run_under_the_advisory_lock_and_release_it(pg_scratch):
    conn, _ = pg_scratch()
    probe = migrate.Migration(1, "probe", "CREATE TABLE probe AS SELECT count(*) AS n FROM pg_locks WHERE locktype = "
                              "'advisory' AND pid = pg_backend_pid()", "p")
    migrate.migrate(conn, [probe])
    assert conn.execute("SELECT n FROM probe").fetchone()[0] == 1  # held while the file ran
    assert conn.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND pid = pg_backend_pid()"
                        ).fetchone()[0] == 0  # released afterwards


# --- migration files --------------------------------------------------------------------------------------------------------
def test_the_shipped_migrations_are_numbered_without_gaps_and_name_no_trading_column():
    ms = migrate.load_migrations()
    assert [m.version for m in ms] == [1, 2, 3, 4]
    code = re.sub(r"--.*", "", "\n".join(m.sql for m in ms))
    assert not re.search(r"\b(cash|order|position|quantity|shares_held|in_holdings)\b", code, re.I)
    assert "RULE-MA200" not in code  # the rule ids live in the catalogue only


def test_a_gap_or_a_bad_file_name_is_refused(tmp_path):
    (tmp_path / "0001_a.sql").write_text("SELECT 1")
    (tmp_path / "0003_c.sql").write_text("SELECT 1")
    with pytest.raises(migrate.SchemaMismatch, match="gaps"):
        migrate.load_migrations(tmp_path)
    (tmp_path / "0003_c.sql").rename(tmp_path / "three.sql")
    with pytest.raises(migrate.SchemaMismatch, match="does not match"):
        migrate.load_migrations(tmp_path)


# --- init-db and serve ------------------------------------------------------------------------------------------------------
def test_init_db_applies_then_reports_current_and_refuses_a_newer_database(pg_scratch, capsys):
    conn, _ = pg_scratch()
    assert cli.cmd_init_db(conn, argparse.Namespace()) == 0
    assert "schema at version 4; applied 0001, 0002, 0003, 0004" in capsys.readouterr().out
    assert cli.cmd_init_db(conn, argparse.Namespace()) == 0
    assert "nothing (already current)" in capsys.readouterr().out
    conn.execute("INSERT INTO schema_migrations (version, name, checksum) VALUES (99, 'x', 'x')")
    assert cli.cmd_init_db(conn, argparse.Namespace()) == 3
    assert "refused" in capsys.readouterr().err


def _serve(conn, tmp_path, **kw):
    ctx, _ = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 9, 12, 0)}

    def sleep(sec):
        clock["t"] += timedelta(seconds=sec)

    return ops.serve(ctx, connect=lambda: (Keep(conn), Keep(conn)), now_fn=lambda: clock["t"], sleep_fn=sleep, **kw)


def test_serve_refuses_to_start_on_a_database_newer_than_the_code(pg_scratch, tmp_path, capsys):
    conn = _fresh(pg_scratch)
    conn.execute("INSERT INTO schema_migrations (version, name, checksum) VALUES (99, 'from_the_future', 'x')")
    assert _serve(conn, tmp_path, max_jobs=1) == 3
    out = capsys.readouterr().out
    assert "SCHEMA_MISMATCH" in out and "newer than the code" in out and "RUN_START" not in out
    assert conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 0  # no run record, nothing evaluated


def test_serve_applies_pending_migrations_before_it_runs_anything(pg_scratch, tmp_path, capsys):
    conn, _ = pg_scratch()
    migrate.migrate(conn, migrate.load_migrations()[:1])  # an older database: version 1
    assert _serve(conn, tmp_path, max_jobs=1) == 0
    assert migrate.check_version(conn) == LATEST
    out = capsys.readouterr().out
    assert "version=4 applied=0002,0003,0004" in out and out.index("SCHEMA ") < out.index("RUN_START")
    assert conn.execute("SELECT count(*) FROM runs WHERE job = 'startup'").fetchone()[0] == 1


def test_serve_on_a_current_database_applies_nothing(pg_scratch, tmp_path, capsys):
    conn = _fresh(pg_scratch)
    assert _serve(conn, tmp_path, max_jobs=1) == 0
    assert "version=4 applied=-" in capsys.readouterr().out


def test_db_has_no_apply_schema_any_more():
    assert not hasattr(db, "apply_schema") and not (Path(db.__file__).with_name("schema.sql")).exists()
