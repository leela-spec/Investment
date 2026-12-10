"""RULES derived columns: indicator derivation, swing pivots, relative volume, Donchian, weekly frames, regime series."""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from ...aggregate.regime import (
    classify_history,  # C8: the benchmark regime label comes from regime.py, never reimplemented
)
from ..lineeval import bars_frame
from ..price import DATA_DELAY_ALLOWANCE
from .catalogue import P


# --- derived columns: named computations of catalogue section 2 / the rule rows (all causal, C7) -------------------------
def pctile(x: pd.Series, window: int) -> pd.Series:
    """C7: fraction of the previous `window` values (excluding x_t) that are <= x_t; NaN while any of them is NaN."""
    a = x.to_numpy(float)
    out = np.full(len(a), np.nan)
    if len(a) > window:
        past = sliding_window_view(a, window)[:-1]  # past[i] = a[i : i + window], paired with a[i + window]
        cur = a[window:]
        res = (past <= cur[:, None]).mean(axis=1)
        res[np.isnan(past).any(axis=1) | np.isnan(cur)] = np.nan
        out[window:] = res
    return pd.Series(out, index=x.index)


def derive_daily(f: pd.DataFrame, ind: pd.DataFrame) -> pd.DataFrame:
    """Daily rule columns beside the engine columns `ind` (same index as `f`)."""
    c = f["close"]
    d = pd.DataFrame(index=f.index)
    d["MA200_LAG"] = ind["MA200"].shift(int(P["MA200_SLOPE_LOOKBACK"]))
    slope_abs = (ind["MA50"] / ind["MA50"].shift(int(P["CONTRACTION_SLOPE_LOOKBACK"])) - 1).abs()
    rw = int(P["CONTRACTION_RANGE_WINDOW"])
    range20 = (f["high"].rolling(rw).max() - f["low"].rolling(rw).min()) / c
    pw = int(P["CONTRACTION_PCTILE_WINDOW"])
    d["SLOPE_PCTILE"], d["RANGE_PCTILE"] = pctile(slope_abs, pw), pctile(range20, pw)
    d["MA200_DEV"] = (c / ind["MA200"] - 1).abs()
    sgn = np.sign(c - ind["MA200"])
    prev = sgn.shift(1)
    flips = (sgn != prev).astype(float).where(sgn.notna() & prev.notna())
    d["CROSSINGS"] = flips.rolling(int(P["WHIPSAW_WINDOW"])).sum()
    d["ADTV"] = ind["VOLUME_MA20"].where(ind["VOLUME_MA20"] > 0)  # zero volume is no data (R-CAT-02)
    d["ADV_USD"] = (c * f["volume"]).rolling(int(P["LIQ_ADTV_WINDOW"])).mean()
    d["PEAK"] = c.rolling(int(P["DD_PEAK_WINDOW"])).max()
    d["DD"] = 1 - c / d["PEAK"]
    # wave 3: tertiary-scale structure SD3 (daily pivots, C3); causal, a pivot is known R sessions after its bar
    d["STRUCT_SD3"] = structure_column(f["high"].to_numpy(float), f["low"].to_numpy(float), int(P["SD3_L"]),
                                       int(P["SD3_R"]))
    return ind.join(d)


def derive_weekly(w: pd.DataFrame, ind: pd.DataFrame) -> pd.DataFrame:
    """Weekly rule columns beside the engine columns `ind` (same index as `w`)."""
    d = pd.DataFrame(index=w.index)
    d["ATR_LAG"] = ind["ATR14"].shift(int(P["ATR_ACCEL_LAG"]))
    d["ATR_RATIO"] = ind["ATR14"] / d["ATR_LAG"]
    n = int(P["OVERLAP_WINDOW"])
    c = w["close"]
    path = c.diff().abs().rolling(n - 1).sum()  # sum |C_i - C_{i-1}| for the n - 1 steps ending at t
    d["OVERLAP"] = (1 - (c - c.shift(n - 1)).abs() / path.where(path > 0))
    k = int(P["STOCH_CROSS_WINDOW"])
    d["K_MIN"], d["K_MAX"] = ind["STOCH_K"].rolling(k).min(), ind["STOCH_K"].rolling(k).max()
    # wave 3: primary-scale structure SW3 (weekly pivots, C3)
    d["STRUCT_SW3"] = structure_column(w["high"].to_numpy(float), w["low"].to_numpy(float), int(P["SW3_L"]),
                                       int(P["SW3_R"]))
    return derive_pivot_columns(w, ind.join(d))


