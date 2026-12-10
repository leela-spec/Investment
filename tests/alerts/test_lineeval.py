"""LINEEVAL tests (T-LINEEVAL-01..09 style). Daily and hourly bars are the REAL yfinance fixtures
(conftest). Scenario tests that need a chosen price path keep the REAL bar timestamps and sessions but
set the OHLC values relative to the line level and its bands: those prices are SYNTHETIC and say so.
Lines are SYNTHETIC drawings (levels and anchor prices come from real fixture bars where stated)."""

from __future__ import annotations

import hashlib
import math
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pandas as pd
import pytest

from ipos.alerts import events as ev
from ipos.alerts import lineeval as le
from ipos.alerts import lines, price
from ipos.alerts.models import Line, UniverseEntry
from tests.alerts.conftest import NOW, SYMS, batch

UTC = timezone.utc
ENTRIES = [UniverseEntry(s, c, s, False) for s, c in SYMS.items()]
ENTRY = {e.symbol: e for e in ENTRIES}


from tests.alerts.conftest import real_bars  # noqa: E402,F401  (shared, computed once per session)


def mk_line(line_id=1, symbol="NVDA", kind="hline", p1=(datetime(2026, 12, 1, tzinfo=UTC), 100.0), p2=None,
            read_at=datetime(2026, 12, 9, 18, tzinfo=UTC)) -> Line:
    ext = {"hline": "FLAT_ALL", "hray": "FLAT_FROM_P1"}.get(kind, "SLOPED_ALL")
    geo = hashlib.sha256(f"{kind}{p1}{p2}".encode()).hexdigest()
    return Line(line_id, symbol, kind, p1[0], p1[1], p2[0] if p2 else None,
                p2[1] if p2 else None, ext, "1D", "", None, None, geo, lines.TICKVIEW_COMMIT, read_at, read_at)


def day_ts(y, m, d) -> datetime:
    return datetime(y, m, d, tzinfo=UTC)


def close_of(bars, d: date) -> float:
    return next(b.close for b in bars if b.session_date == d)


def index_for(sym, daily):
    return le.SessionIndex(price.calendar(ENTRY[sym].calendar), daily[sym])


# --- config (R-LINEEVAL-14) ------------------------------------------------------------------------------------
def test_threshold_order_is_enforced_at_start_up():
    le.Thresholds()  # spec defaults pass
    for bad in (dict(touch_pct=0.006), dict(break_pct=0.02), dict(touch_atr=0.3), dict(approach_atr=0.25)):
        with pytest.raises(le.ConfigError):
            le.Thresholds(**bad)
    b = le.Thresholds().bands(100.0, 1.0)  # percent part wins at small ATR
    assert (b.A, b.T, b.B) == (2.0, 0.3, 0.5) and b.Hy == 0.25
    b = le.Thresholds().bands(100.0, 10.0)  # ATR part wins at large ATR
    assert (b.A, b.T, b.B, b.Hy) == (7.5, 1.5, 2.5, 2.5)


# --- indicators (R-LINEEVAL-11/12) ---------------------------------------------------------------------------------
def test_indicators_match_an_independent_pandas_computation(daily):
    bars = daily["NVDA"]
    atr, ma200, rsi = le.indicators(bars)
    df = pd.DataFrame([(b.high, b.low, b.close) for b in bars if b.complete], columns=["h", "l", "c"])
    tr = pd.concat([df.h - df.l, (df.h - df.c.shift()).abs(), (df.l - df.c.shift()).abs()], axis=1).max(axis=1)
    assert atr == pytest.approx(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1], rel=1e-4)
    assert ma200 == pytest.approx(df.c.iloc[-200:].mean())
    d = df.c.diff()
    ag = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    al = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    assert rsi == pytest.approx(100 - 100 / (1 + ag / al), rel=1e-3)
    assert 0.5 < 100 * atr / df.c.iloc[-1] < 10  # plausible for NVDA
    assert bars[-1].complete is False  # the forming daily bar is excluded from the indicators


def _talib_values(bars):
    """ATR14, MA200, RSI14 of the complete daily bars straight from TA-Lib (the engine's library)."""
    import numpy as np
    import talib

    done = [b for b in bars if b.complete]
    hi, lo, cl = (np.array([getattr(b, k) for b in done], float) for k in ("high", "low", "close"))
    return (talib.ATR(hi, lo, cl, 14)[-1], talib.SMA(cl, 200)[-1], talib.RSI(cl, 14)[-1])


