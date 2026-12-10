"""RUN-17b: scale (F11), duplicate slots (F16), the alert image's import closure (F13), the untested failure modes of
R1 F15 (Yahoo timeouts, a Postgres statement timeout inside a loop, a hung sender) and the explicit-skip rule of the
test database. Prices are the REAL fixtures; nothing touches the network or the live tables (the `pg` schema is private)."""

from __future__ import annotations

import math
import subprocess
import sys
import time
from datetime import timedelta, timezone
from pathlib import Path

import pandas as pd
import psycopg
import pytest
import requests

from ipos.alerts import ops, price
from ipos.alerts import rules as rl
from ipos.alerts import sender
from ipos.alerts.models import UniverseEntry
from tests.alerts import conftest as cf
from tests.alerts.conftest import NOW, SYMS, _read
from tests.alerts.test_ops import FlakyConnect, Keep, at, make_ctx, runs

UTC = timezone.utc
REPO = Path(__file__).resolve().parents[2]
BASES = list(SYMS)
N = 100


def universe(n: int = N) -> list[UniverseEntry]:
    """n symbols S001..: each is a copy of one real fixture (NVDA, SAP.DE, ^GDAXI in turn) under its own name."""
    return [UniverseEntry(f"S{i:03d}", SYMS[BASES[i % 3]], f"S{i:03d}", False) for i in range(1, n + 1)]


class FakeYahoo:
    """`yf.download` stand-in: serves the real fixture of each symbol's base, records every call (symbols, start)."""

    def __init__(self, bases: dict[str, str]):
        self.bases = bases
        self.calls: list[tuple[int, object, str]] = []
        self._cache = {(b, iv): _read(b, iv) for b in BASES for iv in ("1d", "1h")}

    def __call__(self, symbols, interval, start=None, **kw):
        self.calls.append((len(symbols), start, interval))
        return pd.concat({s: self._cache[(self.bases[s], interval)] for s in symbols}, axis=1, sort=True)


def base_map(entries):
    return {e.symbol: BASES[(int(e.symbol[1:]) % 3)] for e in entries}


# --- F11: 100 symbols, no network ---------------------------------------------------------------------------------------
def test_one_hundred_symbols_price_run_is_batched_and_one_hourly_cycle_is_under_a_minute(pg, capsys):
    entries = universe()
    yahoo = FakeYahoo(base_map(entries))
    t0 = time.perf_counter()
    res = price.run_price(pg, entries, NOW, yahoo)
    t_price = time.perf_counter() - t0
    assert res.status == "OK" and len(res.updated) == N and res.failed == []
    # empty database: one start per interval, so ceil(100 / YAHOO_CHUNK) calls each, never one call per symbol
    per_iv = math.ceil(N / price.YAHOO_CHUNK)
    assert [c[2] for c in yahoo.calls].count("1d") == per_iv and [c[2] for c in yahoo.calls].count("1h") == per_iv
    assert max(c[0] for c in yahoo.calls) <= price.YAHOO_CHUNK

    # steady state: the hourly cycle (PRICE + stale check + RULES seed) on 100 symbols
    yahoo2 = FakeYahoo(base_map(entries))
    now = NOW + timedelta(hours=1)
    t1 = time.perf_counter()
    res2 = price.run_price(pg, entries, now, yahoo2)
    t_price2 = time.perf_counter() - t1
    t2 = time.perf_counter()
    stale = ops.stale_items(pg, entries, now)
    t_stale = time.perf_counter() - t2
    t3 = time.perf_counter()
    rules = rl.run_rules(pg, entries, now, stale=[s for s in stale if isinstance(s, str)])
    t_rules = time.perf_counter() - t3
    total = time.perf_counter() - t0
    # F-PRICE-07: one grouped count, every fixture has 500+ daily sessions, so nobody is short
    assert res2.short == [] and res.short == []
    assert rules.rows > 0
    n_states = pg.execute("SELECT count(*) FROM rule_state").fetchone()[0]
    assert n_states >= N * 20
    with capsys.disabled():
        print(f"\nF11 100 symbols: PRICE first fill {t_price:.1f}s ({len(yahoo.calls)} yahoo calls), PRICE steady {t_price2:.1f}s "
              f"({len(yahoo2.calls)} calls), stale {t_stale:.1f}s, RULES first seed {t_rules:.1f}s ({n_states} states), "
              f"whole cycle {total:.1f}s")
    assert total < 60, f"one 100-symbol cycle took {total:.1f}s"


