"""PRICE: batched yfinance download, cleaning, UTC and session_date, upsert, step result.

Requirements: R-PRICE-03/04 (one batched call per interval, auto_adjust=False, no custom session),
R-PRICE-05/06 (window planning), R-PRICE-07 (upsert key), R-PRICE-08 (no invented bar),
R-PRICE-09 (UTC, session_date, complete), R-PRICE-10 (1d ts_utc midnight), R-PRICE-12 (step result),
R-PRICE-13 (no holdings data). F-PRICE-01/02/03/04/07. Not here: R-PRICE-11 restatement (P1,
tolerance unspecified) and R-PRICE-14 (P2).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Callable, Optional

import datetime as _dt
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
import pandas as pd
from exchange_calendars import ExchangeCalendar
from pandas.tseries.holiday import AbstractHolidayCalendar

import requests

from .models import COMPUTE_ERRORS, INTERVALS, Bar, Finding, StepResult, UniverseEntry

OHLCV = ["Open", "High", "Low", "Close", "Volume"]
MIN_DAILY_SESSIONS = 300  # R-PRICE-05, [DB7]
BACKFILL_1D_DAYS = 1100  # about 750 sessions
OVERLAP_1D_DAYS = 10  # redownload_sessions: to verify (spec 8); a forming day is always re-fetched
INITIAL_1H_DAYS = 7  # first 1h fill; max yfinance 1h lookback to verify (spec 10)
MAX_1H_DAYS = 700  # stay inside yfinance's 730-day 1h limit
DATA_DELAY_ALLOWANCE = timedelta(minutes=20)  # RL-04: Yahoo lags XETR by about 20 minutes


YAHOO_TIMEOUT_S = 15  # R1 F04: per HTTP request inside one yfinance.download (library default 10); the run deadline caps the sum

CALENDAR_HORIZON_DAYS = 400  # RL-11/RL-13: explicit calendar `end` = today + 400 days, the same everywhere


def calendar_end(now: Optional[datetime] = None) -> date:
    """RL-13: first day of the current UTC month + 400 days; OPS, PRICE, LINEEVAL and RULES share this end."""
    d = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date()
    return date(d.year, d.month, 1) + timedelta(days=CALENDAR_HORIZON_DAYS)


class WeekdaysCalendar(ExchangeCalendar):
    """`WEEKDAYS` (indicator-and-macro-tracking.md section 10, W1 check): every Monday to Friday is a session, no holiday.
    The spot FX leg `EURUSD=X` has a daily bar on US holidays, which XNYS would drop (27 of 782 bars in the W1 probe).
    Sessions are UTC dates; the session closes at 23:59 UTC."""

    name = "WEEKDAYS"
    tz = ZoneInfo("UTC")
    open_times = ((None, _dt.time(0, 0)),)
    close_times = ((None, _dt.time(23, 59)),)

    @property
    def regular_holidays(self) -> AbstractHolidayCalendar:
        return AbstractHolidayCalendar(rules=[])


xcals.register_calendar_type("WEEKDAYS", WeekdaysCalendar, force=True)


@lru_cache(maxsize=16)
def _calendar(code: str, end: date):
    return xcals.get_calendar(code, end=pd.Timestamp(end))


def calendar(code: str, now: Optional[datetime] = None):
    """Exchange calendar with the explicit `end` (the library default ends about one year after import)."""
    return _calendar(code, calendar_end(now))


# --- download (E01) ------------------------------------------------------------------------------
class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


def _download_errors() -> tuple[type[Exception], ...]:
    """R1 F19: what a yfinance call can raise on the network or the parse: OSError (timeouts), requests errors and the
    library's own `YFException` family."""
    try:
        from yfinance.exceptions import YFException
    except ImportError:  # yfinance absent (tests inject `yf_download`)
        return (OSError, requests.RequestException)
    return (OSError, requests.RequestException, YFException)