def test_lineeval_indicators_equal_talib_on_the_real_nvda_fixture():
    # RL-07: written against the old duplicate functions (passed at 1e-6), kept as the regression test against
    # TechnicalEngine, which `le.indicators` now reads.
    bars = real_bars("1d")["NVDA"]
    done = [b for b in bars if b.complete]
    assert len(done) > 450
    checked = 0
    for n in list(range(200, len(done), 25)) + [len(done)]:  # every prefix length after the MA200 warm-up
        got = le.indicators(done[:n])
        ref = _talib_values(done[:n])
        for g, r in zip(got, ref):
            assert g == pytest.approx(r, rel=1e-6), (n, got, ref)
        checked += 1
    assert checked > 10
    engine_row = le.ENGINE.compute_indicators(le.bars_frame(done), "daily")[0].iloc[-1]
    assert le.indicators(done)[0] == engine_row["ATR14"] and le.indicators(done)[1] == engine_row["MA200"]


def test_atr_unavailable_skips_the_symbol(daily):
    with pytest.raises(le.LineSkip) as e:
        le.indicators(daily["NVDA"][:10])
    assert e.value.failure_id == "F-LINEEVAL-05"


# --- line value (R-LINEEVAL-02/03, T-LINEEVAL-01/02) ---------------------------------------------------------------
def test_sloped_value_steps_per_session_across_a_weekend(daily):
    sap = daily["SAP.DE"]
    d1, d2 = date(2026, 11, 30), date(2026, 12, 4)  # Mon .. Fri: 4 sessions apart
    p1, p2 = close_of(sap, d1), close_of(sap, d2)
    line = mk_line(symbol="SAP.DE", kind="trend", p1=(day_ts(2026, 11, 30), p1), p2=(day_ts(2026, 12, 4), p2))
    idx = index_for("SAP.DE", daily)
    step = (p2 - p1) / 4
    fri, mon, tue = (le.line_value(line, d, idx) for d in (date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)))
    assert fri == pytest.approx(p2)
    assert mon == pytest.approx(p2 + step) and tue == pytest.approx(p2 + 2 * step)  # one step per session
    assert mon - fri == pytest.approx(tue - mon)  # the weekend adds no step
    cal_sec = p1 + (p2 - p1) * (date(2026, 12, 7) - d1).days / (d2 - d1).days  # TickView calendar-day math
    assert mon != pytest.approx(cal_sec, rel=1e-4)  # negative control: 7/4 days is not accepted


def test_anchor_beyond_the_last_bar_uses_calendar_days(daily):
    sap = daily["SAP.DE"]
    idx = index_for("SAP.DE", daily)
    last = sap[-1]
    assert last.session_date == date(2026, 12, 9)
    p1_day = date(2026, 12, 3)
    p1 = close_of(sap, p1_day)
    future = last.ts_utc + timedelta(days=7)  # Wed 2026-12-16, after the last stored bar
    line = mk_line(symbol="SAP.DE", kind="ray", p1=(day_ts(2026, 12, 3), p1), p2=(future, p1 + 10.0))
    i1, i2 = idx.session(p1_day), idx.anchor(future)
    assert idx.anchor(day_ts(2026, 12, 3)) == i1
    assert i2 == pytest.approx(idx.last_index + 7.0)
    assert idx.last_index == len(sap) - 1  # n-1 when no stored session is missing
    value = le.line_value(line, date(2026, 12, 9), idx)
    assert value == pytest.approx(p1 + 10.0 * (idx.session(date(2026, 12, 9)) - i1) / (i2 - i1))
    session_based = p1 + 10.0 * 4 / (4 + 5)  # Dec 10, 11, 14, 15, 16 = 5 sessions: the wrong denominator
    assert value != pytest.approx(session_based, rel=1e-4) and value == pytest.approx(p1 + 10.0 * 4 / 11)
    left = idx.anchor(sap[0].ts_utc - timedelta(days=10))  # mirror at the left edge
    assert left == pytest.approx(-10.0)


