"""Fixtures for the alerts tests. Prices are REAL yfinance downloads (tests/fixtures/alerts/*.csv,
2y daily + last 5 days hourly for NVDA, SAP.DE, ^GDAXI, fetched 2026-12-09). Nothing is invented."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from ipos.alerts import price
from ipos.alerts.models import UniverseEntry

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "alerts"
SYMS = {"NVDA": "XNAS", "SAP.DE": "XETR", "^GDAXI": "XETR"}
# download time of the 1h fixture (18:55 +01:00): the NVDA 17:30 UTC bar is still forming
NOW = datetime(2026, 12, 9, 17, 55, tzinfo=timezone.utc)

# TickView @ 8056c2f: tickview/logic/cache.py lines 44-53 (drawings) and 169-171, 176-177 (migrations).
DRAWINGS_BASE = """
CREATE TABLE IF NOT EXISTS drawings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    source     TEXT    NOT NULL,
    symbol     TEXT    NOT NULL,
    timeframe  TEXT    NOT NULL,
    kind       TEXT    NOT NULL,
    points     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_drawings ON drawings (source, symbol, timeframe);
ALTER TABLE drawings ADD COLUMN color TEXT;
ALTER TABLE drawings ADD COLUMN text TEXT;
ALTER TABLE drawings ADD COLUMN options TEXT;
"""
DRAWINGS_LAYOUT = """
ALTER TABLE drawings ADD COLUMN layout TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_drawings_layout ON drawings (layout);
"""


def _read(sym: str, interval: str) -> pd.DataFrame:
    df = pd.read_csv(FIX / f"{sym.replace('^', '')}_{interval}.csv", index_col=0, parse_dates=True)
    if interval == "1h":  # shape of the real batched frame: one common tz
        df.index = pd.DatetimeIndex(df.index).tz_convert("Europe/Berlin")
    return df


def batch(interval: str, syms=tuple(SYMS)) -> pd.DataFrame:
    """Batched frame like yf.download(group_by='ticker'): columns (Ticker, Price), union index."""
    return pd.concat({s: _read(s, interval) for s in syms}, axis=1, sort=True)


@pytest.fixture
def frame_1h() -> pd.DataFrame:
    return batch("1h")


@pytest.fixture
def frame_1d() -> pd.DataFrame:
    return batch("1d")


def real_bars(interval: str) -> dict[str, list]:
    """The real fixture frames through the real PRICE conversion (F15 perf: computed once per session by the fixtures below)."""
    entries = [UniverseEntry(s, c, s, False) for s, c in SYMS.items()]
    out_bars, res = price.collect_bars(entries, interval, batch(interval), "", NOW)
    assert res.failed == []
    out: dict[str, list] = {}
    for b in sorted(out_bars, key=lambda b: (b.symbol, b.ts_utc)):
        out.setdefault(b.symbol, []).append(b)
    return out


@pytest.fixture(scope="session")
def daily() -> dict[str, list]:
    return real_bars("1d")


@pytest.fixture(scope="session")
def hourly() -> dict[str, list]:
    return real_bars("1h")


@pytest.fixture(scope="session")
def bars(daily) -> dict[str, list]:
    """Daily Bars per symbol (the RULES tests' input). Shared and read-only: Bar is a frozen record, tests copy before editing."""
    return daily


def make_tickview_db(data_dir: Path, with_layout: bool = True) -> sqlite3.Connection:
    """TickView-schema SQLite in WAL mode. The writer stays open (TickView keeps writing)."""
    conn = sqlite3.connect(data_dir / "tickview.db")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(DRAWINGS_BASE + (DRAWINGS_LAYOUT if with_layout else ""))
    conn.execute("PRAGMA user_version=4")  # cache.py:282 sets 4 (RL-03); the LINES default compares to it
    conn.commit()
    return conn


def add_drawing(conn, id_, symbol, kind, points, source="yahoo", timeframe="1D", layout="", text=None):
    # SYNTHETIC drawing row: ids, times and prices are made up for the test, not owner data.
    import json

    cols = "id, source, symbol, timeframe, kind, points, text" + (", layout" if _has_layout(conn) else "")
    vals = [id_, source, symbol, timeframe, kind, json.dumps(points), text] + ([layout] if _has_layout(conn) else [])
    conn.execute(f"INSERT INTO drawings ({cols}) VALUES ({', '.join('?' * len(vals))})", vals)
    conn.commit()


def _has_layout(conn) -> bool:
    return "layout" in [r[1] for r in conn.execute("PRAGMA table_info(drawings)")]


@pytest.fixture
def tv(tmp_path):
    conn = make_tickview_db(tmp_path)
    yield tmp_path, conn
    conn.close()


# --- real Postgres in a throwaway schema (EVENTS trigger, rollback and dedupe need the real engine) ---------
ENV_FILE = Path.home() / ".config" / "ipos-alerts" / "ipos-alerts.env"


def _pg_env() -> dict:
    """DB_* from the process env, else from the app env file (parsed, never printed or logged)."""
    import os

    env = {k: v for k, v in os.environ.items() if k.startswith("DB_")}
    if "DB_PASSWORD" not in env and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and k.startswith("DB_") and v:
                env.setdefault(k, v)
    env.setdefault("DB_PORT", "5432")
    env.setdefault("DB_DATABASE", "priv_ipos_alerts")
    env.setdefault("DB_USERNAME", "priv_ipos_alerts_app")
    return env


def _pg_host(env: dict) -> str:
    import os
    import socket
    import subprocess

    host = os.environ.get("IPOS_TEST_DB_HOST") or env.get("DB_HOST", "postgres")
    try:
        socket.getaddrinfo(host, int(env["DB_PORT"]))
        return host
    except OSError:
        pass
    try:  # WSL host: the shared Postgres container is reachable at its network IP
        out = subprocess.run(["docker", "inspect", "ki-basis-shared-postgres", "--format",
                              "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}"],
                             capture_output=True, text=True, timeout=10).stdout.split()
        return out[0] if out else host
    except (OSError, subprocess.SubprocessError):
        return host


# --- Postgres isolation (R1 F15) ---------------------------------------------------------------------------------
# The app role cannot create a database (`rolcreatedb` is false), so tests use ONE throwaway schema per session on the
# shared instance (`ipos_alerts_test_<uuid>`, migrations applied once), pinned by `search_path` with no `public`, so the
# live tables are unreachable by name. Each test gets a connection to that schema with its tables truncated. The schema
# is dropped at session end; the next session also drops leftovers of a crashed one (same prefix only).
# IPOS_REQUIRE_DB=1 (or CI=true) turns "no database" from a skip into a failure.
TEST_SCHEMA_PREFIX = "ipos_alerts_test_"
_DB_STATE: dict = {"reason": None, "skipped": 0}


def _require_db() -> bool:
    import os

    return os.environ.get("IPOS_REQUIRE_DB") == "1" or os.environ.get("CI", "").lower() in ("1", "true")


def _db_unavailable(reason: str):
    _DB_STATE["reason"] = reason
    if _require_db():
        pytest.fail(f"database tests are required (IPOS_REQUIRE_DB=1 or CI) but: {reason}", pytrace=False)
    _DB_STATE["skipped"] += 1
    pytest.skip(reason)


def _pg_connect(env: dict, schema: str | None = None):
    import psycopg

    options = f"-c search_path={schema}" if schema else None
    return psycopg.connect(host=_pg_host(env), port=int(env["DB_PORT"]), dbname=env["DB_DATABASE"],
                           user=env["DB_USERNAME"], password=env["DB_PASSWORD"], autocommit=True, connect_timeout=5,
                           options=options)


@pytest.fixture(scope="session")
def _pg_session():
    """(env, schema) of the session schema with every migration applied, or (None, reason) when there is no database;
    the tests that need it then skip with that reason, or fail under IPOS_REQUIRE_DB=1 / CI."""
    import uuid

    import psycopg

    from ipos.alerts import migrate

    env = _pg_env()
    if "DB_PASSWORD" not in env:
        yield None, "no DB_PASSWORD (env or ~/.config/ipos-alerts/ipos-alerts.env)"
        return
    try:
        admin = _pg_connect(env)
    except psycopg.OperationalError as exc:
        yield None, f"Postgres unreachable: {type(exc).__name__}"
        return
    for (name,) in admin.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name LIKE %s",
                                 (TEST_SCHEMA_PREFIX + "%",)).fetchall():  # leftovers of a crashed session
        admin.execute(f'DROP SCHEMA "{name}" CASCADE')
    schema = TEST_SCHEMA_PREFIX + uuid.uuid4().hex[:12]
    admin.execute(f"CREATE SCHEMA {schema}")
    try:
        conn = _pg_connect(env, schema)
        migrate.migrate(conn)
        conn.close()
        yield env, schema
    finally:
        admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        admin.close()


