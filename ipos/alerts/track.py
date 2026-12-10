"""TRACK, wave 1 (indicator-and-macro-tracking.md): the registry indicators that Yahoo feeds (class a).

Daily job steps 1, 2 and 4 of section 5: `load_indicators` (R-TRACK-01..04), `fetch_yahoo` (R-TRACK-05/06, one batched
`1d` call through `ipos.alerts.price`) and `evaluate_bars` (R-TRACK-10..12, the existing RULES evaluator with the
`INDICATOR_RULE` family). Observation series (steps 3 and 5), the macro ingest and the exports are later waves.

Information only: no order, size, cash or holding field exists here. The `in_holdings` flag of the universe entries handed
to PRICE is always False and is never stored.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence
from uuid import UUID, uuid4

import yaml

from .models import Finding, StepResult, UniverseEntry
from .price import run_price
from .rules import (BUILT_RULE_IDS, CX_PARENTS, CX_RULE_IDS, MKT_RULE_IDS, RULE_IDS, WAVE1_RULE_IDS,
                    RulesResult, run_rules)

CONFIGS_DIR = Path(__file__).resolve().parents[2] / "configs"  # baked copy: fallback
DEFAULT_INDICATOR_UNIVERSE_PATH = CONFIGS_DIR / "indicator_universe.yaml"
DEFAULT_REGISTRY_PATH = CONFIGS_DIR / "registry.yaml"
MOUNTED_INDICATOR_UNIVERSE_PATH = "/config/indicator_universe.yaml"  # read-only bind mount of the repo file (E22)
MOUNTED_REGISTRY_PATH = "/config/registry.yaml"
KINDS = ("price", "level", "rate", "spread", "index")
DATA = ("ohlc", "close")
INDICATOR_CALENDARS = ("XNYS", "XETR", "WEEKDAYS")  # WEEKDAYS: spot FX (price.WeekdaysCalendar)
_FIELDS = {"series_id", "kind", "data", "calendar", "exclude_rules"}
OBS_CONNECTORS = ("ustreasury", "fred")  # R-TRACK-07: the only legs TRACK may use for observation series
STEP = "INDICATORS"  # step name toward OPS (section 6)

# Section 3.7: what a rule needs. `close` = close series only, `ohlc` = high and low, `volume` = volume, `market` = the
# benchmark regime or other rules. Composites (RULE-CX-*) carry no tag: they apply when every parent applies.
NEEDS: dict[str, str] = {
    **{r: "close" for r in ("RULE-MA200", "RULE-MA50-200", "RULE-MA200-SLOPE", "RULE-MA200-WHIPSAW", "RULE-RSI-WEEKLY",
                            "RULE-SYM-OVERLAP", "RULE-DD-SYMBOL", "RULE-LIQ-PRICE")},
    **{r: "ohlc" for r in ("RULE-MA-CONTRACTION", "RULE-STOCH-ZONE", "RULE-STOCH-CROSS", "RULE-SYM-ATR-ACCEL",
                           "RULE-SYM-RETRACE", "RULE-TREND-STRUCT", "RULE-TREND-BREAK", "RULE-TREND-ALIGN",
                           "RULE-TREND-CORRECTION", "RULE-TRL-RELHILO", "RULE-TRL-DON14", "RULE-TRL-DON10",
                           "RULE-TRL-POLICY")},
    **{r: "volume" for r in ("RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE", "RULE-LIQ-ADTV")},
    **{r: "market" for r in MKT_RULE_IDS},
}
PROVIDES = {"ohlc": frozenset({"close", "ohlc"}), "close": frozenset({"close"})}  # volume is never assumed (3.7)
_LIQ = frozenset(r for r in RULE_IDS if r.startswith("RULE-LIQ-"))
KIND_EXCLUDES: dict[str, frozenset[str]] = {  # section 3.7 "Exclusions by kind"
    "price": _LIQ,
    "level": frozenset({"RULE-DD-SYMBOL"}) | _LIQ,
    "rate": frozenset({"RULE-DD-SYMBOL"}) | _LIQ,
    "index": frozenset({"RULE-DD-SYMBOL"}) | _LIQ,
    "spread": frozenset({"RULE-DD-SYMBOL", "RULE-MA200-WHIPSAW"}) | _LIQ,
}
# Rules TRACK runs today: the 13 rules of the built set and wave 1 (4 + 9). The section 3.7 row counts (66 + 30 + 20 + 18)
# and the W1 done-when (96 rows) are counts of exactly these 13. Wave 2 and 3 rules (24 more, tagged in NEEDS above)
# join by extending this tuple; no other code changes (R-TRACK-04).
INDICATOR_RULE_SET: tuple[str, ...] = BUILT_RULE_IDS + WAVE1_RULE_IDS
RULE_IDS_ALL: tuple[str, ...] = tuple(RULE_IDS)


class TrackConfigError(ValueError):
    """`indicator_universe.yaml` or the registry is invalid or the two are not 1:1: the TRACK step aborts (F-TRACK-01)."""

    failure_id = "F-TRACK-01"


@dataclass(frozen=True)
class IndicatorEntry:
    """Section 2.1: the five YAML fields plus the fields derived at load from the registry (never copied into the YAML)."""

    series_id: str
    kind: str
    data: str
    calendar: Optional[str]
    exclude_rules: tuple[str, ...]
    name: str
    frequency: str  # D, W or M
    yahoo_symbol: Optional[str]  # locator of the first `type: yahoo` source
    obs_sources: tuple[tuple[str, str], ...]  # ordered (connector, locator) legs, `ustreasury` and `fred` only
    covered: bool  # the Yahoo symbol is already in alert_universe.yaml (R-TRACK-03)

    @property
    def state_key(self) -> str:
        """The Yahoo symbol, else `ind:<series_id>` (the prefix cannot collide with a Yahoo ticker)."""
        return self.yahoo_symbol or f"ind:{self.series_id}"

    @property
    def family(self) -> str:
        return "SYMBOL_RULE" if self.covered else "INDICATOR_RULE"


# --- loader (step 1) -------------------------------------------------------------------------------------------------
def _read_yaml(path: Path | str, what: str) -> Any:
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise TrackConfigError(f"cannot read {what}: {type(exc).__name__}") from exc


def indicator_universe_path(env: Optional[Mapping[str, str]] = None) -> Path:
    """`INDICATOR_UNIVERSE_PATH` (default /config/indicator_universe.yaml); the baked copy when that file is absent."""
    env = os.environ if env is None else env
    p = Path(env.get("INDICATOR_UNIVERSE_PATH") or MOUNTED_INDICATOR_UNIVERSE_PATH)
    return p if p.is_file() else DEFAULT_INDICATOR_UNIVERSE_PATH


def registry_path(env: Optional[Mapping[str, str]] = None) -> Path:
    """`REGISTRY_PATH` (default /config/registry.yaml); the baked copy when that file is absent."""
    env = os.environ if env is None else env
    p = Path(env.get("REGISTRY_PATH") or MOUNTED_REGISTRY_PATH)
    return p if p.is_file() else DEFAULT_REGISTRY_PATH


def _registry(path: Path | str) -> dict[str, dict[str, Any]]:
    data = _read_yaml(path, "registry")
    if not isinstance(data, dict) or not isinstance(data.get("indicators"), list):
        raise TrackConfigError("registry: top-level `indicators:` list missing")
    out: dict[str, dict[str, Any]] = {}
    for i, raw in enumerate(data["indicators"]):
        if not isinstance(raw, dict) or not isinstance(raw.get("series_id"), str) or not raw["series_id"].strip():
            raise TrackConfigError(f"registry entry {i}: series_id missing")
        if raw["series_id"] in out:
            raise TrackConfigError(f"registry: duplicate series_id {raw['series_id']}")
        out[raw["series_id"]] = raw
    return out


def _yahoo_symbol(reg: Mapping[str, Any]) -> Optional[str]:
    for src in reg.get("sources") or ():
        if isinstance(src, dict) and src.get("type") == "yahoo" and str(src.get("locator") or "").strip():
            return str(src["locator"]).strip()
    return None


def _obs_sources(reg: Mapping[str, Any]) -> tuple[tuple[str, str], ...]:
    return tuple((str(s["type"]), str(s["locator"])) for s in reg.get("sources") or ()
                 if isinstance(s, dict) and s.get("type") in OBS_CONNECTORS and s.get("locator"))


def _row(i: int, raw: object) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise TrackConfigError(f"row {i}: not a mapping")
    keys = set(raw)
    if keys - _FIELDS or _FIELDS - keys:
        raise TrackConfigError(f"row {i}: keys must be exactly {sorted(_FIELDS)}")
    sid = raw["series_id"]
    if not isinstance(sid, str) or not sid.strip():
        raise TrackConfigError(f"row {i}: series_id must be a non-empty string")
    if raw["kind"] not in KINDS:
        raise TrackConfigError(f"row {sid}: kind {raw['kind']!r} not in {KINDS}")
    if raw["data"] not in DATA:
        raise TrackConfigError(f"row {sid}: data {raw['data']!r} not in {DATA}")
    if raw["calendar"] is not None and raw["calendar"] not in INDICATOR_CALENDARS:
        raise TrackConfigError(f"row {sid}: calendar {raw['calendar']!r} not in {INDICATOR_CALENDARS} or null")
    ex = raw["exclude_rules"]
    if not isinstance(ex, list) or any(r not in RULE_IDS for r in ex):
        raise TrackConfigError(f"row {sid}: exclude_rules must be a list of catalogue rule ids")
    return raw


def load_indicators(universe_file: Path | str, registry_file: Path | str,
                    watch_symbols: Sequence[str] = ()) -> list[IndicatorEntry]:
    """R-TRACK-01/02: one entry per registry series, 1:1 with the rows of `indicator_universe.yaml`; name, frequency,
    Yahoo symbol and observation legs come from the registry. `watch_symbols` are the symbols of `alert_universe.yaml`
    (decides `covered`, R-TRACK-03). Any violation raises `TrackConfigError` (F-TRACK-01); nothing is dropped silently."""
    reg = _registry(registry_file)
    data = _read_yaml(universe_file, "indicator universe")
    if not isinstance(data, dict) or not isinstance(data.get("indicators"), list):
        raise TrackConfigError("indicator universe: top-level `indicators:` list missing")
    rows: dict[str, dict[str, Any]] = {}
    for i, raw in enumerate(data["indicators"]):
        row = _row(i, raw)
        if row["series_id"] in rows:
            raise TrackConfigError(f"duplicate series_id {row['series_id']}")
        rows[row["series_id"]] = row
    missing, extra = sorted(set(reg) - set(rows)), sorted(set(rows) - set(reg))
    if missing or extra:
        raise TrackConfigError("indicator universe is not 1:1 with the registry"
                               + (f"; registry series without a row: {', '.join(missing)}" if missing else "")
                               + (f"; rows without a registry series: {', '.join(extra)}" if extra else ""))
    watch = set(watch_symbols)
    out: list[IndicatorEntry] = []
    for sid, row in rows.items():
        r = reg[sid]
        freq = r.get("frequency")
        if freq not in ("D", "W", "M"):
            raise TrackConfigError(f"registry {sid}: frequency {freq!r} not in D, W, M")
        ysym = _yahoo_symbol(r)
        if (ysym is None) == (row["calendar"] is not None) or (ysym is None) == (row["data"] == "ohlc"):
            raise TrackConfigError(f"row {sid}: a Yahoo-fed series needs data ohlc and a calendar; an observation series "
                                   "needs data close and calendar null")
        out.append(IndicatorEntry(sid, row["kind"], row["data"], row["calendar"], tuple(row["exclude_rules"]),
                                  str(r.get("name") or sid), freq, ysym, () if ysym else _obs_sources(r),
                                  ysym is not None and ysym in watch))
    keys = [e.state_key for e in out]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise TrackConfigError(f"two series share the state key {', '.join(dup)}")
    return out


# --- applicability (R-TRACK-04, R-TRACK-12, section 3.7) ----------------------------------------------------------------
def applicable_rules(entry: IndicatorEntry, rule_set: Sequence[str] = INDICATOR_RULE_SET) -> tuple[str, ...]:
    """The catalogue rules that apply to a series, in catalogue order: the rule's `needs` tag is provided by the series'
    `data`, the rule is neither excluded by the series nor by its `kind`, and a composite has every parent applicable.
    Series with frequency W or M get no technical rule (R-TRACK-12)."""
    if entry.frequency != "D":
        return ()
    provided = PROVIDES[entry.data]
    banned = set(entry.exclude_rules) | KIND_EXCLUDES[entry.kind]
    ok = {r for r in rule_set if r not in CX_PARENTS and NEEDS.get(r) in provided and r not in banned}
    ok |= {r for r in rule_set if r in CX_RULE_IDS and r not in banned and all(p in ok for p in CX_PARENTS[r])}
    return tuple(r for r in RULE_IDS if r in ok)


# --- one run (steps 2 and 4) -------------------------------------------------------------------------------------------
def _entry_for_price(e: IndicatorEntry) -> UniverseEntry:
    assert e.yahoo_symbol and e.calendar  # a Yahoo-fed series has both (checked at load)
    return UniverseEntry(e.yahoo_symbol, e.calendar, e.name, False)  # in_holdings: never set (R-TRACK-25)


def run_track(conn: Any, watch_symbols: Sequence[str], now_utc: Optional[datetime] = None,
              run_id: Optional[UUID] = None, env: Optional[Mapping[str, str]] = None,
              yf_download: Optional[Callable[..., Any]] = None,
              universe_file: Optional[Path | str] = None, registry_file: Optional[Path | str] = None) -> RulesResult:
    """The wave-1 TRACK step: load, fetch the non-covered Yahoo indicators once (`1d` only), evaluate them.

    Returns one step result named INDICATORS (the findings of PRICE and RULES for these symbols, plus F-TRACK-01 when the
    configuration is invalid; then nothing is fetched and no state changes). `watch_symbols` is `ctx.entries` of the
    owner's universe, read only: TRACK never adds an indicator to it (R-TRACK-06)."""
    now = now_utc or datetime.now(timezone.utc)
    run_id = run_id or uuid4()
    env = os.environ if env is None else env
    try:
        inds = load_indicators(universe_file or indicator_universe_path(env), registry_file or registry_path(env),
                               watch_symbols)
    except TrackConfigError as exc:  # F-TRACK-01: abort the step, no fetch, no state change
        res = RulesResult(STEP, status="FAILED")
        res.add(Finding(exc.failure_id, "", "RAISED", f"TRACK: indicator universe invalid: {exc}"[:300], "TRACK"))
        return res
    fetch = [e for e in inds if not e.covered and e.yahoo_symbol]  # R-TRACK-03: covered series are not fetched again
    price_res = run_price(conn, [_entry_for_price(e) for e in fetch], now, yf_download, intervals=("1d",))
    evaluate = [e for e in fetch if applicable_rules(e)]
    res = run_rules(conn, [_entry_for_price(e) for e in evaluate], now, run_id, stale=price_res.failed,
                    family="INDICATOR_RULE", rule_ids={e.state_key: applicable_rules(e) for e in evaluate},
                    series_ids={e.state_key: e.series_id for e in evaluate}, step=STEP)
    for f in price_res.findings:
        res.add(f)
    res.failed = [s for s in price_res.failed if s not in res.failed]
    res.short = list(price_res.short)
    res.fetched = price_res.rows  # bars upserted by PRICE; `rows` stays the rule states written
    if res.failure_ids and res.status == "OK":  # a PRICE finding (failed, partial or short symbol) degrades the step
        res.status = "DEGRADED"
    return res
