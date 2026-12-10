"""Versioned schema (R1 F06): numbered SQL files in `migrations/`, a `schema_migrations` table and one runner.

`migrate(conn)` applies every pending file, each in its own transaction, under a session advisory lock so that
`serve` and `init-db` never migrate at the same time. It refuses (SchemaMismatch) when the database holds a version
the code does not know (a newer image wrote it), when a recorded checksum differs from the file, or when the recorded
versions skip a migration. `check_version(conn)` is the read-only form for start-up checks.

Import-safe without a database or driver.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

MIGRATIONS_DIR = Path(__file__).with_name("migrations")
LOCK_NAME = "ipos-alerts-migrate"
LOCK_KEY = int.from_bytes(hashlib.sha256(LOCK_NAME.encode()).digest()[:8], "big", signed=True)
_FILE = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    integer     PRIMARY KEY CHECK (version >= 1),
    name       text        NOT NULL,
    checksum   text        NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""


class SchemaMismatch(RuntimeError):
    """The database schema version does not match the code; the service refuses to start (never repaired silently)."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str
    checksum: str


def load_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """All `NNNN_name.sql` files in version order; versions must run 1, 2, 3 ... without gaps or duplicates."""
    found: list[Migration] = []
    for path in sorted(directory.glob("*.sql")):
        m = _FILE.match(path.name)
        if not m:
            raise SchemaMismatch(f"migration file name {path.name!r} does not match NNNN_name.sql")
        sql = path.read_text(encoding="utf-8")
        found.append(Migration(int(m.group(1)), m.group(2), sql, hashlib.sha256(sql.encode("utf-8")).hexdigest()))
    if [x.version for x in found] != list(range(1, len(found) + 1)):
        raise SchemaMismatch("migration versions are not 1..N without gaps: " + ", ".join(str(x.version) for x in found))
    return found


def code_version(migrations: Optional[list[Migration]] = None) -> int:
    """The newest version the code knows."""
    ms = load_migrations() if migrations is None else migrations
    return ms[-1].version if ms else 0


def _applied(conn: Any) -> dict[int, tuple[str, str]]:
    """version -> (name, checksum) of the database; empty when `schema_migrations` does not exist yet."""
    if conn.execute("SELECT to_regclass('schema_migrations')").fetchone()[0] is None:
        return {}
    return {v: (n, c) for v, n, c in conn.execute("SELECT version, name, checksum FROM schema_migrations").fetchall()}


def _verify(applied: dict[int, tuple[str, str]], migrations: list[Migration]) -> None:
    known = {m.version: m for m in migrations}
    if any(v not in known for v in applied):
        raise SchemaMismatch(f"database schema version {max(applied)} is newer than the code (version "
                             f"{code_version(migrations)}); start the image that wrote it or upgrade this one")
    for v, (name, checksum) in sorted(applied.items()):
        if checksum != known[v].checksum or name != known[v].name:
            raise SchemaMismatch(f"migration {v:04d}_{name} in the database differs from the file {known[v].version:04d}_"
                                 f"{known[v].name}.sql (an applied migration was edited)")
    skipped = [m.version for m in migrations if m.version < max(applied, default=0) and m.version not in applied]
    if skipped:
        raise SchemaMismatch("database skipped migration(s) " + ", ".join(f"{v:04d}" for v in skipped))


@contextmanager
def advisory_lock(conn: Any, key: int = LOCK_KEY) -> Iterator[None]:
    conn.execute("SELECT pg_advisory_lock(%s)", (key,))
    try:
        yield
    finally:
        conn.execute("SELECT pg_advisory_unlock(%s)", (key,))


def current_version(conn: Any) -> int:
    """The newest applied version, 0 when none."""
    return max(_applied(conn), default=0)


def check_version(conn: Any, migrations: Optional[list[Migration]] = None) -> int:
    """Read-only: raise SchemaMismatch unless the database is at exactly the code's version; return that version."""
    ms = load_migrations() if migrations is None else migrations
    applied = _applied(conn)
    _verify(applied, ms)
    if max(applied, default=0) != code_version(ms):
        raise SchemaMismatch(f"database schema version {max(applied, default=0)} differs from the code version "
                             f"{code_version(ms)}; run init-db")
    return code_version(ms)


def migrate(conn: Any, migrations: Optional[list[Migration]] = None) -> list[int]:
    """Apply every pending migration under the advisory lock; return the versions applied (empty when current).
    Works on an autocommit connection (each file is wrapped in `conn.transaction()`)."""
    ms = load_migrations() if migrations is None else migrations
    done: list[int] = []
    with advisory_lock(conn):
        with conn.transaction():
            conn.execute(CREATE_TABLE)
        applied = _applied(conn)
        _verify(applied, ms)
        for m in ms:
            if m.version in applied:
                continue
            with conn.transaction():
                conn.execute(m.sql)
                conn.execute("INSERT INTO schema_migrations (version, name, checksum) VALUES (%s, %s, %s)",
                             (m.version, m.name, m.checksum))
            done.append(m.version)
    return done