def test_domain_per_kind_and_value_checks(daily):
    sap = daily["SAP.DE"]
    idx = index_for("SAP.DE", daily)
    p1, p2 = close_of(sap, date(2026, 12, 3)), close_of(sap, date(2026, 12, 8))
    early, late = date(2026, 12, 2), date(2026, 12, 9)  # left of p1 and right of p2
    pts = dict(p1=(day_ts(2026, 12, 3), p1), p2=(day_ts(2026, 12, 8), p2))
    assert le.line_value(mk_line(symbol="SAP.DE", kind="trend", **pts), early, idx) is None  # RL-02
    assert le.line_value(mk_line(symbol="SAP.DE", kind="ray", **pts), early, idx) is None
    assert le.line_value(mk_line(symbol="SAP.DE", kind="extended", **pts), early, idx) is not None
    assert le.line_value(mk_line(symbol="SAP.DE", kind="trend", **pts), late, idx) is not None  # beyond p2
    hray = mk_line(symbol="SAP.DE", kind="hray", p1=pts["p1"])
    assert le.line_value(hray, early, idx) is None and le.line_value(hray, late, idx) == p1
    assert le.line_value(mk_line(symbol="SAP.DE", kind="hline", p1=pts["p1"]), early, idx) == p1
    same = mk_line(symbol="SAP.DE", kind="trend", p1=(day_ts(2026, 12, 3), p1), p2=(day_ts(2026, 12, 3), p1 + 1))
    with pytest.raises(le.LineSkip) as e:
        le.line_value(same, late, idx)
    assert e.value.failure_id == "F-LINEEVAL-03"
    falling = mk_line(symbol="SAP.DE", kind="extended", p1=(day_ts(2026, 12, 3), 100.0),
                      p2=(day_ts(2026, 12, 4), 50.0))  # extrapolates to <= 0 five sessions later
    with pytest.raises(le.LineSkip) as e:
        le.line_value(falling, late, idx)
    assert e.value.failure_id == "F-LINEEVAL-04"
    rising = replace(falling, p2_price=150.0)
    assert le.line_value(rising, late, idx) > 0  # negative control
    weekend = mk_line(symbol="SAP.DE", kind="hray", p1=(day_ts(2026, 12, 5), 100.0))  # Saturday inside the range
    with pytest.raises(le.LineSkip) as e:
        le.line_value(weekend, late, idx)
    assert e.value.failure_id == "F-LINEEVAL-02"


# --- state machine table (pure) -----------------------------------------------------------------------------------
def test_state_machine_rows_and_mirrors():
    L, b = 100.0, le.Bands(A=3.0, T=0.5, B=1.0, Hy=1.0)

    def t(state, side, C, H=None, Lo=None, new_close=True):
        s = le.transition(state, side, L, b, C, C if H is None else H, C if Lo is None else Lo, new_close)
        return None if s is None else (s.state, s.side, s.emit)

    assert t("CLEAR_ABOVE", None, 98.9) == ("CROSSED_DOWN", None, True)  # row 1
    assert t("CLEAR_ABOVE", None, 110, Lo=100.4) == ("TOUCHED", "ABOVE", True)  # row 2 (wick low)
    assert t("CLEAR_ABOVE", None, 110, Lo=102.9) == ("APPROACHING", "ABOVE", True)  # row 3
    assert t("CLEAR_ABOVE", None, 110, Lo=103.1) is None
    assert t("APPROACHING", "ABOVE", 98.9) == ("CROSSED_DOWN", None, True)  # row 4
    assert t("APPROACHING", "ABOVE", 101, Lo=100.5) == ("TOUCHED", "ABOVE", True)  # row 5
    assert t("APPROACHING", "ABOVE", 104.1) == ("CLEAR_ABOVE", None, False)  # row 6, silent
    assert t("APPROACHING", "ABOVE", 103.9) is None  # inside the hysteresis
    assert t("TOUCHED", "ABOVE", 98.9) == ("CROSSED_DOWN", None, True)  # row 7
    assert t("TOUCHED", "ABOVE", 104.1) == ("CLEAR_ABOVE", None, False)  # row 8
    assert t("CROSSED_DOWN", None, 101.1) == ("CROSSED_UP", None, True)  # row 9
    assert t("CROSSED_DOWN", None, 95.9) == ("CLEAR_BELOW", None, False)  # row 10
    assert t("CROSSED_DOWN", None, 97) is None
    # mirror (price below the line)
    assert t("CLEAR_BELOW", None, 101.1) == ("CROSSED_UP", None, True)
    assert t("CLEAR_BELOW", None, 90, H=99.6) == ("TOUCHED", "BELOW", True)
    assert t("CLEAR_BELOW", None, 90, H=97.1) == ("APPROACHING", "BELOW", True)
    assert t("APPROACHING", "BELOW", 95.9) == ("CLEAR_BELOW", None, False)
    assert t("TOUCHED", "BELOW", 101.1) == ("CROSSED_UP", None, True)
    assert t("CROSSED_UP", None, 98.9) == ("CROSSED_DOWN", None, True)
    assert t("CROSSED_UP", None, 104.1) == ("CLEAR_ABOVE", None, False)
    # without a new complete close only the touch/approach rows run
    assert t("TOUCHED", "ABOVE", 98.9, new_close=False) is None
    assert t("CROSSED_DOWN", None, 101.1, new_close=False) is None
    assert t("CLEAR_ABOVE", None, 110, Lo=100.4, new_close=False) == ("TOUCHED", "ABOVE", True)
    # seed
    assert le.seed_state(103.1, L, b) == ("CLEAR_ABOVE", None) and le.seed_state(96.9, L, b) == ("CLEAR_BELOW", None)
    assert le.seed_state(101, L, b) == ("APPROACHING", "ABOVE") and le.seed_state(99, L, b) == ("APPROACHING", "BELOW")