def structure_column(high: np.ndarray, low: np.ndarray, left: int, right: int) -> np.ndarray:
    """C3 `structure` at every bar (+1 UP, -1 DOWN, 0 NONE) of the pivot set (left, right): the snapshot at bar t holds
    only pivots confirmed at or before t, so the column is causal (R-CAT-05)."""
    snaps = swing_snapshots(high, low, left, right, max(6, 2 * int(P["STRUCT_WINDOW"])))
    return np.array([structure_of(sn)[0] for sn in snaps], dtype=float)


def attach_weekly(ind_d: pd.DataFrame, ind_w: pd.DataFrame) -> pd.DataFrame:
    """TREND-ALIGN: the weekly structures SW1 and SW3 of the last completed week on or before each daily session
    (`W_STRUCT_SW1`, `W_STRUCT_SW3`; NaN before the first completed week)."""
    wd = list(ind_w.index)
    pos = np.array([bisect.bisect_right(wd, d) - 1 for d in ind_d.index], dtype=int)
    cols: dict[str, np.ndarray] = {}
    for src, dst in (("STRUCT", "W_STRUCT_SW1"), ("STRUCT_SW3", "W_STRUCT_SW3")):
        col = np.full(len(pos), float("nan"))
        if wd:
            vals = ind_w[src].to_numpy(float)
            ok = pos >= 0
            col[ok] = vals[pos[ok]]
        cols[dst] = col
    return ind_d.join(pd.DataFrame(cols, index=ind_d.index))


# --- C3 swing pivots, C4 relative volume, C5 Donchian (weekly, causal) ------------------------------------------
Pivot = tuple[int, str, float]  # (bar index, "H" or "L", price)


def swing_pivots(high: Sequence[float] | np.ndarray, low: Sequence[float] | np.ndarray, left: int, right: int) -> list[Pivot]:
    """C3: pivot high `high[i] > high[i-k]` (k = 1..L) and `>= high[i+k]` (k = 1..R); pivot low mirrored. A bar that is
    both a pivot high and a pivot low is neither. Known (confirmed) at bar i + R."""
    out: list[Pivot] = []
    for i in range(left, len(high) - right):
        ph = (all(high[i] > high[i - k] for k in range(1, left + 1))
              and all(high[i] >= high[i + k] for k in range(1, right + 1)))
        pl = (all(low[i] < low[i - k] for k in range(1, left + 1))
              and all(low[i] <= low[i + k] for k in range(1, right + 1)))
        if ph != pl:
            out.append((i, "H", float(high[i])) if ph else (i, "L", float(low[i])))
    return out


def swing_snapshots(high: Sequence[float] | np.ndarray, low: Sequence[float] | np.ndarray, left: int, right: int,
                    keep: int) -> list[tuple[Pivot, ...]]:
    """`snap[t]` = the last `keep` alternated pivots confirmed at bars <= t (C3 alternation: of two consecutive pivots of
    one type the more extreme is kept; the earlier wins a tie). Built in confirmation order, so it is causal."""
    piv = swing_pivots(high, low, left, right)
    kept: list[Pivot] = []
    snaps: list[tuple[Pivot, ...]] = []
    j = 0
    for t in range(len(high)):
        while j < len(piv) and piv[j][0] + right <= t:
            p = piv[j]
            j += 1
            if kept and kept[-1][1] == p[1]:
                if (p[2] > kept[-1][2]) if p[1] == "H" else (p[2] < kept[-1][2]):
                    kept[-1] = p
            else:
                kept.append(p)
        snaps.append(tuple(kept[-keep:]))
    return snaps


def last_pivot(snap: tuple[Pivot, ...], kind: str) -> Optional[float]:
    for p in reversed(snap):
        if p[1] == kind:
            return p[2]
    return None


def structure_of(snap: tuple[Pivot, ...]) -> tuple[int, tuple[int, int, int, int]]:
    """C3 `structure`: (+1 UP, -1 DOWN, 0 NONE, (hh, hl, lh, ll)) from the last STRUCT_WINDOW confirmed highs and lows."""
    n = int(P["STRUCT_WINDOW"])
    highs = [p[2] for p in snap if p[1] == "H"][-n:]
    lows = [p[2] for p in snap if p[1] == "L"][-n:]
    hh, lh = (sum(b > a for a, b in zip(highs, highs[1:], strict=False)), sum(b < a for a, b in zip(highs, highs[1:], strict=False)))
    hl, ll = (sum(b > a for a, b in zip(lows, lows[1:], strict=False)), sum(b < a for a, b in zip(lows, lows[1:], strict=False)))
    counts = (hh, hl, lh, ll)
    if len(highs) < P["STRUCT_MIN_HIGHS"] or len(lows) < P["STRUCT_MIN_LOWS"]:
        return 0, counts
    if hh >= P["STRUCT_MIN_TREND_PAIRS"] and hl >= P["STRUCT_MIN_COUNTER_PAIRS"]:
        return 1, counts
    if ll >= P["STRUCT_MIN_TREND_PAIRS"] and lh >= P["STRUCT_MIN_COUNTER_PAIRS"]:
        return -1, counts
    return 0, counts


