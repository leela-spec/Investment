"""OPS tests (T-OPS-01..08). Calendars come from the real exchange_calendars library; bars are the REAL yfinance fixtures
(conftest); the run lock is a real Postgres advisory lock; DIGEST is the real code (dry run or a stubbed `requests.post`).
Time is a fixed `now` argument or a fake clock driven by the fake sleep, never real sleeping. Run records and events live in
the throwaway schema of the `pg` fixture. Module steps are stubs that count calls."""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone

import pytest

from ipos.alerts import digest as dg
from ipos.alerts import events as ev
from ipos.alerts import ops, price
from ipos.alerts.models import Finding, StepResult, UniverseEntry
from tests.alerts.conftest import NOW as FIXTURE_NOW
from tests.alerts.conftest import SYMS, batch
from tests.alerts.test_digest import ENV as TOKEN_ENV, Http, TOKEN

UTC = timezone.utc
CALS = ("XETR", "XNAS", "XNYS")
ENTRIES = [UniverseEntry(s, c, s, False) for s, c in SYMS.items()]
NO_SLEEP = lambda s: None  # noqa: E731


def at(y, m, d, h=0, mi=0) -> datetime:
    return datetime(y, m, d, h, mi, tzinfo=UTC)


def run_hours(day, **kw):
    return [(s.slot.hour, s.reason) for s in (ops.decide_slot(day.replace(hour=h, minute=ops.SLOT_MINUTE), CALS, **kw)
                                               for h in range(24)) if s.run]


# --- schedule (R-OPS-03, T-OPS-01) ----------------------------------------------------------------------------------
def test_normal_us_plus_xetr_day_runs_from_xetr_open_to_the_nasdaq_post_close_slot():
    got = run_hours(at(2026, 12, 9))
    assert [h for h, _ in got] == list(range(8, 22))
    assert got[0] == (8, "IN_SESSION") and got[-1] == (21, "POST_CLOSE")  # Nasdaq closes 21:00Z; 21:25 is 25 minutes after
    assert ops.decide_slot(at(2026, 12, 9, 22, 25), CALS).run is False  # 85 minutes after the close
    assert ops.decide_slot(at(2026, 12, 9, 7, 25), CALS).run is False  # before the XETR open


def test_us_half_day_with_xetr_open_ends_with_the_post_close_slot_at_1825():
    got = run_hours(at(2026, 11, 27))  # day after Thanksgiving: US close 13:00 ET = 18:00Z, XETR normal
    assert [h for h, _ in got] == list(range(8, 19)) and got[-1] == (18, "POST_CLOSE")
    assert ops.decide_slot(at(2026, 11, 27, 19, 25), CALS).run is False


def test_us_half_day_with_xetr_closed_runs_only_the_us_hours():
    got = run_hours(at(2026, 12, 24))  # Xetra is closed on Dec 24; US closes early
    assert got == [(15, "IN_SESSION"), (16, "IN_SESSION"), (17, "IN_SESSION"), (18, "POST_CLOSE")]
    assert ops.decide_slot(at(2026, 12, 24, 14, 25), CALS).run is False  # Nasdaq opens 14:30Z


def test_saturday_slots_are_gated_and_write_no_record(capsys):  # T-OPS-01
    assert run_hours(at(2026, 12, 12)) == []
    assert ops.decide_slot(at(2026, 12, 12, 10, 25), CALS).reason == "GATED"


def test_rules_catch_up_slot_runs_after_a_completed_session_until_rules_ran():  # R-OPS-03 (c)
    sat = at(2026, 12, 12, 9, 25)
    d = ops.decide_slot(sat, CALS, rules_last_ran=None, rules_enabled=True)
    assert d.run and d.rules_due and d.reason == "RULES_CATCHUP" and d.exchanges_due == ("XETR", "XNAS", "XNYS")
    done = ops.decide_slot(sat, CALS, rules_last_ran=at(2026, 12, 12, 0, 0), rules_enabled=True)
    assert not done.run  # a RULES run after the Friday close ends the catch-up
    assert not ops.decide_slot(sat, CALS, rules_last_ran=None, rules_enabled=False).run  # RULES not installed


def test_next_run_slots_skip_the_weekend_and_projection_counts_a_projected_rules_run():
    after = at(2026, 12, 11, 20, 30)  # Friday evening
    plain = ops.run_slots(after, 5, CALS)
    assert [s.slot for s in plain] == [at(2026, 12, 11, 21, 25), at(2026, 12, 14, 8, 25), at(2026, 12, 14, 9, 25),
                                       at(2026, 12, 14, 10, 25), at(2026, 12, 14, 11, 25)]
    first = ops.run_slots(after, 2, CALS, rules_last_ran=at(2026, 12, 11, 16, 0), rules_enabled=True)
    assert first[0].slot == at(2026, 12, 11, 21, 25) and first[0].rules_due  # the post-close slot is the RULES run
    assert first[1].slot == at(2026, 12, 14, 8, 25) and not first[1].rules_due  # projected run ended the catch-up
    late = ops.run_slots(at(2026, 12, 11, 21, 30), 2, CALS, rules_last_ran=at(2026, 12, 11, 16, 0), rules_enabled=True)
    assert [(s.slot, s.reason) for s in late] == [(at(2026, 12, 11, 22, 25), "RULES_CATCHUP"),
                                                  (at(2026, 12, 14, 8, 25), "IN_SESSION")]