# --- scenarios on Postgres ---------------------------------------------------------------------------------------------
class World:
    """NVDA (or SAP.DE) world on the pg fixture: real daily bars; 1h bars follow a chosen path per run."""

    def __init__(self, pg, daily, hourly, sym="NVDA", cfg=le.DEFAULT_CONFIG):
        self.pg, self.sym, self.cfg = pg, sym, cfg
        self.real_1h = [b for b in hourly[sym] if b.complete]
        price.upsert_bars(pg, daily[sym])
        self.atr = le.indicators(daily[sym])[0]
        self.L = None  # the line level on the evaluated session; set by the test
        self.line = None
        self.k = 0
        self.cal = price.calendar(ENTRY[sym].calendar)
        self.entries = [ENTRY[sym]]

    def add_line(self, line: Line):
        self.line = line
        diff = lines.SnapshotDiff(upserts=[line])
        lines.save_snapshot(self.pg, diff, line.read_at)
        return line

    @property
    def bands(self) -> le.Bands:
        return self.cfg.thresholds.bands(self.L, self.atr)

    def run(self, path: list[tuple[float, float, float]], forming: bool = False, **kw):
        """Store the first len(path) real-timestamp bars with SYNTHETIC (high, low, close); evaluate."""
        n = len(path)
        bars = []
        for b, (h, lo, c) in zip(self.real_1h[:n], path):
            o = (h + lo) / 2
            bars.append(replace(b, open=o, high=max(h, o, c), low=min(lo, o, c), close=c, complete=True))
        if forming:
            bars[-1] = replace(bars[-1], complete=False)
        self.pg.execute('DELETE FROM bars WHERE symbol = %s AND "interval" = \'1h\'', (self.sym,))
        price.upsert_bars(self.pg, bars)
        last_end = le.bar_end(self.cal, bars[-1]).to_pydatetime()
        now = last_end + timedelta(minutes=25)
        return le.run_lineeval(self.pg, self.entries, now, uuid4(), cfg=self.cfg, **kw)

    def events(self):
        return [(r[0], r[1]) for r in self.pg.execute(
            "SELECT state_from, state_to FROM events ORDER BY observed_at, event_id").fetchall()]

    def state(self):
        return self.pg.execute("SELECT state, side, last_bar_ts FROM line_state WHERE line_id = %s",
                               (self.line.line_id,)).fetchone()


def hline_world(pg, daily, hourly, cfg=le.DEFAULT_CONFIG, sym="NVDA"):
    level = round(close_of(daily[sym], date(2026, 12, 8)), 2)  # a real close as the line level
    w = World(pg, daily, hourly, sym, cfg=cfg)
    w.L = level
    w.add_line(mk_line(1, sym, "hline", (day_ts(2026, 12, 1), level)))
    return w


def bar(c, h=None, lo=None):
    return (c if h is None else h, c if lo is None else lo, c)


