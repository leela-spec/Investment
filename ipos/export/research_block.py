"""Research block for the weekly report: Machine C notes shown where the
operator acts. DISPLAY ONLY - nothing here feeds a weight, a target or an order.

Reads ``data/private/machine-c/research_markers.json`` (written by
``ipos/research/markers.py``) and, for price levels with their basis, the
``highlights.json`` of the folders that file names. Code computes every number
(score, consensus, counts); this module only filters, groups and formats.

``build_research_block(as_of)`` returns a plain dict that goes under the
snapshot key ``research``; the html and markdown report templates render it
identically. A missing or unreadable file yields ``status: "missing"`` with the
reason, so the report says *why* there is no research instead of staying silent.

Snapshot-only re-render (no weekly pipeline, no data pull)::

    .venv\\Scripts\\python.exe -I -m ipos.export.research_block --as-of 2026-12-11
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from ipos.config.load import REPO_ROOT

MARKERS_PATH = REPO_ROOT / "data" / "private" / "machine-c" / "research_markers.json"

MAX_NOTES_HELD = 5        # notes printed per held instrument; the rest are counted
MAX_QUOTE = 230           # characters of verbatim quote shown
MAX_LEVELS = 6


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _file_url(rel: str, page: int | None) -> str:
    """Absolute file:// URL of a source document; ``#page=N`` opens a PDF there."""
    p = Path(rel)
    if not p.is_absolute():
        p = REPO_ROOT / p
    url = p.as_posix()
    url = "file:///" + url.replace(" ", "%20")
    return f"{url}#page={page}" if page else url


def _loc_text(loc: dict | None) -> str:
    loc = loc or {}
    if loc.get("page"):
        return f"p. {loc['page']}"
    if loc.get("line"):
        return f"line {loc['line']}"
    return ""


def _score_class(score) -> str:
    if score is None:
        return "na"
    return "fav" if score >= 60 else ("unfav" if score <= 40 else "mid")