def impulse_ratio(snap: tuple[Pivot, ...], structure: int, volume: np.ndarray) -> float:
    """VOL-IMPULSE: mean volume of the latest completed leg in the structure direction over the latest leg against it.
    A leg runs from the bar after one pivot through the next pivot. NaN without two legs or a positive correction mean."""
    if structure == 0 or len(snap) < 3:
        return float("nan")
    legs = []  # (is_up_leg, mean volume) of the last two legs
    for a, b in zip(snap[-3:], snap[-2:], strict=False):
        legs.append((a[1] == "L" and b[1] == "H", float(np.mean(volume[a[0] + 1:b[0] + 1]))))
    want_up = structure > 0
    imp = next((m for up, m in legs if up == want_up), None)
    cor = next((m for up, m in legs if up != want_up), None)
    return float("nan") if imp is None or cor is None or not cor > 0 else imp / cor


def derive_pivot_columns(w: pd.DataFrame, ind: pd.DataFrame) -> pd.DataFrame:
    """Wave-2 weekly columns. `LSH`/`LSL` = last swing high/low known at the previous bar (a pivot confirmed at t is not
    used for t); `STRUCT`, `RETRACE` and the legs use pivots confirmed at or before t (C3, R-CAT-05)."""
    n = len(w)
    hi, lo, cl = (w[c].to_numpy(float) for c in ("high", "low", "close"))
    vol = w["volume"].to_numpy(float)
    left, right = int(P["SW1_L"]), int(P["SW1_R"])
    snaps = swing_snapshots(hi, lo, left, right, max(6, 2 * int(P["STRUCT_WINDOW"])))
    nan = float("nan")
    cols = {k: np.full(n, nan) for k in ("STRUCT", "ST_HH", "ST_HL", "ST_LH", "ST_LL", "LSH", "LSL", "BRK_DIR",
                                         "BRK_LEVEL", "RETRACE", "IMPULSE_RATIO")}
    for t in range(n):
        st, counts = structure_of(snaps[t])
        cols["STRUCT"][t] = st
        for k, c in zip(("ST_HH", "ST_HL", "ST_LH", "ST_LL"), counts, strict=False):
            cols[k][t] = c
        if len(snaps[t]) >= 2 and snaps[t][-1][2] != snaps[t][-2][2]:  # C6 retracement_ratio, SW1 pivots P1, P2
            cols["RETRACE"][t] = abs(cl[t] - snaps[t][-1][2]) / abs(snaps[t][-1][2] - snaps[t][-2][2])
        cols["IMPULSE_RATIO"][t] = impulse_ratio(snaps[t], st, vol)
        cols["BRK_DIR"][t] = 0.0
        if t >= 1:
            lsh, lsl = last_pivot(snaps[t - 1], "H"), last_pivot(snaps[t - 1], "L")
            cols["LSH"][t], cols["LSL"][t] = (nan if lsh is None else lsh), (nan if lsl is None else lsl)
            if lsh is not None and cl[t] > lsh and cl[t - 1] <= lsh:  # breakout up (VOL-BREAKOUT)
                cols["BRK_DIR"][t], cols["BRK_LEVEL"][t] = 1.0, lsh
            elif lsl is not None and cl[t] < lsl and cl[t - 1] >= lsl:
                cols["BRK_DIR"][t], cols["BRK_LEVEL"][t] = -1.0, lsl
    d = pd.DataFrame(cols, index=w.index)
    d["ORIENT"] = d["STRUCT"].map({1.0: 1.0, -1.0: -1.0})  # NaN where structure is NONE: the TRL levels are not evaluable
    # C4 relative volume: volume_w(t) / VOLUME_MA20_w(t-1); unusable when the baseline is NaN or 0, or a weekly volume of
    # the last VOL_USABLE_WEEKS weeks (and the evaluated week) is 0 -> NaN, so every volume rule is not evaluable.
    v = w["volume"].astype(float)
    base = ind["VOLUME_MA20"].shift(1)
    usable = (v.rolling(int(P["VOL_USABLE_WEEKS"]) + 1).min() > 0) & (base > 0)
    d["RVOL"] = (v / base).where(usable)
    d.loc[~usable, "IMPULSE_RATIO"] = nan
    for tag, key in (("DON14", "DON14_N"), ("DON10", "DON10_N")):  # C5: window includes week t; breach tests use t-1
        n_w = int(P[key])
        d[f"{tag}_LOW"], d[f"{tag}_HIGH"] = w["low"].rolling(n_w).min(), w["high"].rolling(n_w).max()
        d[f"{tag}_LOW_PREV"], d[f"{tag}_HIGH_PREV"] = d[f"{tag}_LOW"].shift(1), d[f"{tag}_HIGH"].shift(1)
    return ind.join(d)