def test_every_transition_fires_once_and_rerun_adds_nothing(pg, daily, hourly):  # T-LINEEVAL-03
    w = hline_world(pg, daily, hourly)
    L, b = w.L, w.bands
    path = [bar(L + b.A + 1)]  # k0 seed: clear above
    res = w.run(path)
    assert res.seeded == [1] and w.events() == [] and w.state()[:2] == ("CLEAR_ABOVE", None)  # seed emits 0
    path.append(bar(L + 0.6 * b.A, lo=L + 0.5 * b.A))  # approach
    assert w.run(path).transitions == [(1, "CLEAR_ABOVE", "APPROACHING")]
    path.append(bar(L + 2 * b.T, lo=L + 0.5 * b.T))  # touch
    assert w.run(path).transitions == [(1, "APPROACHING", "TOUCHED")]
    for _ in range(5):  # linger in TOUCHED for 5 runs: nothing
        path.append(bar(L + 1.5 * b.T, lo=L + 0.5 * b.T))
        assert w.run(path).transitions == []
    path.append(bar(L - 2 * b.B))  # cross down
    assert w.run(path).transitions == [(1, "TOUCHED", "CROSSED_DOWN")]
    path.append(bar(L + 2 * b.B))  # reversal cross up
    assert w.run(path).transitions == [(1, "CROSSED_DOWN", "CROSSED_UP")]
    path.append(bar(L + b.A + b.Hy + 1))  # clear: silent
    res = w.run(path)
    assert res.transitions == [] and w.state()[0] == "CLEAR_ABOVE" and res.rows == 1
    assert w.events() == [("CLEAR_ABOVE", "APPROACHING"), ("APPROACHING", "TOUCHED"), ("TOUCHED", "CROSSED_DOWN"),
                          ("CROSSED_DOWN", "CROSSED_UP")]
    before = w.pg.execute("SELECT count(*), max(updated_at) FROM line_state").fetchone()
    again = w.run(path)  # identical bars, identical now
    assert (again.inserted, again.ignored, again.rows, again.transitions) == (0, 0, 0, [])
    assert w.pg.execute("SELECT count(*), max(updated_at) FROM line_state").fetchone() == before
    assert len(w.events()) == 4  # no duplicate event


def test_repeated_state_in_one_session_is_silent_and_counted(pg, daily, hourly):  # R-LINEEVAL-16
    w = hline_world(pg, daily, hourly)
    L, b = w.L, w.bands
    path = [bar(L + b.A + 1)]
    w.run(path)
    path.append(bar(L + 0.6 * b.A, lo=L + 0.5 * b.A))
    w.run(path)
    path.append(bar(L + b.A + b.Hy + 1))  # back to CLEAR silently
    w.run(path)
    path.append(bar(L + 0.6 * b.A, lo=L + 0.5 * b.A))  # approach again, same session
    res = w.run(path)
    assert res.transitions == [(1, "CLEAR_ABOVE", "APPROACHING")] and (res.inserted, res.ignored) == (0, 1)
    assert w.state()[0] == "APPROACHING" and len(w.events()) == 1  # state updated, no second message


def test_hysteresis_stops_chatter(pg, daily, hourly):
    def flips(cfg):
        w = hline_world(pg, daily, hourly, cfg)
        L, b = w.L, w.bands
        amp = le.DEFAULT_CONFIG.thresholds.bands(L, w.atr).Hy  # amplitude from the spec hysteresis
        path = [bar(L + 0.5 * b.A)]  # seed APPROACHING above
        w.run(path)
        changes = 0
        for i in range(8):  # close oscillates around L + A by +/- Hy/2
            c = L + b.A + (0.5 if i % 2 == 0 else -0.5) * amp
            path.append(bar(c, lo=c))
            before = w.state()[0]
            w.run(path)
            changes += w.state()[0] != before
        pg.execute("DELETE FROM line_state"); pg.execute("DELETE FROM lines"); pg.execute("DELETE FROM events")
        return changes

    with_hy = flips(le.DEFAULT_CONFIG)
    no_hy = flips(le.LineEvalConfig(thresholds=le.Thresholds(hysteresis_atr=0.0)))
    assert with_hy == 0
    assert no_hy >= 3  # negative control: without hysteresis the state flips back and forth


