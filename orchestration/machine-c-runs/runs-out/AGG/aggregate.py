"""AGG: aggregate record folders (R1, R2, R3, Markt-Bericht ...) into aggregate.json. Standard library only
(PDF locators need pypdf via ipos.evidence.document_adapter, as before).
Reads: CONTRACT.md (format version 2), <folder>/{highlights,landing}.json (+ chunks.json, resolved.json when present), the route sources, snapshot.json
(macro sections only), configs/calendar.yaml, configs/registry.yaml (series-id presence check only).
Writes: runs-out/AGG/aggregate.json (and prints the counts). Code computes every number."""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]                      # .../Investment
RUNS = ROOT / "orchestration" / "machine-c-runs"
CONTRACT = RUNS / "CONTRACT.md"
CAL = ROOT / "configs" / "calendar.yaml"
REGISTRY = ROOT / "configs" / "registry.yaml"
PRIV_AGG = ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out"
RECORDS_ROOT = ROOT / "data" / "private" / "machine-c" / "records"
CANONICAL_FILE = RECORDS_ROOT / "CANONICAL.json"
# default folders: R1, R2 (repo), R3 (private) and every private records folder; CANONICAL.json then drops the superseded ones
DEFAULT_RECORDS = [RUNS / "runs-out" / "R1", RUNS / "runs-out" / "R2", PRIV_AGG / "R3"] + (
    sorted(d for d in RECORDS_ROOT.iterdir() if (d / "highlights.json").is_file() and (d / "landing.json").is_file())
    if RECORDS_ROOT.is_dir() else [])
# a source path inside a test-fixture directory is test data, not research: named on the page and left out of every count
FIXTURE_RE = re.compile(r"(^|[\/])(fixture-acceptance|fixtures?|test-fixtures?|tests?)([\/]|$)", re.I)


def _die(msg):
    sys.stderr.write("aggregate.py: ERROR: " + msg + "\n")
    sys.exit(2)


def select_folders(folders, canon_path, include_fixtures):
    """Drop test-fixture folders and folders that CANONICAL.json lists as superseded (when their canonical folder is loaded too).
    Returns (kept folders, history); history names every folder that is not counted and why."""
    meta = {}
    for f in folders:
        rows = json.loads((f / "highlights.json").read_text(encoding="utf-8"))
        locs = [(r.get("locator") or {}) for r in rows if isinstance(r, dict)]
        meta[f.name] = {"n": len(rows), "paths": sorted({str(l.get("path")) for l in locs if l.get("path")}),
                        "keys": {str(l.get("sha256") or l.get("path") or "unknown") for l in locs}}
    try:
        canon = json.loads(canon_path.read_text(encoding="utf-8")).get("documents", {})
    except (OSError, ValueError):
        canon = {}
    names = {f.name for f in folders}
    history = {"canonical_file": (canon_path.relative_to(ROOT).as_posix() if canon_path.is_relative_to(ROOT) else str(canon_path)),
               "canonical_file_found": canon_path.is_file(), "superseded": [], "fixtures": []}
    kept = []
    for f in folders:
        m = meta[f.name]
        if not include_fixtures and m["paths"] and all(FIXTURE_RE.search(x) for x in m["paths"]):
            history["fixtures"].append({"folder": f.name, "n_records": m["n"], "paths": m["paths"]})
            continue
        by = next((e["canonical"] for k in sorted(m["keys"]) for e in [canon.get(k) or {}]
                   if f.name in (e.get("superseded") or []) and e.get("canonical") in names and e.get("canonical") != f.name), None)
        if by:
            history["superseded"].append({"folder": f.name, "n_records": m["n"], "superseded_by": by,
                                          "title": next((canon[k].get("title") for k in m["keys"] if k in canon), None)})
            continue
        kept.append(f)
    return kept, history


def _args():
    ap = argparse.ArgumentParser(description="Aggregate Machine C record folders into aggregate.json.")
    ap.add_argument("--records", action="append", metavar="DIR",
                    help="folder with highlights.json + landing.json (repeatable; default R1, R2 repo, R3 private)")
    ap.add_argument("--snapshot", metavar="PATH", help="snapshot.json (default: newest data/exports/snapshots/*/snapshot.json)")
    ap.add_argument("--today", metavar="YYYY-MM-DD", help="date used for expiry and event classification (default: today)")
    ap.add_argument("--out", metavar="DIR", default=str(PRIV_AGG / "AGG"), help="output folder for aggregate.json")
    ap.add_argument("--canonical", metavar="PATH", default=str(CANONICAL_FILE),
                    help="CANONICAL.json: one canonical records folder per source document; the superseded folders it names are not counted")
    ap.add_argument("--include-fixtures", action="store_true", help="count folders whose sources sit in a test-fixture directory (default: excluded and named)")
    a = ap.parse_args()
    folders = [Path(x).resolve() for x in a.records] if a.records else DEFAULT_RECORDS
    for f in folders:
        for n in ("highlights.json", "landing.json"):
            if not (f / n).is_file():
                _die(f"records folder {f} is missing {n}")
    if a.snapshot:
        snap_p = Path(a.snapshot).resolve()
    else:
        cands = sorted((ROOT / "data" / "exports" / "snapshots").glob("*/snapshot.json"))
        if not cands:
            _die("no snapshot found under data/exports/snapshots/*/snapshot.json; pass --snapshot")
        snap_p = cands[-1]
    if not snap_p.is_file():
        _die(f"snapshot not found: {snap_p}")
    try:
        today = date.fromisoformat(a.today) if a.today else date.today()
    except ValueError:
        _die(f"--today must be YYYY-MM-DD, got {a.today}")
    folders, history = select_folders(folders, Path(a.canonical), a.include_fixtures)
    if not folders:
        _die("no records folder left after excluding superseded and fixture folders")
    return folders, snap_p, today, Path(a.out).resolve(), history


FOLDERS, SNAP, TODAY, OUTDIR, HISTORY = _args()
ROUTES = [f.name for f in FOLDERS]
if len(set(ROUTES)) != len(ROUTES):
    _die("records folder names must be unique (folder name is the route key): " + ", ".join(ROUTES))
SOURCE_LABEL_KNOWN = {
    "2026-11-29-markt-bericht-agent": {"title": "Chartzeit Markt-Bericht 2026-11-29", "author": "Martin Goersch", "kind": "PDF report"},
    "2026-11-29-markt-bericht": {"title": "Chartzeit Markt-Bericht 2026-11-29 (first pass)", "author": "Martin Goersch", "kind": "PDF report"},
    "2026-11-29-markt-bericht-v2": {"title": "Chartzeit Markt-Bericht 2026-11-29 (full dissection)", "author": "Martin Goersch", "kind": "PDF report"},
    "R1": {"title": "The Elephant In The Room", "author": "Michael Howell", "kind": "article"},
    "R2": {"title": "Markus Koch show (tech pressure)", "author": "Markus Koch", "kind": "video transcript"},
    "R3": {"title": "Chartzeit Eilmeldung: Neue Position", "author": "Chartzeit", "kind": "email trade idea"},
}

class _Label(dict):
    def __missing__(self, k):
        return {"title": k, "author": "", "kind": "records folder"}


SOURCE_LABEL = _Label(SOURCE_LABEL_KNOWN)
TYPES = ["rates_path", "inflation", "growth_recession", "sector_call", "single_name_idea", "dated_risk_event", "fx_commodity"]
NEW_TYPES = ["chart_levels", "position_setup", "corporate_event", "analyst_rating", "market_call", "seasonality_stat",
             "sentiment_reading", "valuation_reading"]            # contract 2a (format version 2)
ALL_TYPES = TYPES + NEW_TYPES
TYPE_FITS = ["native", "nearest", "forced"]
BASES = ["underlying", "certificate", "VIX"]
V2_FIELDS = ["proposed_type", "type_fit", "claim_by", "levels", "instrument", "level_basis", "chunk_id"]
LEVEL_FIELDS = ["kind", "value", "value_text", "unit", "basis"]
CERT_LEVEL_BASIS = "certificate_price_EUR"
DIRECTIONS = ["up", "down", "neutral", "relative"]
CONSUMERS = ["MachineA", "MachineB", "Report", "Owner", "Scorecard"]
STATUSES = ["EXISTS", "UNUSED", "BUILD"]
REC_FIELDS = ["id", "highlight_type", "entity", "direction", "magnitude", "horizon", "condition", "stated_confidence",
              "quote", "locator", "said_on", "ingested_on", "expires_at", "expiry_note", "why_it_matters"]
