"""Postgres connection from env. The schema is versioned in `migrate.py`. Import-safe without a database.

psycopg is imported inside connect() so importing this module never needs a driver or a server.
"""

from __future__ import annotations

from typing import Any, Mapping

from .config import db_settings

# R1 F04: bounded waits on every connection. `connect_timeout` ends a half-open connect, `statement_timeout` ends a
# stuck query, `idle_in_transaction_session_timeout` frees locks of a client that stalled inside a transaction, and
# keepalives let the kernel drop a dead peer (R-OPS-04 had them on the lock connection only).
CONNECT_TIMEOUT_S = 10
STATEMENT_TIMEOUT_MS = 60_000
IDLE_IN_TRANSACTION_TIMEOUT_MS = 120_000
APPLICATION_NAME = "ipos-watch"
KEEPALIVES = {"keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3}


def connection_options() -> dict[str, Any]:
    """The psycopg keyword arguments added to every connection; the caller's kwargs override them."""
    return dict(connect_timeout=CONNECT_TIMEOUT_S, application_name=APPLICATION_NAME,
                options=f"-c statement_timeout={STATEMENT_TIMEOUT_MS} "
                        f"-c idle_in_transaction_session_timeout={IDLE_IN_TRANSACTION_TIMEOUT_MS}", **KEEPALIVES)


def connect(env: Mapping[str, str] | None = None, **kwargs: Any):
    """Open a psycopg 3 connection from DB_* env keys (password never logged)."""
    import psycopg  # lazy: keep the module import-safe

    s = db_settings(env)
    return psycopg.connect(
        host=s.host, port=s.port, dbname=s.database, user=s.username, password=s.password,
        **{**connection_options(), **kwargs}
    )


def db_settings_check() -> None:
    """F-OPS-07: raise SettingsError naming missing DB_* keys (never values)."""
    db_settings()