def test_wick_touch_on_1h_low_without_close(pg, daily, hourly):  # T-LINEEVAL-04
    w = hline_world(pg, daily, hourly)
    L, b = w.L, w.bands
    w.run([bar(L + b.A + 1)])
    top = max(L * 1.03, L + b.A + 2)  # close about 3 % above the line, beyond L + A
    res = w.run([bar(L + b.A + 1), bar(top, lo=L + 0.5 * b.T)])  # low touched
    assert res.transitions == [(1, "CLEAR_ABOVE", "TOUCHED")]
    pg.execute("DELETE FROM line_state"); pg.execute("DELETE FROM events")
    w.run([bar(L + b.A + 1)])
    res = w.run([bar(L + b.A + 1), bar(top, lo=L + b.A + 0.5)])  # control: low stays above L + A
    assert res.transitions == [] and w.events() == []


def test_wick_below_the_break_with_close_back_inside_does_not_cross(pg, daily, hourly):  # T-LINEEVAL-05
    w = hline_world(pg, daily, hourly)
    L, b = w.L, w.bands
    w.run([bar(L + b.A + 1)])
    res = w.run([bar(L + b.A + 1), bar(L + b.A + 1, lo=L - 2 * b.B)])
    assert [t[2] for t in res.transitions] == ["TOUCHED"] and "CROSSED_DOWN" not in [e[1] for e in w.events()]
    pg.execute("DELETE FROM line_state"); pg.execute("DELETE FROM events")
    w.run([bar(L + b.A + 1)])
    res = w.run([bar(L + b.A + 1), bar(L - 2 * b.B)])  # control: the close is below L - B
    assert [t[2] for t in res.transitions] == ["CROSSED_DOWN"]


def test_forming_bar_counts_for_touch_but_not_for_cross(pg, daily, hourly):  # R-LINEEVAL-04/05
    w = hline_world(pg, daily, hourly)
    L, b = w.L, w.bands
    w.run([bar(L + b.A + 1)])
    path = [bar(L + b.A + 1), bar(L - 3 * b.B, h=L + 3 * b.B, lo=L - 3 * b.B)]
    res = w.run(path, forming=True)
    assert [t[2] for t in res.transitions] == ["TOUCHED"]  # the forming bar's low touches
    assert w.state()[2] == w.real_1h[0].ts_utc  # the cursor stays on the newest COMPLETE bar
    again = w.run(path, forming=True)
    assert (again.inserted, again.ignored, again.rows, again.transitions) == (0, 0, 0, [])  # idempotent


def test_stale_symbol_produces_no_market_event(pg, daily, hourly):  # T-LINEEVAL-06
    sap = hourly["SAP.DE"]
    day = sorted({b.session_date for b in sap if b.complete})[-2]  # a full XETR session
    session = [b for b in sap if b.session_date == day and b.complete]
    assert len(session) >= 8 and session[0].ts_utc.hour == 8
    level = round(close_of(daily["SAP.DE"], day), 2)
    w = World(pg, daily, hourly, "SAP.DE")
    w.L = level
    w.add_line(mk_line(1, "SAP.DE", "hline", (day_ts(2026, 12, 1), level)))
    b = w.bands

    def store(n, close_last):
        bars = [replace(x, open=level + b.A + 1, high=level + b.A + 1, low=level + b.A + 1, close=level + b.A + 1)
                for x in session[:n - 1]]
        bars.append(replace(session[n - 1], open=close_last, high=close_last, low=close_last, close=close_last))
        pg.execute('DELETE FROM bars WHERE symbol = %s AND "interval" = \'1h\'', (w.sym,))
        price.upsert_bars(pg, bars)

    def at(h, m):  # a UTC wall-clock time on the session day
        return datetime(day.year, day.month, day.day, h, m, tzinfo=UTC)

    store(2, level + b.A + 1)  # bars 08:00, 09:00 -> seeded at 10:25 (fresh)
    res = le.run_lineeval(pg, w.entries, at(10, 25), uuid4())
    assert res.seeded == [1] and res.skipped == []
    seeded_state = w.state()
    store(3, level - 3 * b.B)  # a crossing close at 10:00-11:00
    assert le.lag_1h(ENTRY["SAP.DE"], le.load_bars(pg, "SAP.DE", "1h"), at(14, 0)) == timedelta(minutes=120)
    stale = le.run_lineeval(pg, w.entries, at(14, 0), uuid4())  # newest bar ends 11:00, expected 13:00
    assert stale.skipped == ["SAP.DE"] and stale.failure_ids == ["F-LINEEVAL-01"] and stale.status == "DEGRADED"
    assert w.events() == [] and w.state() == seeded_state  # nothing written
    ops = le.run_lineeval(pg, w.entries, at(11, 25), uuid4(), stale={"SAP.DE"})  # OPS stale set
    assert ops.skipped == ["SAP.DE"] and w.events() == []
    ok = le.run_lineeval(pg, w.entries, at(11, 25), uuid4())  # control: fresh bars evaluate
    assert ok.skipped == [] and [t[2] for t in ok.transitions] == ["CROSSED_DOWN"]
    assert [e[1] for e in w.events()] == ["CROSSED_DOWN"]