LAND_FIELDS = ["record_id", "slot", "lands_as", "consumer", "next_reader", "numbers_needed", "status", "owner_decision"]
LABEL_SLOTS = {"A8", "P_WATCH", "B3", "B7", "B9"}   # slots that store or show a note only (contract section 4)
GROUP_OF = {"A": "Machine A", "B": "Machine B", "Report": "Report"}


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def iso(s):
    try:
        return date.fromisoformat(s)
    except Exception:
        return None


def nospace(s):
    return re.sub(r"\s+", "", s)


def contract_format_version():
    m = re.search(r"^format_version:\s*(\d+)\s*$", CONTRACT.read_text(encoding="utf-8"), re.M)
    return int(m.group(1)) if m else 1


CONTRACT_VERSION = contract_format_version()


def parse_numbers(text):
    """All numbers in a printed value, German and English reading (3.500 -> 3500 or 3.5; 42,20 -> 42.2)."""
    out = []
    for tok in re.findall(r"\d[\d.,]*\d|\d", text):
        cands = set()
        if "," in tok:
            cands.add(float(tok.replace(".", "").replace(",", ".")))
        elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", tok):
            cands.add(float(tok.replace(".", "")))
            if tok.count(".") == 1:
                cands.add(float(tok))
        else:
            try:
                cands.add(float(tok))
            except ValueError:
                pass
        out.extend(cands)
    return out


def level_role(kind):
    """Role of a level, derived from its kind by code (contract 2b)."""
    k = kind.lower()
    if "stop" in k or "invalidation" in k:
        return "stop"
    if "target" in k:
        return "target"
    if "resistance" in k:
        return "resistance"
    if "support" in k:
        return "support"
    if k.startswith("entry"):
        return "entry"
    return "reference"


# ---------------------------------------------------------------- contract: slot registry
def load_slots():
    slots = {}
    for ln in CONTRACT.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| `((?:A\d+|B\d+|P_[A-Z]+))` \| (\w+) \| (.*?) \| (.*?) \|\s*$", ln)
        if m:
            sid, mach, what, st = m.groups()
            slots[sid] = {"machine": mach, "group": GROUP_OF[mach], "what": what, "status_today": st}
    return slots


# ---------------------------------------------------------------- calendar (no yaml lib)
def parse_calendar():
    text = CAL.read_text(encoding="utf-8")
    events = []
    for blk in re.split(r"\n  - name:", text.split("\nevents:")[1])[1:]:
        name = re.match(r'\s*"(.*?)"', blk).group(1)
        cat = re.search(r"category:\s*(\w+)", blk).group(1)
        rule = re.search(r"rule:\s*\{type:\s*(\w+)(.*?)\}", blk, re.S)
        rtype, rest = rule.group(1), rule.group(2)
        ev = {"name": name, "category": cat, "type": rtype, "approximate": "approximate: true" in rest}
        if rtype == "nth_weekday":
            ev["n"] = int(re.search(r"n:\s*(\d)", rest).group(1))
            ev["weekday"] = int(re.search(r"weekday:\s*(\d)", rest).group(1))
        elif rtype == "day_of_month":
            ev["day"] = int(re.search(r"day:\s*(\d+)", rest).group(1))
        elif rtype == "dates":
            ev["dates"] = sorted(re.findall(r"\d{4}-\d{2}-\d{2}", rest))
        events.append(ev)
    return events


def occurrences(ev, start, end):
    out = []
    y, m = start.year, start.month
    while date(y, m, 1) <= end:
        if ev["type"] == "nth_weekday":
            d = date(y, m, 1)
            d += timedelta(days=(ev["weekday"] - d.weekday()) % 7 + 7 * (ev["n"] - 1))
            out.append(d)
        elif ev["type"] == "first_business_day":
            d = date(y, m, 1)
            while d.weekday() > 4:
                d += timedelta(days=1)
            out.append(d)
        elif ev["type"] == "day_of_month":
            out.append(date(y, m, ev["day"]))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    if ev["type"] == "dates":
        out = [date.fromisoformat(d) for d in ev["dates"]]
    return sorted(d for d in out if start <= d <= end)


def calendar_summary():
    evs = parse_calendar()
    rows = []
    for ev in evs:
        nxt = next(iter(occurrences(ev, TODAY, TODAY + timedelta(days=400))), None)
        dates = ev.get("dates")
        row = {"name": ev["name"], "category": ev["category"], "rule_type": ev["type"], "approximate": ev["approximate"],
               "next_date": nxt.isoformat() if nxt else None,
               "days_ahead": (nxt - TODAY).days if nxt else None}
        if dates:
            row["last_listed"] = dates[-1]
            past = [d for d in dates if d < TODAY.isoformat()]
            row["last_passed"] = past[-1] if past else None
            row["days_since_last_passed"] = (TODAY - date.fromisoformat(past[-1])).days if past else None
        rows.append(row)
    text = CAL.read_text(encoding="utf-8")
    cb = [n for n in ("ECB", "BoE", "BoJ", "PBoC", "Bank of England", "Bank of Japan") if n in text]
    return {"events": rows, "central_bank_names_other_than_FOMC_found": cb,
            "earnings_entries_found": len(re.findall(r"(?i)earnings", text)),
            "source": "configs/calendar.yaml"}


# ---------------------------------------------------------------- snapshot resolver
snap = json.loads(SNAP.read_text(encoding="utf-8"))
IND = {i["id"]: i for i in snap["indicators"]}
MOD = {m["module"]: m for m in snap["modules"]}
STANCE = snap["overall"]["stance_vector"]
SNAP_EVENTS = snap["events"]
SNAP_ASOF = snap["as_of"]
CALSUM = calendar_summary()
REG_TEXT = REGISTRY.read_text(encoding="utf-8")


def missing_concept(text):
    t = text.lower()
    rules = [
        ("us30y", "US 30-year yield series (DGS30)", ["dgs30", "30-year"]),
        ("implied_rate_path", "Market-implied rate path (fed funds futures / OIS / SOFR / 2-year yield)", ["futures", "ois", "sofr", "market-implied"]),
        ("ecb_rate", "ECB policy rate / euro-area short yield", ["ecb"]),
        ("stale_policy_rate", "Fresh policy rate (DFF is flagged stale)", ["fresh policy rate", "dff is stale"]),
        ("obs_date", "Per-series observation date (snapshot carries a stale flag only)", ["observation date"]),
        ("next_meeting_date", "Next central-bank meeting date (calendar ends at the last FOMC entry)", ["next meeting date"]),
        ("nomination_date", "Date of a named policy event the source does not date (chair nomination)", ["chair nomination"]),
        ("source_horizon", "Horizon in the source (source gives none; owner default needed)", ["horizon; source gives none"]),
        ("gold_real_yield", "Gold price / real-yield baseline", ["gold price", "real-yield"]),
        ("semis_index", "Semiconductor price or crowding series", ["semiconductor"]),
        ("earnings_dates", "Earnings-date feed (calendar holds macro dates only)", ["earnings"]),
        ("instrument_prices", "Single-name / instrument price series (registry holds indices and macro only)", ["single-stock", "single-name", "certificate"]),
        ("price_history_baseline", "Price history at the source date or resolve date", ["eurusd value on", "weekly eurusd history", "benchmark close"]),
        ("owner_action_filing", "Owner-approved ACTION filing in the register", ["owner-approved action"]),
    ]
    for cid, label, keys in rules:
        if any(k in t for k in keys):
            return cid, label
    return "other:" + norm(text)[:60], norm(text)[:120]


