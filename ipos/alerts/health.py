"""RUN-11 B6: one health model for Docker's HEALTHCHECK (`python -m ipos.alerts.cli healthz`).

Healthy only when all four hold:
  1. the scheduler loop ticked within `TICK_MAX_AGE` (heartbeat file, no database needed);
  2. Postgres answers `SELECT 1`;
  3. during a session window (an exchange of the universe is open) the last finished hourly run is under
     `HOURLY_MAX_AGE` old, counted from the later of that run and the opening of the session;
  4. during a session window the newest complete 1h bar is within `max_age_1h` (lineeval.lag_1h) for at least one
     symbol whose exchange is open.
`check` returns None when healthy, else one line naming the first failed condition. No secret is ever in the text.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

import pandas as pd

from . import db, lineeval
from .config import SettingsError, load_universe, universe_path
from .lineeval import DEFAULT_CONFIG
from .models import UniverseEntry

UTC = timezone.utc
TICK_MAX_AGE = timedelta(minutes=5)
HOURLY_MAX_AGE = timedelta(hours=2)
HEARTBEAT_FILE = "/app-data/heartbeat"


def tick_age(path: str | Path, now: datetime) -> Optional[timedelta]:
    """Age of the loop tick written by `ops.tick`; None when the file is missing or unreadable."""
    try:
        text = Path(path).read_text(encoding="utf-8").strip()
        t = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except (OSError, ValueError):
        return None
    return now - t


def open_sessions(entries: Sequence[UniverseEntry], now: datetime) -> dict[str, datetime]:
    """Calendar code -> UTC open time of the session now running, for each exchange of the universe that is open."""
    from . import ops  # late: ops imports a lot (pandas calendars)

    t = pd.Timestamp(now).tz_convert("UTC")
    out: dict[str, datetime] = {}
    for code in sorted({e.calendar for e in entries}):
        cal = ops.calendar_for(code, now)
        if cal.is_trading_minute(t):
            out[code] = cal.previous_open(t).to_pydatetime()
    return out


def check(env: Mapping[str, str], now: datetime, connect: Callable[[], Any] = db.connect,
          entries: Optional[Sequence[UniverseEntry]] = None) -> Optional[str]:
    """None = healthy; otherwise the reason (one line)."""
    age = tick_age(env.get("HEARTBEAT_PATH") or HEARTBEAT_FILE, now)
    if age is None:
        return "scheduler loop: no tick file"
    if age > TICK_MAX_AGE:
        return f"scheduler loop: last tick {int(age.total_seconds() // 60)} min ago (limit 5)"
    try:
        conn = connect()
    except SettingsError as exc:
        return f"settings: {exc}"
    except Exception as exc:  # noqa: BLE001 - any driver or OS error means "not reachable"; the text carries no host data
        return f"postgres: not reachable ({type(exc).__name__})"
    try:
        conn.execute("SELECT 1").fetchone()
        if entries is None:
            entries = load_universe(universe_path(env)).entries
        sessions = open_sessions(entries, now)
        if not sessions:
            return None  # no exchange of the universe is open: the run and bar checks do not apply
        opened = max(sessions.values())
        last = conn.execute("SELECT max(finished_at) FROM runs WHERE job = 'hourly' "
                            "AND terminal_state <> 'RUNNING'").fetchone()[0]
        ref = max(last, opened) if last is not None else opened
        if now - ref > HOURLY_MAX_AGE:
            return (f"runs: last hourly run {int((now - last).total_seconds() // 60)} min ago during a session"
                    if last is not None else "runs: no hourly run recorded during a session")
        lags: list[tuple[timedelta, str]] = []
        for e in entries:
            if e.calendar not in sessions:
                continue
            hourly = lineeval.load_bars(conn, e.symbol, "1h", now - timedelta(days=14))
            lags.append((lineeval.lag_1h(e, hourly, now, DEFAULT_CONFIG.data_delay_allowance), e.symbol))
        if lags and min(lags)[0] > DEFAULT_CONFIG.max_age_1h:
            best = min(lags)
            limit = int(DEFAULT_CONFIG.max_age_1h.total_seconds() // 60)
            if best[0] == timedelta.max:
                return "bars: no complete 1h bar for any open exchange"
            return (f"bars: newest complete 1h bar {int(best[0].total_seconds() // 60)} min behind "
                    f"(best symbol {best[1]}, limit {limit})")
        return None
    except Exception as exc:  # noqa: BLE001 - a failing query is an unhealthy service, never a crash of the probe
        return f"postgres: query failed ({type(exc).__name__})"
    finally:
        conn.close()


def run(env: Optional[Mapping[str, str]] = None, now: Optional[datetime] = None) -> int:
    """Print one line and return the exit code (0 healthy)."""
    env = os.environ if env is None else env
    reason = check(env, now or datetime.now(UTC))
    if reason is None:
        print("healthz: OK")
        return 0
    print(f"healthz: UNHEALTHY {reason}")
    return 1
