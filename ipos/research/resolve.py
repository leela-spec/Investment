"""Instrument resolver for research records (Machine C, build #2).

Maps the `instrument` block and `entity` text of a highlight record to one class:

  HELD            a REAL position in the latest broker exports (ipos.etl.portfolio_csv.load_positions: both brokers, PDF
                  included); joined by WKN/ISIN first, then normalised name
  MAPPED_NOT_IN_EXPORT   the instrument is a line of portfolio_mapping.yaml (or flagged in_holdings in the alert universe)
                  but has no position in the latest export: shown as "in mapping, not in latest export (<date>)", never
                  as HELD and never as CANDIDATE
  UNIVERSE        in configs/alert_universe.yaml, not held
  INDEX/COMMODITY/FX/CRYPTO   known market series; `series` = Machine A registry id, or None when the registry has none
  SECTOR          a sector cluster of portfolio_mapping.yaml
  NOT_INSTRUMENT  macro / event / aggregate entity (reason says which)
  CANDIDATE       a single stock named in an `instrument` block, not held, not in the universe
  UNRESOLVED      anything else, with the reason. Ambiguous or conflicting ids/names are always UNRESOLVED.

Join order for stocks: printed underlying id (WKN/ISIN) first, then the curated alias file, then normalised name.
Certificate ids (`wkn_schein`, `isin` of a product) never identify the stock; they are only checked against
holdings and reported as `vehicle_match`. Code only: no network, no LLM, read-only on every input.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import datetime as dt
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
MAPPING_PATH = REPO_ROOT / "configs" / "portfolio_mapping.yaml"
UNIVERSE_PATH = REPO_ROOT / "configs" / "alert_universe.yaml"
REGISTRY_PATH = REPO_ROOT / "configs" / "registry.yaml"
ALIAS_PATH = REPO_ROOT / "configs" / "instrument_aliases.yaml"
INBOX = REPO_ROOT / "data" / "inbox"

_DROP = {"inc", "corp", "corporation", "ag", "se", "sa", "nv", "plc", "ltd", "limited", "holdings", "holding", "group",
         "co", "company", "kgaa", "technologies", "technology", "tech", "the", "adr", "ord", "registered", "shares",
         "dl", "new", "cvr", "etf", "etc", "etp"}
_WKN_RE = re.compile(r"^[A-Z0-9]{6}$")
_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def norm_name(text: str) -> str:
    """Lowercase ASCII tokens without parentheses, punctuation and legal-form words."""
    t = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"\([^)]*\)", " ", t)
    t = t.replace("&", " and ")
    toks = [w for w in re.split(r"[^a-z0-9]+", t) if w and w not in _DROP]
    return " ".join(toks)


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def read_export_rows(path: Path) -> list[dict[str, str]]:
    """Rows with isin / wkn / name from one broker CSV (finanzen.net Zero or Smartbroker); [] when not recognised."""
    try:
        text = _read_text(path)
    except OSError:
        return []
    head = text.splitlines()[0] if text else ""
    delim = ";" if head.count(";") > head.count(",") else ","
    rdr = csv.DictReader(io.StringIO(text), delimiter=delim)
    cols = {str(c).strip().strip('"').lower(): c for c in (rdr.fieldnames or [])}
    c_isin, c_wkn = cols.get("isin"), cols.get("wkn")
    c_name = cols.get("name") or cols.get("name 1")
    if not (c_isin and c_name):
        return []
    out = []
    for row in rdr:
        isin = (row.get(c_isin) or "").strip().upper()
        if not _ISIN_RE.match(isin):
            continue
        out.append({"isin": isin, "wkn": (row.get(c_wkn) or "").strip().upper() if c_wkn else "",
                    "name": (row.get(c_name) or "").strip()})
    return out


@dataclass
class Sources:
    """Everything the resolver reads, as plain data (tests build this directly)."""

    held_isins: set[str] = field(default_factory=set)       # ISINs with a real position (quantity > 0) in the latest exports
    mapped_isins: set[str] = field(default_factory=set)     # ISINs that are lines of portfolio_mapping.yaml
    holdings_as_of: Optional[str] = None                    # latest export date (ISO), None when no export was read
    holdings_files: list[dict[str, Any]] = field(default_factory=list)   # [{"file", "date"}]
    isin_name: dict[str, str] = field(default_factory=dict)      # ISIN -> display name
    isin_sector: dict[str, str] = field(default_factory=dict)    # ISIN -> sector cluster
    isin_module: dict[str, str] = field(default_factory=dict)    # ISIN -> module
    wkn_isin: dict[str, str] = field(default_factory=dict)       # WKN -> ISIN
    isin_wkn: dict[str, str] = field(default_factory=dict)       # ISIN -> WKN
    name_isins: dict[str, set[str]] = field(default_factory=dict)  # normalised name -> ISINs
    universe: list[dict[str, Any]] = field(default_factory=list)   # {symbol,name,in_holdings,skipped}
    yahoo_isin: dict[str, str] = field(default_factory=dict)     # yahoo symbol (alias file) -> ISIN
    sector_keys: set[str] = field(default_factory=set)
    registry: dict[str, str] = field(default_factory=dict)       # series_id -> yahoo locator or ""
    series_alias: dict[str, dict[str, Any]] = field(default_factory=dict)  # norm entity -> alias row
    non_instruments: dict[str, str] = field(default_factory=dict)  # norm entity -> category
    ambiguous: dict[str, list[str]] = field(default_factory=dict)  # norm entity -> candidate readings

    # -- builders --------------------------------------------------------------------------------------------
    def add_identity(self, isin: str, name: str = "", wkn: str = "") -> None:
        isin = isin.upper()
        if name:
            self.isin_name.setdefault(isin, name)
            n = norm_name(name)
            if n:
                self.name_isins.setdefault(n, set()).add(isin)
        if wkn:
            self.wkn_isin.setdefault(wkn.upper(), isin)
            self.isin_wkn.setdefault(isin, wkn.upper())


def _yaml(path: Path) -> dict[str, Any]:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    except (OSError, yaml.YAMLError):
        return {}


_DATE_DMY = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_DATE_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def export_date(path: Path) -> Optional[dt.date]:
    """Date of one broker export: dd.mm.yyyy or yyyy-mm-dd in the file name, else the file's modification date."""
    name = Path(path).name
    try:
        m = _DATE_DMY.search(name)
        if m:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        m = _DATE_ISO.search(name)
        if m:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return dt.date.fromtimestamp(Path(path).stat().st_mtime)
    except (ValueError, OSError):
        return None