def test_calendar_end_is_explicit_and_beyond_the_uptime():  # RL-11
    cal = ops.calendar_for("XETR", at(2026, 12, 9, 12))
    assert cal.last_session >= datetime(2027, 12, 9)  # the library default would end near 2027-12 at import time


# --- heartbeat time (R-OPS-10, DB14) -----------------------------------------------------------------------------------
def test_heartbeat_is_1800_berlin_across_both_daylight_saving_changes():
    seq, t = [], at(2026, 10, 23, 12)
    for _ in range(4):
        t = ops.next_heartbeat(t)
        seq.append(t)
    assert seq == [at(2026, 10, 23, 16), at(2026, 10, 24, 16), at(2026, 10, 25, 17), at(2026, 10, 26, 17)]
    # 2027-03-28 is the change to summer time: 17:00Z the day before, 16:00Z after
    spring = [ops.next_heartbeat(at(2027, 3, 26, 18)), ops.next_heartbeat(at(2027, 3, 27, 18))]
    assert spring == [at(2027, 3, 27, 17), at(2027, 3, 28, 16)]
    for t in seq + spring:
        assert t.astimezone(ops.BERLIN).strftime("%H:%M") == "18:00"
    assert seq[2] - seq[1] == timedelta(hours=25) and spring[1] - spring[0] == timedelta(hours=23)


def test_no_heartbeat_at_1759_berlin_and_next_job_picks_the_earlier_wakeup():
    before = datetime(2026, 12, 12, 17, 59, tzinfo=ops.BERLIN)
    assert ops.next_heartbeat(before) == at(2026, 12, 12, 17, 0)
    assert ops.next_job(at(2026, 12, 12, 16, 30)) == (at(2026, 12, 12, 17, 0), "heartbeat")
    assert ops.next_job(at(2026, 12, 11, 9, 30)) == (at(2026, 12, 11, 10, 25), "hourly")  # RL-23: minute 25
    assert ops.next_job(at(2026, 12, 11, 17, 0)) == (at(2026, 12, 11, 17, 25), "hourly")


# --- terminal state table -------------------------------------------------------------------------------------------------
def D(status, sent=0, fails=()):
    return dg.DigestResult(status, parts_sent=sent, failure_ids=list(fails))


@pytest.mark.parametrize("digest,failures,want", [
    (D("SENT", 1), [], "SENT"),
    (D("SENT", 2), ["F-PRICE-03"], "DEGRADED"),
    (D("SUPPRESSED"), [], "SUPPRESSED"),
    (D("FAILED", 0, ["F-DIGEST-01"]), ["F-DIGEST-01"], "SKIPPED"),
    (D("FAILED", 1, ["F-DIGEST-01", "F-DIGEST-05"]), ["F-DIGEST-05"], "DEGRADED"),
    (None, ["F-OPS-09"], "SKIPPED"),
    (D("DRY_RUN"), [], "SUPPRESSED"),  # dry run, nothing new: no file written
    (dg.DigestResult("DRY_RUN", dry_run_written=True), [], "SENT_DRY_RUN"),  # RUN-09 F2
    (dg.DigestResult("DRY_RUN", dry_run_written=True), ["F-OPS-09"], "DEGRADED"),
    (D("DRY_RUN"), ["F-OPS-09"], "DEGRADED"),  # RL-15: steps ran, failure IDs, dry run
])
def test_terminal_state_follows_the_section_3_table(digest, failures, want):
    assert ops.terminal_state(digest, failures) == want


# --- runs on Postgres ---------------------------------------------------------------------------------------------------
class Calls:
    def __init__(self):
        self.n = {}
        self.stale = None


