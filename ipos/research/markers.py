"""Research markers for the dashboard (Machine C).

Reads every record folder, resolves each record to dashboard targets (module, series, index, cluster, sector, stock),
scores it 0-100 with the dashboard's own polarity (100 = favorable), builds a per-target consensus and a simple
outcome check, and writes `data/private/machine-c/research_markers.json`.

Rules live in `configs/research_targets.yaml` (scale, polarity, keyword rules, lifecycle). Code only: no LLM, no
network; the warehouse is opened read-only. Information only: a marker never changes a weight or creates an order.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Iterable, Optional

import yaml

from ipos.research.resolve import Resolver, load_sources, norm_name

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "configs" / "research_targets.yaml"
RECORDS_ROOT = REPO_ROOT / "data" / "private" / "machine-c" / "records"
ROUTE_FOLDERS = [
    REPO_ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R1",
    REPO_ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R2",
    REPO_ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "R3",
]
OUT_PATH = REPO_ROOT / "data" / "private" / "machine-c" / "research_markers.json"
WAREHOUSE = REPO_ROOT / "data" / "warehouse.duckdb"
SCHEMA_VERSION = "1.2"
SCALE_NOTE = ("0-100, same orientation as fact_score and module_score on the dashboard: 100 = most favorable, "
              "50 = neutral or unclear, <=40 unfavorable (red), >=60 favorable (green).")
_SIGN = {"up": 1, "down": -1}


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def discover_folders(records_root: Path = RECORDS_ROOT, routes: Iterable[Path] = tuple(ROUTE_FOLDERS)) -> list[Path]:
    folders = sorted(p.parent for p in Path(records_root).glob("*/highlights.json")) if Path(records_root).is_dir() else []
    folders += [r for r in routes if (Path(r) / "highlights.json").is_file()]
    return folders


def _date(v: Any) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def _norm_quote(q: str) -> str:
    return re.sub(r"\W+", "", str(q).lower())[:80]


CANONICAL_NAME = "CANONICAL.json"


def document_key(rec: dict[str, Any]) -> str:
    """One source document = its file sha256 when the locator carries one, else its path."""
    loc = rec.get("locator") or {}
    return str(loc.get("sha256") or loc.get("path") or "unknown")


def _extraction_done(folder: Path) -> bool:
    try:
        return json.loads((folder / "extraction.json").read_text(encoding="utf-8")).get("status") == "done"
    except (OSError, ValueError):
        return False


def load_canonical(records_root: Path = RECORDS_ROOT) -> dict[str, Any]:
    """`records/CANONICAL.json`: {"documents": {"<sha256 or path>": {"canonical": "<folder name>", "superseded": [...]}}}."""
    try:
        return json.loads((Path(records_root) / CANONICAL_NAME).read_text(encoding="utf-8")).get("documents", {})
    except (OSError, ValueError):
        return {}


def excluded_reason(path: Any, rules: Iterable[dict[str, Any]]) -> Optional[str]:
    """Reason when a source path is a test fixture (config `exclude_sources`: regex on the '/'-normalised, lower-cased path)."""
    p = str(path or "").replace("\\", "/").lower()
    for r in rules:
        if re.search(r["regex"], p):
            return r["reason"]
    return None


def load_records(folders: Iterable[Path], repo: Path = REPO_ROOT,
                 canonical: Optional[dict[str, Any]] = None,
                 exclude: Optional[Iterable[dict[str, Any]]] = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Records of ONE canonical folder per source document. Several folders may hold records of the same document
    (first pass, hand-built, runner output); only the canonical one counts, the others are superseded and excluded.
    Canonical = the entry in CANONICAL.json, else the newest folder (by name) whose extraction.json says status done,
    else the last folder by name. Returns (records, info) with info = {documents, superseded_folders, dropped_records,
    duplicates_dropped}."""
    canonical = canonical or {}
    exclude = list(exclude or [])
    by_doc: dict[str, dict[str, list[dict[str, Any]]]] = {}
    meta: dict[str, dict[str, Any]] = {}
    for folder in sorted(Path(f) for f in folders):
        try:
            rows = json.loads((folder / "highlights.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        try:
            rel = folder.resolve().relative_to(repo.resolve()).as_posix()
        except ValueError:
            rel = folder.as_posix()
        meta[folder.name] = {"rel": rel, "has_trace": (folder / "trace.html").is_file(), "done": _extraction_done(folder)}
        for r in rows:
            if isinstance(r, dict):
                by_doc.setdefault(document_key(r), {}).setdefault(folder.name, []).append(r)
    out: list[dict[str, Any]] = []
    docs: list[dict[str, Any]] = []
    superseded: set[str] = set()
    excluded: list[dict[str, Any]] = []
    dropped = dupes = 0
    for key, folders_of in by_doc.items():
        names = sorted(folders_of)
        pick = (canonical.get(key) or {}).get("canonical")
        if pick not in folders_of:
            done = [n for n in names if meta[n]["done"]]
            pick = (done or names)[-1]
        first = folders_of[pick][0] if pick in folders_of else folders_of[names[-1]][0]
        why = excluded_reason((first.get("locator") or {}).get("path"), exclude)
        if why:                                            # a test fixture is never a source: no markers, no consensus voice
            excluded.append({"source_id": key, "source_path": (first.get("locator") or {}).get("path"), "folders": names,
                             "n_records": sum(len(v) for v in folders_of.values()), "reason": why})
            continue
        others = [n for n in names if n != pick]
        superseded.update(others)
        dropped += sum(len(folders_of[n]) for n in others)
        seen: set[tuple] = set()
        kept = 0
        for r in folders_of[pick]:
            loc = r.get("locator") or {}
            k = (loc.get("page") or loc.get("line") or loc.get("segment_id"), _norm_quote(r.get("quote", "")))
            if k in seen:
                dupes += 1
                continue
            seen.add(k)
            out.append({**r, "_folder": meta[pick]["rel"], "_has_trace": meta[pick]["has_trace"], "_doc": key})
            kept += 1
        docs.append({"source_id": key, "canonical_folder": pick, "superseded_folders": others, "n_records": kept})
    return out, {"documents": docs, "superseded_folders": sorted(superseded), "dropped_records": dropped, "duplicates_dropped": dupes,
                 "excluded": excluded}


class Labels:
    def __init__(self, repo: Path = REPO_ROOT):
        def y(p: str) -> dict[str, Any]:
            try:
                return yaml.safe_load((repo / p).read_text(encoding="utf-8")) or {}
            except OSError:
                return {}
        self.module = {m["module_id"]: m.get("name", m["module_id"]) for m in y("configs/modules.yaml").get("modules", [])}
        self.series = {i["series_id"]: i.get("name", i["series_id"]) for i in y("configs/registry.yaml").get("indicators", [])}
        self.cluster = {k: v.get("display_name", k) for k, v in (y("configs/portfolio_mapping.yaml").get("sector_definitions") or {}).items()}
        self.sector = {u["id"]: u.get("name", u["id"]) for u in y("configs/sectors.yaml").get("universe", [])}

    def get(self, kind: str, tid: str) -> Optional[str]:
        table = {"module": self.module, "series": self.series, "index": self.series, "cluster": self.cluster,
                 "sector": self.sector, "market": self.sector}.get(kind)
        return None if table is None else table.get(tid)


# --- scoring -----------------------------------------------------------------------------------------------------
def strength_of(rec: dict[str, Any], cfg: dict[str, Any]) -> tuple[str, int]:
    sc = cfg["scoring"]
    conf = str(rec.get("stated_confidence") or "").lower()
    if not rec.get("condition") and any(w in conf for w in sc["strong_words"]):
        return "strong", int(sc["strong"])
    return "mild", int(sc["mild"])


def score_marker(direction: str, polarity: int, rec: dict[str, Any], cfg: dict[str, Any]) -> tuple[int, str, str]:
    unscored = cfg["scoring"].get("unscored_proposed_types", {}).get(rec.get("proposed_type"))
    if unscored:
        return 50, unscored, "none"
    sign = _SIGN.get(direction, 0)
    label, amount = strength_of(rec, cfg)
    if sign == 0:
        return 50, f"direction '{direction}' is neutral or relative: no favorable/unfavorable reading", "none"
    score = max(0, min(100, 50 + polarity * sign * amount))
    why = (f"direction {direction} x polarity {polarity:+d} ({'higher' if polarity > 0 else 'lower'} is favorable for the "
           f"target) x {label} ({amount}) -> {score}")
    return int(score), why, label


# --- target mapping ----------------------------------------------------------------------------------------------
def _text(rec: dict[str, Any]) -> str:
    return " ".join(str(rec.get(k) or "") for k in ("entity", "why_it_matters", "quote")).lower()


def _rule_hits(rule: dict[str, Any], rec: dict[str, Any]) -> bool:
    ent = str(rec.get("entity") or "").lower()
    if rule.get("types") and rec.get("highlight_type") not in rule["types"]:
        return False
    if rule.get("entity_is") and ent.strip() not in [x.lower() for x in rule["entity_is"]]:
        return False
    if rule.get("entity_any") and not any(s.lower() in ent for s in rule["entity_any"]):
        return False
    if rule.get("entity_none") and any(s.lower() in ent for s in rule["entity_none"]):
        return False
    pt = rec.get("proposed_type")
    if rule.get("proposed_types") and pt not in rule["proposed_types"]:
        return False
    if rule.get("proposed_types_none") and pt in rule["proposed_types_none"]:
        return False
    if rule.get("text_any") and not any(s.lower() in _text(rec) for s in rule["text_any"]):
        return False
    return True


def _dedupe(targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen, uniq = set(), []
    for t in targets:
        k = (t["kind"], t["id"])
        if k not in seen:
            seen.add(k)
            uniq.append(t)
    return uniq


def _class_target_list(rec: dict[str, Any], res: dict[str, Any], part: str, series: Any, cfg: dict[str, Any],
                       notes: list[str]) -> list[dict[str, Any]]:
    """Targets of one resolver result (one entity part) from class_targets and market_lines."""
    cls, m = res["class"], res.get("matched") or {}
    out: list[dict[str, Any]] = []
    for t in cfg["class_targets"].get(cls, []):
        if cls in ("HELD", "MAPPED_NOT_IN_EXPORT", "CANDIDATE", "UNIVERSE"):
            ins = rec.get("instrument") or {}
            tid = m.get("isin") or "name:" + norm_name(m.get("name") or ins.get("name") or rec.get("entity", ""))
            out.append({"kind": "stock", "id": tid, "polarity": t["polarity"], "group": cls,
                        "label": m.get("name") or ins.get("name") or rec.get("entity"), "ticker": m.get("universe_symbol"),
                        "held": cls == "HELD"})
        elif cls == "SECTOR":
            out.append({"kind": "cluster", "id": m.get("sector"), "polarity": t["polarity"]})
        elif t.get("needs_series") and not series:
            continue
        else:
            tid = t.get("id") or (series if isinstance(series, str) else None)
            if tid:
                out.append({"kind": t["kind"], "id": tid, "polarity": t["polarity"]})
    if cls in ("INDEX", "COMMODITY", "FX", "CRYPTO") and not series:
        line = cfg.get("market_lines", {}).get(norm_name(part))
        if line:
            out.append({"kind": "market", "id": line, "polarity": 1, "rule": "market_lines"})
            for t in cfg["class_targets"].get(f"{cls}_NO_SERIES", []):    # parent module of a line that has no registry series
                out.append({"kind": t["kind"], "id": t["id"], "polarity": t["polarity"]})
        elif not out:
            notes.append(f"{cls} '{part}' has no Machine A registry series and no market line ({res.get('reason') or 'none'})")
    return out


def map_targets(rec: dict[str, Any], res: dict[str, Any], cfg: dict[str, Any],
                resolver: Optional[Resolver] = None) -> tuple[list[dict[str, Any]], list[str]]:
    """Targets of one record plus the reasons nothing (more) could be mapped."""
    out: list[dict[str, Any]] = []
    notes: list[str] = []
    m = res.get("matched") or {}
    entity = str(rec.get("entity") or "")
    if res["class"] in ("INDEX", "COMMODITY", "FX", "CRYPTO") and isinstance(m.get("series"), list):
        for part, series in zip(m.get("parts") or [], m["series"]):          # "S&P 500, Dow Jones": one target set per part
            sub = {**res, "matched": {"series": series}}
            out += _class_target_list(rec, sub, part, series, cfg, notes)
    elif res["class"] == "UNRESOLVED" and resolver is not None and "," in entity and "(" not in entity:
        for part in [x.strip() for x in entity.split(",") if x.strip()]:     # map the parts that resolve, report the others
            sr = resolver.resolve(None, part).to_dict()
            if sr["class"] == "UNRESOLVED":
                notes.append(f"part '{part}' not mapped: {sr.get('reason')}")
            else:
                out += _class_target_list(rec, sr, part, (sr.get("matched") or {}).get("series"), cfg, notes)
    else:
        out += _class_target_list(rec, res, entity, m.get("series"), cfg, notes)
    for rule in cfg["rules"]:
        if _rule_hits(rule, rec):
            for t in rule["targets"]:
                out.append({"kind": t["kind"], "id": t["id"], "polarity": t["polarity"], "rule": rule["id"]})
    return _dedupe(out), notes


# --- dated events ----------------------------------------------------------------------------------------------
_MONTHS = {"jan": 1, "januar": 1, "january": 1, "feb": 2, "februar": 2, "february": 2, "mar": 3, "maerz": 3, "march": 3,
           "apr": 4, "april": 4, "may": 5, "mai": 5, "jun": 6, "juni": 6, "june": 6, "jul": 7, "juli": 7, "july": 7,
           "aug": 8, "august": 8, "sep": 9, "september": 9, "oct": 10, "okt": 10, "oktober": 10, "october": 10,
           "nov": 11, "november": 11, "dec": 12, "dez": 12, "dezember": 12, "december": 12}


def event_date(rec: dict[str, Any]) -> tuple[Optional[dt.date], str]:
    """The calendar date of a dated event: the record's expires_at when set, else a 'day month' read from the horizon or
    the entity text (year taken from said_on / ingested_on). Returns (date, basis)."""
    exp = _date(rec.get("expires_at"))
    if exp:
        return exp, "expires_at"
    year = (_date(rec.get("said_on")) or _date(rec.get("ingested_on")) or dt.date.today()).year
    for field in ("horizon", "entity"):
        text = unicodedata.normalize("NFKD", str(rec.get(field) or "")).encode("ascii", "ignore").decode().lower()
        m = re.search(r"(\d{1,2})\.?\s*(?:(?:-|und|bis|and|to)\s*\d{1,2}\.?\s*)?([a-z]{3,9})", text)
        if m and m.group(2) in _MONTHS:
            try:
                return dt.date(year, _MONTHS[m.group(2)], int(m.group(1))), f"{field}_parsed"
            except ValueError:
                pass
        m2 = re.search(r"\b([a-z]{3,9})\.?\s+(\d{1,2})\b", text)                 # "Dec 11"
        if m2 and m2.group(1) in _MONTHS:
            try:
                return dt.date(year, _MONTHS[m2.group(1)], int(m2.group(2))), f"{field}_parsed"
            except ValueError:
                pass
    return None, "none"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()).strip("-")[:40]


# --- outcome -----------------------------------------------------------------------------------------------------
class Warehouse:
    """Read-only access to the score tables; every lookup returns (date, value) or None."""

    _SQL = {
        "series": ("fact_score", "series_id", "as_of_date", "score_0_100"),
        "index": ("fact_score", "series_id", "as_of_date", "score_0_100"),
        "module": ("agg_module", "module_id", "as_of_date", "module_score"),
        "cluster": ("cluster_weekly", "cluster_id", "week_end", "score_mean"),
        "sector": ("sector_weekly", "sector_id", "week_end", "rs"),
        "market": ("sector_weekly", "sector_id", "week_end", "close"),     # price line: Dow, Nasdaq Composite, Brent
    }

    def __init__(self, path: Path = WAREHOUSE, retries: int = 1, wait: float = 5.0):
        self.con = None
        self.error = ""
        try:
            import duckdb
        except Exception as exc:  # no duckdb
            self.error = f"warehouse unavailable: {type(exc).__name__}"
            return
        for attempt in range(max(1, int(retries))):
            try:
                self.con = duckdb.connect(str(path), read_only=True)
                self.error = ""
                return
            except Exception as exc:  # missing file, or locked by a writer: wait and retry
                self.error = f"warehouse unavailable: {type(exc).__name__}"
                if not Path(path).exists():
                    return
                if attempt + 1 < retries:
                    time.sleep(wait)

    def value_at(self, kind: str, tid: str, day: dt.date, max_gap: int) -> Optional[tuple[dt.date, float]]:
        spec = self._SQL.get(kind)
        if not self.con or not spec:
            return None
        tbl, idc, dc, vc = spec
        try:
            row = self.con.execute(f"SELECT {dc}, {vc} FROM {tbl} WHERE {idc} = ? AND {dc} <= ? AND {vc} IS NOT NULL "
                                   f"ORDER BY {dc} DESC LIMIT 1", [tid, day]).fetchone()
        except Exception:
            return None
        if not row or (day - row[0]).days > max_gap:
            return None
        return row[0], float(row[1])


def outcome_for(marker: dict[str, Any], rec: dict[str, Any], wh: Warehouse, cfg: dict[str, Any], as_of: dt.date) -> dict[str, Any]:
    """label: right | wrong | pending | not_scoreable. Always with `reason_code` and `scoreable_on`:
    pending = will be scored on `scoreable_on` (the review date); not_scoreable = cannot be scored from this claim and
    data (`scoreable_on` null, `reason_code` says why); right/wrong carry the numbers used."""
    life, oc = cfg["lifecycle"], cfg["outcome"]
    kind, tid, score = marker["target_kind"], marker["target_id"], marker["score"]

    def res(label: str, code: str, reason: str, scoreable_on: Optional[str] = None, **kw: Any) -> dict[str, Any]:
        return {"label": label, "reason_code": code, "scoreable_on": scoreable_on, "reason": reason, **kw}

    said, exp = _date(rec.get("said_on")), _date(rec.get("expires_at"))
    if kind == "stock":
        return res("not_scoreable", "no_price_feed", "stock prices are not in the warehouse (price feed lives in the alerts database)")
    if kind == "event":
        return res("not_scoreable", "event_has_no_value", "an event has no value to score; the markers on its affected lines carry the outcome")
    if score >= cfg["scoring"]["favorable_min"]:
        expected = 1
    elif score <= cfg["scoring"]["unfavorable_max"]:
        expected = -1
    else:
        return res("not_scoreable", "neutral_claim", "neutral or unclear claim (score 41-59)")
    if not said:
        return res("not_scoreable", "no_said_on", "no said_on date: no start value")
    if exp:
        end, basis = exp, "stated_expiry"
    else:
        end, basis = said + dt.timedelta(days=int(life["default_review_days"])), f"default_{life['default_review_days']}d"
    if end > as_of:
        return res("pending", "review_date_not_reached", f"review date {end.isoformat()} ({basis}) not reached",
                   scoreable_on=end.isoformat(), review_date=end.isoformat(), basis=basis)
    if wh.error:
        return res("not_scoreable", "warehouse_unavailable", wh.error, review_date=end.isoformat(), basis=basis)
    gap = int(oc["max_gap_days"])
    a, b = wh.value_at(kind, tid, said, gap), wh.value_at(kind, tid, end, gap)
    if not a or not b or b[0] <= a[0]:
        return res("not_scoreable", "no_history", f"no start/end value for {kind} {tid} around {said} / {end} in the warehouse (history starts later)",
                   review_date=end.isoformat(), basis=basis)
    if kind == "sector":
        delta, unit = (b[1] / a[1] - 1.0) * 100.0, "% relative strength"
    elif kind == "market":
        delta, unit = (b[1] / a[1] - 1.0) * 100.0, "% price change"
    else:
        delta, unit = b[1] - a[1], "score points"
    thr = float(oc["min_move"].get(kind, 5.0))
    nums = {"start_date": a[0].isoformat(), "start_value": round(a[1], 4), "end_date": b[0].isoformat(),
            "end_value": round(b[1], 4), "delta": round(delta, 4), "unit": unit, "review_date": end.isoformat(), "basis": basis}
    if abs(delta) < thr:
        return res("not_scoreable", "inconclusive_move", f"target moved {delta:+.2f} {unit}, under the {thr} threshold (inconclusive)", **nums)
    right = (delta > 0) == (expected > 0)
    return res("right" if right else "wrong", "scored",
               f"claim expected {'favorable' if expected > 0 else 'unfavorable'}, target moved {delta:+.2f} {unit}", **nums)


def outcome_summary(markers: list[dict[str, Any]]) -> dict[str, Any]:
    """Honest outcome line: how many markers are scored, which are pending and when, why the rest cannot be scored."""
    labels: dict[str, int] = {}
    codes: dict[str, int] = {}
    pend_dates: dict[str, int] = {}
    for m in markers:
        o = m["outcome"]
        labels[o["label"]] = labels.get(o["label"], 0) + 1
        if o["label"] == "not_scoreable":
            codes[o["reason_code"]] = codes.get(o["reason_code"], 0) + 1
        if o["label"] == "pending" and o.get("scoreable_on"):
            pend_dates[o["scoreable_on"]] = pend_dates.get(o["scoreable_on"], 0) + 1
    scored = labels.get("right", 0) + labels.get("wrong", 0)
    return {"scored": scored, "right": labels.get("right", 0), "wrong": labels.get("wrong", 0), "pending": labels.get("pending", 0),
            "not_scoreable": labels.get("not_scoreable", 0), "nothing_scored_yet": scored == 0,
            "next_scoreable_on": min(pend_dates) if pend_dates else None, "pending_by_scoreable_on": dict(sorted(pend_dates.items())),
            "not_scoreable_by_reason": dict(sorted(codes.items()))}


# --- build -------------------------------------------------------------------------------------------------------
def _source_title(path: str, cfg: dict[str, Any]) -> str:
    for s in cfg.get("sources", []):
        if s["match"].lower() in str(path).lower():
            return s["title"]
    return Path(str(path)).stem or "unknown source"


def _status(rec: dict[str, Any], cfg: dict[str, Any], as_of: dt.date) -> tuple[str, Optional[str], str]:
    said, exp = _date(rec.get("said_on")), _date(rec.get("expires_at"))
    if exp:
        return ("expired" if exp < as_of else "active"), exp.isoformat(), "stated"
    if said:
        end = said + dt.timedelta(days=int(cfg["lifecycle"]["default_active_days"]))
        return ("expired" if end < as_of else "active"), end.isoformat(), f"default_{cfg['lifecycle']['default_active_days']}d"
    return "no_date", None, "none"


def build_markers(records: list[dict[str, Any]], resolver: Resolver, cfg: dict[str, Any], labels: Labels, wh: Warehouse,
                  as_of: dt.date) -> dict[str, Any]:
    markers: list[dict[str, Any]] = []
    unmapped: list[dict[str, Any]] = []
    partial_rows: list[dict[str, Any]] = []
    for rec in records:
        res = resolver.resolve_record(rec)
        targets, notes = map_targets(rec, res, cfg, resolver)
        ev_date, ev_basis = (event_date(rec) if rec.get("highlight_type") == "dated_risk_event" else (None, "none"))
        affects = [{"kind": t["kind"], "id": t["id"]} for t in targets]
        if rec.get("highlight_type") == "dated_risk_event" and not any(t["kind"] != "stock" for t in targets):
            for rule in cfg.get("event_affects", []):                    # affected lines of an event with no line of its own
                if _rule_hits(rule, rec):
                    targets += [{"kind": t["kind"], "id": t["id"], "polarity": t["polarity"], "rule": "event:" + rule["id"]}
                                for t in rule["targets"]]
            targets = _dedupe(targets)
            affects = [{"kind": t["kind"], "id": t["id"]} for t in targets]
        if rec.get("highlight_type") == "dated_risk_event":              # the event itself, always
            ent = str(rec.get("entity") or "event")
            targets.append({"kind": "event", "id": f"{_slug(ent)}@{ev_date.isoformat() if ev_date else 'undated'}",
                            "polarity": 1, "label": ent[:70], "rule": "event", "event_date": ev_date, "event_basis": ev_basis,
                            "affects": affects})
        if not targets:
            reason = "; ".join(dict.fromkeys(notes)) or (
                f"no rule for type '{rec.get('highlight_type')}' and entity '{rec.get('entity')}'"
                + (f" (resolver: {res['reason']})" if res.get("reason") else ""))
            unmapped.append({"record_id": rec.get("id"), "highlight_type": rec.get("highlight_type"), "entity": rec.get("entity"),
                             "resolver_class": res["class"], "reason": f"[{res['class']}] {reason}"})
            continue
        status, eff_exp, exp_basis = _status(rec, cfg, as_of)
        loc = rec.get("locator") or {}
        partial = notes if notes else []
        chart_date = rec.get("said_on") or rec.get("ingested_on")
        for t in targets:
            score, why, strength = score_marker(rec.get("direction", ""), t["polarity"], rec, cfg)
            label = t.get("label") or labels.get(t["kind"], t["id"]) or t["id"]
            mk = {
                "marker_id": f"{rec.get('id')}|{t['kind']}:{t['id']}", "record_id": rec.get("id"),
                "source_id": rec.get("_doc") or document_key(rec), "source_path": loc.get("path"),
                "source_title": _source_title(loc.get("path", ""), cfg),
                "said_on": rec.get("said_on"), "ingested_on": rec.get("ingested_on"),
                "chart_date": chart_date, "date_basis": "said_on" if rec.get("said_on") else "ingested_on",
                "expires_at": rec.get("expires_at"), "effective_expires_at": eff_exp, "expiry_basis": exp_basis, "status": status,
                "target_kind": t["kind"], "target_id": t["id"], "target_label": label,
                "highlight_type": rec.get("highlight_type"), "direction": rec.get("direction"), "polarity": t["polarity"],
                "claim": str(rec.get("why_it_matters") or "")[:240], "score": score, "score_reason": why, "strength": strength,
                "claim_by": rec.get("claim_by") or "author", "quote": rec.get("quote"),
                "locator": {k: loc.get(k) for k in ("path", "page", "line", "segment_id", "t_start") if loc.get(k) is not None},
                "trace_link": f"{rec['_folder']}/trace.html#rec-{rec.get('id')}" if rec.get("_has_trace") else None,
                "rule": t.get("rule") or f"resolver:{res['class']}",
            }
            if t["kind"] == "stock":
                mk.update({"stock_group": t["group"], "held": t["held"], "ticker": t.get("ticker")})
            if t["kind"] == "event":
                mk.update({"event_date": t["event_date"].isoformat() if t["event_date"] else None, "event_date_basis": t["event_basis"],
                           "affects": t["affects"]})
            elif rec.get("highlight_type") == "dated_risk_event":
                mk["event_date"] = ev_date.isoformat() if ev_date else None
            mk["outcome"] = outcome_for(mk, rec, wh, cfg, as_of)
            markers.append(mk)
        if partial:
            partial_rows.append({"record_id": rec.get("id"), "entity": rec.get("entity"),
                                 "mapped": [f"{t['kind']}:{t['id']}" for t in targets], "reason": "; ".join(dict.fromkeys(partial))})
    return {"markers": markers, "unmapped": unmapped, "partial": partial_rows}


def consensus(markers: list[dict[str, Any]], cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Per target over ACTIVE markers, counted by distinct source DOCUMENT, not by record.
    Each document is one voice: the MEAN of its active marker scores on that target. mean/min/max are taken over the
    voices; marker_min/marker_max over the individual markers. aligned: with at least `min_sources` voices,
    all <= 40 -> unfavorable, all >= 60 -> favorable, otherwise mixed; fewer voices -> none (single_source true)."""
    sc, min_src = cfg["scoring"], int(cfg["consensus"]["min_sources"])
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for m in markers:
        if m["status"] == "active":
            groups.setdefault((m["target_kind"], m["target_id"]), []).append(m)
    out = []
    for (kind, tid), ms in groups.items():
        by_src: dict[str, list[dict[str, Any]]] = {}
        for m in ms:
            by_src.setdefault(m.get("source_id") or m["source_path"], []).append(m)
        voices = [{"source_id": k, "source_title": v[0].get("source_title"), "n_markers": len(v),
                   "score": round(sum(x["score"] for x in v) / len(v), 1)} for k, v in by_src.items()]
        vs = [v["score"] for v in voices]
        if len(voices) >= min_src and all(x <= sc["unfavorable_max"] for x in vs):
            aligned = "unfavorable"
        elif len(voices) >= min_src and all(x >= sc["favorable_min"] for x in vs):
            aligned = "favorable"
        elif len(voices) >= min_src:
            aligned = "mixed"
        else:
            aligned = "none"
        scores = [m["score"] for m in ms]
        out.append({"target_kind": kind, "target_id": tid, "target_label": ms[0]["target_label"], "n_markers": len(ms),
                    "n_active": len(ms), "n_sources": len(voices), "single_source": len(voices) < 2,
                    "mean": round(sum(vs) / len(vs), 1), "min": min(vs), "max": max(vs),
                    "marker_min": min(scores), "marker_max": max(scores), "aligned": aligned, "voices": voices,
                    "marker_ids": [m["marker_id"] for m in ms]})
    return sorted(out, key=lambda c: (-c["n_sources"], -c["n_markers"], c["target_kind"], c["target_id"]))


def run(out_path: Path = OUT_PATH, as_of: Optional[dt.date] = None, folders: Optional[list[Path]] = None,
        warehouse: Path = WAREHOUSE, cfg: Optional[dict[str, Any]] = None, resolver: Optional[Resolver] = None,
        labels: Optional[Labels] = None) -> dict[str, Any]:
    as_of = as_of or dt.date.today()
    cfg = cfg or load_config()
    folders = discover_folders() if folders is None else folders
    records, info = load_records(folders, canonical=load_canonical(), exclude=cfg.get("exclude_sources", []))
    resolver_obj = resolver or Resolver(load_sources())
    built = build_markers(records, resolver_obj, cfg, labels or Labels(), Warehouse(warehouse, retries=6, wait=10.0), as_of)
    mk = built["markers"]
    by_kind: dict[str, int] = {}
    for m in mk:
        by_kind[m["target_kind"]] = by_kind.get(m["target_kind"], 0) + 1
    cons = consensus(mk, cfg)
    doc = {
        "schema_version": SCHEMA_VERSION, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "as_of": as_of.isoformat(), "scale": SCALE_NOTE,
        "counts": {"records": len(records), "records_superseded_excluded": info["dropped_records"],
                   "duplicates_dropped": info["duplicates_dropped"], "sources": len(info["documents"]), "sources_excluded": len(info["excluded"]),
                   "records_excluded": sum(e["n_records"] for e in info["excluded"]), "markers": len(mk), "by_target_kind": dict(sorted(by_kind.items())),
                   "by_status": {s: sum(1 for m in mk if m["status"] == s) for s in ("active", "expired", "no_date")},
                   "by_outcome": {o: sum(1 for m in mk if m["outcome"]["label"] == o) for o in ("right", "wrong", "pending", "not_scoreable")},
                   "outcome_scored": sum(1 for m in mk if m["outcome"]["label"] in ("right", "wrong")),
                   "records_unmapped": len(built["unmapped"]), "records_partial": len(built["partial"])},
        "folders": [Path(f).as_posix() for f in folders], "sources": info["documents"],
        "superseded_folders": info["superseded_folders"], "excluded": info["excluded"],
        "outcome_summary": outcome_summary(mk),
        "holdings": {"as_of": resolver_obj.s.holdings_as_of, "n_positions": len(resolver_obj.s.held_isins)},
        "markers": mk, "consensus": cons, "unmapped": built["unmapped"], "partial": built["partial"],
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return doc


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Build dashboard research markers")
    ap.add_argument("--out", default=str(OUT_PATH))
    ap.add_argument("--as-of", help="YYYY-MM-DD (default today)")
    ap.add_argument("--warehouse", default=str(WAREHOUSE))
    a = ap.parse_args(argv)
    doc = run(Path(a.out), _date(a.as_of), warehouse=Path(a.warehouse))
    print(json.dumps(doc["counts"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