def test_lag_below_max_age_is_not_stale(hourly):
    sap = [b for b in hourly["SAP.DE"] if b.complete]
    day = sorted({b.session_date for b in sap})[-2]
    session = [b for b in sap if b.session_date == day]
    now = datetime(day.year, day.month, day.day, 13, 25, tzinfo=UTC)  # expected newest end 13:00
    cfg = le.DEFAULT_CONFIG
    lag = lambda h: le.lag_1h(ENTRY["SAP.DE"], [b for b in session if b.ts_utc.hour <= h], now)  # noqa: E731
    assert lag(12) == timedelta(0)  # the 12:00 bar ends 13:00
    assert lag(11) == timedelta(minutes=60) and lag(11) <= cfg.max_age_1h  # one missing bar: below max_age_1h
    assert lag(10) == timedelta(minutes=120) and lag(10) > cfg.max_age_1h  # stale
    assert cfg.max_age_1h < timedelta(minutes=90)  # price-feed.md constraint
    closed = datetime(day.year, day.month, day.day, 21, 0, tzinfo=UTC)  # after the close: expected end is the close
    assert le.lag_1h(ENTRY["SAP.DE"], session, closed) == timedelta(0)


def test_changed_geometry_reseeds_silently(pg, daily, hourly):  # T-LINEEVAL-09
    w = hline_world(pg, daily, hourly)
    L, b = w.L, w.bands
    w.run([bar(L + b.A + 1)])
    path = [bar(L + b.A + 1), bar(L + 2 * b.T, lo=L + 0.5 * b.T)]
    w.run(path)
    assert [e[1] for e in w.events()] == ["TOUCHED"]
    moved = replace(w.line, p1_price=L + 20, geometry_hash=hashlib.sha256(b"moved").hexdigest())
    w.add_line(moved)
    w.L = L + 20
    res = w.run(path)
    assert res.seeded == [1] and res.transitions == [] and len(w.events()) == 1  # reseed emits nothing


def test_rejected_and_skipped_lines_write_no_state(pg, daily, hourly):  # R-LINEEVAL-17, F-LINEEVAL-03/04
    w = hline_world(pg, daily, hourly)
    L = w.L
    d1 = day_ts(2026, 12, 3)
    w.add_line(mk_line(2, "NVDA", "trend", (d1, 100.0), (d1, 110.0)))  # i1 == i2
    w.add_line(mk_line(3, "NVDA", "extended", (day_ts(2026, 11, 30), 100.0), (day_ts(2026, 12, 1), 50.0)))  # <= 0 on 12-03
    res = w.run([bar(L + 100)])
    assert sorted(res.skipped) == ["line:2", "line:3"] and set(res.failure_ids) == {"F-LINEEVAL-03", "F-LINEEVAL-04"}
    assert [r[0] for r in pg.execute("SELECT line_id FROM line_state ORDER BY 1").fetchall()] == [1]
    assert res.evaluated == [1] and w.events() == []