def load_holdings_positions(inbox: Path) -> tuple[set[str], Optional[str], list[dict[str, Any]]]:
    """Real positions from ipos.etl.portfolio_csv.load_positions (every broker export in the inbox, PDF included).
    Returns (ISINs with quantity > 0, latest export date ISO or None, [{"file", "date"}])."""
    try:
        from ipos.etl import portfolio_csv as pc
        files = pc.all_portfolio_files(Path(inbox))
        df = pc.load_positions(inbox=Path(inbox)) if files else None
    except Exception:  # unreadable export: no positions, never a guessed holding
        return set(), None, []
    info = [{"file": f.name, "date": (export_date(f).isoformat() if export_date(f) else None)} for f in files]
    dates = [i["date"] for i in info if i["date"]]
    if df is None or df.empty:
        return set(), (max(dates) if dates else None), info
    held = {str(r["instrument"]).upper() for _, r in df.iterrows() if float(r["quantity"]) > 0}
    return held, (max(dates) if dates else None), info


def load_sources(
    mapping_path: Path = MAPPING_PATH,
    universe_path: Path = UNIVERSE_PATH,
    registry_path: Path = REGISTRY_PATH,
    alias_path: Path = ALIAS_PATH,
    inbox: Optional[Path] = INBOX,
) -> Sources:
    s = Sources()
    m = _yaml(mapping_path)
    names = m.get("instrument_names") or {}
    for isin, mod in (m.get("mappings") or {}).items():
        s.mapped_isins.add(str(isin).upper())
        s.isin_module[str(isin).upper()] = str(mod)
    for isin, nm in names.items():
        s.add_identity(str(isin), str(nm))
    s.isin_sector = {str(k).upper(): str(v) for k, v in (m.get("sectors") or {}).items()}
    s.sector_keys = set((m.get("sector_definitions") or {}).keys())

    if inbox is not None and Path(inbox).is_dir():
        for p in sorted(Path(inbox).rglob("*.csv")):
            for r in read_export_rows(p):              # identity only (WKN <-> ISIN <-> name); archived exports included
                s.add_identity(r["isin"], r["name"], r["wkn"])
        s.held_isins, s.holdings_as_of, s.holdings_files = load_holdings_positions(Path(inbox))

    for e in (_yaml(universe_path).get("universe") or []):
        s.universe.append({"symbol": e.get("symbol"), "name": e.get("name", ""), "in_holdings": bool(e.get("in_holdings")),
                           "skipped": bool(e.get("needs_owner_check"))})

    for ind in (_yaml(registry_path).get("indicators") or []):
        loc = ""
        for src in ind.get("sources") or []:
            if src.get("type") == "yahoo":
                loc = src.get("locator", "")
        s.registry[str(ind.get("series_id"))] = loc

    a = _yaml(alias_path)
    for row in a.get("instruments") or []:
        isin = str(row.get("isin") or "").upper()
        if not isin:
            continue
        s.add_identity(isin, str(row.get("name") or ""), str(row.get("wkn") or ""))
        for extra in row.get("names") or []:
            s.name_isins.setdefault(norm_name(extra), set()).add(isin)
        if row.get("yahoo"):
            s.yahoo_isin[str(row["yahoo"])] = isin
    for ent, row in (a.get("series") or {}).items():
        s.series_alias[norm_name(ent)] = {"entity": ent, **row}
    for cat, items in (a.get("non_instruments") or {}).items():
        for ent in items or []:
            s.non_instruments[norm_name(ent)] = cat
    for ent, readings in (a.get("ambiguous") or {}).items():
        s.ambiguous[norm_name(ent)] = list(readings)
    return s