def make_ctx(tmp_path, token=False, calls=None, price_res=None, lineeval_res=None, boom=(), pg_clock=None):
    calls = calls if calls is not None else Calls()
    env = dict(TOKEN_ENV) if token else {"TELEGRAM_BOT_TOKEN": ""}
    env["DIGEST_DRYRUN_DIR"] = str(tmp_path / "alert-digests")

    def stub(name, res):
        def fn(*a, **k):
            calls.n[name] = calls.n.get(name, 0) + 1
            if name in boom:
                raise RuntimeError(f"{name} exploded with {TOKEN}")
            return res if res is not None else StepResult(name)
        return fn

    def lineeval(conn, entries, now, run_id, stale):
        calls.n["LINEEVAL"] = calls.n.get("LINEEVAL", 0) + 1
        calls.stale = list(stale)
        if "LINEEVAL" in boom:
            raise RuntimeError("LINEEVAL exploded")
        return lineeval_res or StepResult("LINEEVAL")

    steps = ops.Steps(price=stub("PRICE", price_res), lines=stub("LINES", None), lineeval=lineeval,
                      digest=lambda conn, run_id, now: dg.send_digest(conn, run_id, now, env, sleep=NO_SLEEP,
                                                                      dryrun_dir=env["DIGEST_DRYRUN_DIR"]))
    ctx = ops.Ctx(list(ENTRIES), steps, env, random.randint(1, 2 ** 62), "test", None)
    if pg_clock:
        ctx.clock = pg_clock
    return ctx, calls


def runs(pg):
    return pg.execute("SELECT job, terminal_state, failure_ids, finished_at IS NOT NULL, step_results "
                      "FROM runs ORDER BY started_at, run_id").fetchall()


def sys_events(pg):
    return [r[0] for r in pg.execute("SELECT subject_id || ':' || state_to FROM events WHERE family = 'SYSTEM' "
                                     "ORDER BY created_at, subject_id").fetchall()]


NOW_SESSION = at(2026, 12, 9, 13, 5)  # Wednesday, XETR in session


def test_normal_hourly_run_calls_every_step_in_order_and_ends_suppressed_with_no_events(pg, locks, tmp_path):
    ctx, calls = make_ctx(tmp_path)
    ev.insert_events(pg, [])
    # bars fresh for every symbol so the stale check is quiet: real fixtures, "now" = the 1h download time
    bars, _ = price.collect_bars(ENTRIES, "1h", batch("1h"), "", FIXTURE_NOW)
    daily, _ = price.collect_bars(ENTRIES, "1d", batch("1d"), "", FIXTURE_NOW)
    price.upsert_bars(pg, bars)
    price.upsert_bars(pg, daily)
    now = at(2026, 12, 9, 17, 20)  # the XETR close at 16:30Z is 50 minutes old, the Nasdaq is in session
    assert ops.stale_items(pg, ENTRIES, now) == []
    rec = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 17, 5), now)
    assert calls.n == {"PRICE": 1, "LINES": 1, "LINEEVAL": 1} and calls.stale == []
    assert [(j, s) for j, s, *_ in runs(pg)] == [("hourly", "SUPPRESSED")]
    assert rec.failure_ids == [] and sys_events(pg) == []


def test_gated_slot_writes_no_run_record_and_calls_no_module(pg, locks, tmp_path, capsys):  # T-OPS-01
    ctx, calls = make_ctx(tmp_path)
    assert ops.run_hourly(ctx, pg, locks, at(2026, 12, 12, 10, 5), at(2026, 12, 12, 10, 6)) is None
    assert runs(pg) == [] and calls.n == {}
    assert "SLOT_GATED" in capsys.readouterr().out


def test_overlapping_run_is_skipped_with_f_ops_03_and_calls_no_module(pg, locks, tmp_path):  # T-OPS-02
    ctx, calls = make_ctx(tmp_path)
    import psycopg

    from tests.alerts import conftest as c

    env = c._pg_env()
    holder = psycopg.connect(host=c._pg_host(env), port=int(env["DB_PORT"]), dbname=env["DB_DATABASE"],
                             user=env["DB_USERNAME"], password=env["DB_PASSWORD"], autocommit=True, connect_timeout=5)
    try:
        assert ops.try_lock(holder, ctx.lock_key)  # a run is active in another session
        rec = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 13, 5), NOW_SESSION)
        assert calls.n == {}  # no module called, no wait
        assert rec.failure_ids == ["F-OPS-03"]
        assert [(j, s, f) for j, s, f, *_ in runs(pg)] == [("hourly", "SKIPPED", ["F-OPS-03"])]
        assert sys_events(pg) == ["F-OPS-03:RAISED"]
        again = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 14, 5), at(2026, 12, 9, 14, 6))
        assert again.failure_ids == ["F-OPS-03"] and sys_events(pg) == ["F-OPS-03:RAISED"]  # once per day
    finally:
        ops.unlock(holder, ctx.lock_key)
        holder.close()
    ok = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 15, 5), at(2026, 12, 9, 15, 6))  # control: free lock runs
    assert calls.n["PRICE"] == 1 and "F-OPS-03" not in ok.failure_ids
    ok2 = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 16, 5), at(2026, 12, 9, 16, 6))  # lock was released
    assert calls.n["PRICE"] == 2 and "F-OPS-03" not in ok2.failure_ids