def resolve(raw):
    """Resolve one numbers_needed key. Returns a dict with status RESOLVED | FEED MISSING."""
    s = raw.strip()
    base = {"raw": raw}
    if s.upper().startswith("FEED MISSING"):
        cid, label = missing_concept(s)
        return {**base, "status": "FEED MISSING", "concept": cid, "concept_label": label, "kind": "missing"}
    m = (re.match(r"^indicators\[id=(\w+)\]\.(\w+)$", s) or re.match(r"^indicators\.(\w+)\.(\w+)$", s))
    if m:
        i, f = m.groups()
        ind = IND.get(i)
        if ind is None or f not in ind:
            return {**base, "status": "FEED MISSING", "concept": "other:" + s, "concept_label": f"snapshot has no {s}", "kind": "missing"}
        return {**base, "status": "RESOLVED", "kind": "indicator", "canonical": f"indicators.{i}.{f}", "id": i, "field": f,
                "value": ind[f], "date": SNAP_ASOF, "stale": ind["stale"],
                "date_note": "snapshot as_of; per-series observation date is not in the snapshot"}
    m = (re.match(r"^modules\[module=(\w+)\]\.(\w+)$", s) or re.match(r"^modules\.(\w+)\.(\w+)$", s)
         or re.match(r"^module (\w+) (score)$", s))
    if m:
        mo, f = m.groups()
        md = MOD.get(mo)
        if md is None or f not in md:
            return {**base, "status": "FEED MISSING", "concept": "other:" + s, "concept_label": f"snapshot has no {s}", "kind": "missing"}
        return {**base, "status": "RESOLVED", "kind": "module", "canonical": f"modules.{mo}.{f}", "id": mo, "field": f,
                "value": md[f], "date": SNAP_ASOF, "stale": None, "date_note": "snapshot as_of"}
    m = re.match(r"^(?:overall\.stance_vector\.|stance vector: )(\w+)$", s)
    if m:
        d = m.group(1)
        if d not in STANCE:
            return {**base, "status": "FEED MISSING", "concept": "other:" + s, "concept_label": f"snapshot has no {s}", "kind": "missing"}
        return {**base, "status": "RESOLVED", "kind": "stance", "canonical": f"overall.stance_vector.{d}", "id": d, "field": "stance",
                "value": STANCE[d], "date": SNAP_ASOF, "stale": None, "date_note": "snapshot as_of"}
    if s == "regime.label":
        return {**base, "status": "RESOLVED", "kind": "regime", "canonical": "regime.label", "value": snap["regime"]["label"],
                "date": SNAP_ASOF, "stale": None, "date_note": "snapshot as_of"}
    m = (re.match(r"^events\[name=(.+?)\]\.(\w+)$", s) or re.match(r"^events\.(.+)\.(date|name)$", s))
    if m:
        nm, f = m.groups()
        ev = next((e for e in SNAP_EVENTS if e["name"] == nm), None)
        cal = next((c for c in CALSUM["events"] if c["name"] == nm), None)
        if ev is None:
            return {**base, "status": "FEED MISSING", "concept": "other:" + s, "concept_label": f"snapshot has no {s}", "kind": "missing"}
        return {**base, "status": "RESOLVED", "kind": "event", "canonical": f"events.{nm}.{f}", "id": nm, "field": f,
                "value": ev[f], "date": ev["date"], "stale": None,
                "passed": ev["date"] < TODAY.isoformat(), "calendar_next_date": cal["next_date"] if cal else None,
                "date_note": "event date in snapshot; passed = before 2026-12-10"}
    m = re.match(r"^events\[\]\.(date|name)$", s)
    if m:
        f = m.group(1)
        return {**base, "status": "RESOLVED", "kind": "event_list", "canonical": f"events[].{f}",
                "value": [e[f] for e in SNAP_EVENTS], "date": SNAP_ASOF, "stale": None, "date_note": "all snapshot events"}
    # unknown shape: keep it visible as missing
    cid, label = missing_concept(s)
    return {**base, "status": "FEED MISSING", "concept": cid, "concept_label": label, "kind": "missing", "unresolved_key": True}


# ---------------------------------------------------------------- source verification
_md_cache = {}


def md_index(path):
    if path in _md_cache:
        return _md_cache[path]
    lines = (ROOT / path).read_text(encoding="utf-8").split("\n")
    parts, starts, pos = [], [], 0
    for n, ln in enumerate(lines, 1):
        t = norm(ln)
        if not t:
            continue
        if parts:
            pos += 1
        starts.append((pos, n))
        parts.append(t)
        pos += len(t)
    _md_cache[path] = (" ".join(parts), starts, {n: norm(l) for n, l in enumerate(lines, 1)})
    return _md_cache[path]


def line_at(starts, off):
    res = None
    for st, n in starts:
        if st <= off:
            res = n
    return res


_json_cache = {}
_pdf_cache = {}


def pdf_doc(path):
    """Extract a PDF once per path (ipos/evidence/document_adapter.py)."""
    if path not in _pdf_cache:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from ipos.evidence.document_adapter import extract_pdf
        _pdf_cache[path] = extract_pdf(ROOT / path)
    return _pdf_cache[path]


def verify(rec):
    q = norm(rec["quote"])
    loc = rec["locator"]
    words = len(q.split())
    res = {"id": rec["id"], "words": words, "words_ok": words <= 30, "locator_kind": None, "found": False, "location_ok": False,
           "detail": ""}
    path = loc.get("path", "")
    if not (ROOT / path).exists():
        res["detail"] = "source file not found: " + path
        res["verified"] = False
        return res
    if "segment_id" in loc:
        res["locator_kind"] = "transcript segment"
        d = _json_cache.get(path) or json.loads((ROOT / path).read_text(encoding="utf-8"))
        _json_cache[path] = d
        seg = next((s for s in d["segments"] if s["id"] == loc["segment_id"]), None)
        res["n_segments"] = len(d["segments"])
        if seg is None:
            res["detail"] = f"segment {loc['segment_id']} not found"
        else:
            res["found"] = q in norm(seg["text"])
            t_ok = abs(float(seg["start"]) - float(loc.get("t_start", -1))) < 0.01
            res["t_start_ok"] = t_ok
            res["location_ok"] = res["found"] and t_ok
            res["detail"] = f"segment {seg['id']} t_start {seg['start']}"
            if not res["found"]:
                res["detail"] += "; quote not in segment text"
            elif not t_ok:
                res["detail"] += f"; t_start mismatch (record {loc.get('t_start')})"
    elif path.lower().endswith(".pdf"):
        res["locator_kind"] = "pdf page"
        from ipos.evidence.document_adapter import verify_pdf_quote
        doc = pdf_doc(path)
        try:
            res["page"] = verify_pdf_quote(doc, rec["quote"]).page_number
            res["found"] = True
        except ValueError:
            res["found"] = False
        sha_ok = loc.get("sha256") == doc.sha256
        res["sha256_ok"] = sha_ok
        res["location_ok"] = res["found"] and loc.get("page") == res.get("page") and sha_ok
        res["detail"] = f"quote on page {res.get('page')}; record says page {loc.get('page')}; sha256 {'match' if sha_ok else 'MISMATCH'}"
    else:
        res["locator_kind"] = "markdown line"
        full, starts, lines = md_index(path)
        offs = [m.start() for m in re.finditer(re.escape(q), full)]
        res["found"] = bool(offs)
        starts_on = sorted({line_at(starts, o) for o in offs})
        res["start_lines"] = starts_on
        res["location_ok"] = loc.get("line") in starts_on
        res["detail"] = f"quote starts on line(s) {starts_on}; record says {loc.get('line')}"
    res["verified"] = bool(res["found"] and res["location_ok"] and res["words_ok"])
    return res


# ---------------------------------------------------------------- version-2 checks (contract 2b)
def ctx_text(h, pages=None):
    """Whitespace-free text a printed value may come from: the quote plus the given pages (default: locator page)
    of a PDF, or the whole markdown file. This is the pages of the chunk, a superset of the chunk text."""
    loc = h["locator"]
    path = loc.get("path", "")
    parts = [norm(h["quote"])]
    if (ROOT / path).exists():
        if path.lower().endswith(".pdf"):
            doc = pdf_doc(path)
            for pg in (pages or ([loc["page"]] if "page" in loc else [])):
                if isinstance(pg, int) and 1 <= pg <= len(doc.pages):
                    parts.append(doc.pages[pg - 1].text)
        elif path.lower().endswith(".md"):
            parts.append(md_index(path)[0])
    return nospace(" ".join(parts))


def id_strings(ids):
    """Flatten ids_as_printed values (string, list of strings) to strings."""
    out = []
    for k, v in ids.items():
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, str) and x.strip():
                out.append((k, x.strip()))
    return out