def test_a_short_symbol_backfills_alone_and_does_not_widen_the_window_of_the_others(pg):
    entries = universe(6)
    yahoo = FakeYahoo(base_map(entries))
    price.run_price(pg, entries[:5], NOW, yahoo)  # five symbols stored
    yahoo2 = FakeYahoo(base_map(entries))
    price.run_price(pg, entries, NOW + timedelta(days=1), yahoo2)  # S006 is new: it must backfill, the others must not
    daily = [(n, s) for n, s, iv in yahoo2.calls if iv == "1d"]
    old = [c for c in daily if (NOW - c[1]).days > 300]
    near = [c for c in daily if (NOW - c[1]).days <= 30]
    assert [c[0] for c in old] == [1]  # S006 alone backfills
    assert sum(c[0] for c in near) == 5 and len(old) + len(near) == len(daily)  # the five others resume near their newest bar


# --- F15: Yahoo failure modes --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("exc", [TimeoutError("timed out"), requests.exceptions.ReadTimeout("read timed out"),
                                 requests.exceptions.ConnectionError("reset by peer")], ids=lambda e: type(e).__name__)
def test_a_yahoo_timeout_fails_every_symbol_with_f_price_01_and_writes_no_bars(pg, exc):
    def boom(*a, **k):
        raise exc

    entries = universe(4)
    res = price.run_price(pg, entries, NOW, boom)
    assert res.status == "FAILED" and sorted(res.failed) == sorted(e.symbol for e in entries) and res.updated == []
    assert {f.failure_id for f in res.findings if f.state_to == "FAILED"} == {"F-PRICE-01"}
    assert pg.execute("SELECT count(*) FROM bars").fetchone()[0] == 0


def test_one_chunk_timing_out_degrades_the_run_and_keeps_the_other_chunks(pg):
    entries = universe(price.YAHOO_CHUNK + 5)  # two chunks per interval
    good = FakeYahoo(base_map(entries))
    state = {"n": 0}

    def flaky(symbols, **kw):
        state["n"] += 1
        if state["n"] == 2:  # the second 1d chunk (the 5 last symbols)
            raise TimeoutError("timed out")
        return good(symbols, **kw)

    res = price.run_price(pg, entries, NOW, flaky)
    assert res.status == "DEGRADED" and len(res.failed) >= 5 and len(res.updated) >= price.YAHOO_CHUNK
    assert pg.execute("SELECT count(DISTINCT symbol) FROM bars").fetchone()[0] >= price.YAHOO_CHUNK


# --- F15: Postgres failure modes -----------------------------------------------------------------------------------------
class StatementTimeout(Keep):
    """The first hourly-run query raises what Postgres raises on `statement_timeout` (QueryCanceled)."""

    def __init__(self, conn, armed):
        super().__init__(conn)
        self.armed = armed

    def execute(self, sql, *a, **k):
        if self.armed["on"] and "max(finished_at)" in str(sql):
            self.armed["on"] = False
            raise psycopg.errors.QueryCanceled("canceling statement due to statement timeout")
        return self._c.execute(sql, *a, **k)


def test_a_postgres_statement_timeout_in_the_loop_is_db_down_then_a_reconnect_and_the_run_completes(pg, tmp_path, capsys):
    ctx, calls = make_ctx(tmp_path)
    clock = {"t": at(2026, 12, 9, 12, 0)}
    armed = {"on": True}
    conns = iter([(StatementTimeout(pg, armed), Keep(pg))] + [(Keep(pg), Keep(pg))] * 5)

    def sleep(sec):
        clock["t"] += timedelta(seconds=sec)

    ops.serve(ctx, connect=lambda: next(conns), now_fn=lambda: clock["t"], sleep_fn=sleep, max_jobs=2)
    out = capsys.readouterr().out
    assert "DB_DOWN" in out and "QueryCanceled" in out and "DB_RECONNECTED" in out
    assert any(j == "hourly" for j, *_ in runs(pg)) and calls.n.get("PRICE", 0) >= 1


