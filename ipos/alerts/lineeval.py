"""LINEEVAL: line value by trading-day index, state machine, LineState, one Event per transition.

Requirements: R-LINEEVAL-01..17 (line-evaluator.md), rulings RL-02 (domain per kind via
`lines.DOMAIN_DF5`), RL-04 (20-minute data delay) and RL-18 (a fib sub-line is a flat line from its earlier anchor;
its identity `(line_id, level)` is the key of state, event subject and dedupe). Failures F-LINEEVAL-01..05.
Numbers come from code only; the event text is a fixed template (axiom: code computes, LLM narrates).

Indicators (ATR14, MA200, RSI14) come from `ipos.indicators.technical_engine.TechnicalEngine` (RL-07,
R-LINEEVAL-11); the stale constants `max_age_1h` and `lines_max_age` are config defaults.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable, Optional
from uuid import UUID, uuid4

import pandas as pd
import psycopg

from ipos.indicators.technical_engine import TechnicalEngine

from . import events as ev
from .lines import DOMAIN_DF5, DAILY_TIMEFRAME
from .models import COMPUTE_ERRORS, Bar, Finding, Line, LineKey, StepResult, UniverseEntry, line_key
from .price import DATA_DELAY_ALLOWANCE, calendar

# R1 F09: what one symbol's evaluation may raise without stopping the others: compute errors and data-level database
# errors. A dead connection (OperationalError) still propagates, so OPS records the step as F-OPS-09.
SYMBOL_ERRORS: tuple[type[BaseException], ...] = (*COMPUTE_ERRORS, psycopg.DataError, psycopg.IntegrityError)
STATES = ("CLEAR_ABOVE", "CLEAR_BELOW", "APPROACHING", "TOUCHED", "CROSSED_UP", "CROSSED_DOWN")
HOUR = timedelta(hours=1)
SECONDS_PER_DAY = 86400.0


class ConfigError(ValueError):
    """R-LINEEVAL-14: thresholds violate touch <= break < approach. Raised at start-up."""


@dataclass(frozen=True)
class Thresholds:
    """line-evaluator.md section 8. Percent parts are fractions of L; ATR parts multiply ATR14; larger applies."""

    approach_pct: float = 0.020
    approach_atr: float = 0.75
    touch_pct: float = 0.003
    touch_atr: float = 0.15
    break_pct: float = 0.005
    break_atr: float = 0.25
    hysteresis_atr: float = 0.25  # no percent part

    def __post_init__(self) -> None:
        if not (self.touch_pct <= self.break_pct < self.approach_pct):
            raise ConfigError("percent parts must satisfy touch <= break < approach")
        if not (self.touch_atr <= self.break_atr < self.approach_atr):
            raise ConfigError("ATR parts must satisfy touch <= break < approach")
        if self.hysteresis_atr < 0:
            raise ConfigError("hysteresis must be >= 0")

    def bands(self, level: float, atr: float) -> "Bands":
        return Bands(A=max(self.approach_pct * level, self.approach_atr * atr),
                     T=max(self.touch_pct * level, self.touch_atr * atr),
                     B=max(self.break_pct * level, self.break_atr * atr),
                     Hy=self.hysteresis_atr * atr)


@dataclass(frozen=True)
class Bands:
    A: float
    T: float
    B: float
    Hy: float


@dataclass(frozen=True)
class LineEvalConfig:
    thresholds: Thresholds = field(default_factory=Thresholds)
    max_age_1h: timedelta = timedelta(minutes=89)  # RL-09: stale at 90 minutes or more (DF8)
    lines_max_age: timedelta = timedelta(hours=6)  # to verify (line-source.md section 8)
    data_delay_allowance: timedelta = DATA_DELAY_ALLOWANCE
    daily_timeframe_value: str = DAILY_TIMEFRAME


DEFAULT_CONFIG = LineEvalConfig()


class LineSkip(Exception):
    """One line is skipped with a failure id; no LineState and no event is written for it."""

    def __init__(self, failure_id: str, reason: str) -> None:
        super().__init__(reason)
        self.failure_id = failure_id
        self.reason = reason


# --- indicators (R-LINEEVAL-11/12, RL-07) --------------------------------------------------------------
ENGINE = TechnicalEngine()


def bars_frame(bars: Iterable[Bar]) -> pd.DataFrame:
    """OHLCV frame of the complete bars, ascending by time, as `TechnicalEngine.compute_indicators` expects."""
    done = sorted((b for b in bars if b.complete), key=lambda b: b.ts_utc)
    return pd.DataFrame({"open": [b.open for b in done], "high": [b.high for b in done],
                         "low": [b.low for b in done], "close": [b.close for b in done],
                         "volume": [float(b.volume) for b in done]},
                        index=pd.Index([b.session_date for b in done], name="session_date"))


def indicators(daily: list[Bar]) -> tuple[float, Optional[float], Optional[float]]:
    """(ATR14, MA200, RSI14) at the last complete daily bar, read from `TechnicalEngine` (one indicator source).
    ATR14 NaN -> LineSkip F-LINEEVAL-05; MA200 or RSI14 NaN -> None."""
    df = bars_frame(daily)
    if len(df) == 0:
        raise LineSkip("F-LINEEVAL-05", "ATR14 unavailable (no complete daily bars)")
    last = ENGINE.compute_indicators(df, "daily")[0].iloc[-1]
    if not math.isfinite(last["ATR14"]):
        raise LineSkip("F-LINEEVAL-05", "ATR14 unavailable (fewer than 15 complete daily bars)")
    return (float(last["ATR14"]), _finite(last["MA200"]), _finite(last["RSI14"]))


def _finite(v: Any) -> Optional[float]:
    return float(v) if math.isfinite(v) else None


# --- trading-day index (R-LINEEVAL-02/03) ---------------------------------------------------------------
class SessionIndex:
    """Session ordinals of one exchange calendar, zero at the first stored daily bar."""

    def __init__(self, cal: Any, daily: list[Bar]) -> None:
        self.cal = cal
        self.first_ts = daily[0].ts_utc
        self.last_ts = daily[-1].ts_utc
        self.first_day = daily[0].session_date
        self.last_day = daily[-1].session_date
        self.base = self._ord(self.first_day)
        self.last_index = float(self._ord(self.last_day) - self.base)  # equals n-1 when no session is missing

    def _ord(self, d: date) -> int:
        return int(self.cal.sessions.get_loc(pd.Timestamp(d)))

    def session(self, d: date) -> float:
        """Index of session `d` (must be a calendar session)."""
        return float(self._ord(d) - self.base)

    def anchor(self, t: datetime) -> float:
        """R-LINEEVAL-03. Inside the stored range the anchor must be a session (F-LINEEVAL-02); outside it
        the index extends by calendar days as TickView draws it (C04 fix)."""
        day = t.astimezone(timezone.utc).date()
        if day > self.last_day:
            return self.last_index + (t - self.last_ts).total_seconds() / SECONDS_PER_DAY
        if day < self.first_day:
            return (t - self.first_ts).total_seconds() / SECONDS_PER_DAY
        if not self.cal.is_session(pd.Timestamp(day)):
            raise LineSkip("F-LINEEVAL-02", f"anchor {day} is not an exchange session")
        return self.session(day)


def line_value(line: Line, d: date, idx: SessionIndex) -> Optional[float]:
    """L(d) per the table in section 3 with the domain from `kind` (RL-02). None = line not yet active."""
    if line.extension == "FLAT_ALL":
        level = line.p1_price
        i1 = i2 = None
    else:
        i1 = idx.anchor(line.p1_time_utc)
        i2 = None
        if line.extension == "SLOPED_ALL":
            if line.p2_time_utc is None or line.p2_price is None:  # the DB CHECK lines_p2_check forbids it; typed, not assumed
                raise LineSkip("F-LINEEVAL-03", "sloped line without a second anchor")
            i2 = idx.anchor(line.p2_time_utc)
        if line.extension == "SLOPED_ALL" and i1 == i2:
            raise LineSkip("F-LINEEVAL-03", "sloped line with equal anchor indices")
        level = line.p1_price
    if i1 is not None and DOMAIN_DF5[line.kind] == "FROM_P1" and idx.session(d) < i1:
        return None
    if line.extension == "SLOPED_ALL":
        if line.p2_price is None or i1 is None or i2 is None:
            raise LineSkip("F-LINEEVAL-03", "sloped line without a second anchor")
        level = line.p1_price + (line.p2_price - line.p1_price) * (idx.session(d) - i1) / (i2 - i1)
    level = float(level)
    if not math.isfinite(level) or level <= 0:
        raise LineSkip("F-LINEEVAL-04", f"line value {level} is not finite or not above zero")
    return level


# --- state machine (section 3 table; mirror by sign) ----------------------------------------------------
@dataclass(frozen=True)
class Step:
    state: str
    side: Optional[str]
    emit: bool


def seed_state(C: float, L: float, b: Bands) -> tuple[str, Optional[str]]:
    if C > L + b.A:
        return "CLEAR_ABOVE", None
    if C < L - b.A:
        return "CLEAR_BELOW", None
    return "APPROACHING", "ABOVE" if C >= L else "BELOW"


def transition(state: str, side: Optional[str], L: float, b: Bands, C: float, H: float, Lo: float,
               new_close: bool = True) -> Optional[Step]:
    """First matching row wins. Returns None when no row matches (unchanged).

    `s` = +1 for the side ABOVE column, -1 for the mirror: c = s*(C-L) is the signed distance of the
    close, e = s*(nearest extreme - L) that of the low (ABOVE) or high (BELOW). Without a new complete
    close only the touch/approach rows (2, 3, 5) run: they read the forming bar's extremes, and the
    close rows already ran on this close, so an identical re-run changes nothing.
    """
    if state in ("CLEAR_ABOVE", "CLEAR_BELOW", "APPROACHING", "TOUCHED"):
        s = {"CLEAR_ABOVE": 1, "CLEAR_BELOW": -1}.get(state) or (1 if side == "ABOVE" else -1)
        c = s * (C - L)
        e = s * (Lo - L) if s == 1 else s * (H - L)
        cross = Step("CROSSED_DOWN" if s == 1 else "CROSSED_UP", None, True)
        touch = Step("TOUCHED", "ABOVE" if s == 1 else "BELOW", True)
        clear = Step("CLEAR_ABOVE" if s == 1 else "CLEAR_BELOW", None, False)
        near = Step("APPROACHING", "ABOVE" if s == 1 else "BELOW", True)
        if state in ("CLEAR_ABOVE", "CLEAR_BELOW"):  # rows 1-3
            if new_close and c < -b.B:
                return cross
            if e <= b.T and c >= -b.B:
                return touch
            return near if e <= b.A else None
        if state == "APPROACHING":  # rows 4-6
            if new_close and c < -b.B:
                return cross
            if e <= b.T and c >= -b.B:
                return touch
            return clear if new_close and c > b.A + b.Hy else None
        if new_close and c < -b.B:  # TOUCHED, rows 7-8
            return cross
        return clear if new_close and c > b.A + b.Hy else None
    if not new_close:
        return None
    s = 1 if state == "CROSSED_DOWN" else -1  # rows 9-10
    c = s * (C - L)
    if c > b.B:
        return Step("CROSSED_UP" if s == 1 else "CROSSED_DOWN", None, True)
    if c < -(b.A + b.Hy):
        return Step("CLEAR_BELOW" if s == 1 else "CLEAR_ABOVE", None, False)
    return None


# --- staleness (R-LINEEVAL-06, price-feed.md section 3) -----------------------------------------------------
def expected_newest_end(cal: Any, now_utc: datetime, allowance: timedelta = DATA_DELAY_ALLOWANCE) -> pd.Timestamp:
    """End of the last 1h bar the calendar shows complete at `now - allowance` (bars run from session open)."""
    t = pd.Timestamp(now_utc).tz_convert("UTC") - allowance
    s = cal.date_to_session(t.tz_localize(None).normalize(), direction="previous")
    while cal.session_open(s) > t:
        s = cal.previous_session(s)
    op, cl = cal.session_open(s), cal.session_close(s)
    if t >= cl:
        return cl
    k = int((t - op) // pd.Timedelta(hours=1))
    return op + pd.Timedelta(hours=k) if k >= 1 else cal.session_close(cal.previous_session(s))


def bar_end(cal: Any, b: Bar) -> pd.Timestamp:
    return min(pd.Timestamp(b.ts_utc) + pd.Timedelta(hours=1), cal.session_close(pd.Timestamp(b.session_date)))


def lag_1h(entry: UniverseEntry, hourly: list[Bar], now_utc: datetime,
           allowance: timedelta = DATA_DELAY_ALLOWANCE) -> timedelta:
    """lag = end(expected newest bar) - end(newest stored complete bar), clamped at 0."""
    cal = calendar(entry.calendar)
    done = [b for b in hourly if b.complete]
    if not done:
        return timedelta.max
    newest = max(bar_end(cal, b) for b in done)
    return max(timedelta(0), (expected_newest_end(cal, now_utc, allowance) - newest).to_pytimedelta())


# --- persistence ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LineStateRow:
    line_id: int
    symbol: str
    state: str
    side: Optional[str]
    geometry_hash: str
    level: Optional[float]  # the line value (price) at the last evaluation
    last_bar_ts: datetime
    state_changed_at: datetime
    updated_at: datetime
    fib_level: Optional[float] = None  # RL-18: Fibonacci ratio of a sub-line; part of the identity


_LINE_COLS = ("line_id, symbol, kind, p1_time_utc, p1_price, p2_time_utc, p2_price, extension, timeframe, "
              "layout, label, color, geometry_hash, source_sha, read_at, first_seen_at, removed_at, level")
_STATE_COLS = ("line_id, symbol, state, side, geometry_hash, level, last_bar_ts, state_changed_at, updated_at, "
               "fib_level")


def _f(v: Any) -> Optional[float]:
    return None if v is None else float(v)


def load_lines(conn: Any, symbol: Optional[str] = None) -> list[Line]:
    q = f"SELECT {_LINE_COLS} FROM lines WHERE removed_at IS NULL" + (" AND symbol = %s" if symbol else "")
    rows = conn.execute(q + " ORDER BY line_id, level NULLS FIRST", (symbol,) if symbol else ()).fetchall()
    return [Line(r[0], r[1], r[2], r[3], float(r[4]), r[5], _f(r[6]), r[7], r[8], r[9], r[10], r[11], r[12],
                 r[13], r[14], r[15], r[16], _f(r[17])) for r in rows]


def load_states(conn: Any, line_ids: Iterable[int]) -> dict[LineKey, LineStateRow]:
    """LineState rows by line key (`Line.key`): line_id, or "id@level" for a fib sub-line."""
    rows = conn.execute(f"SELECT {_STATE_COLS} FROM line_state WHERE line_id = ANY(%s)", (list(line_ids),)).fetchall()
    out = {}
    for r in rows:
        row = LineStateRow(r[0], r[1], r[2], r[3], r[4], _f(r[5]), r[6], r[7], r[8], _f(r[9]))
        out[line_key(row.line_id, row.fib_level)] = row
    return out


def load_bars(conn: Any, symbol: str, interval: str, since: Optional[datetime] = None) -> list[Bar]:
    q = ("SELECT symbol, \"interval\", ts_utc, session_date, open, high, low, close, volume, complete, fetched_at, "
         "source FROM bars WHERE symbol = %s AND \"interval\" = %s" + (" AND ts_utc >= %s" if since else "")
         + " ORDER BY ts_utc")
    rows = conn.execute(q, (symbol, interval) + ((since,) if since else ())).fetchall()
    return [Bar(r[0], r[1], r[2], r[3], float(r[4]), float(r[5]), float(r[6]), float(r[7]), int(r[8]), r[9], r[10],
                r[11]) for r in rows]


_SAVE_STATE = f"""
INSERT INTO line_state ({_STATE_COLS}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (line_id, (COALESCE(fib_level, 'NaN'::numeric))) DO UPDATE SET symbol = EXCLUDED.symbol, state = EXCLUDED.state, side = EXCLUDED.side,
  geometry_hash = EXCLUDED.geometry_hash, level = EXCLUDED.level, last_bar_ts = EXCLUDED.last_bar_ts,
  state_changed_at = EXCLUDED.state_changed_at, updated_at = EXCLUDED.updated_at
"""


def save_state(conn: Any, r: LineStateRow) -> None:
    conn.execute(_SAVE_STATE, (r.line_id, r.symbol, r.state, r.side, r.geometry_hash, r.level, r.last_bar_ts,
                               r.state_changed_at, r.updated_at, r.fib_level))


# --- one line -------------------------------------------------------------------------------------------------
_WORDS = {"CLEAR_ABOVE": "clear above", "CLEAR_BELOW": "clear below", "APPROACHING": "approaching",
          "TOUCHED": "touched", "CROSSED_UP": "crossed up", "CROSSED_DOWN": "crossed down"}


@dataclass
class SymbolData:
    entry: UniverseEntry
    idx: SessionIndex
    hourly: list[Bar]
    atr: float
    ma200: Optional[float]
    rsi: Optional[float]


@dataclass
class Outcome:
    row: Optional[LineStateRow] = None  # LineState to write (None: nothing changes)
    event: Optional[ev.Event] = None
    seeded: bool = False


def _context(d: SymbolData, C: float) -> dict[str, float]:
    ctx = {"close": round(C, 4), "ATR14": round(d.atr, 4)}
    if d.ma200 is not None:
        ctx["MA200"] = round(d.ma200, 4)
    if d.rsi is not None:
        ctx["RSI14"] = round(d.rsi, 2)
    return ctx


def evaluate_line(line: Line, st: Optional[LineStateRow], d: SymbolData, cfg: LineEvalConfig, now: datetime,
                  run_id: UUID) -> Outcome:
    """One line, one run, at most one transition (R-LINEEVAL-08). Raises LineSkip for F-LINEEVAL-02/03/04."""
    done = [b for b in d.hourly if b.complete]
    newest = d.hourly[-1]  # session d = session date of the newest 1h bar, forming bar included
    day = newest.session_date
    L = line_value(line, day, d.idx)
    if L is None:
        return Outcome()  # outside the domain: line not active, nothing to evaluate
    if not done:
        return Outcome()
    last_done = done[-1]
    C = last_done.close
    bands = cfg.thresholds.bands(L, d.atr)
    if st is None or st.geometry_hash != line.geometry_hash:  # R-LINEEVAL-09/10: silent seed or reseed
        state, side = seed_state(C, L, bands)
        return Outcome(LineStateRow(line.line_id, line.symbol, state, side, line.geometry_hash, L, last_done.ts_utc,
                                    now, now, line.level), None, True)
    window = [b for b in d.hourly if b.ts_utc > st.last_bar_ts]  # R-LINEEVAL-04: includes the forming bar
    if not window:
        return Outcome()
    new_close = any(b.complete for b in window)
    step = transition(st.state, st.side, L, bands, C, max(b.high for b in window), min(b.low for b in window),
                      new_close)
    cursor = last_done.ts_utc if new_close else st.last_bar_ts
    state, side = (step.state, step.side) if step else (st.state, st.side)
    changed = step is not None and (state, side) != (st.state, st.side)
    if not changed and cursor == st.last_bar_ts and st.level is not None and math.isclose(L, st.level, rel_tol=1e-9):
        return Outcome()  # identical re-run: nothing changes
    row = LineStateRow(line.line_id, line.symbol, state, side, line.geometry_hash, L, cursor,
                       now if changed else st.state_changed_at, now, line.level)
    event = None
    if changed and step is not None and step.emit:
        side_txt = f" from {'above' if st.state in ('CLEAR_ABOVE',) or st.side == 'ABOVE' else 'below'}" \
            if state in ("APPROACHING", "TOUCHED") else ""
        text = (f"{line.symbol} line {line.line_id} ({line.kind_text}) {_WORDS[state]}{side_txt}: "
                f"close {C:.2f}, level {L:.2f}")  # a fib sub-line reads "(fib 0.618)" (RL-18)
        event = ev.Event("CHART_LINE", line.symbol, str(line.key), st.state, state, now, C, L, text,
                         f"lines:{line.key}", run_id, day, _context(d, C))  # subject_id "7@0.618" = dedupe identity
    return Outcome(row, event)


# --- one run (R-LINEEVAL-01/06/07/15) ----------------------------------------------------------------------------
@dataclass
class LineEvalResult(StepResult):
    transitions: list[tuple[LineKey, str, str]] = field(default_factory=list)  # (line key, from, to), emitting only
    seeded: list[LineKey] = field(default_factory=list)
    evaluated: list[LineKey] = field(default_factory=list)


def _skip_symbol(res: LineEvalResult, sym: str, fid: str, why: str) -> None:
    res.skipped.append(sym)
    res.add(Finding(fid, sym, "SKIPPED", f"LINEEVAL {sym}: {why}", "LINEEVAL", {"reason": why}))


def _evaluate_symbol(conn: Any, res: "LineEvalResult", sym: str, group: list[Line], entry: Optional[UniverseEntry],
                     states: dict[LineKey, "LineStateRow"], stale_set: set[str],
                     now: datetime, run_id: UUID, cfg: LineEvalConfig) -> None:
    """One symbol of `run_lineeval`: gates, indicators, then every line of the symbol (R-LINEEVAL-01/06/07)."""
    if entry is None:
        _skip_symbol(res, sym, "F-LINEEVAL-01", "symbol not in the universe")
        return
    if sym in stale_set:
        _skip_symbol(res, sym, "F-LINEEVAL-01", "stale per OPS; state and cursor kept")
        return
    if any(now - ln.read_at > cfg.lines_max_age for ln in group):
        _skip_symbol(res, sym, "F-LINEEVAL-01", "Line rows older than lines_max_age")
        return
    cursors = [states[ln.key].last_bar_ts for ln in group if ln.key in states]
    hourly = load_bars(conn, sym, "1h", min(cursors + [now - timedelta(days=14)]))
    lag = lag_1h(entry, hourly, now, cfg.data_delay_allowance)
    if not hourly or lag > cfg.max_age_1h:
        _skip_symbol(res, sym, "F-LINEEVAL-01", "1h bars older than max_age_1h" if hourly else "no 1h bars")
        return
    daily = load_bars(conn, sym, "1d")
    try:
        if not daily:
            raise LineSkip("F-LINEEVAL-05", "no daily bars")
        atr, ma200, rsi = indicators(daily)
    except LineSkip as exc:
        _skip_symbol(res, sym, exc.failure_id, exc.reason)
        return
    data = SymbolData(entry, SessionIndex(calendar(entry.calendar), daily), hourly, atr, ma200, rsi)
    res.updated.append(sym)
    for ln in group:
        try:
            out = evaluate_line(ln, states.get(ln.key), data, cfg, now, run_id)
        except LineSkip as exc:
            res.skipped.append(f"line:{ln.key}")
            res.add(Finding(exc.failure_id, f"line:{ln.key}", "SKIPPED",
                            f"LINEEVAL line_id {ln.key} ({sym}): {exc.reason}", "LINEEVAL",
                            {"line_id": ln.line_id, "reason": exc.reason}))
            continue
        res.evaluated.append(ln.key)
        if out.row is None:
            continue
        with conn.transaction():  # R-LINEEVAL-07: state and event commit together
            save_state(conn, out.row)
            ins, ign = ev.insert_events(conn, [out.event]) if out.event else (0, 0)
        res.inserted += ins
        res.ignored += ign
        res.rows += 1
        if out.seeded:
            res.seeded.append(ln.key)
        elif out.event:
            res.transitions.append((ln.key, out.event.state_from or "", out.row.state))


def run_lineeval(conn: Any, entries: list[UniverseEntry], now_utc: Optional[datetime] = None,
                 run_id: Optional[UUID] = None, stale: Iterable[str] = (),
                 cfg: LineEvalConfig = DEFAULT_CONFIG) -> LineEvalResult:
    """Evaluate every active line of every symbol with fresh bars; write LineState and Event per line in one
    transaction on `conn`. `stale` comes from OPS: those symbols are skipped untouched."""
    now = now_utc or datetime.now(timezone.utc)
    run_id = run_id or uuid4()
    res = LineEvalResult("LINEEVAL")
    by_sym = {e.symbol: e for e in entries}
    stale_set = set(stale)
    lines = load_lines(conn)
    states = load_states(conn, [ln.line_id for ln in lines])
    groups: dict[str, list[Line]] = {}
    for ln in lines:
        groups.setdefault(ln.symbol, []).append(ln)
    for sym, group in sorted(groups.items()):
        try:  # R1 F09: one bad symbol never starves the rest (RULES isolates per symbol the same way)
            _evaluate_symbol(conn, res, sym, group, by_sym.get(sym), states, stale_set, now, run_id, cfg)
        except SYMBOL_ERRORS as exc:
            _skip_symbol(res, sym, "F-LINEEVAL-06", f"evaluation failed ({type(exc).__name__}); other symbols continue")
    res.status = "OK" if not res.skipped else "DEGRADED"
    return res


def describe_lines(conn: Any, entries: list[UniverseEntry], now_utc: Optional[datetime] = None,
                   symbol: Optional[str] = None, cfg: LineEvalConfig = DEFAULT_CONFIG) -> list[str]:
    """`check-lines`: one printable line per active line with its value today and stored state. Writes nothing."""
    now = now_utc or datetime.now(timezone.utc)
    by_sym = {e.symbol: e for e in entries}
    lines = load_lines(conn, symbol)
    states = load_states(conn, [ln.line_id for ln in lines])
    out: list[str] = []
    for ln in lines:
        st = states.get(ln.key)
        stored = f"state {st.state}" + (f" ({st.side})" if st and st.side else "") if st else "state unseeded"
        head = f"line {ln.key} {ln.symbol} {ln.kind_text}"
        entry = by_sym.get(ln.symbol)
        hourly = load_bars(conn, ln.symbol, "1h", now - timedelta(days=14)) if entry else []
        daily = load_bars(conn, ln.symbol, "1d") if entry else []
        if not hourly or not daily:
            out.append(f"{head}: no value (bars missing), {stored}")
            continue
        try:
            assert_entry = entry  # `hourly` is non-empty only when `entry` exists
            if assert_entry is None:
                raise LineSkip("F-LINEEVAL-01", "symbol not in the universe")
            value = line_value(ln, hourly[-1].session_date, SessionIndex(calendar(assert_entry.calendar), daily))
        except LineSkip as exc:
            out.append(f"{head}: skipped {exc.failure_id} ({exc.reason}), {stored}")
            continue
        shown = "not active today" if value is None else f"value {value:.4f} on {hourly[-1].session_date}"
        out.append(f"{head}: {shown}, {stored}")
    return out