def test_a_raising_step_is_failed_the_run_continues_and_digest_still_sends_the_system_line(pg, locks, tmp_path, monkeypatch):
    ctx, calls = make_ctx(tmp_path, token=True, boom=("PRICE",))
    h = Http([200])
    monkeypatch.setattr("ipos.alerts.sender.requests.post", h)
    rec = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 13, 5), NOW_SESSION)
    assert calls.n == {"PRICE": 1, "LINES": 1, "LINEEVAL": 1}  # later steps ran
    (job, state, fails, done, steps), = runs(pg)
    assert state == "DEGRADED" and "F-OPS-09" in fails and done and steps["PRICE"] == "FAILED"
    assert steps["LINES"] == "OK" and steps["DIGEST"] == "OK"
    assert len(h.calls) == 1 and "step PRICE failed" in h.calls[0][1]["text"]  # R-OPS-09: SYSTEM line is sent
    assert TOKEN not in h.calls[0][1]["text"] and TOKEN not in (rec.error or "")
    assert pg.execute("SELECT error_summary FROM runs").fetchone()[0].startswith("PRICE: RuntimeError")


def test_dry_run_with_a_failed_step_ends_degraded_not_skipped(pg, locks, tmp_path):  # RL-15
    ctx, calls = make_ctx(tmp_path, boom=("PRICE",))  # no token: DIGEST is a dry run
    ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 13, 5), NOW_SESSION)
    assert calls.n == {"PRICE": 1, "LINES": 1, "LINEEVAL": 1}  # later steps ran: the run evaluated something
    (job, state, fails, done, steps), = runs(pg)
    assert job == "hourly" and state == "DEGRADED" and "F-OPS-09" in fails and done
    assert steps["PRICE"] == "FAILED" and steps["LINES"] == "OK" and steps["DIGEST"] == "OK"


def test_module_failure_ids_become_system_events_and_stale_events_replace_lineeval_noise(pg, locks, tmp_path):
    res = StepResult("PRICE", "DEGRADED")
    res.add(Finding("F-PRICE-03", "SAP.DE", "PARTIAL", "PRICE SAP.DE: partial frame, valid rows kept", "PRICE"))
    res.add(Finding("F-PRICE-06", "NVDA", "RESTATED", "ignored text", "PRICE"))
    ev_res = StepResult("LINEEVAL", "DEGRADED")
    ev_res.add(Finding("F-LINEEVAL-01", "SAP.DE", "SKIPPED", "LINEEVAL SAP.DE: stale", "LINEEVAL"))
    ctx, calls = make_ctx(tmp_path, price_res=res, lineeval_res=ev_res)
    ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 13, 5), NOW_SESSION)  # no bars stored: every symbol is stale
    subjects = sys_events(pg)
    assert "F-PRICE-03:SAP.DE:RAISED" in subjects and "F-PRICE-06:NVDA:RAISED" in subjects
    assert "OPS-STALE:ALL:STALE" in subjects  # every symbol stale: one ALL event instead of per symbol (R-OPS-07)
    assert not any(s.startswith("OPS-STALE:SAP.DE") for s in subjects)
    assert "F-LINEEVAL-01:SAP.DE:RAISED" not in subjects  # reported once, as OPS-STALE
    assert sorted(calls.stale) == sorted(SYMS)  # stale set passed to LINEEVAL
    text = pg.execute("SELECT text FROM events WHERE subject_id = 'F-PRICE-06:NVDA'").fetchone()[0]
    assert text == "check lines for NVDA"  # DF9
    ctx_keys = {k for (c,) in pg.execute("SELECT context FROM events WHERE family = 'SYSTEM'").fetchall() for k in c}
    assert ctx_keys <= ops.SYSTEM_CONTEXT_KEYS  # RL-10


def test_every_run_ends_in_exactly_one_terminal_state(pg, locks, tmp_path, monkeypatch):
    """Success, failed step, failed digest, lock skip, heartbeat, start-up, aborted body: no record stays RUNNING."""
    monkeypatch.setattr("ipos.alerts.sender.requests.post", Http([200, 500, 500, 500, 200]))
    ctx, _ = make_ctx(tmp_path, token=True)
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 12, 0))  # first start: no records, nothing to check
    ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 13, 5), NOW_SESSION)  # sends (stale events exist: no bars)
    ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 14, 5), at(2026, 12, 9, 14, 6))  # same-day events deduped
    ops.run_heartbeat(ctx, pg, locks, at(2026, 12, 9, 17, 0), at(2026, 12, 9, 17, 0))  # 500 x3: digest fails
    ops.run_heartbeat(ctx, pg, locks, at(2026, 12, 10, 17, 0), at(2026, 12, 10, 17, 0))  # sends
    ctx2, _ = make_ctx(tmp_path, boom=("PRICE", "LINES", "LINEEVAL"))
    ops.run_hourly(ctx2, pg, locks, at(2026, 12, 10, 13, 5), at(2026, 12, 10, 13, 6))
    rec = ops.execute(ctx, pg, locks, "hourly", at(2026, 12, 10, 14, 5), at(2026, 12, 10, 14, 6),
                      lambda *a, **k: (_ for _ in ()).throw(RuntimeError(f"body died {TOKEN}")))
    assert rec.error and TOKEN not in rec.error
    rows = runs(pg)
    assert len(rows) == 7
    assert all(state in ops.TERMINAL and done for _, state, _, done, _ in rows)
    assert pg.execute("SELECT count(*) FROM runs WHERE terminal_state = 'RUNNING'").fetchone()[0] == 0
    assert [(j, s) for j, s, *_ in rows] == [  # ordered by started_at
        ("startup", "SUPPRESSED"), ("hourly", "SENT"), ("hourly", "SUPPRESSED"), ("heartbeat", "SKIPPED"),
        ("hourly", "DEGRADED"), ("hourly", "SKIPPED"), ("heartbeat", "SENT")]  # SKIPPED: failed digest, abort; DEGRADED: dry run with failed steps (RL-15)
    with pytest.raises(RuntimeError):  # a second close is refused: one terminal state only
        ops.close_run(pg, pg.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0], "SENT", NOW_SESSION)