def test_a_run_record_the_dead_connection_left_running_is_closed_by_the_next_start_up(pg, locks, tmp_path):  # F-OPS-05
    ctx, _ = make_ctx(tmp_path)
    pg.execute("INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state) VALUES "
               "(gen_random_uuid(), 'hourly', %s, %s, 'RUNNING')", (at(2026, 12, 9, 11, 25), at(2026, 12, 9, 11, 25)))
    ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 12, 0))
    states = [s for j, s, *_ in runs(pg) if j == "hourly"]
    assert states == ["SKIPPED"]


# --- F16: one run per (job, scheduled_for) ----------------------------------------------------------------------------------
def test_the_same_slot_twice_runs_once_and_logs_run_duplicate(pg, locks, tmp_path, capsys):
    ctx, calls = make_ctx(tmp_path)
    slot, now = at(2026, 12, 9, 17, 5), at(2026, 12, 9, 17, 20)
    assert ops.run_hourly(ctx, pg, locks, slot, now) is not None
    assert ops.run_hourly(ctx, pg, locks, slot, now) is None
    assert calls.n["PRICE"] == 1 and len(runs(pg)) == 1
    assert "RUN_DUPLICATE" in capsys.readouterr().out
    with pytest.raises(psycopg.errors.UniqueViolation):  # the database itself refuses a second row
        pg.execute("INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state) "
                   "VALUES (gen_random_uuid(), 'hourly', %s, %s, 'RUNNING')", (slot, now))


# --- F13: the alert image carries neither duckdb nor pydantic ------------------------------------------------------------
def test_the_runtime_import_closure_has_no_duckdb_pydantic_or_jsonschema():
    code = ("import sys; import ipos.alerts.cli, ipos.alerts.ops, ipos.alerts.digest, ipos.alerts.sender; "
            "bad = sorted(m for m in ('duckdb', 'pydantic', 'jsonschema', 'ipos.export', 'ipos.etl') if m in sys.modules); "
            "print(bad)")
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-500:]
    assert out.stdout.strip() == "[]"


def test_the_thin_sender_posts_send_message_and_maps_every_failure(monkeypatch):
    seen = {}

    class Resp:
        status_code, text, ok = 200, "{}", True

        def json(self):
            return {"ok": True, "result": {}}

    def post(url, json=None, timeout=None):
        seen.update(url=url, json=json, timeout=timeout)
        return Resp()

    monkeypatch.setattr(sender.requests, "post", post)
    sender.send_telegram_message("hello", bot_token="T", chat_id="42", thread_id="7")
    assert seen["url"].endswith("/botT/sendMessage") and seen["json"]["chat_id"] == "42" and seen["json"]["text"] == "hello"
    assert seen["json"]["message_thread_id"] == 7 and seen["timeout"] > 0
    with pytest.raises(sender.TelegramConfigError):
        sender.send_telegram_message("x", bot_token="", chat_id="1")

    def hang(*a, **k):
        raise requests.exceptions.ConnectTimeout("no route")

    monkeypatch.setattr(sender.requests, "post", hang)
    with pytest.raises(sender.TelegramDispatchError, match="Network error"):
        sender.send_telegram_message("x", bot_token="T", chat_id="1")

    class Bad(Resp):
        status_code, text, ok = 429, "slow down", False

    monkeypatch.setattr(sender.requests, "post", lambda *a, **k: Bad())
    with pytest.raises(sender.TelegramDispatchError, match="HTTP 429"):
        sender.send_telegram_message("x", bot_token="T", chat_id="1")


# --- F15: a missing database is an explicit skip, or a failure in CI mode ------------------------------------------------------
def test_a_missing_database_skips_with_a_reason_and_fails_in_ci_mode(monkeypatch):
    monkeypatch.setattr(cf, "_DB_STATE", {"reason": None, "skipped": 0})
    monkeypatch.delenv("IPOS_REQUIRE_DB", raising=False)
    monkeypatch.delenv("CI", raising=False)
    with pytest.raises(pytest.skip.Exception, match="no database here"):
        cf._db_unavailable("no database here")
    assert cf._DB_STATE == {"reason": "no database here", "skipped": 1}
    monkeypatch.setenv("IPOS_REQUIRE_DB", "1")
    with pytest.raises(pytest.fail.Exception, match="required"):
        cf._db_unavailable("no database here")
    monkeypatch.delenv("IPOS_REQUIRE_DB")
    monkeypatch.setenv("CI", "true")
    with pytest.raises(pytest.fail.Exception, match="required"):
        cf._db_unavailable("no database here")