def v2_checks(h, chunks, instr_chunks=None):
    """Validate the optional version-2 fields of one record. Returns (errors, warnings, info)."""
    rid, E, W = h.get("id"), [], []
    info = {"levels": [], "instrument_ids_ok": None}
    fv = h.get("format_version")
    if "format_version" in h and (not isinstance(fv, int) or isinstance(fv, bool) or fv < 1 or fv > CONTRACT_VERSION):
        E.append(f"{rid}: format_version {fv!r} is not an integer between 1 and {CONTRACT_VERSION}")
    pt, tf = h.get("proposed_type"), h.get("type_fit")
    if pt is not None and pt not in NEW_TYPES:
        E.append(f"{rid}: bad proposed_type {pt}")
    if tf is not None and tf not in TYPE_FITS:
        E.append(f"{rid}: bad type_fit {tf}")
    if tf == "native" and pt is not None:
        E.append(f"{rid}: type_fit native but proposed_type {pt}")
    if tf in ("nearest", "forced") and pt is None:
        E.append(f"{rid}: type_fit {tf} needs proposed_type")
    if "claim_by" in h and not (isinstance(h["claim_by"], str) and h["claim_by"].strip()):
        E.append(f"{rid}: claim_by must be a non-empty string")
    cid = h.get("chunk_id")
    chunk_pages = None
    if cid is not None:
        if chunks is None:
            W.append(f"{rid}: chunk_id {cid} but the folder has no chunks.json; checks use the locator page")
        elif cid not in chunks:
            E.append(f"{rid}: chunk_id {cid} not in chunks.json")
        else:
            chunk_pages = chunks[cid].get("pages")
    rec_text = ctx_text(h, chunk_pages)
    levels = h.get("levels")
    if levels is not None and not isinstance(levels, list):
        E.append(f"{rid}: levels must be a list")
        levels = []
    for i, lv in enumerate(levels or []):
        tag = f"{rid} level {i + 1}"
        if not isinstance(lv, dict):
            E.append(f"{tag}: not an object")
            continue
        miss = [f for f in LEVEL_FIELDS if f not in lv]
        if miss:
            E.append(f"{tag}: missing {', '.join(miss)}")
            continue
        chk = {"kind": lv["kind"], "text_ok": None, "value_ok": None, "in_quote_ok": None}
        if lv["basis"] not in BASES:
            E.append(f"{tag}: bad basis {lv['basis']}")
        if isinstance(lv["value"], bool) or not isinstance(lv["value"], (int, float)):
            E.append(f"{tag}: value is not a number")
        vt = str(lv["value_text"])
        sc = lv.get("source_chunk")
        if sc is not None and chunks is not None and sc not in chunks:
            E.append(f"{tag}: source_chunk {sc} not in chunks.json")
            lv_text = rec_text
        elif sc is not None and chunks is not None:
            lv_text = ctx_text(h, chunks[sc].get("pages"))
        else:
            lv_text = rec_text
        chk["text_ok"] = nospace(vt) in lv_text
        if not chk["text_ok"]:
            E.append(f"{tag}: value_text {vt!r} does not occur in the chunk or quote")
        if isinstance(lv["value"], (int, float)) and not isinstance(lv["value"], bool):
            chk["value_ok"] = any(abs(x - lv["value"]) < 1e-9 for x in parse_numbers(vt))
            if not chk["value_ok"]:
                E.append(f"{tag}: value {lv['value']} is not parsed from value_text {vt!r}")
        if "in_quote" in lv:
            chk["in_quote_ok"] = (nospace(vt) in nospace(h["quote"])) == bool(lv["in_quote"])
            if not chk["in_quote_ok"]:
                E.append(f"{tag}: in_quote {lv['in_quote']} disagrees with the quote")
        info["levels"].append(chk)
    if any(isinstance(lv, dict) and lv.get("basis") == "certificate" for lv in (levels or [])) and h.get("level_basis") != CERT_LEVEL_BASIS:
        E.append(f"{rid}: certificate-basis levels need level_basis {CERT_LEVEL_BASIS}")
    ins = h.get("instrument")
    if ins is not None:
        if not (isinstance(ins, dict) and isinstance(ins.get("name"), str) and isinstance(ins.get("ids_as_printed"), dict)):
            E.append(f"{rid}: instrument must be an object with name and ids_as_printed")
        else:
            pages = set(chunk_pages or [])
            for c_ in (instr_chunks or {}).get(ins["name"].casefold(), []):
                pages.update((chunks or {}).get(c_, {}).get("pages") or [])
            id_text = ctx_text(h, sorted(pages)) if pages else rec_text
            bad = [f"{k} {x}" for k, x in id_strings(ins["ids_as_printed"]) if nospace(x) not in id_text]
            info["instrument_ids_ok"] = not bad
            for b in bad:
                E.append(f"{rid}: id as printed does not occur in the chunk: {b}")
    return E, W, info


# ---------------------------------------------------------------- load + validate
slots = load_slots()
errors, warnings = [], []
v2info = {}
chunks_of = {}
records, landings = [], []
seen_ids = {}
for r, folder in zip(ROUTES, FOLDERS):
    hp, lp = folder / "highlights.json", folder / "landing.json"
    H, L = json.loads(hp.read_text(encoding="utf-8")), json.loads(lp.read_text(encoding="utf-8"))
    cj = folder / "chunks.json"
    chunks_doc = json.loads(cj.read_text(encoding="utf-8")) if cj.is_file() else None
    chunks = {c["id"]: c for c in chunks_doc["chunks"]} if chunks_doc else None
    chunks_of[r] = chunks_doc
    instr_chunks = {i["name"].casefold(): i.get("chunks", []) for i in chunks_doc.get("instruments", [])} if chunks_doc else {}
    ids = set()
    for h in H:
        for f in REC_FIELDS:
            if f not in h:
                errors.append(f"{r}: record {h.get('id')} missing field {f}")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+-H\d+", str(h.get("id"))):
            errors.append(f"{r}: bad id {h.get('id')}")
        if h.get("id") in seen_ids:
            _die(f"duplicate record id {h.get('id')} in {r} and {seen_ids[h.get('id')]}")
        seen_ids[h.get("id")] = r
        if h.get("highlight_type") not in ALL_TYPES:
            errors.append(f"{h.get('id')}: bad highlight_type {h.get('highlight_type')}")
        if h.get("direction") not in DIRECTIONS:
            errors.append(f"{h.get('id')}: bad direction {h.get('direction')}")
        if iso(h.get("ingested_on")) is None:
            errors.append(f"{h.get('id')}: ingested_on not ISO: {h.get('ingested_on')}")
        if h.get("expires_at") is None and not h.get("expiry_note"):
            errors.append(f"{h.get('id')}: expires_at null without expiry_note")
        for dfield in ("expires_at", "said_on"):
            if h.get(dfield) is not None and iso(h[dfield]) is None:
                errors.append(f"{h.get('id')}: {dfield} not ISO: {h[dfield]}")
        if not isinstance(h.get("locator"), dict) or "path" not in h.get("locator", {}):
            errors.append(f"{h.get('id')}: locator malformed")
        if len(norm(h.get("quote", "")).split()) > 30:
            errors.append(f"{h.get('id')}: quote over 30 words")
        e2, w2, info2 = v2_checks(h, chunks, instr_chunks)
        errors.extend(e2)
        warnings.extend(w2)
        v2info[h["id"]] = info2
        ids.add(h["id"])
        records.append({**h, "route": r})
    for l in L:
        for f in LAND_FIELDS:
            if f not in l:
                errors.append(f"{r}: landing {l.get('record_id')}/{l.get('slot')} missing field {f}")
        if l.get("record_id") not in ids:
            errors.append(f"{r}: landing for unknown record {l.get('record_id')}")
        if l.get("slot") not in slots:
            errors.append(f"{l.get('record_id')}: slot {l.get('slot')} not in contract section 4")
        if l.get("consumer") not in CONSUMERS:
            errors.append(f"{l.get('record_id')}/{l.get('slot')}: bad consumer {l.get('consumer')}")
        if l.get("status") not in STATUSES:
            errors.append(f"{l.get('record_id')}/{l.get('slot')}: bad status {l.get('status')}")
        if not isinstance(l.get("numbers_needed"), list):
            errors.append(f"{l.get('record_id')}/{l.get('slot')}: numbers_needed not a list")
        ps = l.get("proposed_slot")
        if ps is not None:
            pid = ps.split()[0] if isinstance(ps, str) and ps.split() else None
            if pid not in slots:
                errors.append(f"{l.get('record_id')}/{l.get('slot')}: proposed_slot {ps!r} not in contract section 4")
            else:
                l = {**l, "proposed_slot_id": pid}
        sl = slots.get(l.get("slot"))
        if sl:
            exp = {"Machine A": {"MachineA", "Scorecard"}, "Machine B": {"MachineB"}, "Report": {"Report"}}[sl["group"]]
            if l.get("consumer") not in exp and l.get("consumer") != "Owner":
                warnings.append(f"{l['record_id']}/{l['slot']}: consumer {l['consumer']} differs from slot group {sl['group']}")
            sts = sl["status_today"]
            if l.get("status") == "EXISTS" and sts.startswith("BUILD"):
                warnings.append(f"{l['record_id']}/{l['slot']}: landing EXISTS but contract slot status is '{sts}'")
            if l.get("status") == "BUILD" and sts.strip() == "EXISTS":
                warnings.append(f"{l['record_id']}/{l['slot']}: landing BUILD but contract slot status is 'EXISTS'")
        landings.append({**l, "route": r})
    for rid in ids - {l["record_id"] for l in L}:
        errors.append(f"{rid}: record has no landing")