def download_batch(symbols: list[str], interval: str, start: Optional[datetime] = None,
                   yf_download: Optional[Callable[..., Any]] = None) -> tuple[Optional[pd.DataFrame], str]:
    """One batched call (R-PRICE-03). Returns (frame or None on exception, captured yfinance log).

    No custom session is passed. auto_adjust=False (R-PRICE-04). The 'yfinance' logger is captured
    because HTTP 429 returns an empty frame and only logs (F-PRICE-01).
    """
    if yf_download is None:
        import yfinance

        yf_download = yfinance.download
    cap = _Capture()
    logger = logging.getLogger("yfinance")
    logger.addHandler(cap)
    try:
        kw: dict[str, Any] = dict(interval=interval, auto_adjust=False, group_by="ticker", progress=False,
                                  timeout=YAHOO_TIMEOUT_S)
        if start is not None:
            kw["start"] = start
        frame = yf_download(symbols, **kw)
    except (*_download_errors(), *COMPUTE_ERRORS) as exc:  # F-PRICE-01: exception from yfinance
        return None, f"{type(exc).__name__}: {exc}"
    finally:
        logger.removeHandler(cap)
    return frame, " | ".join(cap.lines)


# --- split and clean (F-PRICE-01/02/03) ------------------------------------------------------------
def split_and_clean(frame: Optional[pd.DataFrame], symbols: list[str], log: str = "") -> tuple[
        dict[str, pd.DataFrame], list[Finding]]:
    """Per-symbol rows without NaN; findings for failed or partial symbols. Never fills a gap."""
    out: dict[str, pd.DataFrame] = {}
    found: list[Finding] = []

    def fail(sym: str, fid: str, why: str) -> None:
        found.append(Finding(fid, sym, "FAILED", f"PRICE {sym}: {why}", "PRICE", {"log": log} if log else {}))

    if frame is None or len(frame) == 0:  # F-PRICE-01: zero-row frame is a failure of the whole batch
        for s in symbols:
            fail(s, "F-PRICE-01", "download returned no rows" + (f" ({log[:200]})" if log else ""))
        return out, found
    if not isinstance(frame.columns, pd.MultiIndex):  # single-symbol call
        frame = pd.concat({symbols[0]: frame}, axis=1)
    present = set(frame.columns.get_level_values(0))
    for sym in symbols:
        if sym not in present:
            fail(sym, "F-PRICE-03", "symbol missing from frame")
            continue
        sub = frame[sym].reindex(columns=OHLCV)
        if sub.isna().all(axis=None):  # yfinance failure signal: failed symbol present, all NaN
            fail(sym, "F-PRICE-02", "all-NaN columns")
            continue
        sub = sub.dropna(how="all")  # rows where the symbol has no bar (batch index is a union)
        clean = sub.dropna(how="any")
        if clean.empty:
            fail(sym, "F-PRICE-02", "no complete rows")
            continue
        partial = len(clean) != len(sub) or not clean.index.is_monotonic_increasing or clean.index.has_duplicates
        clean = clean[~clean.index.duplicated(keep="last")].sort_index()
        if partial:
            found.append(Finding("F-PRICE-03", sym, "PARTIAL", f"PRICE {sym}: partial frame, valid rows kept",
                                 "PRICE", {}))
        out[sym] = clean
    return out, found


# --- bars (R-PRICE-09/10) ----------------------------------------------------------------------------
def _num(v: Any) -> float:
    return float(v)


