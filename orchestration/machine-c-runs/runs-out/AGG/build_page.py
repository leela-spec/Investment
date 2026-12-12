"""AGG: build research_flow.html and AGG.md from aggregate.json only. Standard library only.
Every number printed on the page is read from aggregate.json and shown with its source key."""
import argparse
import json
import os
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_ap = argparse.ArgumentParser(description="Build research_flow.html and AGG.md from aggregate.json.")
_ap.add_argument("--in", dest="inp", metavar="DIR", default=None, help="folder holding aggregate.json (default: private AGG folder)")
_ap.add_argument("--out", metavar="DIR", default=None, help="output folder for research_flow.html and AGG.md (default: same as --in)")
_ap.add_argument("--start-link", metavar="URL", default=None,
                 help="link to the start page (default: relative path from the output folder to data/exports/index.html)")
_ap.add_argument("--html-only", action="store_true", help="write research_flow.html only (no AGG.md), e.g. into a frozen version folder")
_a = _ap.parse_args()
_DEF = HERE.parents[3] / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "AGG"
IN_DIR = Path(_a.inp).resolve() if _a.inp else _DEF
OUT_DIR = Path(_a.out).resolve() if _a.out else IN_DIR
if not (IN_DIR / "aggregate.json").is_file():
    sys.exit(f"build_page.py: ERROR: {IN_DIR / 'aggregate.json'} not found; run aggregate.py first")
OUT_DIR.mkdir(parents=True, exist_ok=True)
START_PAGE = ROOT / "data" / "exports" / "index.html"
START_LINK = _a.start_link or os.path.relpath(START_PAGE, OUT_DIR).replace("\\", "/")
A = json.loads((IN_DIR / "aggregate.json").read_text(encoding="utf-8"))
C = A["counts"]
RI = {r["id"]: i for i, r in enumerate(A["records"])}
SLOTS = A["slots"]
TYPES = list(C["records_by_type"].keys())


# ------------------------------------------------------------------ key helpers
def get(path):
    v = A
    for p in path:
        v = v[p]
    return v


def kp(path):
    s = "aggregate.json"
    for p in path:
        s += f"[{p}]" if isinstance(p, int) else ("." + str(p))
    return s


def key(path):
    """Source key of a value. Not shown on the page (plain words only); the number itself carries it as a tooltip."""
    return ""


def n(*path, fmt="{}", plain=False):
    v = get(path)
    txt = escape(fmt.format(v))
    return txt if plain else f'<b title="source: {escape(kp(path))}">{txt}</b>'


def rp(rid, *rest):
    return ("records", RI[rid]) + rest


def rec(rid):
    return A["records"][RI[rid]]


def badge(txt, cls):
    return f'<span class="b {cls}">{escape(str(txt))}</span>'


def st_badge(s):
    return badge(s, {"EXISTS": "ok", "UNUSED": "warn", "BUILD": "bad"}[s])


def short(s, k=70):
    s = " ".join(s.split())
    return s if len(s) <= k else s[: k - 1] + "…"


def expiry_badge(rid):
    r = rec(rid)
    st = r["expiry_status"]
    p = rp(rid, "expires_at")
    if st == "EXPIRED":
        return badge("EXPIRED", "bad") + f' <span class="sm">{escape(str(r["expires_at"]))}{key(p)}, {escape(str(-r["days_to_expiry"]))} days ago{key(rp(rid, "days_to_expiry"))}</span>'
    if st == "ACTIVE":
        return badge("ACTIVE", "ok") + f' <span class="sm">until {escape(str(r["expires_at"]))}{key(p)}</span>'
    return badge("NO EXPIRY DATE", "warn") + key(rp(rid, "expiry_status"))


def ver_badge(rid):
    v = rec(rid)["verification"]
    return (badge("quote verified", "ok") if v["verified"] else badge("NOT VERIFIED", "bad")) + key(rp(rid, "verification", "verified"))


# ------------------------------------------------------------------ a) header
def header():
    bl = (f'{n("counts", "records_total")} records from {n("counts", "sources_total")} sources; '
          f'{n("counts", "records_with_exists_landing")} land somewhere today '
          f'({n("counts", "records_only_label_landing")} of them only as a note or label), '
          f'{n("counts", "records_with_build_landing")} need something built, '
          f'{n("counts", "records_with_no_exists_landing")} have no working landing at all.')
    sub = (f'{n("counts", "landings_total")} landings: {n("counts", "landings_by_status", "EXISTS")} work today, '
           f'{n("counts", "landings_by_status", "UNUSED")} sit unused, {n("counts", "landings_by_status", "BUILD")} need building. '
           f'Quotes verified against source: {n("verification", "verified")} of {n("verification", "total")}. '
           f'Expired at ingest ({n("meta", "today")}): {n("counts", "records_expired_at_ingest")} records; '
           f'no expiry date: {n("counts", "records_no_expiry_date")}; still active: {n("counts", "records_active")}. '
           f'Snapshot as of {n("meta", "snapshot_as_of")}, {n("meta", "snapshot_age_days")} days old. '
           f'Contract check: {n("validation", "n_errors")} errors, {n("validation", "n_warnings")} warnings.')
    types = ", ".join(f'{escape(t)} {n("counts", "records_by_type", t)}' for t in TYPES if C["records_by_type"][t] > 0)
    sub2 = (f'By real type: {types}. Type fit: ' + ", ".join(f'{escape(k)} {n("counts", "records_by_type_fit", k)}' for k in C["records_by_type_fit"]) +
            '. Format versions: ' + ", ".join(f'v{escape(k)} {n("counts", "records_by_format_version", k)}' for k in C["records_by_format_version"]) +
            f'. Chart levels: {n("counts", "levels_total")} in {n("counts", "records_with_levels")} records, '
            f'{n("counts", "levels_certificate")} of them certificate prices (not stock prices).')
    H = A["history"]
    hist_items = "".join(f'<li>{escape(x["folder"])}: {x["n_records"]} records, replaced by {escape(x["superseded_by"])}</li>' for x in H["superseded"])
    hist_items += "".join(f'<li>{escape(x["folder"])}: {x["n_records"]} records, test fixture ({escape("; ".join(x["paths"]))})</li>' for x in H["fixtures"])
    hist = (f'<details class="hist"><summary>History: {len(H["superseded"])} superseded and {len(H["fixtures"])} test-fixture folders, not counted</summary>'
            f'<ul class="dl">{hist_items}</ul><p class="sm">One canonical folder per source document, as listed in <span title="{escape(H["canonical_file"])}">the canonical list</span>; '
            f'a source inside a test-fixture directory is test data and never counted.</p></details>') if (H["superseded"] or H["fixtures"]) else ""
    nav = f'<p class="sm"><a href="{escape(START_LINK)}">&larr; Start page</a> · built {escape(A["meta"]["built_at"])} from {len(A["meta"]["folders"])} source folders</p>'
    return (nav + f'<h1>Research flow: where every piece of research lands</h1><p class="bl">{bl}</p>{hist}'
            f'<p class="sub">{sub}</p><p class="sub">{sub2}</p>'
            '<p class="note">Information only. IPOS never places an order; the owner trades by hand. Code computes every number; the research text only says what the source said.</p>')