def test_close_run_rejects_unknown_states(pg):
    with pytest.raises(ValueError):
        ops.close_run(pg, "x", "RUNNING", NOW_SESSION)


# --- stale check (T-OPS-03) -------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def sap_bars():
    bars, res = price.collect_bars(ENTRIES, "1h", batch("1h"), "", FIXTURE_NOW)
    daily, _ = price.collect_bars(ENTRIES, "1d", batch("1d"), "", FIXTURE_NOW)
    return [b for b in bars if b.symbol == "SAP.DE"], [b for b in daily if b.symbol == "SAP.DE"]


def test_lag_of_90_minutes_or_more_is_stale_below_is_not_and_events_fire_once_per_transition(pg, sap_bars):
    hourly, daily = sap_bars
    sap = [UniverseEntry("SAP.DE", "XETR", "SAP", False)]
    day = sorted({b.session_date for b in hourly if b.complete})[-2]  # a full XETR session
    session = [b for b in hourly if b.session_date == day and b.complete]
    price.upsert_bars(pg, daily)
    price.upsert_bars(pg, session[:3])  # bars 08:00, 09:00, 10:00Z: the newest ends 11:00Z
    d = lambda h, m: at(day.year, day.month, day.day, h, m)  # noqa: E731
    assert ops.stale_items(pg, sap, d(11, 25)) == []  # expected newest ends 11:00: lag 0
    assert ops.stale_items(pg, sap, d(12, 25)) == []  # lag 60 minutes is below max_age_1h (negative control)
    items = ops.stale_items(pg, sap, d(14, 0))  # expected newest ends 13:00: lag 120 minutes
    assert [(i.symbol, i.interval) for i in items] == [("SAP.DE", "1h")] and "120 min" in items[0].detail
    run = __import__("uuid").uuid4()
    assert ops.stale_events(pg, sap, items, d(14, 0), run) == (1, 0)
    assert ops.stale_events(pg, sap, items, d(15, 0), run) == (0, 0)  # second run adds nothing
    assert sys_events(pg) == ["OPS-STALE:ALL:STALE"]  # one symbol in the universe and it is stale: ALL form
    price.upsert_bars(pg, session[3:7])  # bars to 15:00Z: fresh at 15:25
    assert ops.stale_items(pg, sap, d(15, 25)) == []
    assert ops.stale_events(pg, sap, [], d(15, 25), run) == (1, 0)  # recovery adds one FRESH
    assert sys_events(pg) == ["OPS-STALE:ALL:STALE", "OPS-STALE:ALL:FRESH"]
    assert ops.stale_events(pg, sap, [], d(16, 25), run) == (0, 0)


def test_per_symbol_stale_event_when_only_some_symbols_are_stale(pg, sap_bars):
    hourly, daily = sap_bars
    entries = [UniverseEntry("SAP.DE", "XETR", "SAP", False), UniverseEntry("NVDA", "XNAS", "NVDA", False)]
    items = [ops.StaleItem("SAP.DE", "1h", "1h bars 120 min behind")]
    run = __import__("uuid").uuid4()
    assert ops.stale_events(pg, entries, items, at(2026, 12, 9, 14, 0), run) == (1, 0)
    assert sys_events(pg) == ["OPS-STALE:SAP.DE:STALE"]
    assert ops.stale_events(pg, entries, [], at(2026, 12, 9, 15, 0), run) == (1, 0)
    assert sys_events(pg)[-1] == "OPS-STALE:SAP.DE:FRESH"