@pytest.fixture
def pg(_pg_session):
    """Autocommit connection on the session schema (all migrations applied), tables empty at the start of the test."""
    env, schema = _pg_session
    if env is None:
        _db_unavailable(schema)
    conn = _pg_connect(env, schema)
    if "tables" not in _DB_STATE:  # the migrated table list is fixed for the session: one query, not one per test
        _DB_STATE["tables"] = [r[0] for r in conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = %s AND tablename <> 'schema_migrations'", (schema,)).fetchall()]
    conn.execute("TRUNCATE " + ", ".join(_DB_STATE["tables"]))
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def pg_scratch(_pg_session):
    """Factory for an EMPTY private schema (no migration applied) for tests that change the structure: call it, use the
    returned (connection, schema); the schema is dropped at teardown."""
    import uuid

    env, reason = _pg_session
    if env is None:
        _db_unavailable(reason)
    made: list = []

    def make():
        schema = TEST_SCHEMA_PREFIX + "s" + uuid.uuid4().hex[:10]
        admin = _pg_connect(env)
        admin.execute(f"CREATE SCHEMA {schema}")
        conn = _pg_connect(env, schema)
        made.append((admin, conn, schema))
        return conn, schema

    yield make
    for admin, conn, schema in made:
        conn.close()
        admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        admin.close()


@pytest.fixture
def locks(pg):
    """Second connection for the run lock: advisory locks belong to a session, the table access stays on `pg`."""
    import psycopg

    env = _pg_env()
    conn = psycopg.connect(host=_pg_host(env), port=int(env["DB_PORT"]), dbname=env["DB_DATABASE"],
                           user=env["DB_USERNAME"], password=env["DB_PASSWORD"], autocommit=True, connect_timeout=5)
    yield conn
    conn.close()


def pytest_report_header(config):
    return "ipos-alerts database tests: schema per session on the shared Postgres (IPOS_REQUIRE_DB=1 makes a missing DB fail)"


def pytest_terminal_summary(terminalreporter):
    if _DB_STATE["skipped"]:
        terminalreporter.write_line(f"DATABASE TESTS SKIPPED: {_DB_STATE['skipped']} (reason: {_DB_STATE['reason']}); set "
                                    "IPOS_REQUIRE_DB=1 to fail instead", yellow=True, bold=True)