rec_by_id = {r["id"]: r for r in records}
if len(rec_by_id) != len(records):
    errors.append("duplicate record ids across routes")

# verification
ver = {}
for r in records:
    ver[r["id"]] = verify(r)
    if not ver[r["id"]]["verified"]:
        pass
for r in records:
    v = ver[r["id"]]
    ex = iso(r["expires_at"]) if r["expires_at"] else None
    r["source"] = {**SOURCE_LABEL[r["route"]], "path": r["locator"]["path"]}
    r["verification"] = v
    if ex is None:
        r["expiry_status"], r["days_to_expiry"] = "NO DATE", None
    else:
        r["days_to_expiry"] = (ex - TODAY).days
        r["expiry_status"] = "EXPIRED" if ex < TODAY else "ACTIVE"
    r["days_since_said"] = (TODAY - iso(r["said_on"])).days if r["said_on"] and iso(r["said_on"]) else None
    # version 2: real type, format version, level roles (all by code)
    r["type"] = r.get("proposed_type") or r["highlight_type"]
    declared = r.get("format_version")
    r["format_version"] = declared if isinstance(declared, int) else (2 if any(f in r for f in V2_FIELDS) else 1)
    r["type_fit"] = r.get("type_fit") or ("native" if r["type"] in TYPES else None)
    r["format_version_declared"] = isinstance(declared, int)
    lvs = [lv for lv in (r.get("levels") or []) if isinstance(lv, dict) and "kind" in lv and "basis" in lv]
    chk = v2info[r["id"]]["levels"]
    r["levels"] = [{**lv, "role": level_role(lv["kind"]), "certificate": lv["basis"] == "certificate",
                    "check": chk[i] if i < len(chk) and len(chk) == len(lvs) else None} for i, lv in enumerate(lvs)]
    r["has_certificate_levels"] = any(lv["certificate"] for lv in r["levels"])
    r["page"] = r["locator"].get("page")

# resolve numbers
resolved = {}
for i, l in enumerate(landings):
    l["idx"] = i
    l["slot_group"] = slots.get(l["slot"], {}).get("group")
    l["numbers"] = []
    for raw in l["numbers_needed"]:
        x = resolve(raw)
        l["numbers"].append(x)
        key = x.get("canonical") or ("MISSING:" + x["concept"])
        e = resolved.setdefault(key, {k: v for k, v in x.items() if k not in ("raw",)})
        e.setdefault("used_by", [])
        e.setdefault("raw_forms", [])
        ref = f"{l['record_id']}/{l['slot']}"
        if ref not in e["used_by"]:
            e["used_by"].append(ref)
        if raw not in e["raw_forms"]:
            e["raw_forms"].append(raw)

# ---------------------------------------------------------------- counts
by_rec = defaultdict(list)
for l in landings:
    by_rec[l["record_id"]].append(l)
for r in records:
    ls = by_rec[r["id"]]
    r["landing_count"] = len(ls)
    r["statuses"] = dict(Counter(l["status"] for l in ls))

used_slots = sorted({l["slot"] for l in landings}, key=lambda s: (s[0] != "A", s[0] != "B", int(re.sub(r"\D", "", s) or 0), s))
used_slots = sorted(used_slots, key=lambda s: ({"Machine A": 0, "Machine B": 1, "Report": 2}[slots[s]["group"]], int(re.sub(r"\D", "", s) or 99), s))
by_slot = Counter(l["slot"] for l in landings)
by_proposed = Counter(l["proposed_slot_id"] for l in landings if l.get("proposed_slot_id"))
slot_status = {s: dict(Counter(l["status"] for l in landings if l["slot"] == s)) for s in used_slots}
rec_has = lambda rid, pred: any(pred(l) for l in by_rec[rid])
rid_all = [r["id"] for r in records]
rec_exists = [i for i in rid_all if rec_has(i, lambda l: l["status"] == "EXISTS")]
rec_build = [i for i in rid_all if rec_has(i, lambda l: l["status"] == "BUILD")]
rec_unused = [i for i in rid_all if rec_has(i, lambda l: l["status"] == "UNUSED")]
rec_only_build = [i for i in rid_all if i not in rec_exists]
rec_label_only = [i for i in rec_exists if not rec_has(i, lambda l: l["status"] == "EXISTS" and l["slot"] not in LABEL_SLOTS)]
rec_working = [i for i in rec_exists if i not in rec_label_only]
counts = {
    "records_total": len(records),
    "sources_total": len(ROUTES),
    "records_by_route": dict(Counter(r["route"] for r in records)),
    "records_by_type": {t: sum(1 for r in records if r["type"] == t) for t in ALL_TYPES},
    "records_by_highlight_type": {t: sum(1 for r in records if r["highlight_type"] == t) for t in TYPES},
    "records_by_type_fit": dict(Counter(r["type_fit"] or "none" for r in records)),
    "records_by_format_version": {str(k): v for k, v in sorted(Counter(r["format_version"] for r in records).items())},
    "records_by_route_type": {r: dict(Counter(x["type"] for x in records if x["route"] == r)) for r in ROUTES},
    "records_with_levels": sum(1 for r in records if r["levels"]),
    "levels_total": sum(len(r["levels"]) for r in records),
    "levels_certificate": sum(1 for r in records for lv in r["levels"] if lv["certificate"]),
    "levels_by_role": dict(Counter(lv["role"] for r in records for lv in r["levels"])),
    "records_with_certificate_levels": sum(1 for r in records if r["has_certificate_levels"]),
    "records_with_instrument_ids": sum(1 for r in records if r.get("instrument")),
    "landings_by_proposed_slot": dict(by_proposed),
    "landings_total": len(landings),
    "landings_by_route": dict(Counter(l["route"] for l in landings)),
    "landings_by_slot": {s: by_slot[s] for s in used_slots},
    "landings_by_consumer": {c: sum(1 for l in landings if l["consumer"] == c) for c in CONSUMERS},
    "landings_by_status": {s: sum(1 for l in landings if l["status"] == s) for s in STATUSES},
    "landings_by_slot_group": dict(Counter(l["slot_group"] for l in landings)),
    "landings_by_group_status": {g: {s: sum(1 for l in landings if l["slot_group"] == g and l["status"] == s) for s in STATUSES}
                                 for g in ("Machine A", "Machine B", "Report")},
    "slot_status_counts": slot_status,
    "slots_used": len(used_slots),
    "records_with_exists_landing": len(rec_exists),
    "records_with_working_landing_beyond_label": len(rec_working),
    "records_only_label_landing": len(rec_label_only),
    "records_with_build_landing": len(rec_build),
    "records_with_unused_landing": len(rec_unused),
    "records_with_no_exists_landing": len(rec_only_build),
    "records_expired_at_ingest": sum(1 for r in records if r["expiry_status"] == "EXPIRED"),
    "records_no_expiry_date": sum(1 for r in records if r["expiry_status"] == "NO DATE"),
    "records_active": sum(1 for r in records if r["expiry_status"] == "ACTIVE"),
    "owner_decisions_distinct": len({norm(l["owner_decision"]) for l in landings if l["owner_decision"]}),
    "landings_with_owner_decision": sum(1 for l in landings if l["owner_decision"]),
    "record_ids": {"exists": rec_exists, "build": rec_build, "unused": rec_unused, "only_build": rec_only_build,
                   "label_only": rec_label_only, "working": rec_working},
}

# ---------------------------------------------------------------- verification block
vfail = [v for v in ver.values() if not v["verified"]]
verification = {
    "method": "whitespace-normalised exact substring; markdown: quote must start on the locator line; transcript: quote inside the named segment and t_start equal; pdf: quote on the locator page and file sha256 equal; max 30 words",
    "verified": len(ver) - len(vfail), "total": len(ver),
    "failures": vfail, "records": ver,
}

# ---------------------------------------------------------------- missing feeds + BUILD slots
feeds = {}
for l in landings:
    for x in l["numbers"]:
        if x["status"] != "FEED MISSING":
            continue
        f = feeds.setdefault(x["concept"], {"concept": x["concept"], "label": x["concept_label"], "records": [], "slots": [],
                                            "landings": 0, "raw_forms": [], "owner_facing": []})
        if l["record_id"] not in f["records"]:
            f["records"].append(l["record_id"])
        if l["slot"] not in f["slots"]:
            f["slots"].append(l["slot"])
        f["landings"] += 1
        if x["raw"] not in f["raw_forms"]:
            f["raw_forms"].append(x["raw"])
