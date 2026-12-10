"""Universe loader (R-PRICE-01/02, DF12 skip rule) and settings from the environment.

Secrets come from env only and have no default. Env key names follow operations.md section 8:
DB_HOST, DB_PORT, DB_DATABASE, DB_USERNAME, DB_PASSWORD; TICKVIEW_DATA_DIR (R-LINES-23).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional

import yaml

from .models import ALLOWED_CALENDARS, UniverseEntry

DEFAULT_UNIVERSE_PATH = Path(__file__).resolve().parents[2] / "configs" / "alert_universe.yaml"  # baked copy: fallback
MOUNTED_UNIVERSE_PATH = "/config/alert_universe.yaml"  # RUN-09 F4: read-only bind mount of the repo file
_FIELDS = {"symbol", "calendar", "name", "in_holdings"}
_OPTIONAL = {"needs_owner_check"}
DEFAULT_TICKVIEW_DATA_DIR = "/tickview-data"  # line-source.md section 8 `drawings_path` dir


class UniverseError(ValueError):
    """Universe file invalid: the run aborts with F-PRICE-05 before any download."""

    failure_id = "F-PRICE-05"


class SettingsError(RuntimeError):
    """Required env key missing. The message names keys only, never values."""


@dataclass(frozen=True)
class Universe:
    entries: list[UniverseEntry]  # downloadable entries
    skipped: list[UniverseEntry]  # needs_owner_check: true (DF12)

    def skipped_line(self) -> Optional[str]:
        """One SYSTEM line naming all skipped entries, or None when nothing is skipped."""
        if not self.skipped:
            return None
        names = ", ".join(e.symbol for e in self.skipped)
        return f"universe: {len(self.skipped)} entries skipped (needs_owner_check): {names}"


def _entry(i: int, raw: object) -> tuple[UniverseEntry, bool]:
    if not isinstance(raw, dict):
        raise UniverseError(f"entry {i}: not a mapping")
    keys = set(raw)
    if keys - _FIELDS - _OPTIONAL or _FIELDS - keys:
        raise UniverseError(f"entry {i}: keys must be {sorted(_FIELDS)} (+ optional needs_owner_check)")
    for k in ("symbol", "calendar", "name"):
        if not isinstance(raw[k], str) or not raw[k].strip():
            raise UniverseError(f"entry {i}: {k} must be a non-empty string")
    if raw["calendar"] not in ALLOWED_CALENDARS:
        raise UniverseError(f"entry {i} ({raw['symbol']}): calendar {raw['calendar']!r} not in {ALLOWED_CALENDARS}")
    if not isinstance(raw["in_holdings"], bool):
        raise UniverseError(f"entry {i} ({raw['symbol']}): in_holdings must be a bool")
    check = raw.get("needs_owner_check", False)
    if not isinstance(check, bool):
        raise UniverseError(f"entry {i} ({raw['symbol']}): needs_owner_check must be a bool")
    e = UniverseEntry(raw["symbol"].strip(), raw["calendar"], raw["name"].strip(), raw["in_holdings"])
    return e, check


def universe_path(env: Mapping[str, str] | None = None) -> Path:
    """RUN-09 F4: `ALERT_UNIVERSE_PATH` (default /config/alert_universe.yaml); the baked copy when that file is absent."""
    env = os.environ if env is None else env
    p = Path(env.get("ALERT_UNIVERSE_PATH") or MOUNTED_UNIVERSE_PATH)
    return p if p.is_file() else DEFAULT_UNIVERSE_PATH


def load_universe(path: Path | str | None = None) -> Universe:
    """Load and validate the universe. Any invalid entry aborts the whole load (F-PRICE-05)."""
    if path is None:
        path = universe_path()
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise UniverseError(f"cannot read universe file: {type(exc).__name__}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("universe"), list):
        raise UniverseError("top-level `universe:` list missing")
    entries: list[UniverseEntry] = []
    skipped: list[UniverseEntry] = []
    seen: set[str] = set()
    for i, raw in enumerate(data["universe"]):
        entry, check = _entry(i, raw)
        if entry.symbol in seen:
            raise UniverseError(f"duplicate symbol {entry.symbol}")
        seen.add(entry.symbol)
        (skipped if check else entries).append(entry)
    return Universe(entries, skipped)


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    database: str
    username: str
    password: str = field(repr=False)


def db_settings(env: Mapping[str, str] | None = None) -> DbSettings:
    env = os.environ if env is None else env
    keys = ("DB_HOST", "DB_PORT", "DB_DATABASE", "DB_USERNAME", "DB_PASSWORD")
    missing = [k for k in keys if not env.get(k)]
    if missing:
        raise SettingsError("missing env keys: " + ", ".join(missing))
    return DbSettings(env["DB_HOST"], int(env["DB_PORT"]), env["DB_DATABASE"], env["DB_USERNAME"], env["DB_PASSWORD"])


def tickview_data_dir(env: Mapping[str, str] | None = None) -> Path:
    env = os.environ if env is None else env
    return Path(env.get("TICKVIEW_DATA_DIR") or DEFAULT_TICKVIEW_DATA_DIR)