@dataclass
class Resolution:
    cls: str
    method: str = ""
    reason: str = ""
    matched: dict[str, Any] = field(default_factory=dict)
    vehicle_match: Optional[str] = None
    also_via: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"class": self.cls, "method": self.method}
        if self.reason:
            d["reason"] = self.reason
        if self.matched:
            d["matched"] = self.matched
        if self.vehicle_match:
            d["vehicle_match"] = self.vehicle_match
        if self.also_via:
            d["also_via"] = self.also_via
        return d


class Resolver:
    def __init__(self, sources: Sources):
        self.s = sources
        self._universe_by_name: dict[str, list[dict[str, Any]]] = {}
        for u in sources.universe:
            self._universe_by_name.setdefault(norm_name(u["name"]), []).append(u)
        self._yahoo_by_isin = {v: k for k, v in sources.yahoo_isin.items()}

    # -- helpers ---------------------------------------------------------------------------------------------
    def _universe_for(self, isin: Optional[str], name: str) -> Optional[dict[str, Any]]:
        if isin and isin in self._yahoo_by_isin:
            sym = self._yahoo_by_isin[isin]
            for u in self.s.universe:
                if u["symbol"] == sym:
                    return u
        hits = self._universe_by_name.get(norm_name(name), [])
        return hits[0] if len(hits) == 1 else None

    def _not_in_export(self) -> str:
        return "in mapping, not in latest export" + (f" ({self.s.holdings_as_of})" if self.s.holdings_as_of else "")

    def _also_via(self, name: str, exclude: Optional[str]) -> list[str]:
        n = norm_name(name).split()
        if not n:
            return []
        out = []
        for isin, nm in self.s.isin_name.items():
            if isin == exclude:
                continue
            toks = norm_name(nm).split()
            if toks != n and any(toks[i:i + len(n)] == n for i in range(len(toks) - len(n) + 1)):
                out.append(f"{nm} ({isin})")
        return sorted(out)

    def _matched_holding(self, isin: str, universe: Optional[dict[str, Any]]) -> dict[str, Any]:
        d = {"isin": isin, "wkn": self.s.isin_wkn.get(isin), "name": self.s.isin_name.get(isin),
             "sector": self.s.isin_sector.get(isin), "module": self.s.isin_module.get(isin)}
        if universe:
            d.update({"universe_symbol": universe["symbol"], "universe_skipped": universe["skipped"]})
        return d

    def _vehicle(self, ids: dict[str, Any]) -> Optional[str]:
        cand = [str(x).upper() for x in (ids.get("wkn_schein") or [])]
        if ids.get("isin"):
            cand.append(str(ids["isin"]).upper())
        for c in cand:
            isin = c if _ISIN_RE.match(c) else self.s.wkn_isin.get(c)
            if isin and isin in self.s.held_isins:
                return f"{c} is held ({self.s.isin_name.get(isin, isin)})"
        return None

    # -- stock path ------------------------------------------------------------------------------------------
    def _stock(self, name: str, ids: dict[str, Any]) -> Resolution:
        underlying = [str(ids[k]).upper() for k in ("wkn_aktie", "basiswert") if ids.get(k)]
        wkns = [u for u in underlying if _WKN_RE.match(u)]
        id_isins = {self.s.wkn_isin[w] for w in wkns if w in self.s.wkn_isin}
        id_isins |= {u for u in underlying if _ISIN_RE.match(u)}
        name_isins = set(self.s.name_isins.get(norm_name(name), set()))
        veh = self._vehicle(ids)

        method, isin = "", None
        if len(id_isins) > 1:
            return Resolution("UNRESOLVED", reason=f"ambiguous: printed ids map to {len(id_isins)} instruments {sorted(id_isins)}")
        if id_isins:
            isin = next(iter(id_isins))
            if name_isins and isin not in name_isins:
                return Resolution("UNRESOLVED", reason=f"conflict: printed id gives {isin} ({self.s.isin_name.get(isin)}), "
                                  f"name '{name}' gives {sorted(name_isins)}")
            method = "isin_join" if any(_ISIN_RE.match(u) for u in underlying) else "wkn_join"
        elif name_isins:
            if len(name_isins) > 1:
                return Resolution("UNRESOLVED", reason=f"ambiguous: name '{name}' matches {sorted(name_isins)}")
            isin, method = next(iter(name_isins)), "name_join"

        uni = self._universe_for(isin, name)
        if isin and isin in self.s.held_isins:
            return Resolution("HELD", method, matched=self._matched_holding(isin, uni), vehicle_match=veh,
                              also_via=self._also_via(name, isin))
        if isin and isin in self.s.mapped_isins:
            return Resolution("MAPPED_NOT_IN_EXPORT", method, reason=self._not_in_export(),
                              matched={**self._matched_holding(isin, uni), "holdings_as_of": self.s.holdings_as_of},
                              vehicle_match=veh, also_via=self._also_via(name, isin))
        if uni and uni["in_holdings"]:
            return Resolution("MAPPED_NOT_IN_EXPORT", "universe_flag", reason=self._not_in_export() + " (alert-universe in_holdings flag)",
                              matched={"name": uni["name"], "universe_symbol": uni["symbol"], "universe_skipped": uni["skipped"],
                                       "holdings_as_of": self.s.holdings_as_of}, vehicle_match=veh)
        if uni:
            return Resolution("UNIVERSE", method or "universe_name", matched=self._matched_holding(isin, uni) if isin else
                              {"name": uni["name"], "universe_symbol": uni["symbol"], "universe_skipped": uni["skipped"]},
                              vehicle_match=veh)
        matched: dict[str, Any] = {"name": name, "ids_as_printed": ids}
        if isin:
            matched["isin"] = isin
        conf = "id_printed" if underlying else "name_only"
        return Resolution("CANDIDATE", method or "instrument_block", reason=f"not held, not in universe ({conf})",
                          matched=matched, vehicle_match=veh, also_via=self._also_via(name, isin))

    # -- entity-text path ------------------------------------------------------------------------------------
    def _entity_part(self, part: str) -> Resolution:
        n = norm_name(part)
        if not n:
            return Resolution("UNRESOLVED", reason="empty entity")
        if n in self.s.series_alias:
            a = self.s.series_alias[n]
            sid = a.get("series")
            if sid is not None and sid not in self.s.registry:
                return Resolution(a["cls"], "alias_series", reason=f"alias names series {sid} that registry.yaml lacks",
                                  matched={"series": None})
            m: dict[str, Any] = {"series": sid}
            if sid:
                loc = self.s.registry.get(sid, "")
                uni = next((u for u in self.s.universe if loc and u["symbol"] == loc), None)
                if uni:
                    m["universe_symbol"] = uni["symbol"]
            return Resolution(a["cls"], "alias_series", reason=a.get("note", ""), matched=m)
        if n in self.s.ambiguous:
            return Resolution("UNRESOLVED", reason=f"ambiguous: '{part.strip()}' could be " + " or ".join(self.s.ambiguous[n]))
        if n in self.s.non_instruments:
            return Resolution("NOT_INSTRUMENT", "alias_non_instrument", reason=self.s.non_instruments[n])
        key = part.strip().upper().replace(" ", "_")
        if key in self.s.sector_keys:
            return Resolution("SECTOR", "sector_key", matched={"sector": key})
        if n in self.s.name_isins or n in self._universe_by_name:
            return self._stock(part, {})
        return Resolution("UNRESOLVED", reason=f"entity '{part}' matches no holding, universe entry, series, sector or alias")

    def _entity(self, entity: str) -> Resolution:
        whole = self._entity_part(entity)
        if whole.cls != "UNRESOLVED" or "," not in entity:
            return whole
        if "(" in entity:
            return Resolution("UNRESOLVED", reason="multi-name phrase without one instrument block per name")
        parts = [p for p in (x.strip() for x in entity.split(",")) if p]
        subs = [self._entity_part(p) for p in parts]
        bad = [(p, r) for p, r in zip(parts, subs) if r.cls == "UNRESOLVED"]
        if bad:
            return Resolution("UNRESOLVED", reason="; ".join(f"'{p}': {r.reason}" for p, r in bad[:3]))
        classes = {r.cls for r in subs}
        if len(classes) == 1 and classes <= {"INDEX", "COMMODITY", "FX", "CRYPTO"}:
            return Resolution(classes.pop(), "alias_series",
                              matched={"series": [r.matched.get("series") for r in subs], "parts": parts})
        return Resolution("UNRESOLVED", reason=f"mixed entity parts: {[r.cls for r in subs]}")

    # -- public ----------------------------------------------------------------------------------------------
    def resolve(self, instrument: Optional[dict[str, Any]], entity: str = "", highlight_type: str = "") -> Resolution:
        iname = str((instrument or {}).get("name") or "").strip()
        if iname and (norm_name(iname) in self.s.series_alias or norm_name(iname) in self.s.non_instruments):
            return self._entity(iname)  # e.g. Bitcoin carries an instrument block but is a market series, not a stock
        if instrument and iname:
            return self._stock(str(instrument["name"]).strip(), dict(instrument.get("ids_as_printed") or {}))
        if not str(entity or "").strip():
            return Resolution("UNRESOLVED", reason="no instrument block and no entity text")
        r = self._entity(entity)
        if r.cls == "UNRESOLVED" and highlight_type == "dated_risk_event":
            r.reason += " (record is a dated event with no instrument block)"
        return r

    def resolve_record(self, rec: dict[str, Any]) -> dict[str, Any]:
        res = self.resolve(rec.get("instrument"), rec.get("entity", ""), rec.get("highlight_type", ""))
        iname = str((rec.get("instrument") or {}).get("name") or "")
        if res.cls == "CANDIDATE" and norm_name(rec.get("entity", "")) != norm_name(iname):
            res.reason += f"; record entity is a multi-name phrase, only '{iname}' has an instrument block"
        return {"record_id": rec.get("id"), "entity": rec.get("entity"), **res.to_dict()}