# feed discrepancy checks against the snapshot / active registry
checks = {
    "gold_real_yield": ("GOLD", "GOLD" in IND),
    "us30y": ("DGS30", "DGS30" in IND or "DGS30" in REG_TEXT),
    "implied_rate_path": ("DGS2", "DGS2" in IND or re.search(r"\bDGS2\b", REG_TEXT) is not None),
    "ecb_rate": ("ECB", any("ECB" in i for i in IND)),
    "semis_index": ("SOX/SMH", any(k in IND for k in ("SOX", "SMH")) or re.search(r"\b(SOX|SMH)\b", REG_TEXT) is not None),
    "stale_policy_rate": ("DFF.stale", IND["DFF"]["stale"]),
}
for cid, f in feeds.items():
    f["n_records"] = len(f["records"])
    if cid in checks:
        series, present = checks[cid]
        f["check"] = {"series": series, "present_in_snapshot_or_active_registry": bool(present),
                      "command": "membership test in snapshot indicators ids and configs/registry.yaml text"}
        if cid == "stale_policy_rate":
            f["check"]["note"] = "DFF.stale is True in the snapshot (claim confirmed)" if present else "DFF.stale is False (claim contradicted)"
        elif cid == "gold_real_yield":
            f["check"]["note"] = ("GOLD series IS in the snapshot (value %s, stale %s); route R1 says no gold series is wired. "
                                  "Only the real-yield series is absent." % (IND["GOLD"]["value"], IND["GOLD"]["stale"])) if present else "GOLD absent (claim confirmed)"
        elif present:
            f["check"]["note"] = f"{series} IS present: claim contradicted"
        else:
            f["check"]["note"] = f"{series} absent from snapshot and active registry (claim confirmed)"
missing_feeds = sorted(feeds.values(), key=lambda f: (-f["n_records"], -f["landings"], f["concept"]))

build_slots = {}
for l in landings:
    if l["status"] != "BUILD":
        continue
    b = build_slots.setdefault(l["slot"], {"slot": l["slot"], "group": l["slot_group"], "what": slots[l["slot"]]["what"],
                                           "records": [], "landings": 0, "owner_decisions": []})
    if l["record_id"] not in b["records"]:
        b["records"].append(l["record_id"])
    b["landings"] += 1
    if l["owner_decision"] and norm(l["owner_decision"]) not in b["owner_decisions"]:
        b["owner_decisions"].append(norm(l["owner_decision"]))
for b in build_slots.values():
    b["n_records"] = len(b["records"])
build_ranked = sorted(build_slots.values(), key=lambda b: (-b["n_records"], b["slot"]))

owner_dec = {}
for l in landings:
    if l["owner_decision"]:
        k = norm(l["owner_decision"])
        o = owner_dec.setdefault(k, {"decision": k, "records": [], "slots": []})
        if l["record_id"] not in o["records"]:
            o["records"].append(l["record_id"])
        if l["slot"] not in o["slots"]:
            o["slots"].append(l["slot"])
owner_ranked = sorted(owner_dec.values(), key=lambda o: (-len(o["records"]), o["decision"]))
for o in owner_ranked:
    o["n_records"] = len(o["records"])

proposed_slots = {}
for l in landings:
    pid = l.get("proposed_slot_id")
    if not pid:
        continue
    e = proposed_slots.setdefault(pid, {"slot": pid, "label": l["proposed_slot"], "group": slots[pid]["group"], "what": slots[pid]["what"],
                                        "status_today": slots[pid]["status_today"], "records": [], "types": Counter()})
    if l["record_id"] not in e["records"]:
        e["records"].append(l["record_id"])
        e["types"][rec_by_id[l["record_id"]]["type"]] += 1
proposed_ranked = sorted(proposed_slots.values(), key=lambda e: (-len(e["records"]), e["slot"]))
for e in proposed_ranked:
    e["n_records"] = len(e["records"])
    e["types"] = dict(e["types"])

# ---------------------------------------------------------------- views: dashboard (rates / growth / event)
nums_of = lambda rid: [x for l in by_rec[rid] for x in l["numbers"]]


def uniq(items, keyf):
    seen, out = set(), []
    for x in items:
        k = keyf(x)
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def pct(s):
    m = re.fullmatch(r"\s*(\d+(?:,\d+)?) Prozent\s*", s or "")
    return float(m.group(1).replace(",", ".")) if m else None


DIM = {"rates_path": "duration", "growth_recession": "growth"}


def sgn(x):
    return "negative" if x < 0 else ("positive" if x > 0 else "zero")


def dash_block(r):
    rid = r["id"]
    ns = nums_of(rid)
    res = uniq([x for x in ns if x["status"] == "RESOLVED"], lambda x: x["canonical"])
    miss = uniq([x for x in ns if x["status"] == "FEED MISSING"], lambda x: x["concept"])
    market = [x for x in res if x["kind"] == "indicator"]
    # collapse indicator fields per id for display
    mk = {}
    for x in market:
        mk.setdefault(x["id"], {"id": x["id"], "date": x["date"], "date_note": x["date_note"], "stale": x["stale"], "fields": {}})["fields"][x["field"]] = x["value"]
    ipos_mod = [x for x in res if x["kind"] == "module"]
    ipos_stance = [x for x in res if x["kind"] == "stance"]
    dim = DIM.get(r["highlight_type"])
    sign_check = None
    if dim and dim in STANCE and r["direction"] in ("up", "down"):
        # rates up (hike) -> short duration expected; rates down (cuts) -> long duration; growth down -> negative growth stance
        exp = (-1 if r["direction"] == "up" else 1) if dim == "duration" else (1 if r["direction"] == "up" else -1)
        got = STANCE[dim]
        agree = (exp < 0 and got < 0) or (exp > 0 and got > 0)
        sign_check = {"dimension": dim, "stance_value": got, "stance_sign": sgn(got),
                      "implied_sign_of_source_view": "negative" if exp < 0 else "positive", "agrees": agree,
                      "key": f"overall.stance_vector.{dim}", "rule": "sign comparison only, not a forecast"}
    elif dim and r["direction"] in ("neutral", "relative"):
        sign_check = {"dimension": dim, "stance_value": STANCE.get(dim), "stance_sign": sgn(STANCE[dim]) if dim in STANCE else None,
                      "implied_sign_of_source_view": None, "agrees": None, "key": f"overall.stance_vector.{dim}",
                      "rule": "source direction is neutral/relative: no sign comparison"}
    # source level vs market level (only a plain 'x,yz Prozent' level against exactly one indicator)
    level = None
    src_lvl = pct(r["magnitude"])
    if r["highlight_type"] == "rates_path" and src_lvl is not None:
        a1 = [x for l in by_rec[rid] if l["slot"] == "A1" for x in l["numbers"] if x["status"] == "RESOLVED" and x["field"] == "value"]
        if len(a1) == 1:
            mv = a1[0]["value"]
            level = {"source_level_pct": src_lvl, "indicator": a1[0]["id"], "snapshot_value": mv, "difference_pp": round(mv - src_lvl, 4),
                     "snapshot_date": SNAP_ASOF, "key": a1[0]["canonical"],
                     "note": "different dates (source said_on not stated); not like-for-like"}
    evs = [x for x in res if x["kind"] == "event" or x.get("canonical") == "events[].date"]
    nxt_events = []
    for x in evs:
        if x["kind"] == "event":
            c = next(c for c in CALSUM["events"] if c["name"] == x["id"])
            nxt_events.append({"name": x["id"], "snapshot_date": x["value"], "passed": x["passed"], "calendar_next_date": c["next_date"],
                               "days_since_last_passed": c.get("days_since_last_passed")})
        else:
            nxt_events.append({"name": "all snapshot events", "dates": x["value"], "key": x["canonical"]})
    if r["highlight_type"] in ("rates_path", "growth_recession") and not any(e["name"] == "FOMC decision" for e in nxt_events):
        c = next(c for c in CALSUM["events"] if c["name"] == "FOMC decision")
        nxt_events.append({"name": "FOMC decision", "snapshot_date": None, "passed": True, "calendar_next_date": c["next_date"],
                           "days_since_last_passed": c.get("days_since_last_passed"), "last_passed": c.get("last_passed"),
                           "from_calendar_only": True})
    if r["highlight_type"] in ("rates_path", "growth_recession"):
        c = next(c for c in CALSUM["events"] if c["name"] == "US CPI")
        nxt_events.append({"name": "US CPI", "snapshot_date": None, "passed": False, "calendar_next_date": c["next_date"],
                           "days_ahead": c["days_ahead"], "approximate": c["approximate"], "from_calendar_only": True})
    return {"record_id": rid, "type": r["highlight_type"], "route": r["route"], "entity": r["entity"], "direction": r["direction"],
            "magnitude": r["magnitude"], "horizon": r["horizon"], "condition": r["condition"], "stated_confidence": r["stated_confidence"],
            "said_on": r["said_on"], "expiry_status": r["expiry_status"], "expires_at": r["expires_at"],
            "days_to_expiry": r["days_to_expiry"], "verified": r["verification"]["verified"], "quote": r["quote"],
            "market": list(mk.values()), "market_missing": [{"concept": m["concept"], "label": m["concept_label"]} for m in miss],
            "ipos_modules": [{"module": x["id"], "field": x["field"], "value": x["value"], "key": x["canonical"]} for x in ipos_mod],
            "ipos_stance": [{"dimension": x["id"], "value": x["value"], "key": x["canonical"]} for x in ipos_stance],
            "sign_check": sign_check, "level_compare": level, "next_events": nxt_events}


