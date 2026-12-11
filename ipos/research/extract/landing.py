"""Landing rows per record (CONTRACT.md section 3), by record class. Ported from the hand-built v2 set; status values mirror
what the code does today. `proposed_slot` names a slot that does not exist yet (documented in the v2 EXTENSIONS)."""

from __future__ import annotations

import re

from ipos.config.load import REPO_ROOT

CODE = {
    "A1": "ipos/evidence/schemas.py:70-71 (no reader today)", "A3": "ipos/evidence/schemas.py:59-71 (WatchItem has no direction or magnitude field)",
    "A7": "ipos/aggregate/contradictions.py:31 (no helper reads the register)", "A8": "ipos/export/snapshot.py:430-441",
    "A9y": "ipos/export/snapshot.py:393 events_for", "A9n": "configs/calendar.yaml (owner-supplied dates only; agent never invents)",
    "A10": "ipos/forecast.py:91-134 (no writer for a source claim)", "A11": "ipos/ai/bundle.py; run.py:356-362",
    "A2": "owner (series not built)", "A4": "owner (overlay not built)",
    "B2": "ipos/portfolio/decision.py:147-161,352-356 (WATCH never reaches it)", "B7": "ipos/portfolio/action_matrix.py:198",
    "P_WATCH": "ipos/report/html.py:748", "P_INDIC": "ipos/report/html.py:790-792", "P_EVENTS": "ipos/report/html.py (events panel)",
    "P_HIGHLIGHT": "owner (block not built)",
}
OWNER_Q = {
    "A7": "Which stance dimension and threshold counts as a disagreement with a sourced view.",
    "A4": "May a sourced view be shown as a labelled scenario beside the computed stance, never replacing it?",
    "B2": "Is a 0.80 penalty acceptable on a bullish ACTION, or must the sign follow the call? Recommended: keep it WATCH.",
    "setup": "Are the author's own trade setups (stop and target are certificate prices) stored at all? IPOS never trades and never copies a ticket.",
}
CONS = {"A": "MachineA", "B": "MachineB", "P": "Report"}