def test_sloped_line_end_to_end_with_anchor_beyond_the_bars(pg, daily, hourly):  # R-LINEEVAL-01/03
    sap = daily["SAP.DE"]
    p1 = close_of(sap, date(2026, 12, 3))
    future = sap[-1].ts_utc + timedelta(days=7)
    line = mk_line(5, "SAP.DE", "ray", (day_ts(2026, 12, 3), p1), (future, p1 + 10.0))
    w = World(pg, daily, hourly, "SAP.DE")
    w.add_line(line)
    d = w.real_1h[-1].session_date  # the run ends on the newest stored session (2026-12-09)
    assert d == date(2026, 12, 9)
    w.L = le.line_value(line, d, index_for("SAP.DE", daily))
    assert w.L is not None
    w.run([bar(10_000.0)] * len(w.real_1h))  # SYNTHETIC closes far above any level on every session
    row = pg.execute("SELECT state, level FROM line_state WHERE line_id = 5").fetchone()
    assert row[0] == "CLEAR_ABOVE" and float(row[1]) == pytest.approx(w.L, rel=1e-9)
    out = le.describe_lines(pg, w.entries, now_utc=datetime(2026, 12, 9, 17, 55, tzinfo=UTC))
    assert len(out) == 1 and "line 5 SAP.DE ray: value" in out[0] and "CLEAR_ABOVE" in out[0]
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 0  # check-lines path writes nothing
    assert math.isfinite(w.L)


# --- RUN-09b: fib sub-line identity through state, event and text (RL-18) -----------------------------------------
def test_fib_level_touch_gives_one_event_named_fib_0_618(pg, daily, hourly):
    """SYNTHETIC NVDA 1D fib: anchors p1 = 300 (first click), p2 = 100 (second click), levels 0.5, 0.618, 0.786 visible, so
    the sub-lines sit at 200.0, 223.6 and 257.2. Bars are SYNTHETIC paths on the real timestamps; only 0.618 is touched."""
    import json

    sym = "NVDA"
    t1 = datetime(2026, 12, 1, tzinfo=UTC).timestamp()
    t2 = datetime(2026, 12, 3, tzinfo=UTC).timestamp()
    row = {"id": 7, "source": "yahoo", "symbol": sym, "timeframe": "1D", "kind": "fib", "layout": "", "text": None,
           "color": None, "points": json.dumps([{"time": t1, "price": 300.0}, {"time": t2, "price": 100.0}]),
           "options": json.dumps({"levels": [{"value": v, "visible": True} for v in (0.5, 0.618, 0.786)]
                                  + [{"value": 0.236, "visible": False}], "reverse": False})}
    made, skipped, _ = lines.parse_validate([row], {sym}, datetime(2026, 12, 9, 18, tzinfo=UTC))
    assert skipped == [] and [ln.key for ln in made] == ["7@0.5", "7@0.618", "7@0.786"]
    assert [round(ln.p1_price, 6) for ln in made] == [200.0, 223.6, 257.2]
    w = World(pg, daily, hourly, sym)
    lines.save_snapshot(pg, lines.SnapshotDiff(upserts=made), made[0].read_at)
    L = 223.6
    w.L = L
    b = w.bands
    path = [bar(L + b.A + 1)]  # seed: above 0.618 and 0.5, below 0.786; every seed is silent
    res = w.run(path)
    assert sorted(res.seeded, key=str) == ["7@0.5", "7@0.618", "7@0.786"] and w.events() == []
    path.append(bar(L + 2 * b.T, lo=L + 0.5 * b.T))  # low touches the 0.618 level only
    res = w.run(path)
    assert res.transitions == [("7@0.618", "CLEAR_ABOVE", "TOUCHED")] and (res.inserted, res.ignored) == (1, 0)
    (event,) = pg.execute("SELECT subject_id, text, level, symbol, source_ref FROM events").fetchall()
    assert event[0] == "7@0.618" and "line 7 (fib 0.618) touched from above" in event[1]
    assert (float(event[2]), event[3], event[4]) == (pytest.approx(L), sym, "lines:7@0.618")
    states = {r[0]: r[1] for r in pg.execute("SELECT fib_level, state FROM line_state WHERE line_id = 7").fetchall()}
    assert {float(k): v for k, v in states.items()} == {0.5: "CLEAR_ABOVE", 0.618: "TOUCHED", 0.786: "CLEAR_BELOW"}
    again = w.run(path)  # identical bars: nothing changes, no second event
    assert (again.inserted, again.ignored, again.rows, again.transitions) == (0, 0, 0, [])
    out = le.describe_lines(pg, w.entries, now_utc=datetime(2026, 12, 9, 17, 55, tzinfo=UTC))
    assert any(o.startswith("line 7@0.618 NVDA fib 0.618: value 223.6000") and "TOUCHED" in o for o in out)