DASH_TYPES = ("rates_path", "growth_recession", "dated_risk_event")
dash_blocks = {r["id"]: dash_block(r) for r in records if r["highlight_type"] in DASH_TYPES}
# conflict groups: declared by entity family (documented in AGG.md); order R1, R2, R3 inside a group
GROUPS = [
    ("policy_path", "Policy-rate path: hike vs no hike vs cuts", lambda r: r["highlight_type"] == "rates_path" and any(k in r["entity"].upper() for k in ("FED", "ECB", "POLICY"))),
    ("long_yields_curve", "Long yields and the curve: rising yields vs flattening curve as recession signal",
     lambda r: (r["highlight_type"] == "rates_path" and r["entity"] == "US") or r["highlight_type"] == "growth_recession"),
    ("events", "Dated risk events", lambda r: r["highlight_type"] == "dated_risk_event"),
]
conflict_groups = []
assigned = set()
for gid, title, pred in GROUPS:
    members = [r for r in records if r["id"] in dash_blocks and pred(r) and r["id"] not in assigned]
    assigned.update(r["id"] for r in members)
    dirs = Counter(r["direction"] for r in members)
    routes = sorted({r["route"] for r in members})
    conflict_groups.append({
        "id": gid, "title": title, "record_ids": [r["id"] for r in sorted(members, key=lambda x: x["id"])],
        "routes": routes, "directions": dict(dirs), "n_directions": len(dirs),
        "is_conflict": len({d for d in dirs if d in ("up", "down", "neutral")}) > 1 and len(routes) > 1,
        "expired_members": [r["id"] for r in members if r["expiry_status"] == "EXPIRED"],
    })
unassigned_dash = [i for i in dash_blocks if i not in assigned]

# ---------------------------------------------------------------- views: portfolio (Machine B)
alloc = {a["sector_id"]: a for a in snap["macro_portfolio_decision"]["sector_allocations"]}
gate = snap["macro_portfolio_decision"]["gating"]
portfolio = []
for r in records:
    if r["highlight_type"] not in ("sector_call", "single_name_idea", "fx_commodity"):
        continue
    ent = r["entity"].upper()
    cl = next((sid for sid in alloc if sid in ent), None)
    a = alloc.get(cl)
    ls = by_rec[r["id"]]
    b_land = [l for l in ls if l["slot_group"] == "Machine B"]
    other = [l for l in ls if l["slot_group"] != "Machine B"]
    portfolio.append({
        "record_id": r["id"], "route": r["route"], "type": r["highlight_type"], "entity": r["entity"], "direction": r["direction"],
        "magnitude": r["magnitude"], "expiry_status": r["expiry_status"], "expires_at": r["expires_at"],
        "cluster": ({"sector_id": cl, "headwind_tailwind": a["headwind_tailwind"], "macro_tilt_multiplier": a["macro_tilt_multiplier"],
                     "active_register_items": len(a["active_register_items"]), "rationale": a["rationale"],
                     "key": f"macro_portfolio_decision.sector_allocations[{cl}]"} if a else None),
        "machine_b_landings": [{"slot": l["slot"], "status": l["status"], "lands_as": l["lands_as"], "next_reader": l["next_reader"],
                                "owner_decision": l["owner_decision"], "numbers": [x["raw"] for x in l["numbers"]]} for l in b_land],
        "machine_a_report_landings": [{"slot": l["slot"], "status": l["status"]} for l in other],
        "proposed_build_slots": sorted({l["slot"] for l in ls if l["status"] == "BUILD"}),
        "owner_decisions": sorted({norm(l["owner_decision"]) for l in ls if l["owner_decision"]}),
    })
portfolio_gate = {k: gate[k] for k in ("active_open_actions_count", "register_action_gate", "regime_gate", "risk_scaler", "confidence_gate",
                                      "confidence_value", "allow_adds", "allow_sells", "allow_trims", "active_contradictions_count")}
portfolio_gate["key"] = "macro_portfolio_decision.gating"
portfolio_gate["clusters_in_snapshot"] = len(alloc)
portfolio_gate["clusters_with_active_register_items"] = sum(1 for a in alloc.values() if a["active_register_items"])

# ---------------------------------------------------------------- flow (edges for the diagram)
src_type = Counter((r["route"], r["type"]) for r in records)
type_slot = defaultdict(int)
for l in landings:
    type_slot[(rec_by_id[l["record_id"]]["type"], l["slot"], l["status"])] += 1
flow = {
    "source_type": [{"route": a, "type": b, "n": n} for (a, b), n in sorted(src_type.items())],
    "type_slot_status": [{"type": a, "slot": b, "status": c, "n": n} for (a, b, c), n in sorted(type_slot.items())],
    "group_status": counts["landings_by_group_status"],
}

# ---------------------------------------------------------------- views: instruments (one row per instrument)
INSTR_TYPES = {"single_name_idea", "fx_commodity", "chart_levels", "position_setup", "analyst_rating", "corporate_event"}
GROUP_ORDER = ["HELD", "MAPPED_NOT_IN_EXPORT", "CANDIDATE", "UNIVERSE", "INDEX_COMMODITY_FX", "UNRESOLVED", "NOT RESOLVED YET"]


def norm_group(g):
    g = re.sub(r"[^A-Z]+", "_", str(g).upper()).strip("_")
    if g.startswith(("INDEX", "COMMODITY", "FX", "CRYPTO")):
        return "INDEX_COMMODITY_FX"
    return g if g in ("HELD", "CANDIDATE", "UNIVERSE", "UNRESOLVED") else (g or "UNRESOLVED")


def load_resolved():
    """resolved.json per records folder (written by ipos/research/resolve.py). Returns {route: {casefold name: group}}."""
    res = {}
    for route, folder in zip(ROUTES, FOLDERS):
        rp_ = folder / "resolved.json"
        if not rp_.is_file():
            continue
        try:
            d = json.loads(rp_.read_text(encoding="utf-8"))
        except ValueError:
            warnings.append(f"{route}: resolved.json is not valid JSON; ignored")
            continue
        items = d.get("instruments", d) if isinstance(d, dict) else d
        if isinstance(items, dict):
            items = [{"name": k, **(v if isinstance(v, dict) else {"group": v})} for k, v in items.items()]
        m = {}
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            grp = it.get("group") or it.get("class") or it.get("status") or it.get("bucket")
            if grp is None:
                continue
            for nm in [it.get(k) for k in ("name", "canonical", "as_printed", "entity")] + list(it.get("aliases") or []):
                if isinstance(nm, str) and nm.strip():
                    m[nm.strip().casefold()] = {"group": norm_group(grp), "canonical": it.get("canonical"), "ticker": it.get("ticker")}
            for rid_ in it.get("record_ids") or []:
                m.setdefault("#" + str(rid_), {"group": norm_group(grp), "canonical": it.get("canonical"), "ticker": it.get("ticker")})
        res[route] = m
    return res


RESOLVED = load_resolved()
KNOWN = {r_: {i["name"].casefold(): (i["name"], i.get("kind")) for i in (chunks_of[r_] or {}).get("instruments", [])} for r_ in ROUTES}