def test_missing_daily_bar_of_the_previous_session_is_stale_for_1d(pg, sap_bars):
    hourly, daily = sap_bars
    sap = [UniverseEntry("SAP.DE", "XETR", "SAP", False)]
    price.upsert_bars(pg, [b for b in daily if b.session_date <= date(2026, 12, 3)])
    items = ops.stale_items(pg, sap, at(2026, 12, 8, 14, 0))  # session Dec 8 open; Dec 7 daily bar missing
    assert [i.interval for i in items if i.interval == "1d"] == ["1d"] and "2026-12-07" in items[-1].detail
    price.upsert_bars(pg, daily)
    assert [i for i in ops.stale_items(pg, sap, at(2026, 12, 8, 14, 0)) if i.interval == "1d"] == []


# --- start-up (T-OPS-04, T-OPS-05, R-OPS-11) -----------------------------------------------------------------------------
def insert_run(pg, job, state, sched, started, finished=None):
    pg.execute("INSERT INTO runs (run_id, job, scheduled_for, started_at, finished_at, terminal_state) "
               "VALUES (gen_random_uuid(), %s, %s, %s, %s, %s)", (job, sched, started, finished, state))


def test_missed_runs_after_three_hours_raise_f_ops_02_naming_first_and_last_slot(pg, locks, tmp_path):  # T-OPS-04
    ctx, _ = make_ctx(tmp_path)
    insert_run(pg, "hourly", "SENT", at(2026, 12, 9, 10, 25), at(2026, 12, 9, 10, 25), at(2026, 12, 9, 10, 26))
    pg.execute("INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, run_id) "
               "VALUES (repeat('1', 64), 'SYSTEM', NULL, 'OPS-HEARTBEAT', 'ALIVE', %s, 'heartbeat', 'ops:x', gen_random_uuid())",
               (at(2026, 12, 8, 17, 0),))
    miss = ops.missed_slots(pg, at(2026, 12, 9, 13, 30), ctx.calendars)
    assert miss == [at(2026, 12, 9, 11, 25), at(2026, 12, 9, 12, 25), at(2026, 12, 9, 13, 25)]
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 13, 30))
    row = pg.execute("SELECT text, context FROM events WHERE subject_id = 'F-OPS-02'").fetchone()
    assert "3 runs missed from 2026-12-09 11:25 to 2026-12-09 13:25 UTC" == row[0]
    assert row[1]["count"] == 3 and row[1]["since"].startswith("2026-12-09T11:25")
    assert [(j, s) for j, s, *_ in runs(pg)][-1][0] == "startup"


def test_last_record_within_one_slot_raises_nothing(pg, locks, tmp_path):  # negative control of T-OPS-04
    ctx, _ = make_ctx(tmp_path)
    insert_run(pg, "hourly", "SENT", at(2026, 12, 9, 12, 25), at(2026, 12, 9, 12, 25), at(2026, 12, 9, 12, 26))
    assert ops.missed_slots(pg, at(2026, 12, 9, 13, 30), ctx.calendars) == [at(2026, 12, 9, 13, 25)]
    pg.execute("INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, run_id) "
               "VALUES (repeat('1', 64), 'SYSTEM', NULL, 'OPS-HEARTBEAT', 'ALIVE', %s, 'heartbeat', 'ops:x', gen_random_uuid())",
               (at(2026, 12, 8, 17, 0),))
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 13, 30))
    assert "F-OPS-02:RAISED" not in sys_events(pg)


def test_running_record_is_closed_as_skipped_with_f_ops_05(pg, locks, tmp_path):  # T-OPS-05
    ctx, _ = make_ctx(tmp_path)
    insert_run(pg, "hourly", "RUNNING", at(2026, 12, 9, 12, 25), at(2026, 12, 9, 12, 25))
    insert_run(pg, "hourly", "SENT", at(2026, 12, 9, 11, 25), at(2026, 12, 9, 11, 25), at(2026, 12, 9, 11, 26))
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 13, 30))
    rows = pg.execute("SELECT terminal_state, failure_ids FROM runs WHERE job = 'hourly' ORDER BY started_at").fetchall()
    assert rows == [("SENT", None), ("SKIPPED", ["F-OPS-05"])]  # the closed record is untouched
    assert "F-OPS-05:RAISED" in sys_events(pg)
    assert pg.execute("SELECT count(*) FROM runs WHERE terminal_state = 'RUNNING'").fetchone()[0] == 0


def test_first_start_without_any_record_skips_the_checks(pg, locks, tmp_path):  # R-OPS-11
    ctx, _ = make_ctx(tmp_path)
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 13, 30))
    assert sys_events(pg) == [] and [(j, s) for j, s, *_ in runs(pg)] == [("startup", "SUPPRESSED")]


def test_missing_heartbeat_date_raises_f_ops_04_once_per_date(pg, locks, tmp_path):  # R-OPS-11 (d)
    ctx, _ = make_ctx(tmp_path)
    insert_run(pg, "hourly", "SENT", at(2026, 12, 7, 10, 25), at(2026, 12, 7, 10, 25), at(2026, 12, 7, 10, 26))
    assert ops.missed_heartbeats(pg, at(2026, 12, 9, 12, 0)) == [date(2026, 12, 7), date(2026, 12, 8)]
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 12, 0))
    got = [s for s in sys_events(pg) if s.startswith("F-OPS-04")]
    assert got == ["F-OPS-04:2026-12-07:RAISED", "F-OPS-04:2026-12-08:RAISED"]


