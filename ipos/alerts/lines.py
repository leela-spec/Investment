"""LINES: read TickView drawings read-only, validate, diff against the stored snapshot.

Requirements: R-LINES-01..11, R-LINES-13 (no order/holdings data on a Line); rulings RL-17..RL-20 (horizontal kinds
and Fibonacci from any timeframe, sloped kinds on 1D only, unsupported kinds and non-universe symbols). Failures: F-LINES-01
(open/read error), F-LINES-02 (schema), F-LINES-03 (removal), F-LINES-04 (open error "unable to open
database file"), F-LINES-05 (empty read), F-LINES-06 (unusable or unsupported drawing).
Not here: R-LINES-20..27 (tickview service, RUN-03a) and the F-LINES-04 HTTP probe (E21).
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from .models import (FIB_KINDS, LINE_KINDS, SLOPED_KINDS, Finding, Line, LineKey, StepResult, key_order, line_key,
                     split_key)

TICKVIEW_COMMIT = "8056c2f193ebdfdf64c2223ac44e1ebc7756013a"
DB_FILE = "tickview.db"
REQUIRED_COLUMNS = ("id", "source", "symbol", "timeframe", "kind", "points", "layout")
OPTIONAL_COLUMNS = ("color", "text", "options")  # added by ALTER migrations; NULL when absent
DAILY_TIMEFRAME = "1D"  # daily_timeframe_value (RL-03; TickView cache.py)
SOURCE = "yahoo"
EXPECTED_USER_VERSION: Optional[int] = 4  # RL-03: TickView cache.py:282; None = not compared
BUSY_TIMEOUT_S = 5.0  # sqlite_busy_timeout: to verify
FLAT_KINDS = ("hline", "hray")  # one point
EXTENSION = {"hline": "FLAT_ALL", "hray": "FLAT_FROM_P1", "trend": "SLOPED_ALL", "ray": "SLOPED_ALL",
             "extended": "SLOPED_ALL", "fib": "FLAT_FROM_P1", "fibext": "FLAT_FROM_P1"}
# RL-18 default level sets (C4 section 2, TickView `fib_default_levels`), used only when `options.levels` is missing.
FIB_DEFAULT_LEVELS = {"fib": (0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0), "fibext": (0.0, 0.618, 1.0, 1.618, 2.618)}
# DF5 domain of the level, derived from `kind` by LINEEVAL (the three-value `extension` enum cannot
# express it). ALL = every session; FROM_P1 = sessions on or after p1, none left of p1.
DOMAIN_DF5 = {"hline": "ALL", "hray": "FROM_P1", "trend": "FROM_P1", "ray": "FROM_P1", "extended": "ALL",
              "fib": "FROM_P1", "fibext": "FROM_P1"}  # RL-18: a fib level runs from the earlier anchor time onward


class LinesError(Exception):
    """A LINES failure that keeps the previous snapshot and fails the step."""

    def __init__(self, failure_id: str, message: str) -> None:
        super().__init__(message)
        self.failure_id = failure_id


def open_ro(data_dir: Path | str, busy_timeout: float = BUSY_TIMEOUT_S) -> sqlite3.Connection:
    """Open `<data_dir>/tickview.db` with `file:` URI and mode=ro; never immutable=1 (R-LINES-02)."""
    path = Path(data_dir).resolve() / DB_FILE
    uri = f"file:{quote(path.as_posix())}?mode=ro"
    try:
        return sqlite3.connect(uri, uri=True, timeout=busy_timeout)
    except sqlite3.Error as exc:
        raise _open_error(exc) from exc


def _open_error(exc: sqlite3.Error) -> LinesError:
    if "unable to open database file" in str(exc):  # TickView stopped, -wal/-shm gone (spec 4)
        return LinesError("F-LINES-04", f"cannot open TickView database: {exc}")
    return LinesError("F-LINES-01", f"TickView database unreadable: {exc}")


def check_schema(conn: sqlite3.Connection, expected_user_version: Optional[int] = EXPECTED_USER_VERSION) -> list[str]:
    """R-LINES-03. Returns the present column names or raises F-LINES-02 (lists the missing ones)."""
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(drawings)")]
        uv = conn.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.Error as exc:
        raise _open_error(exc) from exc
    missing = [c for c in REQUIRED_COLUMNS if c not in cols]
    if missing:
        raise LinesError("F-LINES-02", "drawings schema differs from pinned commit; missing column(s): "
                         + ", ".join(missing))
    if expected_user_version is not None and uv != expected_user_version:
        raise LinesError("F-LINES-02", f"PRAGMA user_version {uv} != expected {expected_user_version}")
    return cols


def read_drawings(conn: sqlite3.Connection, cols: list[str]) -> list[dict[str, Any]]:
    """Explicit-column SELECT of all drawings in one short transaction (R-LINES-04/11)."""
    sel = list(REQUIRED_COLUMNS) + [c if c in cols else f"NULL AS {c}" for c in OPTIONAL_COLUMNS]
    names = list(REQUIRED_COLUMNS) + list(OPTIONAL_COLUMNS)
    try:
        conn.execute("BEGIN")
        rows = conn.execute(f"SELECT {', '.join(sel)} FROM drawings ORDER BY id").fetchall()
        conn.execute("COMMIT")
    except sqlite3.Error as exc:
        raise _open_error(exc) from exc
    return [dict(zip(names, r, strict=False)) for r in rows]


# --- parse and validate (R-LINES-05/06/07/10) -------------------------------------------------------------
def _skip(row: dict[str, Any], reason: str) -> Finding:
    lid = row["id"]
    return Finding("F-LINES-06", f"line:{lid}", "SKIPPED", f"LINES line_id {lid} ({row['symbol']}): {reason}",
                   "LINES", {"line_id": lid, "reason": reason})


def _points(row: dict[str, Any]) -> list[tuple[float, float]]:
    """First 1 (flat kinds) or 2 points. Sloped kinds are sorted by time; a fib keeps the draw order (p1, p2)."""
    need = 1 if row["kind"] in FLAT_KINDS else 2
    try:
        raw = json.loads(row["points"])
        pts = [(float(p["time"]), float(p["price"])) for p in raw]
    except (TypeError, ValueError, KeyError):
        raise ValueError("points not valid JSON") from None
    if len(pts) < need:
        raise ValueError(f"fewer than {need} points for {row['kind']}")
    if not all(math.isfinite(t) and math.isfinite(p) for t, p in pts[:need]):
        raise ValueError("non-finite price or time")
    pts = pts[:need]
    if need == 2 and row["kind"] not in FIB_KINDS:
        pts.sort(key=lambda p: p[0])  # p1_time <= p2_time
        if pts[0][0] == pts[1][0]:
            raise ValueError("equal anchor times on a sloped kind")
    return pts


def fib_levels(row: dict[str, Any]) -> tuple[bool, list[float]]:
    """RL-18: (reverse flag, visible ratios in slot order, duplicates dropped). `options.levels` entries with
    `visible: false` are ignored; the per-kind default set applies only when `options.levels` is missing (or `options`
    is NULL or empty). R1 F08: `options` that is not a JSON object, a `levels` value that is not a list, or a level
    item without a usable `value` means TickView changed the shape: raise ValueError (F-LINES-06 "options unreadable")
    instead of alerting at levels the owner did not draw."""
    text = row.get("options")
    try:
        opts = json.loads(text) if text not in (None, "") else {}
    except (TypeError, ValueError):
        raise ValueError("options unreadable: not valid JSON") from None
    if not isinstance(opts, dict):
        raise ValueError("options unreadable: not a JSON object")
    reverse = opts.get("reverse") is True
    raw = opts.get("levels")
    if raw is None:
        return reverse, list(FIB_DEFAULT_LEVELS[row["kind"]])
    if not isinstance(raw, list):
        raise ValueError("options unreadable: levels is not a list")
    out: list[float] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("options unreadable: a level is not an object")
        if item.get("visible", True) is not True:
            continue
        v = item.get("value")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError("options unreadable: a visible level has no numeric value")
        if float(v) not in out:
            out.append(float(v))
    return reverse, out


def fib_price(p1: float, p2: float, level: float, reverse: bool) -> float:
    """C4 section 2 (`lightweight_chart.js:4924-4926`): p2 + (p1 - p2) * L, or p1 + (p2 - p1) * L when reversed."""
    return p1 + (p2 - p1) * level if reverse else p2 + (p1 - p2) * level


def _ts(sec: float) -> datetime:
    return datetime.fromtimestamp(sec, tz=timezone.utc)


def parse_validate(rows: list[dict[str, Any]], universe_symbols: set[str], read_at: datetime,
                   daily_timeframe: str = DAILY_TIMEFRAME) -> tuple[list[Line], list[Finding], int]:
    """Returns (lines, skipped findings, out_of_universe count). A fib or fibext drawing yields one Line per visible
    level (RL-18). Skip rules: non-universe symbol or source counted and silent (RL-20); unsupported kind (RL-20) and
    sloped kind off 1D (RL-19) give one finding per drawing; the SYSTEM event dedupe makes that one line per day."""
    lines: list[Line] = []
    skipped: list[Finding] = []
    out_of_universe = 0
    for row in rows:
        if str(row["source"]).startswith("replay-"):
            continue  # excluded without a report (R-LINES-05)
        sym = str(row["symbol"]).upper()
        kind = row["kind"]
        if row["source"] != SOURCE or sym not in universe_symbols:
            out_of_universe += 1  # RL-20: e.g. binance:BTCUSDT; counted, no finding
        elif kind not in LINE_KINDS:
            skipped.append(_skip(row, f"unsupported kind {kind!r}"))
        elif kind in SLOPED_KINDS and row["timeframe"] != daily_timeframe:
            skipped.append(_skip(row, f"{kind} drawn on {row['timeframe']!r}: redraw on {daily_timeframe} to activate"))
        else:
            try:
                pts = _points(row)
            except ValueError as exc:
                skipped.append(_skip(row, str(exc)))
                continue
            common = dict(line_id=int(row["id"]), symbol=sym, kind=kind, extension=EXTENSION[kind],
                          timeframe=row["timeframe"], layout=row["layout"] or "", label=row["text"],
                          color=row["color"], source_sha=TICKVIEW_COMMIT, read_at=read_at, first_seen_at=read_at)
            if kind in FIB_KINDS:
                try:
                    made = _fib_lines(row, pts, common)
                except ValueError as exc:  # R1 F08: options of unexpected shape
                    skipped.append(_skip(row, str(exc)))
                    continue
                if not made:
                    skipped.append(_skip(row, f"{kind} has no visible level"))
                lines.extend(made)
                continue
            p1, p2 = pts[0], (pts[1] if len(pts) > 1 else None)
            geo = json.dumps([kind, p1, p2])
            lines.append(Line(
                p1_time_utc=_ts(p1[0]), p1_price=p1[1],
                p2_time_utc=_ts(p2[0]) if p2 else None, p2_price=p2[1] if p2 else None,
                geometry_hash=hashlib.sha256(geo.encode()).hexdigest(), **common))
    return lines, skipped, out_of_universe


def _fib_lines(row: dict[str, Any], pts: list[tuple[float, float]], common: dict[str, Any]) -> list[Line]:
    """RL-18: one flat sub-line per visible level; domain from the earlier anchor time; no p2 on the sub-line."""
    (t1, a), (t2, b) = pts
    reverse, levels = fib_levels(row)
    out: list[Line] = []
    for lv in levels:
        price = fib_price(a, b, lv, reverse)
        if not math.isfinite(price):
            continue
        geo = json.dumps([row["kind"], lv, price, min(t1, t2)])
        out.append(Line(p1_time_utc=_ts(min(t1, t2)), p1_price=price, p2_time_utc=None, p2_price=None,
                        geometry_hash=hashlib.sha256(geo.encode()).hexdigest(), level=lv, **common))
    return out


# --- snapshot diff (R-LINES-08/09) ----------------------------------------------------------------------------
@dataclass
class SnapshotDiff:
    upserts: list[Line] = field(default_factory=list)
    removed_ids: list[LineKey] = field(default_factory=list)  # line keys: line_id, or "id@level" for a fib sub-line
    changed_ids: list[LineKey] = field(default_factory=list)  # same key, new geometry (owner edited the line)
    findings: list[Finding] = field(default_factory=list)
    keep_snapshot: bool = False


def diff_snapshot(previous: dict[LineKey, tuple[str, str]], current: list[Line], raw_rows: int,
                  all_foreign: int = 0) -> SnapshotDiff:
    """previous: active line key -> (symbol, geometry_hash). raw_rows: rows in the whole drawings read.
    all_foreign: the number of out-of-universe rows (RL-20) when every non-replay row is one, else 0."""
    d = SnapshotDiff()
    if previous and not current and all_foreign > 0:
        # R1 F08: every drawing reads as out of universe (TickView renamed the `yahoo` source label): not an owner
        # deletion. Same treatment as an empty read: keep the snapshot, raise one SYSTEM line.
        d.keep_snapshot = True
        d.findings.append(Finding("F-LINES-05", "lines", "EMPTY_READ",
                                  f"LINES: all {all_foreign} drawings read as outside the universe or source "
                                  f"'{SOURCE}' (TickView schema change?); {len(previous)} active lines kept",
                                  "LINES", {"active_kept": len(previous)}))
        return d
    if raw_rows == 0 and previous:  # F-LINES-05: keep snapshot, no removed_at
        d.keep_snapshot = True
        d.findings.append(Finding("F-LINES-05", "lines", "EMPTY_READ",
                                  f"LINES: drawings read returned 0 rows; {len(previous)} active lines kept",
                                  "LINES", {"active_kept": len(previous)}))
        return d
    d.upserts = list(current)
    now_keys = {ln.key for ln in current}
    d.changed_ids = [ln.key for ln in current
                     if ln.key in previous and previous[ln.key][1] != ln.geometry_hash]
    d.removed_ids = sorted((i for i in previous if i not in now_keys), key=key_order)
    by_sym: dict[str, list[LineKey]] = {}
    for i in d.removed_ids:
        by_sym.setdefault(previous[i][0], []).append(i)
    for sym, ids in sorted(by_sym.items()):  # one report per symbol (informational, not an error)
        d.findings.append(Finding("F-LINES-03", sym, "REMOVED",
                                  f"LINES: {len(ids)} lines removed for {sym}: line_id {', '.join(map(str, ids))}",
                                  "LINES", {"line_ids": [split_key(i)[0] for i in ids]}))
    return d


def run_lines(data_dir: Path | str, universe_symbols: set[str], previous: dict[LineKey, tuple[str, str]],
              now_utc: Optional[datetime] = None,
              expected_user_version: Optional[int] = EXPECTED_USER_VERSION) -> tuple[StepResult, SnapshotDiff]:
    """One LINES read. On F-LINES-01/02/04 the step fails and the diff is empty (snapshot kept)."""
    now = now_utc or datetime.now(timezone.utc)
    res = StepResult("LINES")
    diff = SnapshotDiff(keep_snapshot=True)
    conn = None
    try:
        conn = open_ro(data_dir)
        cols = check_schema(conn, expected_user_version)
        rows = read_drawings(conn, cols)
    except LinesError as exc:
        res.status, res.error = "FAILED", str(exc)
        res.add(Finding(exc.failure_id, "lines", "FAILED", f"LINES: {exc}", "LINES"))
        return res, diff
    finally:
        if conn is not None:
            conn.close()  # R-LINES-11
    lines, skipped, out_of_universe = parse_validate(rows, universe_symbols, now)
    replay = sum(1 for r in rows if str(r["source"]).startswith("replay-"))
    diff = diff_snapshot(previous, lines, len(rows), out_of_universe if out_of_universe == len(rows) - replay else 0)
    for f in skipped + diff.findings:
        res.add(f)
    res.skipped = [f.subject_id for f in skipped]
    res.removed = diff.removed_ids
    res.out_of_universe = out_of_universe
    res.rows = len(diff.upserts)
    res.status = "DEGRADED" if "F-LINES-05" in res.failure_ids else "OK"
    return res, diff


# --- Postgres snapshot (E13) --------------------------------------------------------------------------------------
_COLS = ("line_id, symbol, kind, p1_time_utc, p1_price, p2_time_utc, p2_price, extension, timeframe, layout, "
         "label, color, geometry_hash, source_sha, read_at, first_seen_at, level")
_NO_LEVEL = "COALESCE(level, 'NaN'::numeric)"  # NaN equals NaN in numeric, so (line_id, NULL level) is one identity


def load_active(conn: Any) -> dict[LineKey, tuple[str, str]]:
    q = "SELECT line_id, level, symbol, geometry_hash FROM lines WHERE removed_at IS NULL"
    return {line_key(i, None if lv is None else float(lv)): (s, g) for i, lv, s, g in conn.execute(q).fetchall()}


def save_snapshot(conn: Any, diff: SnapshotDiff, now_utc: datetime) -> None:
    """Upsert current lines (keeps first_seen_at, clears removed_at) and set removed_at on removals."""
    if diff.keep_snapshot:
        return
    ph = ", ".join(["%s"] * 17)
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in _COLS.split(", ")[1:15]) + ", removed_at = NULL"
    sql = (f"INSERT INTO lines ({_COLS}) VALUES ({ph}) ON CONFLICT (line_id, ({_NO_LEVEL})) DO UPDATE SET {sets}")
    rows = [(ln.line_id, ln.symbol, ln.kind, ln.p1_time_utc, ln.p1_price, ln.p2_time_utc, ln.p2_price,
             ln.extension, ln.timeframe, ln.layout, ln.label, ln.color, ln.geometry_hash, ln.source_sha,
             ln.read_at, ln.first_seen_at, ln.level) for ln in diff.upserts]
    removed = [split_key(k) for k in diff.removed_ids]
    with conn.transaction(), conn.cursor() as cur:
        if rows:
            cur.executemany(sql, rows)
        if removed:
            cur.executemany(f"UPDATE lines SET removed_at = %s WHERE line_id = %s AND {_NO_LEVEL} = "
                            "COALESCE(%s::numeric, 'NaN'::numeric) AND removed_at IS NULL",
                            [(now_utc, lid, lv) for lid, lv in removed])