def record_instruments(r):
    """Instrument names a record is about: the instrument field, else entity names found in chunks.json, else the entity of an instrument-typed record."""
    known = KNOWN[r["route"]]
    ins = r.get("instrument")
    if isinstance(ins, dict) and isinstance(ins.get("name"), str):
        names = [ins["name"]]
    else:
        ent = r["entity"]
        if ent.casefold() in known:
            names = [ent]
        else:
            toks = [t.strip() for t in re.split(r",|/| and ", ent)]
            names = [t for t in toks if t.casefold() in known]
            if not names and r["type"] in INSTR_TYPES:
                names = [ent]
    out = []
    for nm in names:
        out.append(known[nm.casefold()] if nm.casefold() in known else (nm, None))
    return out


inst_rows = {}
for r in records:
    for nm, kind in record_instruments(r):
        key = nm.casefold()
        row = inst_rows.setdefault(key, {"name": nm, "kind": kind, "routes": [], "records": []})
        if row["kind"] is None and kind:
            row["kind"] = kind
        if r["route"] not in row["routes"]:
            row["routes"].append(r["route"])
        loc = r["locator"]
        row["records"].append({
            "id": r["id"], "route": r["route"], "type": r["type"], "type_fit": r["type_fit"], "direction": r["direction"],
            "claim_by": r.get("claim_by"), "said_on": r["said_on"], "expires_at": r["expires_at"], "expiry_status": r["expiry_status"],
            "days_to_expiry": r["days_to_expiry"], "quote": r["quote"], "path": loc["path"], "page": loc.get("page"),
            "verified": r["verification"]["verified"], "levels": r["levels"], "has_certificate_levels": r["has_certificate_levels"],
            "ids_as_printed": (r["instrument"] or {}).get("ids_as_printed") if isinstance(r.get("instrument"), dict) else None,
            "magnitude": r["magnitude"], "why_it_matters": r["why_it_matters"]})
inst_list = []
for key, row in inst_rows.items():
    recs_ = row["records"]
    grp, canon, ticker = "NOT RESOLVED YET", None, None
    if any(rt in RESOLVED for rt in row["routes"]):
        hit = next((RESOLVED[rt][key] for rt in row["routes"] if rt in RESOLVED and key in RESOLVED[rt]), None)
        if hit is None:
            hit = next((RESOLVED[x["route"]]["#" + x["id"]] for x in recs_ if x["route"] in RESOLVED and "#" + x["id"] in RESOLVED[x["route"]]), None)
        grp = hit["group"] if hit else "UNRESOLVED"
        canon, ticker = (hit or {}).get("canonical"), (hit or {}).get("ticker")
    by_role = defaultdict(list)
    for x in recs_:
        for lv in x["levels"]:
            by_role[lv["role"]].append({"record_id": x["id"], "kind": lv["kind"], "value_text": lv["value_text"], "unit": lv["unit"],
                                        "basis": lv["basis"], "certificate": lv["certificate"]})
    ids = {}
    for x in recs_:
        for k, v in (x["ids_as_printed"] or {}).items():
            for y in (v if isinstance(v, list) else [v]):
                if y and y not in ids.setdefault(k, []):
                    ids[k].append(y)
    row.update({
        "group": grp, "canonical": canon, "ticker": ticker, "n_records": len(recs_),
        "types": dict(Counter(x["type"] for x in recs_)), "directions": dict(Counter(x["direction"] for x in recs_)),
        "levels_by_role": {k: v for k, v in by_role.items()}, "n_levels": sum(len(v) for v in by_role.values()),
        "has_certificate_levels": any(x["has_certificate_levels"] for x in recs_),
        "claim_by": sorted({x["claim_by"] for x in recs_ if x.get("claim_by")}), "ids_as_printed": ids,
        "mixed_directions": len({d for d in (x["direction"] for x in recs_) if d in ("up", "down")}) > 1})
    inst_list.append(row)
inst_list.sort(key=lambda x: (GROUP_ORDER.index(x["group"]) if x["group"] in GROUP_ORDER else 9, -x["n_records"], x["name"].casefold()))
in_view = {x["id"] for row in inst_list for x in row["records"]}
instruments_view = {
    "rows": inst_list, "n_instruments": len(inst_list),
    "n_records_in_view": len(in_view), "n_records_not_instrument": len(records) - len(in_view),
    "not_instrument_by_type": dict(Counter(r["type"] for r in records if r["id"] not in in_view)),
    "groups": dict(Counter(x["group"] for x in inst_list)),
    "resolved_files": sorted(str((f / "resolved.json").relative_to(ROOT)) if (f / "resolved.json").is_relative_to(ROOT) else str(f / "resolved.json")
                             for rt, f in zip(ROUTES, FOLDERS) if rt in RESOLVED),
    "resolved_routes": sorted(RESOLVED),
    "rule": "one row per instrument named by a record (field instrument, or entity found among the instruments of the folder's chunks.json, or the entity of a single-name, FX/commodity, chart, setup, rating or event record)",
}

# ---------------------------------------------------------------- bottom line (code-built, numbers separately in counts)
out = {
    "meta": {"today": TODAY.isoformat(), "snapshot_as_of": SNAP_ASOF, "snapshot_age_days": (TODAY - date.fromisoformat(SNAP_ASOF)).days,
             "contract": "orchestration/machine-c-runs/CONTRACT.md", "snapshot": SNAP.relative_to(ROOT).as_posix() if SNAP.is_relative_to(ROOT) else str(SNAP),
             "calendar": "configs/calendar.yaml", "generator": "runs-out/AGG/aggregate.py", "label_slots": sorted(LABEL_SLOTS),
             "contract_format_version": CONTRACT_VERSION,
             "built_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "folders": ROUTES},
    "history": HISTORY,
    "routes": {r: {**SOURCE_LABEL[r], "n_records": counts["records_by_route"][r], "n_landings": counts["landings_by_route"][r]} for r in ROUTES},
    "counts": counts,
    "validation": {"errors": errors, "warnings": warnings, "n_errors": len(errors), "n_warnings": len(warnings)},
    "verification": verification,
    "slots": {s: slots[s] for s in slots}, "used_slots": used_slots,
    "records": records,
    "landings": landings,
    "resolved_numbers": resolved,
    "calendar": CALSUM,
    "missing": {"feeds": missing_feeds, "build_slots": build_ranked, "owner_decisions": owner_ranked, "proposed_slots": proposed_ranked},
    "views": {"dashboard": {"blocks": dash_blocks, "groups": conflict_groups, "unassigned": unassigned_dash,
                            "stance_vector": STANCE, "regime": snap["regime"]["label"], "risk_budget": snap["overall"]["risk_budget"]},
              "portfolio": {"rows": portfolio, "gate": portfolio_gate, "multiplier_rule": "OPEN ACTION multiplies one cluster tilt by 0.80 (contract slot B2)"},
              "instruments": instruments_view},
    "flow": flow,
}
OUTDIR.mkdir(parents=True, exist_ok=True)
(OUTDIR / "aggregate.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

c = counts
print(f"records {c['records_total']} from {c['sources_total']} sources; landings {c['landings_total']}; slots used {c['slots_used']}")
print("records by type:", {k: v for k, v in c["records_by_type"].items() if v})
print("type fit:", c["records_by_type_fit"], "format versions:", c["records_by_format_version"])
print(f"levels {c['levels_total']} in {c['records_with_levels']} records (certificate {c['levels_certificate']}); by role {c['levels_by_role']}")
print(f"instrument view: {instruments_view['n_instruments']} instruments, {instruments_view['n_records_in_view']} records; groups {instruments_view['groups']}")
print("records by route:", c["records_by_route"])
print("landings by slot:", c["landings_by_slot"])
print("landings by consumer:", c["landings_by_consumer"])
print("landings by status:", c["landings_by_status"])
print("records with EXISTS/working/label-only/BUILD/only-BUILD:", c["records_with_exists_landing"], c["records_with_working_landing_beyond_label"],
      c["records_only_label_landing"], c["records_with_build_landing"], c["records_with_no_exists_landing"])
print(f"verified {verification['verified']}/{verification['total']}; validation errors {len(errors)}, warnings {len(warnings)}")
for e in errors:
    print("ERROR", e)
for v in vfail:
    print("NOT VERIFIED", v["id"], v["detail"])
print("expired at ingest:", c["records_expired_at_ingest"], "no date:", c["records_no_expiry_date"], "active:", c["records_active"])
print("missing feeds:", [(f["concept"], f["n_records"]) for f in missing_feeds])
sys.exit(1 if errors else 0)