def test_start_up_refuses_a_missing_db_key_and_names_only_the_key(monkeypatch, capsys):  # T-OPS-08, F-OPS-07
    for k in ("DB_HOST", "DB_PORT", "DB_DATABASE", "DB_USERNAME", "DB_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    assert ops.serve_main() == 2
    out = capsys.readouterr().out
    assert "ENV_KEY_MISSING" in out and "DB_PASSWORD" in out and TOKEN not in out


# --- heartbeat (T-OPS-06) ---------------------------------------------------------------------------------------------------
def test_heartbeat_event_is_sent_even_with_no_other_events_and_a_rerun_adds_nothing(pg, locks, tmp_path, monkeypatch):
    h = Http([200, 200])
    monkeypatch.setattr("ipos.alerts.sender.requests.post", h)
    ctx, _ = make_ctx(tmp_path, token=True)
    sat = ops.heartbeat_at(date(2026, 12, 12))  # Saturday 18:00 Berlin
    assert sat == at(2026, 12, 12, 17, 0)
    rec = ops.run_heartbeat(ctx, pg, locks, sat, sat)
    assert rec.digest.status == "SENT" and len(h.calls) == 1
    text = h.calls[0][1]["text"]
    assert "SYSTEM (1)" in text and "heartbeat: 3 symbols, 0 active lines, 3 stale, last run none" in text
    assert "(18:00)" in text  # Berlin time of the line
    assert not any(w in text.lower() for w in ("holding", "position", "cash", "broker"))
    again = ops.run_heartbeat(ctx, pg, locks, sat + timedelta(minutes=1), sat + timedelta(minutes=1))  # a new slot key (R1 F16)
    assert again.digest.status == "SUPPRESSED" and len(h.calls) == 1  # same day: duplicate ignored, nothing to send
    assert sys_events(pg) == ["OPS-HEARTBEAT:ALIVE"]
    assert [s for _, s, *_ in runs(pg)] == ["SENT", "SUPPRESSED"]


def test_heartbeat_dry_run_writes_the_file_and_keeps_the_event_unsent(pg, locks, tmp_path):  # DF14
    ctx, _ = make_ctx(tmp_path)
    t = ops.heartbeat_at(date(2026, 12, 12))
    rec = ops.run_heartbeat(ctx, pg, locks, t, t)
    assert rec.digest.status == "DRY_RUN" and "OPS-HEARTBEAT" not in rec.digest.dry_run_path
    body = open(rec.digest.dry_run_path, encoding="utf-8").read()
    assert body.startswith("DRY_RUN") and "heartbeat: 3 symbols" in body
    assert pg.execute("SELECT count(*) FROM events WHERE digest_id IS NULL").fetchone()[0] == 1
    assert [s for _, s, *_ in runs(pg)] == ["SENT_DRY_RUN"]  # RUN-09 F2: a new dry-run digest, no failure


class Keep:
    """Connection proxy: serve() closes its connections at the end; the fixture connection must survive."""

    def __init__(self, conn):
        self._c = conn

    def __getattr__(self, name):
        return getattr(self._c, name)

    def close(self):
        pass


# --- scheduler loop ---------------------------------------------------------------------------------------------------------
def test_serve_runs_startup_then_slots_and_the_heartbeat_in_clock_order(pg, tmp_path, capsys):
    ctx, calls = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 9, 16, 40)}
    sleeps = []

    def sleep(sec):
        sleeps.append(sec)
        clock["t"] += timedelta(seconds=sec)

    ops.serve(ctx, connect=lambda: (Keep(pg), Keep(pg)), now_fn=lambda: clock["t"], sleep_fn=sleep, max_jobs=5)
    got = pg.execute("SELECT job, scheduled_for FROM runs ORDER BY started_at, scheduled_for NULLS FIRST").fetchall()
    assert [j for j, _ in got] == ["startup", "heartbeat", "hourly", "hourly", "hourly"]
    sched = sorted(s for _, s in got if s)
    assert sched == [at(2026, 12, 9, 17, 0), at(2026, 12, 9, 17, 25), at(2026, 12, 9, 18, 25), at(2026, 12, 9, 19, 25)]
    assert all(x <= 30.0 for x in sleeps)
    out = capsys.readouterr().out
    assert "SCHEDULE" in out and "next_slots=2026-12-09T17:25Z:IN_SESSION" in out and "sending=dry-run" in out
    assert pg.execute("SELECT count(*) FROM runs WHERE terminal_state = 'RUNNING'").fetchone()[0] == 0


