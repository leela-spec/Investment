"""OPS: scheduler, run lock, RunRecord, stale check, heartbeat, start-up checks (operations.md).

Requirements: R-OPS-01 (own scheduler loop, one worker; no APScheduler because the spec does not name it),
02 (order PRICE, stale check, LINES, LINEEVAL, RULES, DIGEST), 03 (calendar gate and RULES catch-up slot),
04 (`pg_try_advisory_lock` on a keepalive connection), 05 (one RunRecord, exactly one terminal state),
06/07 (stale check and `OPS-STALE` events), 08 (module failures become SYSTEM events), 09 (a module fault never stops
DIGEST), 10 (18:00 Europe/Berlin heartbeat), 11 (start-up checks), 12 (logs with run_id, no secret),
15 (no holdings, position, cash or order data), 16 (a failing step is FAILED and the run goes on).
Owns the table `runs`. Information only: IPOS never places an order.
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, time as dtime, timedelta, timezone
from typing import Any, Callable, Mapping, Optional, Sequence
from zoneinfo import ZoneInfo

import pandas as pd
import psycopg

from . import db, digest as dg, events as ev, lineeval, lines as lines_mod, migrate, price, rules as rules_mod, track
from .config import SettingsError, Universe, UniverseError, load_universe, tickview_data_dir, universe_path
from .lineeval import DEFAULT_CONFIG
from .logfmt import log  # R1 F17: the one shared logfmt writer
from .models import COMPUTE_ERRORS, StepResult, UniverseEntry

UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")
SLOT_MINUTE = 25  # RL-23 (was 5, DB14): the bar that closed at :00 is complete after the 20-minute Yahoo allowance (R1 F12)
POST_CLOSE = timedelta(minutes=30)  # DB14
HEARTBEAT_AT = dtime(18, 0)  # DB14, Europe/Berlin
DAILY_AT = dtime(7, 5)  # R-TRACK-26 / spec section 8 `daily_job_time` (DEFAULT, owner review pending), Europe/Berlin, every day
CALENDAR_HORIZON_DAYS = price.CALENDAR_HORIZON_DAYS  # RL-11: explicit calendar `end` = today + 400 days
LATE_SLOT = timedelta(minutes=90)  # a slot handled later than this is dropped and left to the start-up gap check
MISSED_GAP_MIN = 2  # F-OPS-02: "gap larger than one scheduled run" = two or more missed slots
MISSED_LOOKBACK = timedelta(days=14)
HEARTBEAT_LOOKBACK_DAYS = 7
UNSENT_ALARM_AGE = timedelta(hours=3)  # EVENTS `unsent_alarm_age` is "to verify"; this is the assumed default
LOCK_NAME = "ipos-alerts-run"
LOCK_KEY = int.from_bytes(hashlib.sha256(LOCK_NAME.encode()).digest()[:8], "big", signed=True)
KEEPALIVES = db.KEEPALIVES  # R-OPS-04; R1 F04: `db.connect` now applies them to every connection
SLEEP_STEP_S = 5.0  # RUN-11 B8: the loop never sleeps longer than this, so SIGTERM is seen within 5 s
HEARTBEAT_FILE = "/app-data/heartbeat"  # RUN-11 B6: loop tick time (UTC ISO text); read by `cli healthz`
RUN_DEADLINE_S = 20 * 60.0  # R1 F04: whole-run wall-clock limit (E1 V1 C18: 20-minute run limit); the run ends DEGRADED
# R1 F19: what a step or a run may raise and still be isolated as "this step failed". Anything else is a defect and goes to
# the loop guard in `serve`, which logs it and writes a SYSTEM event.
STEP_ERRORS: tuple[type[BaseException], ...] = (*COMPUTE_ERRORS, psycopg.Error, sqlite3.Error, OSError)
SYSTEM_CONTEXT_KEYS = frozenset({"check", "symbols", "count", "since", "step", "failure_ids", "run_id"})  # RL-10
TERMINAL = ("SENT", "SENT_DRY_RUN", "SUPPRESSED", "DEGRADED", "SKIPPED")


class RunDeadlineExceeded(KeyboardInterrupt):
    """The whole-run deadline fired. A KeyboardInterrupt subclass on purpose: psycopg cancels the running query on it
    and leaves the connection usable, and no `except Exception` in a step swallows it (R1 F04)."""


@contextmanager
def run_deadline(seconds: Optional[float]):
    """Arm a SIGALRM timer that raises RunDeadlineExceeded in the main thread (it interrupts a blocking socket, query
    or sleep). Without SIGALRM or outside the main thread the timer is skipped; `_call` still checks the deadline
    between steps."""
    if not seconds or seconds <= 0 or not hasattr(signal, "SIGALRM") or threading.current_thread() is not threading.main_thread():
        yield False
        return

    def _fire(signum: int, frame: Any) -> None:
        raise RunDeadlineExceeded(f"run deadline of {seconds:.0f} s exceeded")

    previous = signal.signal(signal.SIGALRM, _fire)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield True
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


# --- calendars and slots (R-OPS-03) -----------------------------------------------------------------------------
def reload_universe(ctx: "Ctx", rec: Any = None) -> bool:
    """RUN-09 F4: re-read the universe file at the start of every run, so a symbol-list change needs no rebuild.
    An unreadable or invalid file keeps the previous list and records F-PRICE-05; returns True when the list changed."""
    if ctx.universe_loader is None:
        return False
    try:
        uni = ctx.universe_loader()
    except UniverseError as exc:
        log("UNIVERSE_RELOAD_FAILED", failure=exc.failure_id, error=str(exc)[:120])
        if rec is not None:
            rec.fail(exc.failure_id)
        return False
    changed = list(uni.entries) != ctx.entries
    ctx.entries, ctx.skipped_line = list(uni.entries), uni.skipped_line()
    if changed:
        log("UNIVERSE_RELOADED", symbols=len(ctx.entries), detail=ctx.skipped_line or "-")
    return changed


def calendar_for(code: str, now: datetime):
    """Calendar with an explicit `end` beyond the longest uptime (RL-11); rebuilt once per month. Same function
    as `price.calendar` (RL-13)."""
    return price.calendar(code, now)


@dataclass(frozen=True)
class SlotDecision:
    slot: datetime
    run: bool
    exchanges_due: tuple[str, ...]
    rules_due: bool
    reason: str  # IN_SESSION, POST_CLOSE, RULES_CATCHUP or GATED


def decide_slot(slot: datetime, calendars: Sequence[str], rules_last_ran: Optional[datetime] = None,
                rules_enabled: bool = False) -> SlotDecision:
    """R-OPS-03: run when (a) an exchange is in session, (b) a session closed at most 30 minutes before the slot, or
    (c) a completed session has no RULES evaluation yet and the exchange has not opened again."""
    t = pd.Timestamp(slot).tz_convert("UTC")
    due: list[str] = []
    reasons: list[str] = []
    rules_due = False
    for code in sorted(set(calendars)):
        cal = calendar_for(code, slot)
        in_session = bool(cal.is_trading_minute(t))
        close = cal.previous_close(t)
        post_close = (not in_session) and timedelta(0) <= (t - close).to_pytimedelta() <= POST_CLOSE
        pending = False
        if rules_enabled and not in_session:  # not opened again since `close`
            pending = rules_last_ran is None or close.to_pydatetime() > rules_last_ran
        rules_due = rules_due or pending
        if in_session or post_close or pending:
            due.append(code)
            reasons.append("IN_SESSION" if in_session else "POST_CLOSE" if post_close else "RULES_CATCHUP")
    reason = next((r for r in ("IN_SESSION", "POST_CLOSE", "RULES_CATCHUP") if r in reasons), "GATED")
    return SlotDecision(slot, bool(due), tuple(due), rules_due, reason)


def next_slot(after: datetime) -> datetime:
    """First hourly slot (minute 05) strictly after `after`."""
    a = after.astimezone(UTC)
    t = a.replace(minute=SLOT_MINUTE, second=0, microsecond=0)
    return t if t > a else t + timedelta(hours=1)


def run_slots(after: datetime, n: int, calendars: Sequence[str], rules_last_ran: Optional[datetime] = None,
              rules_enabled: bool = False, horizon: timedelta = timedelta(days=14)) -> list[SlotDecision]:
    """The next `n` slots that will run. A projected run with RULES available counts as the RULES evaluation."""
    out: list[SlotDecision] = []
    t, limit = next_slot(after), after + horizon
    while len(out) < n and t <= limit:
        d = decide_slot(t, calendars, rules_last_ran, rules_enabled)
        if d.run:
            out.append(d)
            if d.rules_due:
                rules_last_ran = t
        t += timedelta(hours=1)
    return out


def heartbeat_at(d: date) -> datetime:
    """18:00 Europe/Berlin on date `d` as a UTC instant (DST-safe: zoneinfo applies the offset of that date)."""
    return datetime.combine(d, HEARTBEAT_AT, tzinfo=BERLIN).astimezone(UTC)


def next_heartbeat(after: datetime) -> datetime:
    d = after.astimezone(BERLIN).date()
    t = heartbeat_at(d)
    return t if t > after else heartbeat_at(d + timedelta(days=1))


def daily_at(d: date) -> datetime:
    """07:05 Europe/Berlin on date `d` as a UTC instant (DST-safe)."""
    return datetime.combine(d, DAILY_AT, tzinfo=BERLIN).astimezone(UTC)


def next_daily(after: datetime) -> datetime:
    """First `daily` job strictly after `after`: every day at 07:05 Berlin, weekends included (R-TRACK-26)."""
    d = after.astimezone(BERLIN).date()
    t = daily_at(d)
    return t if t > after else daily_at(d + timedelta(days=1))


def next_job(after: datetime) -> tuple[datetime, str]:
    """The next scheduler wake-up after `after`: ('hourly' slot, 'heartbeat' or 'daily'), the earliest first."""
    return min(((next_slot(after), "hourly"), (next_heartbeat(after), "heartbeat"), (next_daily(after), "daily")),
               key=lambda x: x[0])


# --- stale check (R-OPS-06/07) ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class StaleItem:
    symbol: str
    interval: str
    detail: str


def stale_items(conn: Any, entries: Sequence[UniverseEntry], now: datetime, cfg=DEFAULT_CONFIG) -> list[StaleItem]:
    """PRICE rule (price-feed.md section 3, DF8). 1h: lag behind the expected newest complete bar above `max_age_1h`.
    1d: the complete daily bar of the session before the current or last-opened one is missing."""
    out: list[StaleItem] = []
    for e in entries:
        hourly = lineeval.load_bars(conn, e.symbol, "1h", now - timedelta(days=14))
        if not [b for b in hourly if b.complete]:
            out.append(StaleItem(e.symbol, "1h", "no complete 1h bar"))
        else:
            lag = lineeval.lag_1h(e, hourly, now, cfg.data_delay_allowance)
            if lag > cfg.max_age_1h:
                out.append(StaleItem(e.symbol, "1h", f"1h bars {int(lag.total_seconds() // 60)} min behind"))
        cal = calendar_for(e.calendar, now)
        s = cal.date_to_session(pd.Timestamp(now.astimezone(UTC).date()), direction="previous")
        while cal.session_open(s) > pd.Timestamp(now):
            s = cal.previous_session(s)
        required = cal.previous_session(s).date()
        newest = conn.execute("SELECT max(session_date) FROM bars WHERE symbol = %s AND \"interval\" = '1d' "
                              "AND complete", (e.symbol,)).fetchone()[0]
        if newest is None or newest < required:
            out.append(StaleItem(e.symbol, "1d", f"1d bar for {required} missing"))
    return out


def sys_event(subject_id: str, state_to: str, text: str, now: datetime, run_id: Any,
              context: Optional[dict[str, Any]] = None) -> ev.Event:
    """SYSTEM event written by OPS only (R-OPS-08): symbol null, `ops:<subject_id>`, session_date = UTC date."""
    ctx = dict(context or {})
    bad = set(ctx) - SYSTEM_CONTEXT_KEYS
    if bad:
        raise ValueError(f"context keys not allowed (RL-10): {sorted(bad)}")
    return ev.Event("SYSTEM", None, subject_id, None, state_to, now, None, None, " ".join(text.split()),
                    f"ops:{subject_id}", uuid.UUID(str(run_id)), now.astimezone(UTC).date(), ctx)


def _insert(conn: Any, events: Sequence[ev.Event]) -> tuple[int, int]:
    with conn.transaction():
        return ev.insert_events(conn, events)


def last_state(conn: Any, subject_id: str) -> Optional[str]:
    row = conn.execute("SELECT state_to FROM events WHERE family = 'SYSTEM' AND subject_id = %s "
                       "ORDER BY observed_at DESC, created_at DESC LIMIT 1", (subject_id,)).fetchone()
    return row[0] if row else None


def stale_events(conn: Any, entries: Sequence[UniverseEntry], stale: Sequence[StaleItem], now: datetime,
                 run_id: Any) -> tuple[int, int]:
    """R-OPS-07: one STALE event per transition, one FRESH on recovery; `OPS-STALE:ALL` when every symbol is stale."""
    by_sym: dict[str, list[StaleItem]] = {}
    for s in stale:
        by_sym.setdefault(s.symbol, []).append(s)
    all_stale = bool(entries) and all(e.symbol in by_sym for e in entries)
    want: dict[str, tuple[str, str, list[str]]] = {}  # subject -> (state, text, symbols)
    names = [e.symbol for e in entries]
    want["OPS-STALE:ALL"] = ("STALE" if all_stale else "FRESH",
                             f"prices stale for all {len(names)} symbols" if all_stale else "prices fresh again",
                             names)
    if not all_stale:  # while ALL is raised the per-symbol subjects stay untouched
        for sym in names:
            items = by_sym.get(sym)
            want[f"OPS-STALE:{sym}"] = (("STALE", f"prices stale for {sym}: " + "; ".join(i.detail for i in items), [sym])
                                        if items else ("FRESH", f"prices fresh again for {sym}", [sym]))
    out: list[ev.Event] = []
    for subject, (state, text, syms) in want.items():
        prev = last_state(conn, subject)
        if prev == state or (prev is None and state == "FRESH"):
            continue
        out.append(sys_event(subject, state, text, now, run_id,
                             {"check": "OPS-STALE", "symbols": syms, "count": len(syms)}))
    return _insert(conn, out) if out else (0, 0)


# --- RunRecord (R-OPS-05) ---------------------------------------------------------------------------------------
def try_lock(lock_conn: Any, key: int = LOCK_KEY) -> bool:
    return bool(lock_conn.execute("SELECT pg_try_advisory_lock(%s)", (key,)).fetchone()[0])


def unlock(lock_conn: Any, key: int = LOCK_KEY) -> None:
    lock_conn.execute("SELECT pg_advisory_unlock(%s)", (key,))


def start_run(conn: Any, run_id: Any, job: str, scheduled_for: Optional[datetime], now: datetime,
              exchanges_due: Sequence[str], build_ref: str) -> bool:
    """Insert the RUNNING record. False when another record exists for (job, scheduled_for) (R1 F16, migration 0003):
    the slot was already handled, here or by a second stack on the same database, so it is not run again."""
    cur = conn.execute("INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state, exchanges_due, build_ref) "
                       "VALUES (%s, %s, %s, %s, 'RUNNING', %s, %s) ON CONFLICT (job, scheduled_for) DO NOTHING",
                       (str(run_id), job, scheduled_for, now, list(exchanges_due), build_ref))
    return bool(cur.rowcount == 1)


def close_run(conn: Any, run_id: Any, state: str, now: datetime, **f: Any) -> None:
    """Closes a RUNNING record with exactly one terminal state; a second close raises (R-OPS-05)."""
    if state not in TERMINAL:
        raise ValueError(f"terminal state {state!r} not in {TERMINAL}")
    cur = conn.execute(
        "UPDATE runs SET terminal_state = %s, finished_at = %s, rules_ran = %s, symbols_total = %s, "
        "symbols_stale = %s, events_written = %s::jsonb, digest_parts_sent = %s, step_results = %s::jsonb, "
        "failure_ids = %s, error_summary = %s WHERE run_id = %s AND terminal_state = 'RUNNING'",
        (state, now, f.get("rules_ran"), f.get("symbols_total"), f.get("symbols_stale"),
         json.dumps(f.get("events_written") or {}), f.get("digest_parts_sent"),
         json.dumps(f.get("step_results") or {}), list(f.get("failure_ids") or []), f.get("error_summary"),
         str(run_id)))
    if cur.rowcount != 1:
        raise RuntimeError("run already closed or unknown")


def terminal_state(d: Optional[dg.DigestResult], failure_ids: Sequence[str]) -> str:
    """Section 3 table. A dry run accepts no part: DEGRADED with failure ids (RL-15); SENT_DRY_RUN when it wrote a new
    dry-run digest (RUN-09 F2); SUPPRESSED when nothing was new."""
    if d is None or d.status == "FAILED" and d.parts_sent == 0:
        return "SKIPPED"
    if d.parts_sent >= 1:
        return "DEGRADED" if failure_ids else "SENT"
    if d.status == "DRY_RUN":
        if failure_ids:
            return "DEGRADED"
        return "SENT_DRY_RUN" if d.dry_run_written else "SUPPRESSED"
    return "SUPPRESSED"


# --- steps ------------------------------------------------------------------------------------------------------
@dataclass
class Steps:
    """The module entry points OPS calls (E12). Tests replace them; `rules` is RULES in `default_steps`."""

    price: Callable[..., StepResult]
    lines: Callable[..., StepResult]
    lineeval: Callable[..., StepResult]
    digest: Callable[..., dg.DigestResult]
    rules: Optional[Callable[..., StepResult]] = None
    track: Optional[Callable[..., StepResult]] = None  # TRACK steps 1, 2, 4 of the `daily` job (INDICATORS)


def default_steps(env: Optional[Mapping[str, str]] = None, dryrun_dir: Optional[str] = None) -> Steps:
    env = os.environ if env is None else env

    def _lines(conn: Any, entries: Sequence[UniverseEntry], now: datetime) -> StepResult:
        res, diff = lines_mod.run_lines(tickview_data_dir(env), {e.symbol for e in entries},
                                        lines_mod.load_active(conn), now)
        lines_mod.save_snapshot(conn, diff, now)
        return res

    return Steps(
        price=lambda conn, entries, now: price.run_price(conn, list(entries), now),
        lines=_lines,
        lineeval=lambda conn, entries, now, run_id, stale: lineeval.run_lineeval(
            conn, list(entries), now, run_id, stale=stale),
        digest=lambda conn, run_id, now: dg.send_digest(conn, run_id, now, env, dryrun_dir=dryrun_dir),
        rules=lambda conn, entries, now, run_id, stale: rules_mod.run_rules(conn, list(entries), now, run_id, stale),
        track=lambda conn, entries, now, run_id: track.run_track(conn, [e.symbol for e in entries], now, run_id, env),
    )


@dataclass
class Ctx:
    entries: list[UniverseEntry]
    steps: Steps
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    lock_key: int = LOCK_KEY
    build_ref: str = "dev"
    skipped_line: Optional[str] = None
    universe_loader: Optional[Callable[[], Universe]] = None  # RUN-09 F4: re-read at the start of every run
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)  # finished_at; tests pass a fixed clock
    run_deadline_s: Optional[float] = RUN_DEADLINE_S  # R1 F04
    telegram_probe: Optional[Callable[[Mapping[str, str]], Optional[str]]] = None  # R1 F07: `digest.probe_bot` in service
    heartbeat_path: Optional[str] = None  # RUN-11 B6: tick file; None (tests) = no file is written

    @property
    def calendars(self) -> list[str]:
        return sorted({e.calendar for e in self.entries})

    @property
    def sending(self) -> bool:
        return bool((self.env.get("TELEGRAM_BOT_TOKEN") or "").strip())


@dataclass
class Rec:
    """Mutable fields of the RunRecord while a run executes."""

    run_id: uuid.UUID
    step_results: dict[str, str] = field(default_factory=dict)
    failure_ids: list[str] = field(default_factory=list)
    rules_ran: bool = False
    symbols_total: Optional[int] = None
    symbols_stale: Optional[int] = None
    parts_sent: Optional[int] = None
    dups: int = 0
    error: Optional[str] = None
    digest: Optional[dg.DigestResult] = None
    step: Optional[str] = None  # the step running now (names the step a deadline interrupted)
    deadline_at: Optional[float] = None  # time.monotonic() value of the run deadline

    def fail(self, *ids: str) -> None:
        for i in ids:
            if i not in self.failure_ids:
                self.failure_ids.append(i)


def tick(ctx: Ctx, now: Optional[datetime] = None) -> None:
    """RUN-11 B6: write the loop tick time to the heartbeat file (atomic replace). A write error is logged once per
    call and never stops the scheduler."""
    if not ctx.heartbeat_path:
        return
    path = ctx.heartbeat_path
    try:
        stamp = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(stamp + "\n")
        os.replace(path + ".tmp", path)
    except OSError as exc:
        log("HEARTBEAT_FILE_FAILED", error=type(exc).__name__)


def nap(ctx: Ctx, seconds: float, sleep_fn: Callable[[float], None], should_stop: Callable[[], bool]) -> None:
    """RUN-11 B8: sleep `seconds` in steps of at most `SLEEP_STEP_S`, ticking the heartbeat file and checking the stop
    flag between steps."""
    left = seconds
    while left > 0 and not should_stop():
        step = min(SLEEP_STEP_S, left)
        sleep_fn(step)
        left -= step
        tick(ctx)


def _scrub(ctx: Ctx, text: str) -> str:
    return dg.redact(text, ctx.env.get("TELEGRAM_BOT_TOKEN"), ctx.env.get("TELEGRAM_CHAT_ID"),
                     ctx.env.get("DB_PASSWORD"))


def _call(ctx: Ctx, conn: Any, rec: Rec, now: datetime, name: str, fn: Callable[..., Any], *args: Any) -> Any:
    """R-OPS-16: a raising or empty step is FAILED, gets one F-OPS-09 SYSTEM event, and the run goes on."""
    rec.step = name
    tick(ctx)  # RUN-11 B6: a run of several minutes still shows a live loop
    if rec.deadline_at is not None and time.monotonic() > rec.deadline_at:
        raise RunDeadlineExceeded(f"deadline passed before step {name}")
    try:
        res = fn(*args)
        if res is None:
            raise RuntimeError("step returned no result")
    except STEP_ERRORS as exc:
        text = _scrub(ctx, f"{type(exc).__name__}: {exc}")[:200]
        rec.step_results[name] = "FAILED"
        rec.fail("F-OPS-09")
        rec.error = rec.error or f"{name}: {text}"
        log("STEP_FAILED", rec.run_id, step=name, error=text)
        _, ign = _insert(conn, [sys_event(f"F-OPS-09:{name}", "RAISED", f"step {name} failed: {text}", now, rec.run_id,
                                          {"check": "F-OPS-09", "step": name})])
        rec.dups += ign
        return None
    rec.step_results[name] = getattr(res, "status", "OK") if isinstance(res, StepResult) else "OK"
    return res


def relay_faults(conn: Any, results: Sequence[StepResult], stale_syms: set[str], now: datetime, rec: Rec) -> None:
    """R-OPS-08: one SYSTEM event per failure id of each step (OPS is the only writer of SYSTEM events)."""
    out: list[ev.Event] = []
    for res in results:
        for f in res.findings:
            if res.step == "LINEEVAL" and f.failure_id == "F-LINEEVAL-01" and f.subject_id in stale_syms:
                continue  # already reported once as OPS-STALE (R-OPS-07)
            text = f"check lines for {f.subject_id}" if f.failure_id == "F-PRICE-06" else f.text  # DF9
            subject = f.failure_id if not f.subject_id else f"{f.failure_id}:{f.subject_id}"
            out.append(sys_event(subject, "RAISED", text, now, rec.run_id,
                                 {"check": f.failure_id, "step": res.step, "run_id": str(rec.run_id)}))
            rec.fail(f.failure_id)
        for fid in res.failure_ids:
            rec.fail(fid)
    if out:
        _, ign = _insert(conn, out)
        rec.dups += ign


def _events_written(conn: Any, run_id: Any, dups: int) -> dict[str, int]:
    rows = conn.execute("SELECT family, count(*) FROM events WHERE run_id = %s GROUP BY family", (str(run_id),))
    out = {fam: n for fam, n in rows.fetchall()}
    out["duplicates_ignored"] = dups
    return out


def _digest(ctx: Ctx, conn: Any, rec: Rec, now: datetime) -> None:
    """Step 9. A digest failure becomes a SYSTEM event for the next trigger (F-DIGEST-01) and fails the run record."""
    d = _call(ctx, conn, rec, now, "DIGEST", ctx.steps.digest, conn, rec.run_id, now)
    if d is None:
        return
    rec.digest, rec.parts_sent = d, d.parts_sent
    if d.status == "DRY_RUN":
        rec.error = rec.error or "DIGEST dry run: TELEGRAM_BOT_TOKEN empty, events stay unsent"
    for fid in d.failure_ids:
        rec.fail(fid)
        text = "digest delivery failed" if fid in ("F-DIGEST-01", "F-DIGEST-03") else f"digest problem {fid}"
        _, ign = _insert(conn, [sys_event(fid, "RAISED", text, now, rec.run_id,
                                          {"check": fid, "step": "DIGEST", "count": d.attempts})])
        rec.dups += ign
    if d.error:
        rec.error = rec.error or _scrub(ctx, d.error)[:300]
    rec.step_results["DIGEST"] = "FAILED" if d.status == "FAILED" else "OK"


def _hourly_body(ctx: Ctx, conn: Any, rec: Rec, now: datetime, decision: SlotDecision) -> None:
    entries = ctx.entries
    rec.symbols_total = len(entries)
    results: list[StepResult] = []
    price_res = _call(ctx, conn, rec, now, "PRICE", ctx.steps.price, conn, entries, now)  # step 4
    if price_res is not None:
        results.append(price_res)
    stale_syms: set[str] = set()  # step 5, R-OPS-06: right after PRICE, before LINES and LINEEVAL
    items = _call(ctx, conn, rec, now, "STALE", lambda: stale_items(conn, entries, now))
    if items is not None:
        stale_syms = {i.symbol for i in items}
        _, ign = stale_events(conn, entries, items, now, rec.run_id)
        rec.dups += ign
        rec.step_results["STALE"] = "DEGRADED" if items else "OK"
    rec.symbols_stale = len(stale_syms)
    r = _call(ctx, conn, rec, now, "LINES", ctx.steps.lines, conn, entries, now)  # step 6
    results += [r] if r is not None else []
    r = _call(ctx, conn, rec, now, "LINEEVAL", ctx.steps.lineeval, conn, entries, now, rec.run_id,
              sorted(stale_syms))
    if r is not None:
        results.append(r)
        rec.dups += getattr(r, "ignored", 0)
    if decision.rules_due and ctx.steps.rules is not None:  # step 7
        r = _call(ctx, conn, rec, now, "RULES", ctx.steps.rules, conn, entries, now, rec.run_id, sorted(stale_syms))
        if r is not None:
            results.append(r)
            rec.rules_ran = not getattr(r, "retry", False)  # a session still inside the data delay keeps the slot open
    try:
        relay_faults(conn, results, stale_syms, now, rec)  # step 8
        if ctx.sending:  # F-EVENTS-04: with no token every event stays unsent by design (DF14)
            age = ev.oldest_unsent_age(conn)
            if age is not None and age > UNSENT_ALARM_AGE:
                _, ign = _insert(conn, [sys_event("F-EVENTS-04", "RAISED",
                                                  f"oldest unsent event is {int(age.total_seconds() // 3600)} h old",
                                                  now, rec.run_id, {"check": "F-EVENTS-04"})])
                rec.dups += ign
                rec.fail("F-EVENTS-04")
    except STEP_ERRORS as exc:  # R-OPS-09: DIGEST still runs
        rec.fail("F-OPS-09")
        rec.error = rec.error or _scrub(ctx, f"relay_faults: {type(exc).__name__}: {exc}")[:300]
    _digest(ctx, conn, rec, now)  # step 9


def heartbeat_text(conn: Any, ctx: Ctx, now: datetime, run_id: Any) -> tuple[str, int]:
    """R-OPS-10: symbol count, active line count, stale count, last run state; nothing about holdings."""
    active = conn.execute("SELECT count(*) FROM lines WHERE removed_at IS NULL").fetchone()[0]
    stale = len({i.symbol for i in stale_items(conn, ctx.entries, now)})
    row = conn.execute("SELECT terminal_state FROM runs WHERE terminal_state <> 'RUNNING' AND run_id <> %s "
                       "ORDER BY started_at DESC LIMIT 1", (str(run_id),)).fetchone()
    n = len(ctx.entries)
    return f"heartbeat: {n} symbols, {active} active lines, {stale} stale, last run {row[0] if row else 'none'}", n


def write_heartbeat(conn: Any, ctx: Ctx, now: datetime, run_id: Any) -> tuple[int, int]:
    text, n = heartbeat_text(conn, ctx, now, run_id)
    return _insert(conn, [sys_event("OPS-HEARTBEAT", "ALIVE", text, now, run_id,
                                    {"check": "OPS-HEARTBEAT", "count": n})])


def _heartbeat_body(ctx: Ctx, conn: Any, rec: Rec, now: datetime, decision: Optional[SlotDecision]) -> None:
    rec.symbols_total = len(ctx.entries)
    r = _call(ctx, conn, rec, now, "HEARTBEAT", lambda: write_heartbeat(conn, ctx, now, rec.run_id))
    if r is not None:
        rec.dups += r[1]
    _digest(ctx, conn, rec, now)  # heartbeat is sent even when no other event exists (it is itself an event)


def _daily_body(ctx: Ctx, conn: Any, rec: Rec, now: datetime, decision: Optional[SlotDecision] = None) -> None:
    """The `daily` job (R-TRACK-26, section 5): TRACK, relay its findings as SYSTEM events, then DIGEST. W1 runs steps
    1, 2 and 4 (INDICATORS); the observation, macro and export steps join in later waves."""
    rec.symbols_total = len(ctx.entries)
    results: list[StepResult] = []
    if ctx.steps.track is not None:
        r = _call(ctx, conn, rec, now, track.STEP, ctx.steps.track, conn, ctx.entries, now, rec.run_id)
        if r is not None:
            results.append(r)
            rec.dups += getattr(r, "ignored", 0)
    try:
        relay_faults(conn, results, set(), now, rec)
    except STEP_ERRORS as exc:  # R-OPS-09: DIGEST still runs
        rec.fail("F-OPS-09")
        rec.error = rec.error or _scrub(ctx, f"relay_faults: {type(exc).__name__}: {exc}")[:300]
    _digest(ctx, conn, rec, now)


# --- start-up (R-OPS-11) ----------------------------------------------------------------------------------------
def close_crashed(conn: Any, now: datetime) -> int:
    """(b) every RUNNING record is a crash (F-OPS-05): close it as SKIPPED."""
    cur = conn.execute(
        "UPDATE runs SET terminal_state = 'SKIPPED', finished_at = %s, failure_ids = array_append(coalesce("
        "failure_ids, '{}'), 'F-OPS-05'), error_summary = 'RUNNING record found at start-up (crash)' "
        "WHERE terminal_state = 'RUNNING'", (now,))
    return cur.rowcount


def missed_slots(conn: Any, now: datetime, calendars: Sequence[str], rules_enabled: bool = False) -> list[datetime]:
    """(c) expected run slots after the last hourly record that have no stored hourly record."""
    last = conn.execute("SELECT max(scheduled_for) FROM runs WHERE job = 'hourly'").fetchone()[0]
    if last is None:
        return []
    rules_last = conn.execute("SELECT max(finished_at) FROM runs WHERE rules_ran").fetchone()[0]
    have = {r[0] for r in conn.execute("SELECT scheduled_for FROM runs WHERE job = 'hourly' AND scheduled_for > %s",
                                       (last - timedelta(hours=1),)).fetchall()}
    out: list[datetime] = []
    t = next_slot(max(last, now - MISSED_LOOKBACK))
    while t < now:
        if t not in have and decide_slot(t, calendars, rules_last, rules_enabled).run:
            out.append(t)
        t += timedelta(hours=1)
    return out


def missed_heartbeats(conn: Any, now: datetime, exclude: Any = None) -> list[date]:
    """(d) each 18:00 Berlin date after the last RunRecord (not counting `exclude`, the start-up run itself) without
    an `OPS-HEARTBEAT` event."""
    last = conn.execute("SELECT max(started_at) FROM runs WHERE run_id <> %s",
                        (str(exclude or uuid.UUID(int=0)),)).fetchone()[0]
    if last is None:
        return []
    have = {r[0].astimezone(BERLIN).date() for r in conn.execute(
        "SELECT observed_at FROM events WHERE family = 'SYSTEM' AND subject_id = 'OPS-HEARTBEAT'").fetchall()}
    out: list[date] = []
    d = max(last.astimezone(BERLIN).date(), now.astimezone(BERLIN).date() - timedelta(days=HEARTBEAT_LOOKBACK_DAYS))
    while heartbeat_at(d) <= now:
        if heartbeat_at(d) > last and d not in have:
            out.append(d)
        d += timedelta(days=1)
    return out


def _startup_body(ctx: Ctx, conn: Any, rec: Rec, now: datetime, first: bool, crashed: int) -> None:
    rec.symbols_total = len(ctx.entries)
    events: list[ev.Event] = []
    if ctx.sending and ctx.telegram_probe is not None:  # R1 F07: skipped in dry run (no token); never sends a message
        reason = ctx.telegram_probe(ctx.env)
        if reason:
            reason = _scrub(ctx, reason)[:160]
            rec.fail("F-DIGEST-02")
            log("TELEGRAM_GETME_FAILED", rec.run_id, reason=reason)
            events.append(sys_event("F-DIGEST-02:getMe", "RAISED", f"Telegram getMe check failed: {reason}; no alert "
                                    "can be delivered until TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are fixed", now,
                                    rec.run_id, {"check": "F-DIGEST-02", "step": "DIGEST"}))
    if not first:
        if crashed:
            rec.fail("F-OPS-05")
            events.append(sys_event("F-OPS-05", "RAISED", f"{crashed} run(s) were still RUNNING at start-up: crash, "
                                    "closed as SKIPPED", now, rec.run_id, {"check": "F-OPS-05", "count": crashed}))
        miss = missed_slots(conn, now, ctx.calendars, ctx.steps.rules is not None)
        if len(miss) >= MISSED_GAP_MIN:
            rec.fail("F-OPS-02")
            events.append(sys_event("F-OPS-02", "RAISED", f"{len(miss)} runs missed from {miss[0]:%Y-%m-%d %H:%M} to "
                                    f"{miss[-1]:%Y-%m-%d %H:%M} UTC", now, rec.run_id,
                                    {"check": "F-OPS-02", "count": len(miss), "since": miss[0].isoformat()}))
        for d in missed_heartbeats(conn, now, rec.run_id):
            rec.fail("F-OPS-04")
            events.append(sys_event(f"F-OPS-04:{d}", "RAISED", f"heartbeat of {d} missing: service was down at 18:00 "
                                    "Berlin", now, rec.run_id, {"check": "F-OPS-04", "since": d.isoformat()}))
    if events:
        _, ign = _insert(conn, events)
        rec.dups += ign
    _digest(ctx, conn, rec, now)


# --- one run ----------------------------------------------------------------------------------------------------
Body = Callable[..., None]


def execute(ctx: Ctx, conn: Any, lock_conn: Any, job: str, scheduled_for: Optional[datetime], now: datetime,
            body: Body, decision: Optional[SlotDecision] = None, **body_kw: Any) -> Optional[Rec]:
    """Lock, RunRecord RUNNING, body, exactly one terminal state, unlock. Never waits for the lock (R-OPS-04)."""
    run_id = uuid.uuid4()
    due = decision.exchanges_due if decision else ()
    if not try_lock(lock_conn, ctx.lock_key):
        rec = Rec(run_id, failure_ids=["F-OPS-03"])
        if not start_run(conn, run_id, job, scheduled_for, now, due, ctx.build_ref):
            log("RUN_DUPLICATE", run_id, job=job, scheduled_for=scheduled_for.isoformat() if scheduled_for else "-")
            return None
        _insert(conn, [sys_event("F-OPS-03", "RAISED", "run skipped: the previous run was still active", now, run_id,
                                 {"check": "F-OPS-03"})])
        close_run(conn, run_id, "SKIPPED", now, failure_ids=["F-OPS-03"], step_results={},
                  error_summary="run lock held by another run")
        log("RUN_SKIPPED", run_id, job=job, reason="F-OPS-03")
        return rec
    try:
        return _locked(ctx, conn, run_id, job, scheduled_for, now, body, decision, due, **body_kw)
    finally:
        try:
            unlock(lock_conn, ctx.lock_key)
        except psycopg.Error as exc:  # connection gone: the lock dies with the session
            log("UNLOCK_FAILED", run_id, error=type(exc).__name__)


def _deadline_exceeded(ctx: Ctx, conn: Any, rec: Rec, now: datetime) -> None:
    """R1 F04: the run deadline fired. Record it on the RunRecord and write one SYSTEM event (F-OPS-09, subject
    `F-OPS-09:deadline`); the event reaches the digest of the next run."""
    minutes = int((ctx.run_deadline_s or 0) // 60)
    step = rec.step or "run"
    rec.fail("F-OPS-09")
    rec.error = rec.error or f"run deadline of {minutes} min exceeded during {step}"
    log("RUN_DEADLINE", rec.run_id, step=step, limit_min=minutes)
    try:
        _, ign = _insert(conn, [sys_event("F-OPS-09:deadline", "RAISED", f"run exceeded the {minutes} min deadline "
                                          f"during {step}; run closed DEGRADED", now, rec.run_id,
                                          {"check": "F-OPS-09", "step": step})])
        rec.dups += ign
    except psycopg.Error as exc:  # the close_run below fails too when Postgres is gone; the loop guard takes over
        log("DEADLINE_EVENT_FAILED", rec.run_id, error=type(exc).__name__)


def _locked(ctx: Ctx, conn: Any, run_id: uuid.UUID, job: str, scheduled_for: Optional[datetime], now: datetime,
            body: Body, decision: Optional[SlotDecision], due: Sequence[str], **body_kw: Any) -> Optional[Rec]:
    rec = Rec(run_id)
    reload_universe(ctx, rec)
    if job == "startup":  # R-OPS-11: before this run's own record exists
        first = conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 0
        body_kw.update(first=first, crashed=0 if first else close_crashed(conn, now))
    if not start_run(conn, run_id, job, scheduled_for, now, due, ctx.build_ref):
        log("RUN_DUPLICATE", run_id, job=job, scheduled_for=scheduled_for.isoformat() if scheduled_for else "-")
        return None  # R1 F16: the slot already has a run record; "already done"
    log("RUN_START", run_id, job=job, scheduled_for=scheduled_for.isoformat() if scheduled_for else "-",
        exchanges_due=",".join(due) or "-")
    state = "SKIPPED"
    rec.deadline_at = time.monotonic() + ctx.run_deadline_s if ctx.run_deadline_s else None
    try:
        with run_deadline(ctx.run_deadline_s):
            body(ctx, conn, rec, now, **({"decision": decision} if job != "startup" else {}), **body_kw)
        state = terminal_state(rec.digest, rec.failure_ids)
    except RunDeadlineExceeded:  # R1 F04: the run ends DEGRADED with a SYSTEM event for the next digest
        state = "DEGRADED"
        _deadline_exceeded(ctx, conn, rec, now)
    except STEP_ERRORS as exc:  # run aborted (F-OPS-06 included): SKIPPED with a redacted summary
        rec.error = _scrub(ctx, f"{type(exc).__name__}: {exc}")[:300]
        rec.fail("F-OPS-06" if "psycopg" in type(exc).__module__ else "F-OPS-09")
        log("RUN_ABORTED", run_id, error=rec.error)
    finally:
        try:
            close_run(conn, run_id, state, ctx.clock(),
                      rules_ran=rec.rules_ran, symbols_total=rec.symbols_total, symbols_stale=rec.symbols_stale,
                      events_written=_events_written(conn, run_id, rec.dups), digest_parts_sent=rec.parts_sent,
                      step_results=rec.step_results, failure_ids=rec.failure_ids, error_summary=rec.error)
        except (psycopg.Error, RuntimeError) as exc:  # Postgres gone: record stays RUNNING, next start-up closes it
            log("DB_DOWN", run_id, error=type(exc).__name__)
            raise
    log("RUN_END", run_id, job=job, state=state, failures=",".join(rec.failure_ids) or "-")
    return rec


def run_hourly(ctx: Ctx, conn: Any, lock_conn: Any, slot: datetime, now: datetime, rules_last_ran: Optional[datetime]
               = None) -> Optional[Rec]:
    reload_universe(ctx)  # F4: the slot decision already needs the current calendars
    d = decide_slot(slot, ctx.calendars, rules_last_ran, ctx.steps.rules is not None)
    if not d.run:
        log("SLOT_GATED", slot=slot.isoformat())  # no RunRecord (R-OPS-03)
        return None
    return execute(ctx, conn, lock_conn, "hourly", slot, now, _hourly_body, d)


def run_heartbeat(ctx: Ctx, conn: Any, lock_conn: Any, scheduled_for: datetime, now: datetime) -> Optional[Rec]:
    return execute(ctx, conn, lock_conn, "heartbeat", scheduled_for, now, _heartbeat_body)


def run_daily(ctx: Ctx, conn: Any, lock_conn: Any, scheduled_for: datetime, now: datetime) -> Optional[Rec]:
    reload_universe(ctx)  # the watch universe decides which indicators are `covered`
    return execute(ctx, conn, lock_conn, "daily", scheduled_for, now, _daily_body)


def run_startup(ctx: Ctx, conn: Any, lock_conn: Any, now: datetime) -> Optional[Rec]:
    return execute(ctx, conn, lock_conn, "startup", None, now, _startup_body)


def digest_once(ctx: Ctx, conn: Any, lock_conn: Any, now: datetime) -> dg.DigestResult:
    """CLI `digest-once`: one DIGEST trigger under the run lock, no RunRecord (not a scheduler run)."""
    if not try_lock(lock_conn, ctx.lock_key):
        raise RuntimeError("a run is active (lock held); nothing sent")
    try:
        return ctx.steps.digest(conn, uuid.uuid4(), now)
    finally:
        unlock(lock_conn, ctx.lock_key)


# --- service ----------------------------------------------------------------------------------------------------
def build_ctx(env: Optional[Mapping[str, str]] = None, uni: Optional[Universe] = None) -> Ctx:
    env = os.environ if env is None else env
    loader = (lambda: load_universe(universe_path(env))) if uni is None else None
    uni = uni or load_universe(universe_path(env))
    return Ctx(list(uni.entries), default_steps(env), env, LOCK_KEY, env.get("BUILD_REF") or "dev", uni.skipped_line(),
               universe_loader=loader, telegram_probe=dg.probe_bot,
               heartbeat_path=env.get("HEARTBEAT_PATH") or HEARTBEAT_FILE)


def connect_pair() -> tuple[Any, Any]:
    """Main connection and a separate lock connection (R-OPS-04). R1 F04: `db.connect` gives both connect and statement
    timeouts and keepalives."""
    return db.connect(autocommit=True), db.connect(autocommit=True)


def gap_event(conn: Any, subject_id: str, text: str, now: datetime, context: dict[str, Any]) -> tuple[int, int]:
    """R1 F03: one SYSTEM event outside a run (a dropped slot, a database reconnect). Events carry no foreign key to
    `runs`, so a fresh run id names the writer; the next DIGEST trigger sends it."""
    return _insert(conn, [sys_event(subject_id, "RAISED", text, now, uuid.uuid4(), context)])


def record_dropped_slot(ctx: Ctx, conn: Any, slot: datetime, kind: str, late: timedelta, now: datetime) -> bool:
    """R1 F03: a slot handled more than `LATE_SLOT` late is dropped. When it would have run (an open session or a
    heartbeat), write an F-OPS-02 SYSTEM event (hourly) or an F-OPS-04 event (heartbeat). Returns True when one was
    written or already existed."""
    late_min = int(late.total_seconds() // 60)
    if kind == "heartbeat":
        d = slot.astimezone(BERLIN).date()
        gap_event(conn, f"F-OPS-04:{d}", f"heartbeat of {d} dropped: scheduler {late_min} min late (host asleep or "
                  "loop stalled)", now, {"check": "F-OPS-04", "since": d.isoformat()})
        return True
    if kind == "daily":
        d = slot.astimezone(BERLIN).date()
        gap_event(conn, f"F-OPS-02:daily:{d}", f"daily job of {d} dropped: scheduler {late_min} min late (host asleep or "
                  "loop stalled)", now, {"check": "F-OPS-02", "count": 1, "since": slot.isoformat()})
        return True
    rules_last = conn.execute("SELECT max(finished_at) FROM runs WHERE rules_ran").fetchone()[0]
    if not decide_slot(slot, ctx.calendars, rules_last, ctx.steps.rules is not None).run:
        return False  # a gated slot loses nothing
    gap_event(conn, f"F-OPS-02:slot:{slot:%Y-%m-%dT%H:%MZ}",
              f"run slot {slot:%Y-%m-%d %H:%M} UTC dropped: handled {late_min} min late (host asleep or loop stalled)",
              now, {"check": "F-OPS-02", "count": 1, "since": slot.isoformat()})
    return True


def record_reconnect(conn: Any, down_since: datetime, now: datetime) -> None:
    """R1 F03: Postgres was unreachable from `down_since` until `now`; one F-OPS-02 SYSTEM event per outage."""
    minutes = int((now - down_since).total_seconds() // 60)
    gap_event(conn, f"F-OPS-02:db:{down_since:%Y-%m-%dT%H:%MZ}",
              f"database connection lost at {down_since:%Y-%m-%d %H:%M} UTC and restored after {minutes} min; runs "
              "in that window may be missing", now, {"check": "F-OPS-02", "since": down_since.isoformat()})


DB_FAILURES = (psycopg.Error, OSError)  # an outage: reconnect and retry (F-OPS-06)


def _close_quietly(*conns: Any) -> None:
    for c in conns:
        if c is None:
            continue
        try:
            c.close()
        except psycopg.Error as exc:
            log("CLOSE_FAILED", error=type(exc).__name__)


def serve(ctx: Ctx, connect: Callable[[], tuple[Any, Any]] = connect_pair,
          now_fn: Callable[[], datetime] = lambda: datetime.now(UTC), sleep_fn: Callable[[float], None] = time.sleep,
          should_stop: Callable[[], bool] = lambda: False, max_jobs: Optional[int] = None) -> int:
    """Start-up job, then the scheduler loop: one job at a time (R-OPS-01). Returns 0 on stop."""
    done = 0
    conn = lock_conn = None
    handled: Optional[datetime] = None
    started = False
    down_since: Optional[datetime] = None  # R1 F03: first failed connect or query of the current outage
    while not should_stop() and (max_jobs is None or done < max_jobs):
        tick(ctx, now_fn())  # RUN-11 B6
        try:
            if conn is None:
                conn, lock_conn = connect()
                applied = migrate.migrate(conn)  # R1 F06: pending migrations under the advisory lock, then the version holds
                version = migrate.check_version(conn)
                log("SCHEMA", version=version, applied=",".join(f"{v:04d}" for v in applied) or "-")
                if down_since is not None:  # R1 F03: the outage ends here; tell the owner
                    record_reconnect(conn, down_since, now_fn())
                    log("DB_RECONNECTED", down_since=down_since.isoformat())
                    down_since = None
            now = now_fn()
            if not started:
                plan = run_slots(now, 5, ctx.calendars, None, ctx.steps.rules is not None)
                log("SCHEDULE", build=ctx.build_ref, calendars=",".join(ctx.calendars), rules="on" if ctx.steps.rules else "off",
                    sending="on" if ctx.sending else "dry-run", next_slots=";".join(
                        f"{d.slot:%Y-%m-%dT%H:%MZ}:{d.reason}:{'+'.join(d.exchanges_due)}" for d in plan),
                    next_heartbeat=next_heartbeat(now).isoformat(), next_daily=next_daily(now).isoformat(),
                    track="on" if ctx.steps.track else "off")
                if ctx.skipped_line:
                    log("UNIVERSE", detail=ctx.skipped_line)
                run_startup(ctx, conn, lock_conn, now)
                started, handled = True, now
                done += 1
                continue
            if handled is None:  # set with `started` in the same step
                raise RuntimeError("scheduler state: no handled slot after start-up")
            t, kind = next_job(handled)
            wait = (t - now_fn()).total_seconds()
            if wait > 0:
                sleep_fn(min(wait, SLEEP_STEP_S))
                continue
            late = now_fn() - t
            if late > LATE_SLOT:
                log("SLOT_MISSED", slot=t.isoformat(), late_min=int(late.total_seconds() // 60))
                record_dropped_slot(ctx, conn, t, kind, late, now_fn())  # R1 F03: raises on a DB error, slot retried
                handled = t
                continue
            handled = t
            if kind == "hourly":
                rules_last = conn.execute("SELECT max(finished_at) FROM runs WHERE rules_ran").fetchone()[0]
                run_hourly(ctx, conn, lock_conn, t, now_fn(), rules_last)
            elif kind == "daily":
                run_daily(ctx, conn, lock_conn, t, now_fn())
            else:
                run_heartbeat(ctx, conn, lock_conn, t, now_fn())
            done += 1
        except migrate.SchemaMismatch as exc:  # R1 F06: never start against a schema this code does not own
            log("SCHEMA_MISMATCH", detail=_scrub(ctx, str(exc))[:200])
            _close_quietly(conn, lock_conn)
            return 3
        except DB_FAILURES as exc:  # F-OPS-06: Postgres unreachable or tables missing; retry next tick
            down_since = down_since or now_fn()
            log("DB_DOWN", error=type(exc).__name__, detail=_scrub(ctx, str(exc))[:120])
            _close_quietly(conn, lock_conn)
            conn = lock_conn = None
            nap(ctx, 30.0, sleep_fn, should_stop)
        except Exception as exc:  # noqa: BLE001 - OPS loop guard: nothing may stop the scheduler; log and tell the owner
            _loop_guard(ctx, conn, exc, now_fn())
            nap(ctx, 30.0, sleep_fn, should_stop)
    _close_quietly(conn, lock_conn)
    return 0


def _loop_guard(ctx: Ctx, conn: Any, exc: Exception, now: datetime) -> None:
    """R1 F19: the one deliberately broad handler. Any other exception in the scheduler loop is a defect: log it and
    write one SYSTEM event (F-OPS-09, once per exception type and day) so the owner sees it in the digest."""
    detail = _scrub(ctx, f"{type(exc).__name__}: {exc}")[:160]
    log("LOOP_ERROR", error=type(exc).__name__, detail=detail)
    if conn is None:
        return
    try:
        gap_event(conn, f"F-OPS-09:loop:{type(exc).__name__}", f"scheduler loop error {detail}", now,
                  {"check": "F-OPS-09"})
    except psycopg.Error as exc2:
        log("LOOP_ERROR_EVENT_FAILED", error=type(exc2).__name__)


def serve_main() -> int:
    """`cli serve`: install a SIGTERM handler (PID 1 ignores signals without one) and run the scheduler."""
    stop = {"flag": False}

    def _stop(signum: int, _frame: Any) -> None:
        stop["flag"] = True
        log("STOP_SIGNAL", signal=signum)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        ctx = build_ctx()
        db.db_settings_check()
    except SettingsError as exc:  # F-OPS-07: key names only
        log("ENV_KEY_MISSING", detail=str(exc))
        return 2
    return serve(ctx, should_stop=lambda: stop["flag"])