# ------------------------------------------------------------------ b) flow diagram
def flow_svg():
    W = 1260
    groups = ["Machine A", "Machine B", "Report"]
    node_h, gap, gg, gh = 22, 4, 16, 22
    y = 10
    slot_y, gbox = {}, {}
    for g in groups:
        ss = [s for s in A["used_slots"] if SLOTS[s]["group"] == g]
        top = y
        y += gh
        for s in ss:
            slot_y[s] = y + node_h / 2
            y += node_h + gap
        gbox[g] = (top, y - gap + 6)
        y += gg
    H = int(y)
    types = [t for t in TYPES if C["records_by_type"][t] > 0]
    ty = {t: 40 + i * (H - 80) / max(1, len(types) - 1) for i, t in enumerate(types)}
    routes = list(A["routes"].keys())
    sy = {r: 80 + i * (H - 160) / max(1, len(routes) - 1) for i, r in enumerate(routes)}
    SX0, SX1, TX0, TX1, GX0, GX1, OX0, OX1 = 10, 200, 390, 570, 790, 1020, 1110, 1250
    o = [f'<svg class="flow" viewBox="0 0 {W} {H}" role="img" aria-label="Flow from research sources to records, slots and owner" xmlns="http://www.w3.org/2000/svg">']
    # column titles
    for x, t in ((SX0, "Sources"), (TX0, "Records by highlight type"), (GX0, "Slots by machine"), (OX0, "Owner")):
        o.append(f'<text x="{x}" y="8" class="cap">{t}</text>')
    # source -> type edges (neutral)
    for i, e in enumerate(A["flow"]["source_type"]):
        x1, y1, x2, y2 = SX1, sy[e["route"]], TX0, ty[e["type"]]
        w = 1 + 1.6 * e["n"]
        o.append(f'<path d="M{x1},{y1} C{(x1+x2)/2},{y1} {(x1+x2)/2},{y2} {x2},{y2}" class="edge neutral" stroke-width="{w:.1f}"><title>{e["route"]} to {e["type"]}: {e["n"]} records [{kp(("flow","source_type",i,"n"))}]</title></path>')
    # type -> slot edges (status colour)
    for i, e in enumerate(A["flow"]["type_slot_status"]):
        x1, y1, x2, y2 = TX1, ty[e["type"]], GX0, slot_y[e["slot"]]
        w = min(1 + 0.9 * e["n"], 9)
        o.append(f'<path d="M{x1},{y1} C{x1+110},{y1} {x2-110},{y2} {x2},{y2}" class="edge st-{e["status"]}" stroke-width="{w:.1f}"><title>{e["type"]} to {e["slot"]}: {e["status"]}, {e["n"]} landings [{kp(("flow","type_slot_status",i,"n"))}]</title></path>')
    # group boxes + slot nodes
    for g in groups:
        top, bot = gbox[g]
        o.append(f'<rect x="{GX0}" y="{top}" width="{GX1-GX0}" height="{bot-top}" rx="8" class="grp"/>')
        o.append(f'<text x="{GX0+8}" y="{top+15}" class="gt">{g}</text>')
        for s in A["used_slots"]:
            if SLOTS[s]["group"] != g:
                continue
            sc = C["slot_status_counts"][s]
            cy = slot_y[s]
            o.append(f'<rect x="{GX0+8}" y="{cy-node_h/2}" width="{GX1-GX0-16}" height="{node_h}" rx="4" class="node"/>')
            o.append(f'<text x="{GX0+14}" y="{cy+4}" class="nt">{s}</text>')
            lab = " ".join(f'{k[0]}{sc[k]}' for k in ("EXISTS", "UNUSED", "BUILD") if k in sc)
            o.append(f'<text x="{GX1-14}" y="{cy+4}" class="ns" text-anchor="end">{lab}<title>{s}: {escape(SLOTS[s]["what"])} [{kp(("counts","slot_status_counts",s))}]</title></text>')
    # type nodes
    for t in types:
        o.append(f'<rect x="{TX0}" y="{ty[t]-16}" width="{TX1-TX0}" height="32" rx="6" class="node"/>')
        o.append(f'<text x="{TX0+8}" y="{ty[t]+5}" class="nt">{t}</text>')
        o.append(f'<text x="{TX1-8}" y="{ty[t]+5}" class="ns" text-anchor="end">{C["records_by_type"][t]}<title>[{kp(("counts","records_by_type",t))}]</title></text>')
    # source nodes
    for r in routes:
        o.append(f'<rect x="{SX0}" y="{sy[r]-30}" width="{SX1-SX0}" height="60" rx="6" class="node"/>')
        o.append(f'<text x="{SX0+8}" y="{sy[r]-10}" class="nt">{r} · {A["routes"][r]["kind"]}</text>')
        o.append(f'<text x="{SX0+8}" y="{sy[r]+6}" class="ns">{escape(short(A["routes"][r]["title"], 30))}</text>')
        o.append(f'<text x="{SX0+8}" y="{sy[r]+22}" class="ns">{A["routes"][r]["n_records"]} records<title>[{kp(("routes",r,"n_records"))}]</title></text>')
    # group -> owner (status stacks)
    oy = H / 2
    o.append(f'<rect x="{OX0}" y="{oy-30}" width="{OX1-OX0}" height="60" rx="8" class="owner"/><text x="{(OX0+OX1)/2}" y="{oy+5}" class="nt" text-anchor="middle">Owner</text>')
    for g in groups:
        top, bot = gbox[g]
        gy = (top + bot) / 2
        k = 0
        for s in ("EXISTS", "UNUSED", "BUILD"):
            cnt = C["landings_by_group_status"][g][s]
            if not cnt:
                continue
            w = min(1 + 0.3 * cnt, 12)
            off = (k - 1) * 7
            k += 1
            o.append(f'<path d="M{GX1},{gy+off} C{GX1+45},{gy+off} {OX0-45},{oy+off} {OX0},{oy+off}" class="edge st-{s}" stroke-width="{w:.1f}"><title>{g} to owner: {s}, {cnt} landings [{kp(("counts","landings_by_group_status",g,s))}]</title></path>')
    o.append("</svg>")
    legend = ('<p class="legend">' + badge("EXISTS: works today", "ok") + " " + badge("UNUSED: container exists, nothing reads it", "warn") + " " +
              badge("BUILD: needs building (dashed)", "bad") + ' <span class="sm">Line width = number of landings. Grey = source to record. Slot labels E/U/B = counts of EXISTS/UNUSED/BUILD landings. Hover a line or a number for its source. ' +
              f'Types with no record are omitted (inflation: {n("counts","records_by_type","inflation")} records).</span></p>')
    return '<div class="scroll">' + "\n".join(o) + "</div>" + legend