def to_bars(sym: str, df: pd.DataFrame, entry: UniverseEntry, interval: str, now_utc: datetime,
            fetched_at: datetime) -> tuple[list[Bar], list[str]]:
    """Convert cleaned rows to Bars. Returns (bars, timestamps dropped for lying outside the calendar)."""
    cal = calendar(entry.calendar)
    now = pd.Timestamp(now_utc) - DATA_DELAY_ALLOWANCE  # RL-04: complete only after the delay
    bars: list[Bar] = []
    dropped: list[str] = []
    idx = df.index
    if interval == "1h":
        if idx.tz is None:
            raise ValueError("1h frame index must be timezone-aware")
        idx = idx.tz_convert("UTC")  # R-PRICE-09: after the batched download, per symbol
    elif idx.tz is not None:
        idx = idx.tz_localize(None)  # 1d index is the session-date label
    for ts, row in zip(idx, df.itertuples(index=False), strict=False):
        o, h, lo, c, v = (_num(x) for x in row)
        if interval == "1d":
            sess = pd.Timestamp(ts).normalize()
            if not cal.is_session(sess):
                dropped.append(str(ts.date()))
                continue
            start_utc = sess.tz_localize("UTC")
            end = cal.session_close(sess)
        else:
            if not cal.is_trading_minute(ts):
                dropped.append(str(ts))
                continue
            sess = cal.minute_to_session(ts, direction="none")  # calendar, not frame wall-clock
            start_utc = ts
            end = min(ts + pd.Timedelta(hours=1), cal.session_close(sess))
        bars.append(Bar(sym, interval, start_utc.to_pydatetime(), sess.date(), o, h, lo, c, int(v),
                        bool(end <= now), fetched_at))
    return bars, dropped


def collect_bars(entries: list[UniverseEntry], interval: str, frame: Optional[pd.DataFrame], log: str,
                 now_utc: datetime) -> tuple[list[Bar], StepResult]:
    """Pure core of one interval: frame in, Bars and a StepResult out (no database)."""
    res = StepResult("PRICE")
    by_sym = {e.symbol: e for e in entries}
    clean, findings = split_and_clean(frame, list(by_sym), log)
    for f in findings:
        res.add(f)
    res.failed = [f.subject_id for f in findings if f.state_to == "FAILED"]
    bars: list[Bar] = []
    for sym, df in clean.items():
        b, dropped = to_bars(sym, df, by_sym[sym], interval, now_utc, now_utc)
        if dropped:
            res.add(Finding("F-PRICE-03", sym, "PARTIAL",
                            f"PRICE {sym}: {len(dropped)} {interval} timestamps outside calendar dropped",
                            "PRICE", {"dropped": dropped[:10]}))
        if b:
            bars.extend(b)
            res.updated.append(sym)
        elif sym not in res.failed:
            res.failed.append(sym)
    res.rows = len(bars)
    res.status = "FAILED" if not bars else ("DEGRADED" if res.failed or res.failure_ids else "OK")
    return bars, res


# --- store (E02, F-PRICE-04) -----------------------------------------------------------------------------
_UPSERT = """
INSERT INTO bars (symbol, "interval", ts_utc, session_date, open, high, low, close, volume, complete,
                  fetched_at, source)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (symbol, "interval", ts_utc) DO UPDATE SET
  session_date = EXCLUDED.session_date, open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low,
  close = EXCLUDED.close, volume = EXCLUDED.volume, complete = EXCLUDED.complete,
  fetched_at = EXCLUDED.fetched_at, source = EXCLUDED.source
"""


def upsert_bars(conn: Any, bars: list[Bar]) -> int:
    """Upsert on (symbol, interval, ts_utc); duplicates in the batch collapse to the last (R-PRICE-07)."""
    uniq = {(b.symbol, b.interval, b.ts_utc): b for b in bars}
    rows = [(b.symbol, b.interval, b.ts_utc, b.session_date, b.open, b.high, b.low, b.close, b.volume,
             b.complete, b.fetched_at, b.source) for b in uniq.values()]
    with conn.transaction(), conn.cursor() as cur:  # driver error aborts, no partial commit (F-PRICE-04)
        cur.executemany(_UPSERT, rows)
    return len(rows)


def plan_start(interval: str, now_utc: datetime, last_ts: Optional[datetime], short_history: bool) -> datetime:
    """Window start for one batched call (R-PRICE-05/06). last_ts: oldest per-symbol newest complete bar."""
    if interval == "1d":
        if short_history or last_ts is None:
            return now_utc - timedelta(days=BACKFILL_1D_DAYS)
        return last_ts - timedelta(days=OVERLAP_1D_DAYS)
    floor = now_utc - timedelta(days=MAX_1H_DAYS)
    start = last_ts if last_ts is not None else now_utc - timedelta(days=INITIAL_1H_DAYS)
    return max(start, floor)