@dataclass(frozen=True)
class RegimeView:
    """The benchmark regime of one completed week (C8): label and features straight from `regime.classify_history`."""
    label: str
    confidence: float
    features: dict[str, Any]
    week: date  # last session of the benchmark week


class RegimeSeries:
    """C8 market-wide input: the benchmark's regime per completed week. The label is computed by `classify_history`
    (ipos/aggregate/regime.py) on the benchmark's weekly OHLC up to the week, never reimplemented here, and only for the
    weeks that are asked for. A session reads the latest benchmark week on or before it (causal); a week older than
    REGIME_MAX_AGE_DAYS, or before REGIME_WARMUP_WEEKS, gives None (not evaluable, R-CAT-02)."""

    def __init__(self, wk: pd.DataFrame):
        self.dates: list[date] = list(wk.index)
        self._h: np.ndarray
        self._l: np.ndarray
        self._c: np.ndarray
        self._h, self._l, self._c = ((wk[k].to_numpy(float) for k in ("high", "low", "close")) if len(wk)
                                     else (np.array([]), np.array([]), np.array([])))
        self._cache: dict[int, Optional[RegimeView]] = {}

    def at(self, d: date) -> Optional[RegimeView]:
        i = bisect.bisect_right(self.dates, d) - 1
        if i < 0 or (d - self.dates[i]).days > int(P["REGIME_MAX_AGE_DAYS"]):
            return None
        if i not in self._cache:
            view = None
            if i + 1 >= int(P["REGIME_WARMUP_WEEKS"]):
                r = classify_history(self._c[:i + 1].tolist(), self._h[:i + 1].tolist(), self._l[:i + 1].tolist())
                view = RegimeView(r.label, float(r.confidence), dict(r.features), self.dates[i])
            self._cache[i] = view
        return self._cache[i]

    def label(self, d: date) -> Optional[str]:
        v = self.at(d)
        return v.label if v else None


def build_regime(bars: Sequence[Any], cal: Any, now: datetime,
                 allowance: timedelta = DATA_DELAY_ALLOWANCE) -> Optional[RegimeSeries]:
    """The benchmark's `RegimeSeries` from its complete 1d bars, or None when it has none."""
    done = [b for b in bars if b.complete]
    if not done:
        return None
    wk = weekly_frame(bars_frame(done), cal, latest_session(cal, now, allowance))
    return RegimeSeries(wk) if len(wk) else None



# --- weekly bars (R-RULES-07) -----------------------------------------------------------------------------------
def week_sessions(cal: Any, first: date, last: date) -> pd.DataFrame:
    """Per ISO week (`to_period("W-SUN")`): first and last exchange session. The range runs to the Sunday of `last`'s
    week so the group maximum is the true last session of that week (the calendar has no week lookup)."""
    end = last + timedelta(days=6 - last.weekday())
    sess = cal.sessions_in_range(pd.Timestamp(first), pd.Timestamp(end))
    s = pd.Series(sess, index=sess)
    return s.groupby(sess.to_period("W-SUN")).agg(first="min", last="max")


def weekly_frame(daily: pd.DataFrame, cal: Any, newest: date) -> pd.DataFrame:
    """Weekly OHLCV from the daily frame, indexed by the last session of the week. Only completed weeks: a week
    whose last session lies after `newest` is dropped (DF3), and so is a leading week the history starts inside."""
    if daily.empty:
        return daily.copy()
    dates = list(daily.index)
    weeks = week_sessions(cal, dates[0], max(dates[-1], newest))
    key = pd.DatetimeIndex([pd.Timestamp(d) for d in dates]).to_period("W-SUN")
    g = daily.groupby(key)
    w = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last(), "volume": g["volume"].sum()})
    w = w.join(weeks)
    w = w[(w["last"] <= pd.Timestamp(newest)) & (w["first"] >= pd.Timestamp(dates[0]))]
    w.index = pd.Index([t.date() for t in w["last"]], name="session_date")
    return w[["open", "high", "low", "close", "volume"]]

def latest_session(cal: Any, now: datetime, allowance: timedelta = timedelta(0)) -> date:
    """Newest session whose close is at or before `now - allowance`."""
    t = pd.Timestamp(now).tz_convert("UTC") - allowance
    s = cal.date_to_session(t.tz_localize(None).normalize(), direction="previous")
    while cal.session_close(s) > t:
        s = cal.previous_session(s)
    return s.date()