_GROUP = {"HELD": "HELD", "MAPPED_NOT_IN_EXPORT": "MAPPED_NOT_IN_EXPORT", "CANDIDATE": "CANDIDATE", "UNRESOLVED": "UNRESOLVED", "UNIVERSE": "UNIVERSE",
          "INDEX": "INDEX_COMMODITY_FX", "COMMODITY": "INDEX_COMMODITY_FX", "FX": "INDEX_COMMODITY_FX",
          "CRYPTO": "INDEX_COMMODITY_FX"}


def group_instruments(records: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One entry per distinct printed name (instrument.name, else entity) for the page reader.
    SECTOR and NOT_INSTRUMENT rows are not instruments and stay only in `records`."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for rec, row in zip(records, rows):
        group = _GROUP.get(row["class"])
        if not group:
            continue
        name = str((rec.get("instrument") or {}).get("name") or rec.get("entity") or "").strip()
        m = row.get("matched") or {}
        series = m.get("series")
        e = out.setdefault((name, group), {
            "name": name, "group": group, "class": row["class"], "canonical": m.get("name") or name,
            "ticker": m.get("universe_symbol"), "isin": m.get("isin"), "series": series,
            "method": row.get("method"), "reason": row.get("reason", ""), "record_ids": []})
        e["record_ids"].append(row["record_id"])
    return list(out.values())


def resolve_records(records: Iterable[dict[str, Any]], resolver: Optional[Resolver] = None) -> dict[str, Any]:
    rv = resolver or Resolver(load_sources())
    recs = list(records)
    rows = [rv.resolve_record(r) for r in recs]
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    s = rv.s
    holdings = {"as_of": s.holdings_as_of, "files": s.holdings_files, "n_positions": len(s.held_isins),
                "n_mapped_without_position": len(s.mapped_isins - s.held_isins),
                "source": "ipos.etl.portfolio_csv.load_positions (both brokers, PDF included); HELD = a position with quantity > 0",
                "label": f"holdings as of {s.holdings_as_of}" if s.holdings_as_of else "no broker export read"}
    return {"holdings": holdings, "counts": dict(sorted(counts.items())), "instruments": group_instruments(recs, rows), "records": rows}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Resolve instrument names of research records")
    ap.add_argument("--records", required=True, help="folder holding highlights.json")
    ap.add_argument("--out", help="output file (default: <records>/resolved.json)")
    args = ap.parse_args(argv)
    folder = Path(args.records)
    recs = json.loads((folder / "highlights.json").read_text(encoding="utf-8"))
    out = resolve_records(recs)
    target = Path(args.out) if args.out else folder / "resolved.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["counts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