def known_flags(name: str | None) -> dict:
    """Is the name in the holdings map / alert universe (name match in the two config files)?"""
    out = {"portfolio_mapping": False, "alert_universe": False}
    if not name:
        return out
    for key, fname in (("portfolio_mapping", "portfolio_mapping.yaml"), ("alert_universe", "alert_universe.yaml")):
        f = REPO_ROOT / "configs" / fname
        if f.exists():
            out[key] = bool(re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", f.read_text(encoding="utf-8"), re.I))
    return out


def _ind_nums(ids: list[str]) -> list[str]:
    out: list[str] = []
    for i in ids:
        out += [f"indicators[id={i}].value", f"indicators[id={i}].stale"]
    return out


def _lvl_text(rec: dict) -> str | None:
    return "; ".join(f"{l['kind']} {l['value_text']}" for l in rec["levels"] if l["basis"] != "certificate") or None


def make_landings(records: list[dict], metas: list[dict]) -> list[dict]:
    lands: list[dict] = []

    def add(rec, slot, lands_as, status, next_reader=None, numbers=None, owner=None, proposed=None):
        lands.append({"record_id": rec["id"], "slot": slot, "lands_as": lands_as, "consumer": CONS[slot[0]],
                      "next_reader": next_reader or CODE.get(slot, "owner"), "numbers_needed": numbers or [], "status": status,
                      "owner_decision": owner, "proposed_slot": proposed})

    for rec, m in zip(records, metas):
        cls, ht, pt = m["cls"], rec["highlight_type"], rec["proposed_type"]
        ind, nums, page = m["ind"], _ind_nums(m["ind"]), rec["locator"].get("page") or f"line {rec['locator'].get('line')}"
        ent = rec["entity"]
        if cls == "macro":
            add(rec, "A3", f"claim fields: entity={ent}, direction={rec['direction']}, magnitude={rec['magnitude']!r}, horizon={rec['horizon']!r}, expires_at={rec['expires_at']}", "BUILD")
            add(rec, "A8", f"WATCH item '{ent}: {rec['quote'][:70]}' (source p.{page}) copied into snapshot.action_watch_register", "EXISTS")
            add(rec, "P_WATCH", f"row in Watch Register with quote and source location {page}", "EXISTS")
            add(rec, "P_HIGHLIGHT", f"Source says: {ent} {rec['direction']}" + (f" ({rec['magnitude']})" if rec["magnitude"] else "") + ". Market shows: see numbers. IPOS computes: see stance.", "BUILD", numbers=nums)
            if ind and rec["levels"]:
                add(rec, "A1", f"watch pair (metric={ind[0]}, threshold={rec['levels'][0]['value_text']}) on the register item", "UNUSED", numbers=nums)
            if ht == "rates_path" and ent == "FED":
                add(rec, "A2", "market-implied rate path beside the policy rate", "BUILD", numbers=["FEED MISSING: fed funds futures / OIS / SOFR / 2-year yield"])
            if ht in ("rates_path", "growth_recession") and rec["direction"] in ("up", "down"):
                dim = "duration" if ht == "rates_path" else "growth"
                add(rec, "A7", f"contradiction rule: source {rec['direction']} view vs computed {dim} stance", "EXISTS",
                    numbers=[f"overall.stance_vector.{dim}"], owner=OWNER_Q["A7"])
            if ht in ("rates_path", "growth_recession", "fx_commodity", "inflation") and rec["direction"] in ("up", "down") and (rec["magnitude"] or rec["levels"]):
                add(rec, "A10", f"scorecard entry: claim '{ent} {rec['direction']}' with baseline at said_on, resolved at expiry or on a fixed rule", "BUILD",
                    numbers=list(nums) or [f"FEED MISSING: baseline series for {ent}"])
        elif cls == "event":
            has = bool(m["ev"])
            add(rec, "A9", f"calendar entry: {ent}" + (f" {rec['expires_at']}" if rec["expires_at"] else " (no date stated)"),
                "EXISTS" if has else "BUILD", next_reader=CODE["A9y"] if has else CODE["A9n"],
                numbers=[f"events[name={m['ev']}].date"] if has else [f"FEED MISSING: calendar entry for {ent}"])
            add(rec, "P_EVENTS", f"row in Events this / next week: {ent}" + (" (date already passed at ingest)" if rec["expires_at"] and rec["expires_at"] < rec["ingested_on"] else ""),
                "EXISTS" if has else "BUILD", numbers=[f"events[name={m['ev']}].date"] if has else [])
            if m["cluster"] or rec["instrument"]:
                add(rec, "P_WATCH", f"row in Watch Register: dated risk for {ent}, quote and source location {page}", "EXISTS")
        elif cls == "index":
            if rec["levels"]:
                add(rec, "A1", f"watch pair (metric={ind[0] if ind else 'FEED MISSING'}, {_lvl_text(rec)}) on the register item", "UNUSED",
                    numbers=nums or [f"FEED MISSING: series for {ent}"])
            add(rec, "A8", f"WATCH item '{ent}: {_lvl_text(rec) or pt}' (source p.{page}) carried to the owner as a chart-line candidate", "EXISTS",
                proposed="A12 chart_line_candidate" if rec["levels"] else None)
            add(rec, "P_INDIC", f"Indicators table row for {ind[0] if ind else ent} shows the IPOS value beside the source level", "EXISTS" if ind else "BUILD",
                numbers=nums or [f"FEED MISSING: series for {ent}"])
            add(rec, "P_HIGHLIGHT", f"Source says: {ent} {_lvl_text(rec) or rec['quote'][:60]}. Market shows: see numbers. IPOS computes: see stance.", "BUILD", numbers=nums)
            if pt == "market_call":
                add(rec, "A7", f"contradiction rule: source {rec['direction']} equity view vs computed equity stance", "EXISTS",
                    numbers=["overall.stance_vector.equity"], owner=OWNER_Q["A7"])
        elif cls == "stock":
            nm = rec["instrument"]["name"] if rec["instrument"] else ent
            kf = known_flags(m.get("known") or nm)
            feed = [f"FEED MISSING: single-stock price for {nm} (snapshot indicators are index and macro series; holding map: "
                    f"{'yes' if kf['portfolio_mapping'] else 'no'}; alert universe: {'yes' if kf['alert_universe'] else 'no'})"]
            add(rec, "P_WATCH", f"row in Watch Register: {nm} {pt or ht}, quote and source location {page}", "EXISTS", numbers=feed,
                owner=OWNER_Q["setup"] if pt == "position_setup" else None)
            add(rec, "A8", f"WATCH item '{nm}: {pt or ht}' (source p.{page}) copied into snapshot.action_watch_register", "EXISTS",
                proposed=("A12 chart_line_candidate" if (pt == "chart_levels" and rec["levels"]) else ("B10 watchlist_candidate" if not kf["portfolio_mapping"] else None)))
            if m["cluster"]:
                add(rec, "B7", f"research tag on the {m['cluster']} action row (label only)", "EXISTS")
            add(rec, "P_HIGHLIGHT", f"Source says: {nm} {pt or ht} {rec['direction']}. Market shows: FEED MISSING. IPOS computes: nothing for a single name.", "BUILD", numbers=feed)
            if pt == "chart_levels" and rec["levels"]:
                add(rec, "A1", f"watch pair (metric={nm}, {_lvl_text(rec)}) on the register item", "UNUSED", numbers=feed)
        elif cls == "sector":
            add(rec, "A4", f"labelled scenario overlay: Source view {ent} {rec['direction']} beside the computed stance", "BUILD",
                numbers=["overall.stance_vector.equity"], owner=OWNER_Q["A4"])
            if m["cluster"]:
                add(rec, "B2", f"0.80 sector penalty on {m['cluster']} only if the owner files an OPEN ACTION; WATCH is ignored", "EXISTS", owner=OWNER_Q["B2"])
                add(rec, "B7", f"research tag on the {m['cluster']} action row (label only)", "EXISTS")
            add(rec, "P_WATCH", f"row in Watch Register with quote and source location {page}", "EXISTS")
            add(rec, "P_HIGHLIGHT", f"Source says: {ent} {rec['direction']}. IPOS computes: see stance.", "BUILD", numbers=["overall.stance_vector.equity"])
            if m["cluster"] == "TECHNOLOGY_AI" and rec["direction"] in ("up", "down"):
                add(rec, "A7", f"contradiction rule: source {rec['direction']} technology view vs computed equity stance", "EXISTS",
                    numbers=["overall.stance_vector.equity"], owner=OWNER_Q["A7"])
        else:  # soft: sentiment, seasonality, valuation
            prop = {"seasonality_stat": "A13 seasonal_prior", "sentiment_reading": "P_SENTIMENT reading panel",
                    "valuation_reading": "P_VALUATION reading panel"}.get(pt)
            add(rec, "A8", f"annotation '{ent}: {pt}' (source p.{page}) copied into snapshot.action_watch_register", "EXISTS", proposed=prop)
            add(rec, "A11", "LLM narration of the finished highlight (words only, no numbers)", "EXISTS")
            add(rec, "P_HIGHLIGHT", f"Source says: {ent} {pt} {rec['direction']}" + (f" ({rec['magnitude']})" if rec["magnitude"] else ""), "BUILD",
                numbers=nums or [f"FEED MISSING: {pt} series"])
    return lands