# ------------------------------------------------------------------ c) landing matrix
def matrix():
    used = A["used_slots"]
    by_pair = {}
    for i, l in enumerate(A["landings"]):
        by_pair.setdefault((l["record_id"], l["slot"]), []).append((i, l))
    gr = []
    for g in ("Machine A", "Machine B", "Report"):
        cnt = sum(1 for s in used if SLOTS[s]["group"] == g)
        gr.append(f'<th colspan="{cnt}" class="grp-h">{g}</th>')
    head1 = '<tr><th rowspan="2" class="stick">Record</th>' + "".join(gr) + '<th rowspan="2">lands_as / next_reader</th></tr>'
    head2 = "<tr>" + "".join(f'<th class="rot" title="{escape(SLOTS[s]["what"])}"><span>{s}</span></th>' for s in used) + "</tr>"
    rows = []
    for r in A["records"]:
        rid = r["id"]
        cells = []
        det = []
        for s in used:
            ls = by_pair.get((rid, s))
            if not ls:
                cells.append('<td class="mx empty">·</td>')
                continue
            sts = sorted({l["status"] for _, l in ls})
            tip = " | ".join(f'{l["lands_as"]} → {l["next_reader"]}' for _, l in ls)
            cells.append(f'<td class="mx st-{sts[0]}" title="{escape(tip)}">{sts[0][0]}</td>')
            for i, l in ls:
                det.append(f'<li><b>{s}</b> {st_badge(l["status"])} {escape(l["lands_as"])}<br><span class="sm">next reader: {escape(l["next_reader"])}'
                           f'{" · owner decision needed" if l["owner_decision"] else ""}'
                           f'{" · needs new slot " + escape(l["proposed_slot"]) if l.get("proposed_slot") else ""}</span></li>')
        rows.append(
            f'<tr><th class="stick" scope="row"><span class="tag">{rid}</span> <span class="sm">{escape(r["type"])}</span><br>'
            f'<span class="sm">{escape(short(r["quote"], 60))}</span></th>' + "".join(cells) +
            f'<td class="detc"><details><summary>{r["landing_count"]} landings{key(rp(rid, "landing_count"))}</summary><ul class="dl">{"".join(det)}</ul></details></td></tr>')
    foot = '<tr><th class="stick">landings per slot</th>' + "".join(
        f'<td class="mx tot" title="{kp(("counts","landings_by_slot",s))}">{C["landings_by_slot"][s]}</td>' for s in used) + "<td></td></tr>"
    return ('<div class="scroll"><table class="mtx"><thead>' + head1 + head2 + "</thead><tbody>" + "".join(rows) + foot + "</tbody></table></div>"
            '<p class="sm">Cell letter: E = EXISTS, U = UNUSED, B = BUILD. Hover a cell for lands_as and next reader. Columns shown: the '
            f'{n("counts","slots_used")} slots used at least once. Per-slot totals read from counts.landings_by_slot.</p>')


# ------------------------------------------------------------------ d) dashboard view
def fmtv(v):
    return f"{v:.4g}" if isinstance(v, float) else str(v)


def dash_card(rid):
    base = ("views", "dashboard", "blocks", rid)
    b = get(base)
    exp = (f'<p class="line"><b>Source expects</b></p><ul>'
           f'<li>about: {escape(b["entity"])}; direction <b>{escape(b["direction"])}</b>{key(base+("direction",))}</li>')
    for f, lab in (("magnitude", "number"), ("horizon", "horizon"), ("condition", "if"), ("stated_confidence", "confidence"), ("said_on", "said on")):
        if b[f]:
            exp += f'<li>{lab}: {escape(str(b[f]))}{key(base+(f,))}</li>'
        elif f in ("magnitude", "horizon"):
            exp += f'<li>{lab}: <span class="sm">not stated</span></li>'
    exp += f'<li class="q">“{escape(b["quote"])}”</li></ul>'
    mk = '<p class="line"><b>Market data shows</b></p><ul>'
    for i, m in enumerate(b["market"]):
        mp = base + ("market", i)
        flds = ", ".join(f'{escape(f)} {escape(fmtv(v))}' for f, v in m["fields"].items() if f != "stale")
        st = badge("STALE", "bad") if m["stale"] else badge("fresh", "ok")
        mk += f'<li><b>{escape(m["id"])}</b>: {flds}{key(mp+("fields",))} {st}{key(mp+("stale",))} value date {escape(m["date"])}{key(mp+("date",))}<br><span class="sm">{escape(m["date_note"])}</span></li>'
    if b["level_compare"]:
        lc = b["level_compare"]
        lp = base + ("level_compare",)
        mk += (f'<li>Source level {n(*lp, "source_level_pct", fmt="{}")}% vs snapshot {escape(lc["indicator"])} {n(*lp, "snapshot_value")}: '
               f'difference {n(*lp, "difference_pp", fmt="{:+.2f}")} pp. <span class="sm">{escape(lc["note"])}</span></li>')
    if not b["market"] and not b["market_missing"]:
        mk += '<li><span class="sm">no market series named for this record</span></li>'
    for i, m in enumerate(b["market_missing"]):
        mk += f'<li>{badge("FEED MISSING", "bad")} {escape(m["label"])}{key(base+("market_missing",i,"concept"))}</li>'
    mk += "</ul>"
    ip = '<p class="line"><b>IPOS computes</b></p><ul>'
    for i, m in enumerate(b["ipos_modules"]):
        ip += f'<li>module {escape(m["module"])} {escape(m["field"])} <b>{escape(fmtv(m["value"]))}</b>{key(base+("ipos_modules",i,"value"))}</li>'
    sc = b["sign_check"]
    if sc:
        sp = base + ("sign_check",)
        ip += f'<li>stance {escape(sc["dimension"])} <b>{escape(fmtv(sc["stance_value"]))}</b> ({escape(sc["stance_sign"])}){key(sp+("stance_value",))}'
        if sc["agrees"] is None:
            ip += f' · {badge("no sign check", "warn")} <span class="sm">source direction neutral or relative</span>'
        else:
            ip += f' · source view implies {escape(sc["implied_sign_of_source_view"])}: ' + (badge("same sign", "ok") if sc["agrees"] else badge("opposite sign", "bad")) + key(sp+("agrees",))
        ip += f'<br><span class="sm">{escape(sc["rule"])}</span></li>'
    if not b["ipos_modules"] and not sc:
        ip += '<li><span class="sm">no IPOS module applies; the calendar has no entry for this event</span></li>'
    ip += "</ul>"
    ne = '<p class="line"><b>Next event</b></p><ul>'
    for i, e in enumerate(b["next_events"]):
        ep = base + ("next_events", i)
        if e["name"] == "all snapshot events":
            ne += f'<li>snapshot events: {escape(", ".join(e["dates"]))}{key(ep+("dates",))}</li>'
        elif e.get("from_calendar_only") and e["name"] == "US CPI":
            ne += f'<li>next US CPI <b>{escape(str(e["calendar_next_date"]))}</b>{key(ep+("calendar_next_date",))} in {n(*ep, "days_ahead")} days (approximate)</li>'
        elif e["name"] == "FOMC decision":
            if e["calendar_next_date"] is None:
                last = e.get("last_passed") or e["snapshot_date"]
                ne += (f'<li>{badge("NO FOMC DATE AHEAD", "bad")} last listed FOMC {escape(str(last))}, passed {n(*ep, "days_since_last_passed")} day(s) ago; calendar has no later date{key(ep+("calendar_next_date",))}</li>')
            else:
                ne += f'<li>next FOMC <b>{escape(e["calendar_next_date"])}</b>{key(ep+("calendar_next_date",))}</li>'
    if b["type"] == "dated_risk_event":
        ne += (f'<li>source event date <b>{escape(str(b["expires_at"]))}</b>{key(base+("expires_at",))}: {escape(b["expiry_status"])}; '
               f'{n(*base, "days_to_expiry")} days from today. Calendar earnings entries: {n("calendar","earnings_entries_found")}</li>')
    ne += "</ul>"
    head = (f'<div class="row"><span class="tag">{rid} · {escape(b["type"])}</span>'
            f'<span>{badge(b["route"], "info")} {badge(b["direction"], "info")} {ver_badge(rid)}</span></div>'
            f'<p class="sm">{expiry_badge(rid)}</p>')
    return f'<div class="cmp">{head}<div class="quad"><div>{exp}</div><div>{mk}</div><div>{ip}</div><div>{ne}</div></div></div>'