def _truncate(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _levels_by_record(folders: list[str]) -> dict[str, list[dict]]:
    """record_id -> compact price levels, read from each folder's highlights.json.

    Only an enrichment: a folder that is missing or malformed is skipped."""
    out: dict[str, list[dict]] = {}
    for folder in folders or []:
        p = Path(folder) / "highlights.json"
        if not p.exists():
            continue
        try:
            recs = _load_json(p)
        except (OSError, ValueError):
            continue
        if isinstance(recs, dict):
            recs = recs.get("records") or recs.get("highlights") or []
        for r in recs:
            lv = r.get("levels") or []
            rid = r.get("id") or r.get("record_id")
            if rid and lv and rid not in out:
                out[rid] = [
                    {"kind": x.get("kind"), "value_text": x.get("value_text") or str(x.get("value")),
                     "unit": x.get("unit") or "", "basis": x.get("basis") or ""}
                    for x in lv if x.get("kind")
                ]
    return out


def _levels_text(levels: list[dict]) -> str:
    """'entry_1 1,78 EUR (certificate) · cap_1 200,00 USD (underlying)'."""
    parts = []
    for lv in levels[:MAX_LEVELS]:
        basis = f" ({lv['basis']})" if lv.get("basis") else ""
        parts.append(f"{lv['kind']} {lv['value_text']} {lv['unit']}".rstrip() + basis)
    more = len(levels) - MAX_LEVELS
    return " · ".join(parts) + (f" · +{more} more" if more > 0 else "")


def _note(m: dict, levels: dict[str, list[dict]]) -> dict:
    loc = m.get("locator") or {}
    lv = levels.get(m.get("record_id")) or []
    return {
        "marker_id": m["marker_id"],
        "direction": m.get("direction"),
        "arrow": {"up": "▲", "down": "▼"}.get(m.get("direction"), "◆"),
        "score": m.get("score"),
        "score_class": _score_class(m.get("score")),
        "strength": m.get("strength"),
        "claim_by": m.get("claim_by"),
        "said_on": m.get("said_on"),
        "expires": m.get("effective_expires_at") or m.get("expires_at"),
        "expiry_basis": m.get("expiry_basis"),
        "claim": _truncate(m.get("claim") or "", 200),
        "quote": _truncate(m.get("quote") or "", MAX_QUOTE),
        "quote_short": _truncate(m.get("quote") or "", 140),
        "page": _loc_text(loc),
        "link": _file_url(loc["path"], loc.get("page")) if loc.get("path") else None,
        "source_title": m.get("source_title"),
        "source_path": m.get("source_path"),
        "levels": lv,
        "levels_text": _levels_text(lv),
        "highlight_type": m.get("highlight_type"),
    }


def _status(m: dict, as_of: dt.date) -> str:
    """'active' | 'expired' | 'undated', re-evaluated against the report date."""
    if m.get("status") == "no_date":
        return "undated"
    exp = m.get("effective_expires_at") or m.get("expires_at")
    if exp:
        try:
            if dt.date.fromisoformat(exp) < as_of:
                return "expired"
        except ValueError:
            pass
    return "expired" if m.get("status") == "expired" else "active"


def _consensus_index(data: dict) -> dict[tuple[str, str], dict]:
    return {(c["target_kind"], c["target_id"]): c for c in data.get("consensus") or []}


def _cons_view(c: dict | None, notes: list[dict]) -> dict:
    """Consensus numbers come from the markers file; the source count falls
    back to the distinct source documents among the shown notes."""
    if c:
        n_sources = c.get("n_sources")
        if n_sources is None:
            n_sources = len({n["source_path"] for n in notes}) or None
        return {"mean": c.get("mean"), "min": c.get("min"), "max": c.get("max"),
                "aligned": _aligned_text(c.get("aligned"), n_sources), "n_sources": n_sources,
                "label": _label(_aligned_text(c.get("aligned"), n_sources), n_sources),
                "n_active": c.get("n_active", len(notes))}
    scores = [n["score"] for n in notes if n["score"] is not None]
    n_src = len({n["source_path"] for n in notes}) or None
    return {"mean": round(sum(scores) / len(scores), 1) if scores else None,
            "min": min(scores) if scores else None, "max": max(scores) if scores else None,
            "aligned": _aligned_text(None, n_src), "n_sources": n_src,
            "label": _label(_aligned_text(None, n_src), n_src), "n_active": len(notes)}


def _label(aligned: str, n_sources: int | None) -> str:
    """'single source' or 'mixed, 3 sources'."""
    return aligned if aligned == "single source" else f"{aligned}, {n_sources} sources"


def _aligned_text(aligned: str | None, n_sources: int | None) -> str:
    """One voice cannot align with itself: say so instead of printing 'none'."""
    if not n_sources or n_sources < 2:
        return "single source"
    return aligned if aligned and aligned != "none" else "mixed"


def _newest(notes: list[dict]) -> dict | None:
    return max(notes, key=lambda n: (n["said_on"] or "", n["marker_id"])) if notes else None


def missing_block(as_of: dt.date, reason: str) -> dict:
    return {"status": "missing", "reason": reason, "as_of": as_of.isoformat()}


def build_research_block(as_of: dt.date, markers_path: Path | None = None) -> dict | None:
    """The block for the snapshot, or None when research is switched off
    (``MARKERS_PATH is None``: the golden build and the test suite, so they never
    read the operator's private research files)."""
    path = markers_path or MARKERS_PATH
    if path is None:
        return None
    if not path.exists():
        return missing_block(as_of, f"{path.name} not found under {path.parent.as_posix()}; "
                                    "run ipos/research/markers.py to write it")
    try:
        data = _load_json(path)
        markers = data["markers"]
    except (OSError, ValueError, KeyError) as exc:
        return missing_block(as_of, f"{path.name} unreadable ({type(exc).__name__}: {exc})")

    levels = _levels_by_record(data.get("folders") or [])
    cons = _consensus_index(data)

    held: dict[str, dict] = {}
    mapped: dict[str, dict] = {}      # in portfolio_mapping.yaml, no position in the latest export
    cand_by_doc: dict[str, dict] = {}
    mod: dict[str, dict] = {}
    n_other_active = 0
    counts = {"active": 0, "expired": 0, "undated": 0}
    by_inst: dict[str, dict] = {}

    for m in sorted(markers, key=lambda x: (x.get("said_on") or "", x["marker_id"]), reverse=True):
        st = _status(m, as_of)
        counts[st] += 1
        kind, tid = m.get("target_kind"), m.get("target_id")
        if kind == "stock":
            if m.get("held") or m.get("stock_group") == "MAPPED_NOT_IN_EXPORT":
                bucket = held if m.get("held") else mapped
                h = bucket.setdefault(tid, {"isin": tid, "name": m.get("target_label"),
                                          "ticker": m.get("ticker"), "notes": [], "n_expired": 0,
                                          "n_undated": 0})
                if st == "active":
                    h["notes"].append(_note(m, levels))
                elif st == "expired":
                    h["n_expired"] += 1
                else:
                    h["n_undated"] += 1
            elif m.get("stock_group") == "CANDIDATE":
                doc = cand_by_doc.setdefault(m.get("source_path") or "?", {
                    "source_title": m.get("source_title"), "source_path": m.get("source_path"),
                    "names": {}, "n_expired": 0})
                nm = doc["names"].setdefault(tid, {"target_id": tid, "name": m.get("target_label"),
                                                  "notes": []})
                if st == "active":
                    nm["notes"].append(_note(m, levels))
                elif st == "expired":
                    doc["n_expired"] += 1
            elif st == "active":
                n_other_active += 1
        elif kind == "module":
            e = mod.setdefault(tid, {"module": tid, "label": m.get("target_label"),
                                     "notes": [], "n_expired": 0, "n_undated": 0})
            if st == "active":
                e["notes"].append(_note(m, levels))
            elif st == "expired":
                e["n_expired"] += 1
            else:
                e["n_undated"] += 1
        elif st == "active":
            n_other_active += 1

    def _rows(group: dict, track: bool) -> list[dict]:
        out = []
        for tid, h in group.items():
            if not h["notes"] and not h["n_expired"] and not h["n_undated"]:
                continue
            notes = h["notes"]
            c = _cons_view(cons.get(("stock", tid)), notes)
            newest = _newest(notes)
            row = {"isin": tid, "name": h["name"], "ticker": h["ticker"], "n_active": len(notes),
                   "n_expired": h["n_expired"], "n_undated": h["n_undated"], "consensus": c,
                   "newest_said_on": newest["said_on"] if newest else None,
                   "newest_link": newest["link"] if newest else None,
                   "notes": notes[:MAX_NOTES_HELD], "n_more": max(0, len(notes) - MAX_NOTES_HELD)}
            out.append(row)
            if track:
                by_inst[tid] = {k: row[k] for k in ("name", "n_active", "n_expired", "newest_said_on",
                                                    "newest_link")}
                by_inst[tid].update(mean=c["mean"], aligned=c["aligned"], n_sources=c["n_sources"])
        out.sort(key=lambda r: (-r["n_active"], r["name"] or ""))
        return out

    held_rows = _rows(held, True)
    mapped_rows = _rows(mapped, False)

    cand_rows = []
    for doc in cand_by_doc.values():
        names = []
        for nm in doc["names"].values():
            if not nm["notes"]:
                continue
            c = _cons_view(cons.get(("stock", nm["target_id"])), nm["notes"])
            newest = _newest(nm["notes"])
            with_levels = next((n for n in nm["notes"] if n["levels"]), None)
            names.append({"name": nm["name"], "n_active": len(nm["notes"]), "consensus": c,
                          "newest_said_on": newest["said_on"], "newest": newest,
                          "levels_text": with_levels["levels_text"] if with_levels else "",
                          "notes": nm["notes"][:MAX_NOTES_HELD],
                          "n_more": max(0, len(nm["notes"]) - MAX_NOTES_HELD)})
        if not names:
            continue
        names.sort(key=lambda r: (-r["n_active"], r["name"] or ""))
        cand_rows.append({"source_title": doc["source_title"], "source_path": doc["source_path"],
                          "said_on": max(n["newest_said_on"] for n in names),
                          "n_expired": doc["n_expired"], "names": names})
    cand_rows.sort(key=lambda d: (d["said_on"] or ""), reverse=True)

    mod_rows = []
    for tid, e in mod.items():
        notes = e["notes"]
        c = _cons_view(cons.get(("module", tid)), notes)
        strongest = max(notes, key=lambda n: abs((n["score"] if n["score"] is not None else 50) - 50),
                        default=None)
        mod_rows.append({"module": tid, "label": e["label"], "n_active": len(notes),
                         "n_expired": e["n_expired"], "n_undated": e["n_undated"],
                         "consensus": c, "strongest": strongest})
    mod_rows.sort(key=lambda r: (-r["n_active"], r["module"]))

    markers_as_of = data.get("as_of")
    stale = None
    if markers_as_of and markers_as_of != as_of.isoformat():
        stale = (f"markers were computed for {markers_as_of}; this report is for "
                 f"{as_of.isoformat()}. Notes are re-checked against the report date, "
                 "consensus numbers are as written in the markers file.")
    return {
        "status": "loaded", "reason": "", "as_of": as_of.isoformat(),
        "markers_as_of": markers_as_of, "markers_generated_at": data.get("generated_at"),
        "stale_note": stale,
        "counts": {**counts, "other_active": n_other_active,
                   "held_active": sum(r["n_active"] for r in held_rows),
                   "mapped_active": sum(r["n_active"] for r in mapped_rows),
                   "candidate_active": sum(n["n_active"] for d in cand_rows for n in d["names"]),
                   "module_active": sum(r["n_active"] for r in mod_rows),
                   "n_documents": len({m.get("source_path") for m in markers})},
        "held": held_rows, "mapped": mapped_rows,
        "holdings_as_of": (data.get("holdings") or {}).get("as_of") or "unknown",
        "candidates": cand_rows, "modules": mod_rows,
        "by_instrument": by_inst,
    }


# --- snapshot-only re-render --------------------------------------------------

def refresh_reconciliation(snap: dict, positions=None) -> None:
    """Recompute ``portfolio.reconciliation`` for a stored snapshot (code, not a hand edit).

    Compares the stored action-matrix rows with the broker exports now in the inbox and the current
    mapping file. When the inbox total differs from the snapshot's total the exports changed after the
    snapshot was written; the block then says so and only the next weekly run fixes the matrix."""
    from ipos.etl.portfolio_csv import load_positions
    from ipos.portfolio.reconcile import reconcile_holdings

    pf = snap.get("portfolio")
    if not pf:
        return
    pos = positions if positions is not None else load_positions()
    block = reconcile_holdings(pos, (snap.get("action_matrix") or {}).get("items") or [])
    inbox_total = round(float(pos["value_eur"].sum()), 2) if pos is not None and not pos.empty else None
    block["inbox_total_eur"] = inbox_total
    block["snapshot_total_eur"] = pf.get("total_value_eur")
    block["inbox_changed_since_snapshot"] = (
        inbox_total is None or abs(inbox_total - float(pf.get("total_value_eur") or 0.0)) > 0.01)
    pf["reconciliation"] = block


def rerender(as_of: dt.date, exports_dir: Path | None = None, db_path: Path | None = None) -> dict:
    """Attach a fresh research block to the stored snapshot and re-write
    snapshot.json, report.md and report.html. No data pull, no scoring."""
    from ipos.export import snapshot as snap_mod
    from ipos.export.report import write_report
    from ipos.report.html import write_html
    from ipos.warehouse.db import connect

    base = exports_dir or snap_mod.EXPORTS_DIR
    snap_path = base / as_of.isoformat() / "snapshot.json"
    snap = _load_json(snap_path)
    snap["research"] = build_research_block(as_of)
    with connect(db_path, read_only=True) as con:
        # the like-for-like change, regime age and cluster price trend come from the
        # warehouse history, so a re-render refreshes them too (no data pull, no scoring)
        for key, fn in (("budget_attribution", snap_mod._budget_attribution),
                        ("regime_run", snap_mod._regime_run),
                        ("cluster_trend", snap_mod._cluster_trend)):
            val = fn(con, as_of)
            if val is not None:
                snap[key] = val
            else:
                snap.pop(key, None)
        snap_mod.validate(snap)
        paths = snap_mod.write_snapshot(snap, as_of, base)
        paths["report"] = write_report(snap, as_of, base)
        paths.update(write_html(con, snap, as_of, base))
    return paths


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--as-of", required=True, help="snapshot date, YYYY-MM-DD")
    ap.add_argument("--db", default=None, help="warehouse path (default data/warehouse.duckdb)")
    args = ap.parse_args(argv)
    paths = rerender(dt.date.fromisoformat(args.as_of), db_path=Path(args.db) if args.db else None)
    for k, v in paths.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