def stored_state(conn: Any, symbols: list[str]) -> dict[str, dict[str, Any]]:
    """Per symbol: newest complete bar ts and daily session count, per interval."""
    st: dict[str, dict[str, Any]] = {s: {"1d": (None, 0), "1h": (None, 0)} for s in symbols}
    q = ('SELECT symbol, "interval", max(ts_utc) FILTER (WHERE complete), count(*) FROM bars '
         'WHERE symbol = ANY(%s) GROUP BY symbol, "interval"')
    for sym, iv, last, n in conn.execute(q, (symbols,)).fetchall():
        st[sym][iv] = (last, n)
    return st


YAHOO_CHUNK = 25  # R1 F11: symbols per yfinance.download call (one call of 100 symbols is slow and all-or-nothing)


def plan_groups(entries: list[UniverseEntry], interval: str, state: dict[str, dict[str, Any]],
                now_utc: datetime) -> list[tuple[datetime, list[UniverseEntry]]]:
    """R1 F11: one window per group of symbols instead of one global window. Each symbol gets its own start
    (R-PRICE-05/06): a short-history symbol backfills, a symbol with data resumes at its newest bar. Symbols whose
    start falls on the same calendar day share a call (the group takes the earliest start), then each group is
    chunked to YAHOO_CHUNK symbols. A symbol that is short no longer drags every other symbol into the backfill."""
    groups: dict[date, tuple[datetime, list[UniverseEntry]]] = {}
    for e in entries:
        last, n = state[e.symbol][interval]
        start = plan_start(interval, now_utc, last, interval == "1d" and n < MIN_DAILY_SESSIONS)
        key = start.date()
        if key in groups:
            groups[key] = (min(groups[key][0], start), groups[key][1] + [e])
        else:
            groups[key] = (start, [e])
    out: list[tuple[datetime, list[UniverseEntry]]] = []
    for start, members in groups.values():
        for i in range(0, len(members), YAHOO_CHUNK):
            out.append((start, members[i:i + YAHOO_CHUNK]))
    return out


def run_price(conn: Any, entries: list[UniverseEntry], now_utc: Optional[datetime] = None,
              yf_download: Optional[Callable[..., Any]] = None, intervals: tuple[str, ...] = INTERVALS) -> StepResult:
    """Download, clean and upsert the `intervals` (both by default); return the step result for OPS. Writes no `runs`.
    TRACK passes `("1d",)` for the indicator symbols (R-TRACK-05: no `1h` fetch for them)."""
    now = now_utc or datetime.now(timezone.utc)
    symbols = [e.symbol for e in entries]
    state = stored_state(conn, symbols)
    total = StepResult("PRICE")
    for iv in intervals:
        for start, members in plan_groups(entries, iv, state, now):
            frame, log = download_batch([e.symbol for e in members], iv, start, yf_download)
            bars, res = collect_bars(members, iv, frame, log, now)
            total.rows += upsert_bars(conn, bars) if bars else 0
            for f in res.findings:
                total.add(f)
            total.updated += [s for s in res.updated if s not in total.updated]
            total.failed += [s for s in res.failed if s not in total.failed]
    counts = dict(conn.execute('SELECT symbol, count(*) FROM bars WHERE symbol = ANY(%s) AND "interval" = \'1d\' '
                               'GROUP BY symbol', (symbols,)).fetchall())  # F-PRICE-07: one grouped count after backfill
    for s in symbols:
        n = counts.get(s, 0)
        if n < MIN_DAILY_SESSIONS:
            total.short.append(s)
            total.add(Finding("F-PRICE-07", s, "SHORT", f"PRICE {s}: only {n} daily sessions", "PRICE", {"n": n}))
    total.status = "FAILED" if not total.updated else ("DEGRADED" if total.failure_ids else "OK")
    return total