def dashboard():
    out = ['<p class="note">One block per rates, growth or event record. Blocks that talk about the same thing sit side by side: this is the conflict view. '
           'A sign check compares the source direction with the sign of the IPOS stance; it is not a forecast. Nothing here is live: slot P_HIGHLIGHT is BUILD.</p>']
    for gi, g in enumerate(A["views"]["dashboard"]["groups"]):
        gp = ("views", "dashboard", "groups", gi)
        dirs = ", ".join(f'{escape(k)} {n(*gp, "directions", k)}' for k in g["directions"])
        conf = badge("CONFLICT: sources disagree", "bad") if g["is_conflict"] else badge("single view", "info")
        exp = ""
        if g["expired_members"]:
            exp = f' · expired at ingest: {escape(", ".join(g["expired_members"]))}{key(gp+("expired_members",))}'
        out.append(f'<h3>{escape(g["title"])}</h3><p class="sm">{conf}{key(gp+("is_conflict",))} directions: {dirs}; sources: {escape(", ".join(g["routes"]))}{exp}</p>'
                   f'<div class="cols">{"".join(dash_card(rid) for rid in g["record_ids"])}</div>')
    return "\n".join(out)


# ------------------------------------------------------------------ e) portfolio
def portfolio():
    g = A["views"]["portfolio"]["gate"]
    gp = ("views", "portfolio", "gate")
    note = (f'<p class="note">Machine B today: register gate <b>{escape(g["register_action_gate"])}</b>{key(gp+("register_action_gate",))}, '
            f'open ACTION items {n(*gp, "active_open_actions_count")}, clusters with an active register item {n(*gp, "clusters_with_active_register_items")} of {n(*gp, "clusters_in_snapshot")}. '
            f'Rule today: an OPEN sector ACTION multiplies one cluster tilt by 0.80 (slot B2); no rates or FX cluster exists. '
            f'Regime gate {escape(g["regime_gate"])}, risk scaler {n(*gp, "risk_scaler")}. No holdings, amounts or weights are shown on this page.</p>')
    rows = []
    for i, p in enumerate(A["views"]["portfolio"]["rows"]):
        pp = ("views", "portfolio", "rows", i)
        cl = p["cluster"]
        if cl:
            cp = pp + ("cluster",)
            clh = (f'<br><span class="sm">cluster {escape(cl["sector_id"])}: {escape(cl["headwind_tailwind"])}, tilt multiplier {n(*cp, "macro_tilt_multiplier")}, '
                   f'active register items {n(*cp, "active_register_items")}</span>')
        else:
            clh = '<br><span class="sm">no sector cluster named in the record</span>'
        say = (f'<span class="tag">{p["record_id"]}</span> {badge(p["route"], "info")} <span class="sm">{escape(p["type"])}</span><br>{escape(p["entity"])}, '
               f'<b>{escape(p["direction"])}</b>{key(pp+("direction",))}'
               + (f'<br><span class="sm">{escape(p["magnitude"])}{key(pp+("magnitude",))}</span>' if p["magnitude"] else "")
               + f'<br>{expiry_badge(p["record_id"])}')
        if p["machine_b_landings"]:
            today = "<ul>" + "".join(
                f'<li><b>{l["slot"]}</b> {st_badge(l["status"])} {escape(l["lands_as"])}<br><span class="sm">next reader: {escape(l["next_reader"])}</span></li>'
                for l in p["machine_b_landings"]) + "</ul>"
        else:
            today = '<span class="sm">No Machine B landing. The record stays a note in Machine A and the report.</span>'
        today += clh
        build = ("<ul>" + "".join(f'<li><b>{escape(x)}</b> <span class="sm">{escape(SLOTS[x]["what"])}</span></li>' for x in p["proposed_build_slots"]) + "</ul>") if p["proposed_build_slots"] else '<span class="sm">nothing to build; stays a note</span>'
        decs = "".join(f"<li>{escape(d)}</li>" for d in p["owner_decisions"]) or '<li class="sm">none recorded</li>'
        rows.append(f'<tr><td>{say}</td><td>{today}</td><td>BUILD slots needed{key(pp+("proposed_build_slots",))}:{build}</td><td><ul>{decs}</ul></td></tr>')
    return (note + '<div class="scroll"><table class="pt"><thead><tr><th>Record</th><th>Today’s code (B2 / B3 / B7)</th><th>Proposed</th><th>Owner decision needed</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


# ------------------------------------------------------------------ f) missing
def missing():
    o = ['<h3>Feeds and data missing (ranked by records that need them)</h3><div class="scroll"><table><thead><tr><th>#</th><th>Missing</th><th>Records</th><th>Slot IDs</th><th>Check against snapshot / registry</th></tr></thead><tbody>']
    for i, f in enumerate(A["missing"]["feeds"]):
        fp = ("missing", "feeds", i)
        chk = ""
        if "check" in f:
            chk = escape(f["check"]["note"]) + key(fp + ("check", "note"))
        o.append(f'<tr><td>{i+1}</td><td>{escape(f["label"])}</td><td><b>{f["n_records"]}</b>{key(fp+("n_records",))}<br><span class="sm">{escape(", ".join(f["records"]))}</span></td>'
                 f'<td>{escape(", ".join(f["slots"]))}</td><td>{chk}</td></tr>')
    o.append("</tbody></table></div>")
    o.append('<h3>Slots to build (ranked by records that need them)</h3><div class="scroll"><table><thead><tr><th>Slot</th><th>What it is</th><th>Records</th><th>Landings</th></tr></thead><tbody>')
    for i, b in enumerate(A["missing"]["build_slots"]):
        bp = ("missing", "build_slots", i)
        o.append(f'<tr><td><b>{b["slot"]}</b><br><span class="sm">{escape(b["group"])}</span></td><td>{escape(b["what"])}</td>'
                 f'<td><b>{b["n_records"]}</b>{key(bp+("n_records",))}<br><span class="sm">{escape(", ".join(b["records"]))}</span></td><td>{n(*bp, "landings")}</td></tr>')
    o.append("</tbody></table></div>")
    if A["missing"]["proposed_slots"]:
        o.append('<h3>New slots the version-2 landings propose (contract section 4; none exists in code)</h3><div class="scroll"><table><thead><tr><th>Slot</th><th>What the operator sees</th><th>Records</th><th>By type</th></tr></thead><tbody>')
        for i, e in enumerate(A["missing"]["proposed_slots"]):
            ep = ("missing", "proposed_slots", i)
            o.append(f'<tr><td><b>{escape(e["slot"])}</b><br><span class="sm">{escape(e["group"])} · {escape(e["status_today"])}</span></td><td>{escape(e["what"])}</td>'
                     f'<td><b>{e["n_records"]}</b>{key(ep+("n_records",))}</td><td>{escape(", ".join(f"{t} {c}" for t, c in e["types"].items()))}</td></tr>')
        o.append("</tbody></table></div>")
    o.append(f'<details><summary>Owner decisions blocking a landing: {n("counts","owner_decisions_distinct")} distinct, on {n("counts","landings_with_owner_decision")} landings</summary><ol class="dl">')
    for i, d in enumerate(A["missing"]["owner_decisions"]):
        dp = ("missing", "owner_decisions", i)
        o.append(f'<li>{escape(d["decision"])} <span class="sm">({n(*dp, "n_records")} records; slots {escape(", ".join(d["slots"]))})</span></li>')
    o.append("</ol></details>")
    return "\n".join(o)


# ------------------------------------------------------------------ instruments (one row per instrument)
GROUP_LABEL = {"HELD": "Held positions", "MAPPED_NOT_IN_EXPORT": "In the mapping, not in the latest broker export",
               "CANDIDATE": "Research candidates (not held)", "UNIVERSE": "Alert universe", "INDEX_COMMODITY_FX": "Index, commodity, FX, crypto",
               "UNRESOLVED": "Not matched to any known instrument", "NOT RESOLVED YET": "Not resolved yet"}
ROLES = ["support", "resistance", "target", "stop", "entry"]
BASIS_TXT = {"underlying": "", "certificate": "certificate price", "VIX": "VIX points"}


def level_html(lv, rid=None):
    basis = (" " + badge("certificate price, not the stock", "bad")) if lv["certificate"] else \
            ("" if lv["basis"] == "underlying" else " " + badge(BASIS_TXT.get(lv["basis"], lv["basis"]), "warn"))
    return (f'<span class="lv"><b>{escape(lv.get("role", lv.get("kind", "")))}</b> {escape(str(lv["value_text"]))} {escape(str(lv["unit"]))}{basis}'
            f'<span class="sm"> ({escape(lv["kind"])}{", " + escape(rid) if rid else ""})</span></span>')


def levels_html(levels):
    return "; ".join(level_html(lv) for lv in levels)


def pdf_href(path, page):
    pth = Path(path)
    pth = pth if pth.is_absolute() else ROOT / pth
    return pth.as_uri() + (f"#page={page}" if page else "")


def instruments():
    V = A["views"]["instruments"]
    vp = ("views", "instruments")
    resolved_note = (f'Rows are grouped by the instrument matching of each source (<span title="{escape(", ".join(V["resolved_files"]))}">file</span>); a source that has not been matched shows "Not resolved yet".'
                     if V["resolved_files"] else
                     'No instrument matching has run yet, so every row shows "Not resolved yet"; held, candidate and index groups appear once it has.')
    notinstr = ", ".join(f'{escape(k)} {n(*vp, "not_instrument_by_type", k)}' for k in V["not_instrument_by_type"])
    out = [f'<p class="note">One card per instrument (stock, index, commodity, FX, crypto) with every record about it from all sources. '
           f'{n(*vp, "n_instruments")} instruments hold {n(*vp, "n_records_in_view")} records; {n(*vp, "n_records_not_instrument")} records are not about one instrument '
           f'(macro, sector, event, whole market): {notinstr}; they stay in the other sections. {resolved_note} '
           'Levels show the role (support, resistance, target, stop, entry) and their basis; a certificate price is the price of the product, not of the stock. '
           'Every quote links to its PDF page. No levels are invented: each value is text copied from the source and checked by code.</p>']
    last = None
    for i, row in enumerate(V["rows"]):
        rp_ = vp + ("rows", i)
        if row["group"] != last:
            last = row["group"]
            out.append(f'<h3>{escape(GROUP_LABEL.get(last, last))} <span class="sm">{n(*vp, "groups", last)} instruments{key(vp+("groups", last))}</span></h3>')
        ids = "; ".join(f'{escape(k)} {escape(", ".join(v))}' for k, v in row["ids_as_printed"].items())
        who = escape(" ".join(x for x in (row.get("canonical"), row.get("ticker")) if x))
        head = (f'<div class="row"><span class="tag">{escape(row["name"])}</span><span>{badge(row["kind"] or "kind unknown", "info")} {badge(GROUP_LABEL.get(row["group"], row["group"]), "ok" if row["group"] in ("HELD", "CANDIDATE", "UNIVERSE") else "warn" if row["group"] in ("NOT RESOLVED YET", "MAPPED_NOT_IN_EXPORT") else "info")}'
                f'{" " + badge("mixed directions", "warn") if row["mixed_directions"] else ""}'
                f'{" " + badge("certificate levels", "warn") if row["has_certificate_levels"] else ""}</span></div>'
                f'<p class="sm">{who + " · " if who else ""}{n(*rp_, "n_records")} records: '
                + ", ".join(f'{escape(t)} {c}' for t, c in row["types"].items())
                + f' · directions: ' + ", ".join(f'{escape(d)} {c}' for d, c in row["directions"].items())
                + (f' · claim by: {escape(", ".join(row["claim_by"]))}' if row["claim_by"] else "")
                + f'{key(rp_)}' + (f'<br>ids as printed: {ids}' if ids else "") + "</p>")
        if row["n_levels"]:
            lv = '<div class="lvs">'
            for role in ROLES:
                for x in row["levels_by_role"].get(role, []):
                    cert = badge("certificate price", "bad") if x["certificate"] else (badge("VIX points", "warn") if x["basis"] == "VIX" else "")
                    lv += f'<span class="lv"><b>{role}</b> {escape(str(x["value_text"]))} {escape(str(x["unit"]))} {cert}<span class="sm"> {escape(x["kind"])}, {escape(x["record_id"])}</span></span>'
            ref = row["levels_by_role"].get("reference", [])
            if ref:
                lv += f'<details><summary class="sm">{len(ref)} reference levels (last, close, high, low, moving averages)</summary>' + \
                      "".join(f'<span class="lv">{escape(str(x["value_text"]))} {escape(str(x["unit"]))}<span class="sm"> {escape(x["kind"])}, {escape(x["record_id"])}</span></span>' for x in ref) + "</details>"
            lv += "</div>"
        else:
            lv = '<p class="sm">no levels in the source for this instrument</p>'
        rows = ""
        for j, x in enumerate(row["records"]):
            xp = rp_ + ("records", j)
            ex = expiry_badge(x["id"]) if x["id"] in RI else ""
            rows += (f'<tr><td><a href="#rec-{escape(x["id"])}">{escape(x["id"])}</a></td><td>{escape(x["type"])}</td>'
                     f'<td><b>{escape(x["direction"])}</b>{key(xp+("direction",))}</td>'
                     f'<td>{levels_html(x["levels"]) if x["levels"] else "<span class=sm>none</span>"}</td>'
                     f'<td>{escape(x["claim_by"] or "")}</td><td>{escape(x["said_on"] or "not stated")}</td><td>{ex}</td>'
                     f'<td class="q">“{escape(short(x["quote"], 140))}”<br><a href="{escape(pdf_href(x["path"], x["page"]))}">{escape(Path(x["path"]).name)}{", p. " + str(x["page"]) if x["page"] else ""}</a>'
                     f'{" " + badge("quote verified", "ok") if x["verified"] else " " + badge("NOT VERIFIED", "bad")}</td></tr>')
        out.append(f'<div class="card inst">{head}{lv}<div class="scroll"><table class="it"><thead><tr><th>Record</th><th>Type</th><th>Direction</th><th>Levels</th>'
                   f'<th>Claim by</th><th>Said on</th><th>Expires</th><th>Quote and PDF page</th></tr></thead><tbody>{rows}</tbody></table></div></div>')
    return "\n".join(out)


# ------------------------------------------------------------------ g) records
def trace_link(route):
    """Link to the document trace page of a source, only if its trace.html exists."""
    root = HERE.parents[3]
    priv = root / "data" / "private" / "machine-c"
    for d in (root / "orchestration" / "machine-c-runs" / "runs-out" / route, priv / "orchestration" / "machine-c-runs" / "runs-out" / route, priv / "records" / route):
        if (d / "trace.html").is_file():
            t = d / "trace.html"
            return f'<p class="sm">Document trace: <a href="{escape(t.as_uri())}">{escape(str(t))}</a></p>'
    return ""


def records():
    o = []
    last_route = None
    for r in A["records"]:
        rid = r["id"]
        loc = r["locator"]
        if r["route"] != last_route:
            last_route = r["route"]
            o.append(f'<div class="srchd" style="grid-column:1/-1"><b>Source {escape(last_route)}: {escape(r["source"]["title"])}</b>{trace_link(last_route)}</div>')
        where = (f'segment {loc["segment_id"]}, t_start {loc["t_start"]} s' if "segment_id" in loc else f'p. {loc["page"]}' if "page" in loc else f'line {loc["line"]}')
        o.append(
            f'<div class="card" id="rec-{rid}"><div class="row"><span class="tag">{rid} · {escape(r["type"])}</span><span>{badge(r["route"], "info")} {ver_badge(rid)}</span></div>'
            f'<p class="sm">{escape(r["source"]["title"])} ({escape(r["source"]["kind"])}) · about {escape(r["entity"])} · direction <b>{escape(r["direction"])}</b>{key(rp(rid,"direction"))}'
            + (f' · claim by {escape(r["claim_by"])}{key(rp(rid,"claim_by"))}' if r.get("claim_by") else "")
            + (f' · type fit {escape(r["type_fit"])}' + (f' (nearest of the 7: {escape(r["highlight_type"])})' if r["type"] != r["highlight_type"] else "") if r.get("type_fit") and r["type_fit"] != "native" else "")
            + (f' · number: {escape(r["magnitude"])}{key(rp(rid,"magnitude"))}' if r["magnitude"] else "")
            + (f' · said on {escape(r["said_on"])}{key(rp(rid,"said_on"))}' if r["said_on"] else " · said on: not stated")
            + f'</p><blockquote>“{escape(r["quote"])}”<br><span class="sm">{escape(loc["path"])}, {where}{key(rp(rid,"locator"))}</span></blockquote>'
            + (f'<p class="sm">levels: {levels_html(r["levels"])}{key(rp(rid,"levels"))}</p>' if r["levels"] else "")
            + f'<p class="sm">expiry: {expiry_badge(rid)}<br>{escape(r["expiry_note"] or "")}</p><p class="why">{escape(r["why_it_matters"])}</p>'
            f'<p class="sm">lands in {n("records", RI[rid], "landing_count")} slots: '
            + " ".join(badge(f"{k} {v}", {"EXISTS": "ok", "UNUSED": "warn", "BUILD": "bad"}[k]) for k, v in r["statuses"].items()) + f'{key(rp(rid,"statuses"))}</p></div>')
    return '<div class="cards">' + "".join(o) + "</div>"


CSS = """
:root{--bg:#fff;--fg:#1b1f24;--mut:#5b6570;--card:#f4f6f8;--line:#d5dbe1;--acc:#1f5fbf;--ok:#1a7f37;--warn:#9a6700;--bad:#b42318;--okbg:#dcfce7;--warnbg:#fff1c2;--badbg:#fee4e2;--infobg:#e3edff}
@media (prefers-color-scheme:dark){:root{--bg:#10151b;--fg:#e6eaee;--mut:#9aa6b2;--card:#18202a;--line:#2b3644;--acc:#6ea8ff;--ok:#6ee7a0;--warn:#f5c451;--bad:#ff9b92;--okbg:#12361f;--warnbg:#4a3b0c;--badbg:#4a1d19;--infobg:#1b2c4a}}
*{box-sizing:border-box}
body{margin:0;padding:12px;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,Segoe UI,Arial,sans-serif;max-width:1280px;margin-inline:auto}
h1{font-size:1.35rem;margin:.2rem 0}h2{font-size:1.15rem;margin:1.8rem 0 .5rem;border-bottom:1px solid var(--line);padding-bottom:.2rem}h3{font-size:1rem;margin:1.1rem 0 .3rem}
.bl{font-size:1.05rem;margin:.4rem 0}.sub{color:var(--mut);font-size:.88rem}
.k{color:var(--mut);font-size:.62rem;font-weight:400;margin-left:2px;word-break:break-all}.sm{color:var(--mut);font-size:.8rem}
.note{background:var(--card);border:1px dashed var(--line);border-radius:6px;padding:6px 10px;font-size:.82rem;color:var(--mut)}
.b{display:inline-block;padding:1px 7px;border-radius:10px;font-size:.72rem;font-weight:600;white-space:nowrap}
.b.ok{background:var(--okbg);color:var(--ok)}.b.warn{background:var(--warnbg);color:var(--warn)}.b.bad{background:var(--badbg);color:var(--bad)}.b.info{background:var(--infobg);color:var(--acc)}
.tag{font-weight:600;color:var(--acc)}.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
.row{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center}
svg.flow{min-width:1000px;width:100%;height:auto;display:block}
svg .cap{font:600 12px system-ui;fill:var(--mut)}svg .nt{font:600 12.5px system-ui;fill:var(--fg)}svg .ns{font:11px system-ui;fill:var(--mut)}svg .gt{font:700 12px system-ui;fill:var(--acc)}
svg .node{fill:var(--card);stroke:var(--line)}svg .grp{fill:none;stroke:var(--line);stroke-dasharray:2 3}svg .owner{fill:var(--infobg);stroke:var(--acc)}
.edge{fill:none;opacity:.62}.edge.neutral{stroke:var(--mut);opacity:.35}.st-EXISTS.edge{stroke:var(--ok)}.st-UNUSED.edge{stroke:var(--warn)}.st-BUILD.edge{stroke:var(--bad);stroke-dasharray:7 4}
table{border-collapse:collapse;width:100%}th,td{border:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top;font-size:.83rem}thead th{background:var(--card)}
.mtx{min-width:900px}.mtx th.stick{position:sticky;left:0;background:var(--card);min-width:190px;max-width:230px;z-index:1}
.mx{text-align:center;padding:2px 0;width:26px;font-weight:700;font-size:.78rem}.mx.empty{color:var(--line)}
td.st-EXISTS{background:var(--okbg);color:var(--ok)}td.st-UNUSED{background:var(--warnbg);color:var(--warn)}td.st-BUILD{background:var(--badbg);color:var(--bad)}.mx.tot{color:var(--mut);font-weight:600}
th.rot{padding:3px 2px;text-align:center}th.rot span{writing-mode:vertical-rl;transform:rotate(180deg);font-size:.72rem}.grp-h{text-align:center;color:var(--acc)}
.detc{min-width:230px}ul.dl,ol.dl{margin:.3rem 0;padding-left:1.1rem}ul.dl li,ol.dl li{margin:.25rem 0}details summary{cursor:pointer}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px;align-items:start}
.cmp,.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px}
.cmp .quad{display:grid;grid-template-columns:1fr;gap:6px}.cmp ul{margin:.1rem 0;padding-left:1.1rem}.cmp li{margin:.25rem 0}.line{margin:.5rem 0 0;color:var(--acc);font-size:.8rem;text-transform:uppercase;letter-spacing:.04em}
.cmp .q{color:var(--mut);font-size:.8rem;list-style:none;margin-left:-1rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:10px}blockquote{margin:.4rem 0;padding:.2rem .6rem;border-left:3px solid var(--acc)}.why{margin:.3rem 0}
.pt td ul{margin:.1rem;padding-left:1rem}.legend{margin:.4rem 0}
.hist{margin:.4rem 0;font-size:.85rem}.inst{margin:.5rem 0}.lvs{display:flex;flex-wrap:wrap;gap:4px 10px;margin:.3rem 0}.lv{border:1px solid var(--line);border-radius:6px;padding:1px 6px;background:var(--bg);font-size:.82rem}
table.it th,table.it td{font-size:.78rem}table.it td.q{min-width:260px}
@media (max-width:480px){body{padding:8px;font-size:14px}h1{font-size:1.15rem}}
"""


def page():
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>IPOS research flow: records, instruments, landings</title><style>{CSS}</style></head><body>
{header()}
<h2>Instruments: every record about each stock, index, commodity and currency</h2>
{instruments()}
<h2>Flow: sources → records → slots → owner</h2>
{flow_svg()}
<h2>Landing matrix: every record × every slot used</h2>
{matrix()}
<h2>Dashboard view (proposed)</h2>
{dashboard()}
<h2>Portfolio (Machine B): today vs proposed</h2>
{portfolio()}
<h2>What is missing</h2>
{missing()}
<h2>Records by source</h2>
{records()}
<hr><p class="sub">Run stamp: records loaded {escape(A["meta"]["built_at"])} from {escape(", ".join(A["meta"]["folders"]))}; snapshot as of {escape(A["meta"]["snapshot_as_of"])}. <a href="{escape(START_LINK)}">Back to the start page</a>.</p>
<details class="sub"><summary>Loader notes ({len(A["validation"]["warnings"])} warnings)</summary><ul class="dl">{"".join("<li>" + escape(w) + "</li>" for w in A["validation"]["warnings"]) or "<li>none</li>"}</ul></details></p>
</body></html>"""
    (OUT_DIR / "research_flow.html").write_text(html, encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ AGG.md
def agg_md():
    V = A["verification"]
    feeds = A["missing"]["feeds"]
    g = A["views"]["dashboard"]["groups"]
    pol = next(x for x in g if x["id"] == "policy_path")
    L = []
    L.append("# AGG: routes R1, R2, R3 on one page\n")
    L.append("## Bottom line\n")
    L.append(f"- {C['records_total']} records from {C['sources_total']} sources, {C['landings_total']} landings into {C['slots_used']} slots; the page is `research_flow.html`.")
    L.append(f"- {C['records_with_exists_landing']} records land somewhere today, but {C['records_only_label_landing']} of those land only as a note or label (slots A8, P_WATCH, B3, B7, B9); {C['records_with_working_landing_beyond_label']} reach a working check or panel.")
    L.append(f"- {C['records_with_build_landing']} records need something built; {C['records_with_no_exists_landing']} have no working landing. Landings: {C['landings_by_status']['EXISTS']} EXISTS, {C['landings_by_status']['UNUSED']} UNUSED, {C['landings_by_status']['BUILD']} BUILD.")
    exp_ids = ", ".join(r["id"] for r in A["records"] if r["expiry_status"] == "EXPIRED")
    L.append(f"- {C['records_expired_at_ingest']} records are already expired on {A['meta']['today']} ({exp_ids}); {C['records_no_expiry_date']} carry no expiry date; {C['records_active']} are active with a date. The owner must set a default expiry before any landing may affect a number.")
    L.append(f"- The policy-rate path has {pol['n_directions']} different directions across the 3 sources ({', '.join(f'{k} {v}' for k, v in pol['directions'].items())}); the calendar has no FOMC date after {next(e for e in A['calendar']['events'] if e['name'] == 'FOMC decision')['last_listed']}. Top missing feed: {feeds[0]['label']} ({feeds[0]['n_records']} records).\n")
    L.append("## Counts\n")
    L.append("| Count | Value |\n|---|---|")
    L.append(f"| Records per route | {', '.join(f'{k} {v}' for k, v in C['records_by_route'].items())} |")
    L.append(f"| Records per real type (proposed_type, else highlight_type) | {', '.join(f'{k} {v}' for k, v in C['records_by_type'].items() if v)} |")
    L.append(f"| Type fit / format version | {', '.join(f'{k} {v}' for k, v in C['records_by_type_fit'].items())}; {', '.join(f'v{k} {v}' for k, v in C['records_by_format_version'].items())} |")
    L.append(f"| Chart levels | {C['levels_total']} in {C['records_with_levels']} records; {C['levels_certificate']} certificate prices; by role {', '.join(f'{k} {v}' for k, v in C['levels_by_role'].items())} |")
    L.append(f"| Instrument view | {A['views']['instruments']['n_instruments']} instruments, {A['views']['instruments']['n_records_in_view']} records; groups {', '.join(f'{k} {v}' for k, v in A['views']['instruments']['groups'].items())} |")
    L.append(f"| Landings per slot | {', '.join(f'{k} {v}' for k, v in C['landings_by_slot'].items())} |")
    L.append(f"| Landings per consumer | {', '.join(f'{k} {v}' for k, v in C['landings_by_consumer'].items())} |")
    L.append(f"| Landings per status | {', '.join(f'{k} {v}' for k, v in C['landings_by_status'].items())} |")
    L.append(f"| Landings per machine group and status | {'; '.join(g_ + ': ' + ', '.join(f'{k} {v}' for k, v in d.items()) for g_, d in C['landings_by_group_status'].items())} |")
    L.append(f"| Expiry at ingest | EXPIRED {C['records_expired_at_ingest']}, NO DATE {C['records_no_expiry_date']}, ACTIVE {C['records_active']} |")
    L.append(f"| Distinct owner decisions | {C['owner_decisions_distinct']} on {C['landings_with_owner_decision']} landings |")
    L.append("\nSource of every count: `aggregate.json` key `counts`.\n")
    L.append("## Verification and contract check\n")
    L.append(f"- Quotes verified: {V['verified']}/{V['total']} (whitespace-normalised exact match; markdown: quote starts on the locator line; transcript: quote inside the named segment and t_start equal; pdf: quote on the locator page and file sha256 equal; max 30 words).")
    if V["failures"]:
        for f in V["failures"]:
            L.append(f"- FAILED {f['id']}: {f['detail']}")
    else:
        L.append("- Verification failures: none.")
    L.append(f"- Contract validation: {A['validation']['n_errors']} errors (field presence, enums, slot IDs, record/landing pairing, ISO dates, 30-word cap).")
    for w in A["validation"]["warnings"]:
        L.append(f"- Warning: {w}")
    gold = next((f for f in feeds if f["concept"] == "gold_real_yield"), None)
    if gold:
        L.append(f"- Route discrepancy: {gold['check']['note']}")
    L.append("")
    L.append("## Ranked missing list (de-duplicated across routes)\n")
    L.append("| # | Missing | Records | Slot IDs |\n|---|---|---|---|")
    for i, f in enumerate(feeds, 1):
        L.append(f"| {i} | {f['label']} | {f['n_records']}: {', '.join(f['records'])} | {', '.join(f['slots'])} |")
    L.append("\nSlots to build, ranked by records:\n")
    L.append("| Slot | Records |\n|---|---|")
    for b in A["missing"]["build_slots"]:
        L.append(f"| {b['slot']} | {b['n_records']}: {', '.join(b['records'])} |")
    L.append("\n## Commands log\n")
    L.append("```\n"
             "cat CONTRACT.md; cat R1..R3/highlights.json landing.json; tail R1..R3/R<n>.md; read RUN-04/build_panel.py, verify_quotes.py\n"
             "python3 -c (read-only) on snapshot.json: keys of indicators, modules, overall, regime, events, macro_portfolio_decision.gating\n"
             "python3 aggregate.py            # exit 0; wrote aggregate.json, printed the counts\n"
             "python3 build_page.py           # wrote research_flow.html and AGG.md from aggregate.json\n"
             "```\n"
             "Interpreter: system `python3` (standard library only); the repo `.venv` was not touched. No git command, no write outside `runs-out/AGG/`.\n")
    (OUT_DIR / "AGG.md").write_text("\n".join(L), encoding="utf-8")


page()
if _a.html_only:
    print("wrote research_flow.html")
else:
    agg_md()
    print("wrote research_flow.html and AGG.md")