def test_serve_drops_a_slot_handled_more_than_90_minutes_late(pg, tmp_path, capsys):
    ctx, calls = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 9, 12, 0)}
    state = {"n": 0}

    def sleep(sec):
        state["n"] += 1
        clock["t"] += timedelta(hours=3) if state["n"] == 1 else timedelta(seconds=sec)  # the host slept 3 hours

    ops.serve(ctx, connect=lambda: (Keep(pg), Keep(pg)), now_fn=lambda: clock["t"], sleep_fn=sleep, max_jobs=2)
    assert "SLOT_MISSED" in capsys.readouterr().out
    # R1 F03: every dropped slot that would have run is an F-OPS-02 SYSTEM event, and the next digest carries it
    got = pg.execute("SELECT subject_id, context->>'check', text FROM events WHERE subject_id LIKE 'F-OPS-02:slot:%' "
                     "ORDER BY subject_id").fetchall()
    assert [g[0] for g in got] == ["F-OPS-02:slot:2026-12-09T12:25Z", "F-OPS-02:slot:2026-12-09T13:25Z"]
    assert all(g[1] == "F-OPS-02" and "dropped" in g[2] for g in got)
    digest_files = sorted((tmp_path / "alert-digests").glob("*.md"))
    assert digest_files and "run slot 2026-12-09 12:25 UTC dropped" in digest_files[-1].read_text(encoding="utf-8")
    assert pg.execute("SELECT count(*) FROM events WHERE subject_id LIKE 'F-OPS-02:slot:%' AND digest_id IS NULL"
                      ).fetchone()[0] == 2  # dry run: unsent by design (DF14), listed in the digest file


def test_serve_does_not_report_a_dropped_slot_nobody_needed(pg, tmp_path):  # gated hours lose nothing
    ctx, _ = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 12, 9, 0)}  # Saturday: every slot is gated
    state = {"n": 0}

    def sleep(sec):
        state["n"] += 1
        clock["t"] += timedelta(hours=3) if state["n"] == 1 else timedelta(seconds=sec)

    ops.serve(ctx, connect=lambda: (Keep(pg), Keep(pg)), now_fn=lambda: clock["t"], sleep_fn=sleep,
              should_stop=lambda: clock["t"] > at(2026, 12, 12, 13, 0))
    assert pg.execute("SELECT count(*) FROM events WHERE subject_id LIKE 'F-OPS-02:slot:%'").fetchone()[0] == 0


class FlakyConnect:
    """`connect` that fails `n` times before it returns the fixture connections."""

    def __init__(self, pg, n):
        self.pg, self.left = pg, n

    def __call__(self):
        if self.left:
            self.left -= 1
            raise OSError("connection refused")
        return Keep(self.pg), Keep(self.pg)


def test_serve_writes_an_f_ops_02_event_after_a_db_outage_and_the_digest_carries_it(pg, tmp_path, capsys):  # R1 F03
    ctx, _ = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 9, 12, 0)}

    def sleep(sec):
        clock["t"] += timedelta(seconds=sec)

    ops.serve(ctx, connect=FlakyConnect(pg, 2), now_fn=lambda: clock["t"], sleep_fn=sleep, max_jobs=1)
    out = capsys.readouterr().out
    assert out.count("DB_DOWN") == 2 and "DB_RECONNECTED" in out
    row = pg.execute("SELECT subject_id, text FROM events WHERE subject_id LIKE 'F-OPS-02:db:%'").fetchall()
    assert [r[0] for r in row] == ["F-OPS-02:db:2026-12-09T12:00Z"] and "restored after 1 min" in row[0][1]
    digest_files = sorted((tmp_path / "alert-digests").glob("*.md"))
    assert digest_files and "database connection lost at 2026-12-09 12:00 UTC" in digest_files[-1].read_text("utf-8")


def test_serve_loop_guard_logs_an_unexpected_error_and_writes_a_system_event(pg, tmp_path, capsys):  # R1 F19
    ctx, _ = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 9, 12, 0)}
    state = {"n": 0}

    def sleep(sec):
        clock["t"] += timedelta(seconds=sec)

    real = ops.run_startup

    def broken(*a, **k):
        state["n"] += 1
        if state["n"] == 1:
            raise ImportError("defect, not an outage")
        return real(*a, **k)

    import ipos.alerts.ops as ops_mod
    orig, ops_mod.run_startup = ops_mod.run_startup, broken
    try:
        ops.serve(ctx, connect=lambda: (Keep(pg), Keep(pg)), now_fn=lambda: clock["t"], sleep_fn=sleep, max_jobs=1)
    finally:
        ops_mod.run_startup = orig
    assert "LOOP_ERROR" in capsys.readouterr().out and state["n"] == 2  # the loop went on
    assert pg.execute("SELECT count(*) FROM events WHERE subject_id = 'F-OPS-09:loop:ImportError'").fetchone()[0] == 1
