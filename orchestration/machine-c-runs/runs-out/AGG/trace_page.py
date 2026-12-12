"""Machine C document trace page: how ONE research document entered the machines.

Reads only files and computes everything by code (no LLM text, no invented values).
  --records DIR     records folder of one document (highlights.json, landing.json) [required]
  --aggregate PATH  aggregate.json (default: private AGG aggregate.json)
  --out PATH        output html (default: DIR/trace.html)
Also writes DIR/extracted_text.txt (PDF text with '=== page N ===' markers).
Run with the repo venv: .venv\\Scripts\\python.exe -I orchestration\\machine-c-runs\\runs-out\\AGG\\trace_page.py --records DIR
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import statistics
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
DEF_AGG = ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "AGG" / "aggregate.json"

ap = argparse.ArgumentParser(description="Build trace.html for one research document (records folder).")
ap.add_argument("--records", required=True, metavar="DIR", help="records folder (highlights.json, landing.json)")
ap.add_argument("--aggregate", metavar="PATH", default=str(DEF_AGG), help="aggregate.json (default: private AGG folder)")
ap.add_argument("--out", metavar="PATH", default=None, help="output html (default: DIR/trace.html)")
ap.add_argument("--original", metavar="PATH", default=None, help="original document path (default: found in the stage report)")
ap.add_argument("--stage-report", metavar="PATH", default=None, help="stage report .md (default: docs/machine-c/test-run-*-<name>.md)")
ap.add_argument("--start-link", metavar="URL", default=None,
                help="link to the start page (default: relative path from the output file to data/exports/index.html)")
args = ap.parse_args()

DIR = Path(args.records).resolve()
if not (DIR / "highlights.json").is_file() or not (DIR / "landing.json").is_file():
    sys.exit(f"trace_page.py: ERROR: {DIR} needs highlights.json and landing.json")
OUT = Path(args.out).resolve() if args.out else DIR / "trace.html"
AGGP = Path(args.aggregate).resolve()
START_LINK = args.start_link or os.path.relpath(ROOT / "data" / "exports" / "index.html", OUT.parent).replace("\\", "/")
ROUTE = DIR.name

RECS = json.loads((DIR / "highlights.json").read_text(encoding="utf-8"))
LANDS = json.loads((DIR / "landing.json").read_text(encoding="utf-8"))
AGG = json.loads(AGGP.read_text(encoding="utf-8")) if AGGP.is_file() else None
SLOTDEF = AGG["slots"] if AGG else {}


# ------------------------------------------------------------------ helpers
def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def uri(p):
    return Path(p).resolve().as_uri()


def link(p, label=None, frag=""):
    """clickable file link; the full path is always visible as text."""
    p = Path(p)
    return f'<a href="{escape(uri(p) + frag)}">{escape(label or str(p))}</a>'


def rel(p):
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p)


def resolve_path(s):
    p = Path(s)
    return p if p.is_absolute() else ROOT / p


def badge(txt, cls):
    return f'<span class="b {cls}">{escape(txt)}</span>'


def slot_key(s):
    m = re.match(r"([A-Z]+)_?(\w*)", s)
    num = re.match(r"[A-Z]+(\d+)$", s)
    return (0 if s.startswith("A") and num else 1 if s.startswith("B") and num else 2, int(num.group(1)) if num else 0, s)


ST_CLS = {"EXISTS": "ok", "UNUSED": "warn", "BUILD": "bad"}
ST_LTR = {"EXISTS": "E", "UNUSED": "U", "BUILD": "B"}

V2_FIELDS = ("proposed_type", "type_fit", "claim_by", "levels", "instrument", "level_basis", "chunk_id")
ROLE_WORDS = (("stop", "stop"), ("invalidation", "stop"), ("target", "target"), ("resistance", "resistance"), ("support", "support"))


def real_type(r):
    return r.get("proposed_type") or r["highlight_type"]


def level_role(kind):
    k = kind.lower()
    for w, role in ROLE_WORDS:
        if w in k:
            return role
    return "entry" if k.startswith("entry") else "reference"


def levels_cell(r):
    out = []
    for lv in r.get("levels") or []:
        cert = " " + badge("certificate price, not the stock", "bad") if lv.get("basis") == "certificate" else (
            " " + badge("VIX points", "warn") if lv.get("basis") == "VIX" else "")
        out.append(f"<b>{level_role(lv['kind'])}</b> {escape(str(lv['value_text']))} {escape(str(lv['unit']))}{cert}"
                   f" <span class='sm'>({escape(lv['kind'])}; value {escape(str(lv['value']))}; in quote: {'yes' if lv.get('in_quote') else 'no'}; chunk {escape(str(lv.get('source_chunk')))})</span>")
    return "<br>".join(out)


PROP_ID = lambda l: (l.get("proposed_slot") or "").split()[0] if l.get("proposed_slot") else None  # noqa: E731

# ------------------------------------------------------------------ locate documents
locs = {}
for r in RECS:
    p = (r.get("locator") or {}).get("path")
    if p:
        locs.setdefault(p, []).append(r["id"])
INTAKE_S = max(locs, key=lambda k: len(locs[k])) if locs else None
INTAKE = resolve_path(INTAKE_S) if INTAKE_S else None
DOCNAME = INTAKE.name if INTAKE else ROUTE

slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", ROUTE)
if args.stage_report:
    STAGE = Path(args.stage_report).resolve()
else:
    cands = sorted((ROOT / "docs" / "machine-c").glob(f"test-run-*{slug}*.md"))
    STAGE = cands[-1] if cands else None
STAGE_LINES = STAGE.read_text(encoding="utf-8").splitlines() if STAGE and STAGE.is_file() else []

ORIG = Path(args.original) if args.original else None
if ORIG is None and INTAKE:
    for ln in STAGE_LINES:
        m = re.search(r"([A-Za-z]:\\[^`|]*?" + re.escape(INTAKE.name) + ")", ln)
        if m:
            ORIG = Path(m.group(1))
            break

# ------------------------------------------------------------------ extract (extract_pdf) and verify (verify_pdf_quote)
from ipos.evidence.document_adapter import extract_pdf, verify_pdf_quote  # noqa: E402

DOCS = {}
for s in locs:
    p = resolve_path(s)
    try:
        DOCS[s] = extract_pdf(p) if p.is_file() else None
    except Exception as e:  # noqa: BLE001
        DOCS[s] = f"extract failed: {type(e).__name__}: {e}"
DOC = DOCS.get(INTAKE_S) if INTAKE_S else None
DOC = DOC if (DOC is not None and not isinstance(DOC, str)) else None

EXTRACT_TXT = DIR / "extracted_text.txt"
if DOC:
    EXTRACT_TXT.write_text("".join(f"=== page {p.page_number} ===\n{p.text}\n" for p in DOC.pages), encoding="utf-8")

page_chars = [len(p.text) for p in DOC.pages] if DOC else []
median_chars = statistics.median(page_chars) if page_chars else 0
img_counts = {}
if DOC:
    try:
        from pypdf import PdfReader
        rd = PdfReader(str(INTAKE))
        for i, pg in enumerate(rd.pages):
            try:
                img_counts[i + 1] = len(pg.images)
            except Exception:  # noqa: BLE001
                img_counts[i + 1] = None
    except Exception:  # noqa: BLE001
        pass
LOWTEXT = [i + 1 for i, c in enumerate(page_chars) if c < 0.25 * median_chars]  # rule shown on page

VER = {}
for r in RECS:
    loc = r.get("locator") or {}
    d = DOCS.get(loc.get("path"))
    v = {"found": False, "page_ok": False, "sha_ok": False, "chars_ok": None, "verified": False, "page": None, "detail": ""}
    if d is None or isinstance(d, str) or "page" not in loc:
        v["detail"] = d if isinstance(d, str) else ("document not found" if d is None else "locator has no page (not a PDF locator)")
    else:
        try:
            g = verify_pdf_quote(d, r["quote"])
            v.update(found=True, page=g.page_number, page_ok=(g.page_number == loc["page"]),
                     sha_ok=(d.sha256 == loc.get("sha256")))
            if "start_char" in loc:
                v["chars_ok"] = (g.start_char == loc["start_char"] and g.end_char == loc["end_char"])
            v["verified"] = v["found"] and v["page_ok"] and v["sha_ok"]
            v["detail"] = f"quote found on page {g.page_number} (chars {g.start_char}-{g.end_char})"
        except ValueError as e:
            v["detail"] = str(e)[:120]
    VER[r["id"]] = v
N_VER = sum(v["verified"] for v in VER.values())

# ------------------------------------------------------------------ real intake check (live)
INTAKE_CHECK = None
if INTAKE and INTAKE.is_file():
    try:
        from ipos.evidence.ingest import discover_research_inbox
        found = discover_research_inbox(INTAKE.parent)
        INTAKE_CHECK = {"ok": True, "n": len(found), "pdf_found": any(Path(x).resolve() == INTAKE for x in found)}
    except Exception as e:  # noqa: BLE001
        INTAKE_CHECK = {"ok": False, "err": f"{type(e).__name__}: {e}"}

# ------------------------------------------------------------------ weekly-run loader scan
TOKENS = ("highlights.json", "landing.json", "machine-c/records", "machine-c\\records", "machine_c", "machine-c-runs")
SCAN, HITS = 0, []
for sub, pats in (("ipos", ("*.py",)), ("scripts", ("*.py", "*.ps1", "*.sh", "*.bat", "*.cmd")), ("configs", ("*.yaml", "*.yml"))):
    for pat in pats:
        for f in sorted((ROOT / sub).rglob(pat)):
            if "__pycache__" in f.parts:
                continue
            SCAN += 1
            try:
                t = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if any(k in t for k in TOKENS):
                HITS.append(rel(f))
LOADED_WEEKLY = len(HITS)  # files in the weekly-run code that mention the records folder

# ------------------------------------------------------------------ landing summary
LC = {"EXISTS": 0, "UNUSED": 0, "BUILD": 0}
for l in LANDS:
    LC[l["status"]] += 1
SLOTS_USED = sorted({l["slot"] for l in LANDS}, key=slot_key)
CONSUMER_OF = {}
for l in LANDS:
    CONSUMER_OF.setdefault(l["slot"], l["consumer"])
for _s in CONSUMER_OF:  # slots whose contract meaning is the forecast scorecard form their own destination column
    if "scorecard" in (SLOTDEF.get(_s) or {}).get("what", "").lower():
        CONSUMER_OF[_s] = "Scorecard"
PROP_SLOTS = sorted({PROP_ID(l) for l in LANDS if PROP_ID(l)}, key=slot_key)
GROUP_CONSUMER = {"Machine A": "MachineA", "Machine B": "MachineB", "Report": "Report"}


def prop_consumer(s):
    g = (SLOTDEF.get(s) or {}).get("group")
    return GROUP_CONSUMER.get(g) or ("MachineA" if s.startswith("A") else "MachineB" if s.startswith("B") else "Report")


GROUPS = [("MachineA", "Machine A"), ("MachineB", "Machine B"), ("Report", "Report panels"), ("Scorecard", "Scorecard")]

# ------------------------------------------------------------------ views
VIEWS = [
    ("Weekly report", ROOT / "data" / "exports" / "latest.html"),
    ("Machine A dashboard", ROOT / "data" / "exports" / "machine-a" / "dashboard.html"),
    ("Research page (Machine C)", AGGP.parent / "research_flow.html"),
]
VIEW_ROWS = []
for name, p in VIEWS:
    row = {"name": name, "path": p, "exists": p.is_file(), "ids": [], "pdfname": False, "anchors": False}
    if row["exists"]:
        t = p.read_text(encoding="utf-8", errors="replace")
        for r in RECS:
            if re.search(r"(?<![\w-])" + re.escape(r["id"]) + r"(?![\w-])", t):
                row["ids"].append(r["id"])
        row["pdfname"] = bool(INTAKE and INTAKE.name in t)
        row["anchors"] = all(f'id="rec-{r["id"]}"' in t for r in RECS)
        row["mtime"] = datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        row["size"] = p.stat().st_size
    row["shows"] = bool(row["ids"])
    VIEW_ROWS.append(row)
SHOWN_IN = [v["name"] for v in VIEW_ROWS if v["shows"]]
RESEARCH_ROW = VIEW_ROWS[2]


def shown_text():
    if not SHOWN_IN:
        return "none"
    if SHOWN_IN == ["Research page (Machine C)"]:
        return "research page only"
    return ", ".join(SHOWN_IN)


# ------------------------------------------------------------------ numbers (from aggregate.json landings)
def agg_numbers(rid):
    if not AGG:
        return None
    seen, rows = {}, []
    for l in AGG["landings"]:
        if l.get("record_id") != rid or l.get("route") != ROUTE:
            continue
        for nmb in l.get("numbers", []):
            k = nmb.get("canonical") or nmb.get("concept") or nmb.get("raw")
            if k not in seen:
                seen[k] = dict(nmb, slots=[])
                rows.append(seen[k])
            seen[k]["slots"].append(l["slot"])
    return rows


def agg_block(rid):
    if not AGG:
        return None
    return AGG["views"]["dashboard"]["blocks"].get(rid)


AGG_HAS_ROUTE = bool(AGG and ROUTE in AGG["routes"])
NUM_RES = NUM_MISS = 0
NUMROWS = {}
for r in RECS:
    NUMROWS[r["id"]] = agg_numbers(r["id"]) if AGG_HAS_ROUTE else None
    for nmb in NUMROWS[r["id"]] or []:
        if nmb["status"] == "RESOLVED":
            NUM_RES += 1
        else:
            NUM_MISS += 1

# ------------------------------------------------------------------ flow status
if INTAKE_CHECK and INTAKE_CHECK.get("ok") and INTAKE_CHECK["pdf_found"]:
    st_arrive = ("worked", "real intake finds the file")
elif INTAKE and INTAKE.is_file():
    st_arrive = ("standin", "hand copy; real intake ignores it")
else:
    st_arrive = ("broken", "intake copy missing")
st_extract = ("worked", "extract_pdf ran now") if DOC else ("broken", "no text")
st_dissect = ("standin", "by hand; weekly step I2 not built")
st_verify = ("worked", "by code, now") if N_VER == len(RECS) and RECS else ("broken", "quotes fail")
st_numbers = ("worked", "from snapshot, by code") if AGG_HAS_ROUTE else ("broken", "route not in aggregate.json")
st_land = ("notbuilt", f"loaded by weekly run: {LOADED_WEEKLY}") if LOADED_WEEKLY == 0 else ("standin", "partly loaded")
if len(SHOWN_IN) == 0:
    st_shown = ("notbuilt", "no operator view shows it")
elif SHOWN_IN == ["Research page (Machine C)"]:
    st_shown = ("standin", "research page only (hand-built)")
else:
    st_shown = ("worked", "shown in " + str(len(SHOWN_IN)) + " views")
STATUS_LABEL = {"worked": "worked", "standin": "manual stand-in", "broken": "broken", "notbuilt": "not built"}

nrec = len(RECS)
BOTTOM = (f"{nrec} records; {len(LANDS)} landings: {LC['EXISTS']} slots exist in code, {LC['BUILD']} need building, "
          f"{LC['UNUSED']} unused; loaded by the weekly run: {LOADED_WEEKLY}; shown today in: {shown_text()}.")
TYPE_COUNT = {}
for _r in RECS:
    TYPE_COUNT[real_type(_r)] = TYPE_COUNT.get(real_type(_r), 0) + 1
N_LEVELS = sum(len(_r.get("levels") or []) for _r in RECS)
N_CERT = sum(1 for _r in RECS for _lv in (_r.get("levels") or []) if _lv.get("basis") == "certificate")
TYPE_LINE = ("Real types: " + ", ".join(f"{k} {v}" for k, v in sorted(TYPE_COUNT.items(), key=lambda kv: -kv[1]))
             + f". Levels: {N_LEVELS}, of which {N_CERT} certificate prices. Proposed new slots: " + (", ".join(PROP_SLOTS) or "none") + ".")
SAID = sorted({r["said_on"] for r in RECS if r.get("said_on")})
INGESTED = sorted({r["ingested_on"] for r in RECS if r.get("ingested_on")})

# ------------------------------------------------------------------ html sections
S = []


def section(sid, title, body):
    S.append(f'<h2 id="{sid}">{escape(title)}</h2>\n{body}')


def kv(rows):
    return "<table class='kv'>" + "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows) + "</table>"


# --- flow
def flow_box(num, title, count, st, href):
    cls, note = st
    return (f'<a class="fb {cls}" href="#{href}"><span class="n">{num}</span><b>{escape(title)}</b>'
            f'<span class="c">{escape(count)}</span><span class="t">{escape(STATUS_LABEL[cls])}</span>'
            f'<span class="x">{escape(note)}</span></a>')


land_box_count = f"{len(LANDS)} landings: {LC['EXISTS']} E / {LC['UNUSED']} U / {LC['BUILD']} B"
FLOW = '<div class="flow">' + '<span class="ar">&rarr;</span>'.join([
    flow_box(1, "Arrive", "1 file, " + (f"{INTAKE.stat().st_size:,} bytes" if INTAKE and INTAKE.is_file() else "missing"), st_arrive, "s1"),
    flow_box(2, "Extract text", f"{len(page_chars)} pages, {sum(page_chars):,} chars", st_extract, "s2"),
    flow_box(3, "Dissect into records", f"{nrec} records", st_dissect, "s3"),
    flow_box(4, "Verify quotes", f"{N_VER} of {nrec} verified", st_verify, "s4"),
    flow_box(5, "Resolve numbers", f"{NUM_RES} resolved, {NUM_MISS} FEED MISSING" if AGG_HAS_ROUTE else "no aggregate", st_numbers, "s5"),
    flow_box(6, "Land in Machine A / B / Report / Scorecard", land_box_count, st_land, "s6"),
    flow_box(7, "Shown to operator", f"{len(SHOWN_IN)} of {len(VIEW_ROWS)} views", st_shown, "s7"),
]) + "</div>"
LEGEND = (" ".join(badge(STATUS_LABEL[k], {"worked": "ok", "standin": "warn", "broken": "bad", "notbuilt": "nb"}[k]) for k in STATUS_LABEL)
          + ' <span class="sm">worked = code did it now; manual stand-in = done by hand, no weekly code; broken = failed; not built = no code exists.</span>')

# --- s1 arrive
def file_rows(label, p):
    p = Path(p) if p else None
    if not p or not p.is_file():
        return f"<tr><th>{label}</th><td>{escape(str(p))} {badge('MISSING', 'bad')}</td></tr>"
    return (f"<tr><th>{label}</th><td>{link(p)}<br><span class='sm'>sha256 <code>{sha256_file(p)}</code> &middot; "
            f"{p.stat().st_size:,} bytes</span></td></tr>")


arr = ["<table class='kv'>", file_rows("Original", ORIG), file_rows("Intake copy", INTAKE)]
if ORIG and INTAKE and ORIG.is_file() and INTAKE.is_file():
    same = sha256_file(ORIG) == sha256_file(INTAKE)
    arr.append(f"<tr><th>Copies identical</th><td>{badge('sha256 equal', 'ok') if same else badge('DIFFERENT', 'bad')}</td></tr>")
arr.append(f"<tr><th>Pages / characters</th><td>{len(page_chars)} pages, {sum(page_chars):,} characters (extract_pdf)</td></tr>")
imgs = [v for v in img_counts.values() if v is not None]
arr.append(f"<tr><th>Image-only / low-text pages</th><td>{', '.join(map(str, LOWTEXT)) or 'none'} "
           f"<span class='sm'>(rule: fewer than 25 % of the median page, median {median_chars:,.0f} chars; embedded images in the file: {sum(imgs) if imgs else 'unknown'})</span></td></tr>")
arr.append("</table>")
body = "".join(arr)
body += "<h3>What the real intake code does with this file today</h3>"
if INTAKE_CHECK and INTAKE_CHECK.get("ok"):
    body += (f"<p>Live check now: <code>ipos.evidence.ingest.discover_research_inbox({escape(rel(INTAKE.parent))})</code> returns "
             f"{INTAKE_CHECK['n']} file(s); this PDF found: "
             f"{badge('yes', 'ok') if INTAKE_CHECK['pdf_found'] else badge('NO: silently skipped', 'bad')}. "
             f"Code: <code>ipos/evidence/ingest.py</code> (suffix filter in <code>discover_research_inbox</code>).</p>")
elif INTAKE_CHECK:
    body += f"<p>Live check not runnable: {escape(INTAKE_CHECK['err'])}</p>"
sel = [(i + 1, ln) for i, ln in enumerate(STAGE_LINES) if ln.startswith(("| 1 ", "| 2 "))]
brk = []
in_brk = False
for i, ln in enumerate(STAGE_LINES):
    if ln.startswith("## Breaks"):
        in_brk = True
        continue
    if in_brk and ln.startswith("## "):
        break
    if in_brk and re.match(r"[123]\. ", ln):
        brk.append((i + 1, ln))
if STAGE and (sel or brk):
    body += f"<p>From the stage report {link(STAGE)} (quoted, with line numbers):</p><ul class='dl'>"
    for i, ln in sel + brk:
        body += f"<li><code>{escape(rel(STAGE))}:{i}</code> {escape(ln.strip('| ').replace(' | ', ' | '))}</li>"
    body += "</ul>"
else:
    body += "<p class='sm'>No stage report found for this document.</p>"
section("s1", "1. Arrive", body)

# --- s2 extract
if DOC:
    rows = "".join(
        f"<tr><td>{p.page_number}</td><td class='num'>{len(p.text):,}</td><td class='num'>{img_counts.get(p.page_number, '?')}</td>"
        f"<td>{badge('low text', 'warn') if p.page_number in LOWTEXT else ''}</td>"
        f"<td>{link(INTAKE, 'open page', '#page=' + str(p.page_number))}</td></tr>" for p in DOC.pages)
    body = (f"<p>Raw extracted text, every page marked <code>=== page N ===</code>: {link(EXTRACT_TXT)}</p>"
            f"<p class='sm'>Tool: <code>ipos/evidence/document_adapter.py</code> <code>extract_pdf</code> (pypdf, no OCR). Charts are images and are not read.</p>"
            f"<table><thead><tr><th>Page</th><th>Characters</th><th>Images</th><th>Flag</th><th>PDF</th></tr></thead><tbody>{rows}</tbody>"
            f"<tfoot><tr><th>Total</th><th class='num'>{sum(page_chars):,}</th><th class='num'>{sum(imgs) if imgs else '?'}</th><th></th><th></th></tr></tfoot></table>")
else:
    body = "<p>" + badge("no text extracted", "bad") + " document missing or unreadable.</p>"
section("s2", "2. Extract text", body)

# --- s3 dissect
DISS_LINE = next((i + 1 for i, ln in enumerate(STAGE_LINES) if ln.startswith("| 3 DISSECT")), None)
cards = []
for r in RECS:
    loc = r.get("locator") or {}
    p = resolve_path(loc["path"]) if loc.get("path") else None
    pagelink = link(p, f"open PDF at page {loc['page']}", f"#page={loc['page']}") if p and "page" in loc else ""
    fields = [(k, r.get(k)) for k in ("id", "highlight_type", "entity", "direction", "magnitude", "horizon", "condition",
                                      "stated_confidence", "said_on", "ingested_on", "expires_at")]
    ft = "".join(f"<tr><th>{k}</th><td>{escape(str(v)) if v is not None else '<span class=sm>null</span>'}</td></tr>" for k, v in fields)
    if any(k in r for k in V2_FIELDS):
        ft += (f"<tr><th>real type</th><td><b>{escape(real_type(r))}</b> <span class='sm'>(type_fit {escape(str(r.get('type_fit')))}; "
               f"nearest of the 7: {escape(r['highlight_type'])})</span></td></tr>")
        ft += f"<tr><th>claim_by</th><td>{escape(str(r.get('claim_by'))) if r.get('claim_by') else '<span class=sm>null</span>'}</td></tr>"
        if r.get("chunk_id"):
            ft += f"<tr><th>chunk_id</th><td>{escape(r['chunk_id'])}</td></tr>"
        if r.get("levels"):
            ft += f"<tr><th>levels</th><td>{levels_cell(r)}</td></tr>"
        ins = r.get("instrument")
        if isinstance(ins, dict):
            ids = "; ".join(f"{escape(k)} {escape(', '.join(v) if isinstance(v, list) else str(v))}" for k, v in (ins.get('ids_as_printed') or {}).items())
            ft += f"<tr><th>instrument</th><td>{escape(str(ins.get('name')))}<br><span class='sm'>ids as printed: {ids or 'none'}</span></td></tr>"
        if r.get("level_basis"):
            ft += f"<tr><th>level_basis</th><td>{badge(r['level_basis'], 'bad')}</td></tr>"
    ft += f"<tr><th>expiry_note</th><td>{escape(r.get('expiry_note') or '') or '<span class=sm>null</span>'}</td></tr>"
    ft += f"<tr><th>why_it_matters</th><td>{escape(r.get('why_it_matters') or '')}</td></tr>"
    ft += (f"<tr><th>locator</th><td>{escape(loc.get('path', ''))}, page {escape(str(loc.get('page')))}, chars "
           f"{escape(str(loc.get('start_char')))}-{escape(str(loc.get('end_char')))}<br><span class='sm'>sha256 <code>{escape(str(loc.get('sha256')))}</code></span><br>{pagelink}</td></tr>")
    cards.append(f'<div class="card" id="rec-{escape(r["id"])}"><div class="row"><b class="tag">{escape(r["id"])} &middot; {escape(real_type(r))}</b>'
                 f'<span>{badge("manual stand-in", "warn")}</span></div>'
                 f'<blockquote>{escape(r["quote"])}</blockquote><table class="kv">{ft}</table></div>')
body = ("<p>Who dissected: " + badge("manual stand-in", "warn") + f" The {nrec} records were written by a hand-run stand-in"
        + (f" (stage report <code>{escape(rel(STAGE))}:{DISS_LINE}</code>)" if DISS_LINE else "") + ", "
        "not by the weekly run. The recurring extraction step <b>I2</b> is <b>not built</b> "
        "(<code>docs/machine-c/build-inventory-2026-12-11.md:32</code>). Records file: " + link(DIR / "highlights.json")
        + (f"; route note: {link(DIR / 'R-MB.md')}" if (DIR / "R-MB.md").is_file() else "") + ".</p>"
        + '<div class="cards">' + "".join(cards) + "</div>")
section("s3", "3. Dissect into records", body)

# --- s4 verify
rows = ""
for r in RECS:
    v = VER[r["id"]]
    loc = r.get("locator") or {}
    yn = lambda ok: badge("yes", "ok") if ok else badge("NO", "bad")  # noqa: E731
    rows += (f"<tr><td><a href='#rec-{escape(r['id'])}'>{escape(r['id'])}</a></td><td>{yn(v['found'])}</td>"
             f"<td>{yn(v['page_ok'])} <span class='sm'>record p. {escape(str(loc.get('page')))}, found p. {escape(str(v['page']))}</span></td>"
             f"<td>{yn(v['sha_ok'])}</td><td>{'' if v['chars_ok'] is None else yn(v['chars_ok'])}</td>"
             f"<td>{badge('VERIFIED', 'ok') if v['verified'] else badge('FAILED', 'bad')}</td><td class='sm'>{escape(v['detail'])}</td></tr>")
body = (f"<p>Re-run now: <code>verify_pdf_quote(extract_pdf(pdf), quote)</code> (whitespace-only normalisation, never fuzzy). "
        f"Result: <b>{N_VER} of {nrec}</b> verified. A record is verified when the quote is found, the page equals the record's page, and the file sha256 equals the locator sha256.</p>"
        f"<table><thead><tr><th>Record</th><th>Quote found</th><th>Page match</th><th>sha256 match</th><th>Char range match</th><th>Result</th><th>Detail</th></tr></thead><tbody>{rows}</tbody></table>")
LV_ROWS, LV_BAD = "", 0
N_LEVELS_ALL = sum(len(r.get("levels") or []) for r in RECS)
CHUNKS = {}
if (DIR / "chunks.json").is_file():
    CHUNKS = {c["id"]: c for c in json.loads((DIR / "chunks.json").read_text(encoding="utf-8")).get("chunks", [])}


def _ns(t):
    return re.sub(r"\s+", "", t)


for r in RECS:
    d = DOCS.get((r.get("locator") or {}).get("path"))
    for lv in r.get("levels") or []:
        vt = _ns(str(lv["value_text"]))
        where = "NOT FOUND"
        if vt in _ns(r["quote"]):
            where = "quote"
        elif d is not None and not isinstance(d, str):
            pages = (CHUNKS.get(lv.get("source_chunk")) or {}).get("pages") or [(r.get("locator") or {}).get("page")]
            hit = [p for p in pages if isinstance(p, int) and 1 <= p <= len(d.pages) and vt in _ns(d.pages[p - 1].text)]
            if hit:
                where = "page " + ", ".join(map(str, hit))
        LV_BAD += where == "NOT FOUND"
        LV_ROWS += (f"<tr><td><a href='#rec-{escape(r['id'])}'>{escape(r['id'])}</a></td><td>{escape(level_role(lv['kind']))} <span class='sm'>({escape(lv['kind'])})</span></td>"
                    f"<td>{escape(str(lv['value_text']))} {escape(str(lv['unit']))}</td><td>{escape(str(lv['basis']))}"
                    f"{' ' + badge('certificate price', 'bad') if lv['basis'] == 'certificate' else ''}</td>"
                    f"<td>{badge(where, 'ok') if where != 'NOT FOUND' else badge(where, 'bad')}</td></tr>")
if LV_ROWS:
    body += (f"<h3>Levels check</h3><p>Each level's <code>value_text</code> is looked up now in the quote, else in the pages of its chunk "
             f"(whitespace ignored). Not found: <b>{LV_BAD}</b> of {N_LEVELS_ALL}.</p>"
             f"<table><thead><tr><th>Record</th><th>Role</th><th>Value as printed</th><th>Basis</th><th>Found in</th></tr></thead><tbody>{LV_ROWS}</tbody></table>")
section("s4", "4. Verify quotes", body)


# --- s5 numbers
def fmtv(v):
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


if not AGG:
    body = f"<p>{badge('aggregate.json not found', 'bad')} {escape(str(AGGP))}. Build it with aggregate.py.</p>"
elif not AGG_HAS_ROUTE:
    body = (f"<p>{badge('route not in aggregate.json', 'bad')} <code>{escape(ROUTE)}</code> is not in {link(AGGP)}; "
            f"rebuild with aggregate.py --records {escape(rel(DIR))}.</p>")
else:
    body = (f"<p>Source: {link(AGGP)} (snapshot as of <b>{escape(AGG['meta']['snapshot_as_of'])}</b>, aggregate built for today {escape(AGG['meta']['today'])}). "
            f"Resolved by code from the snapshot; a series that is not in the snapshot or registry shows FEED MISSING. {NUM_RES} resolved, {NUM_MISS} FEED MISSING.</p>")
    for r in RECS:
        rid = r["id"]
        rows = ""
        for nmb in NUMROWS[rid]:
            slots = ", ".join(sorted(set(nmb["slots"]), key=slot_key))
            if nmb["status"] == "RESOLVED":
                what = nmb.get("canonical") or nmb.get("raw")
                rows += (f"<tr><td>{escape(str(what))}</td><td>{badge('RESOLVED', 'ok')}</td><td class='num'><b>{escape(fmtv(nmb.get('value')))}</b></td>"
                         f"<td>{escape(str(nmb.get('date')))}{' ' + badge('STALE', 'bad') if nmb.get('stale') else ''}"
                         f"<br><span class='sm'>{escape(nmb.get('date_note') or '')}</span></td><td>{escape(slots)}</td></tr>")
            else:
                rows += (f"<tr><td>{escape(nmb.get('concept_label') or nmb.get('raw') or '')}</td><td>{badge('FEED MISSING', 'bad')}</td>"
                         f"<td></td><td></td><td>{escape(slots)}</td></tr>")
        comp = ""
        b = agg_block(rid)
        if b:
            sc = b.get("sign_check")
            if sc and sc.get("implied_sign_of_source_view") is None:
                comp += f"<li>Sign check: none (source direction is neutral or relative); IPOS {escape(str(sc.get('dimension')))} stance {fmtv(sc.get('stance_value'))}</li>"
            elif sc:
                comp += (f"<li>Sign check ({escape(sc['rule'])}): IPOS {escape(sc['dimension'])} stance {fmtv(sc['stance_value'])} is {escape(sc['stance_sign'])}; "
                         f"the source view implies {escape(sc['implied_sign_of_source_view'])}: {badge('same sign', 'ok') if sc['agrees'] else badge('opposite sign', 'bad')}</li>")
            lc = b.get("level_compare")
            if lc:
                comp += (f"<li>Level comparison: source {fmtv(lc['source_level_pct'])} vs snapshot {escape(lc['indicator'])} {fmtv(lc['snapshot_value'])} "
                         f"(difference {lc['difference_pp']:+.2f} pp). {escape(lc['note'])}</li>")
            for e in b.get("next_events", []):
                comp += (f"<li>Event {escape(e['name'])}: " + (f"passed (last {escape(str(e.get('last_passed') or e.get('snapshot_date')))})" if e.get("passed") else
                         f"next {escape(str(e.get('calendar_next_date') or e.get('snapshot_date')))}") + "</li>")
        if not rows:
            rows = "<tr><td colspan='5' class='sm'>no numbers needed by any landing of this record</td></tr>"
        body += (f"<h3 id='num-{escape(rid)}'>{escape(rid)} <span class='sm'>{escape(r['highlight_type'])} &middot; {escape(r['entity'])} &middot; {escape(str(r.get('magnitude') if r.get('magnitude') is not None else '-'))}</span></h3>"
                 f"<table><thead><tr><th>Series / field</th><th>Status</th><th>Value</th><th>Snapshot date</th><th>Needed by slot</th></tr></thead><tbody>{rows}</tbody></table>"
                 + (f"<ul class='dl'>{comp}</ul>" if comp else ""))
section("s5", "5. Numbers resolved from the snapshot", body)

# --- s6 landing
byrs = {(l["record_id"], l["slot"]): [] for l in LANDS}
for l in LANDS:
    byrs[(l["record_id"], l["slot"])].append(l)
COLS_OF = {c: [s for s in SLOTS_USED if CONSUMER_OF[s] == c] + [("*" + s) for s in PROP_SLOTS if prop_consumer(s) == c and s not in SLOTS_USED]
           for c, _ in GROUPS}
head1 = "".join(f"<th colspan='{len(COLS_OF[c])}' class='grp'>{lab}</th>" for c, lab in GROUPS if COLS_OF[c])
head1 += "<th rowspan='2'>Loaded by the weekly run today?</th>"
cols = [s for c, _ in GROUPS for s in COLS_OF[c]]
head2 = "".join(f"<th class='rot' title='{escape((SLOTDEF.get(s.lstrip('*')) or {}).get('what', ''))}{' (proposed, not in code)' if s.startswith('*') else ''}'><span>{escape(s)}</span></th>" for s in cols)
mrows = ""
for r in RECS:
    tds = ""
    for s in cols:
        if s.startswith("*"):
            pl = [l for l in LANDS if l["record_id"] == r["id"] and PROP_ID(l) == s[1:]]
            if pl:
                tip = "&#10;".join(escape(f"proposed slot {l['proposed_slot']}: {l['lands_as']}") for l in pl)
                tds += f"<td class='mx st-PROP' title='{tip}'>P</td>"
            else:
                tds += "<td class='mx empty'>&middot;</td>"
            continue
        ls = byrs.get((r["id"], s))
        if not ls:
            tds += "<td class='mx empty'>&middot;</td>"
            continue
        tip = "&#10;".join(escape(f"{l['status']}: {l['lands_as']} | next reader: {l['next_reader']}") for l in ls)
        tds += f"<td class='mx st-{ls[0]['status']}' title='{tip}'>{ST_LTR[ls[0]['status']]}</td>"
    mrows += f"<tr><td class='stick'><a href='#rec-{escape(r['id'])}'>{escape(r['id'])}</a></td>{tds}<td class='ctr'>{badge('no', 'bad') if LOADED_WEEKLY == 0 else badge('check', 'warn')}</td></tr>"
details = ""
for r in RECS:
    items = "".join(
        f"<li><b>{escape(l['slot'])}</b> ({escape(l['consumer'])}) {badge(l['status'], ST_CLS[l['status']])} {escape(l['lands_as'])}"
        f"<br><span class='sm'>next reader: {escape(l['next_reader'])}"
        + (f"; numbers needed: {escape(', '.join(l['numbers_needed']))}" if l.get("numbers_needed") else "")
        + (f"; owner decision: {escape(str(l['owner_decision']))}" if l.get("owner_decision") else "")
        + (f"; <b>proposed slot {escape(l['proposed_slot'])}</b> (not in code)" if l.get("proposed_slot") else "") + "</span></li>"
        for l in LANDS if l["record_id"] == r["id"])
    cnt = {k: sum(1 for l in LANDS if l["record_id"] == r["id"] and l["status"] == k) for k in LC}
    details += (f"<details><summary><b>{escape(r['id'])}</b>: {cnt['EXISTS']} EXISTS, {cnt['UNUSED']} UNUSED, {cnt['BUILD']} BUILD</summary>"
                f"<ul class='dl'>{items}</ul></details>")
basis = (f"Basis: scanned {SCAN} files (ipos/**/*.py, scripts/*.py|ps1|sh|bat|cmd, configs/*.yaml) for the tokens "
         + ", ".join(f"<code>{escape(t)}</code>" for t in TOKENS) + f"; {LOADED_WEEKLY} file(s) mention them"
         + (": " + ", ".join(escape(h) for h in HITS) if HITS else ", so no weekly-run code reads the records folder") + ".")
body = (f"<p class='sm'>Cell = status of the landing (E/U/B); hover a cell for lands_as and next_reader, or expand the record below. Column header hover = what the slot is. "
        f"Slot meanings: <code>orchestration/machine-c-runs/CONTRACT.md</code> section 4.</p>"
        f"<ul class='dl'><li>{badge('EXISTS', 'ok')} the slot exists in today's code and can hold or show this.</li>"
        f"<li>{badge('UNUSED', 'warn')} the mechanism exists but nothing reads it for research records.</li>"
        f"<li>{badge('BUILD', 'bad')} the slot does not exist yet; code must be written.</li>"
        f"<li><span class='b info'>P</span> the landing names a new slot in <code>proposed_slot</code> (columns marked *): the cell in the nearest existing slot is shown as before, the star column shows what the record really needs.</li></ul>"
        f"<div class='scroll'><table class='mtx'><thead><tr><th rowspan='2'>Record</th>{head1}</tr><tr>{head2}</tr></thead><tbody>{mrows}</tbody></table></div>"
        f"<p class='sm'>{basis}</p>{details}")
section("s6", "6. Landing: record x destination", body)

# --- s7 views
rows = ""
for v in VIEW_ROWS:
    if not v["exists"]:
        rows += f"<tr><td>{escape(v['name'])}</td><td>{escape(rel(v['path']))} {badge('file missing', 'bad')}</td><td></td><td>{badge('no', 'bad')}</td><td></td></tr>"
        continue
    idl = ""
    if v["shows"]:
        idl = " ".join(
            (f'<a href="{escape(uri(v["path"]) + "#rec-" + i)}">{escape(i)}</a>' if v["anchors"] else escape(i)) for i in v["ids"])
    rows += (f"<tr><td><b>{escape(v['name'])}</b></td><td>{link(v['path'])}<br><span class='sm'>built {v['mtime']}, {v['size']:,} bytes</span></td>"
             f"<td>{len(v['ids'])} of {nrec} record ids found{'; PDF file name found' if v['pdfname'] else ''}<br><span class='sm'>{idl}</span></td>"
             f"<td>{badge('yes', 'ok') if v['shows'] else badge('no', 'bad')}</td>"
             f"<td>{'per-record anchors in the research page' if v['anchors'] else ''}</td></tr>")
body = (f"<p class='sm'>Computed by searching each file's text for the record ids ({escape(RECS[0]['id'] if RECS else '')} ...). No match means the view does not show this document, "
        f"even if it was built after the records were written.</p>"
        f"<table><thead><tr><th>Operator view</th><th>File</th><th>Record ids found</th><th>Shows this document</th><th>Note</th></tr></thead><tbody>{rows}</tbody></table>")
section("s7", "7. Shown to the operator", body)

# ------------------------------------------------------------------ footer
cmd = f".venv\\Scripts\\python.exe -I orchestration\\machine-c-runs\\runs-out\\AGG\\trace_page.py --records {rel(DIR).replace('/', chr(92))}"
if AGGP != DEF_AGG.resolve():
    cmd += f" --aggregate {rel(AGGP).replace('/', chr(92))}"
shas = [("highlights.json", DIR / "highlights.json"), ("landing.json", DIR / "landing.json"), ("aggregate.json", AGGP),
        ("intake copy", INTAKE), ("original", ORIG), ("stage report", STAGE)]
srows = "".join(f"<li>{escape(n)}: <code>{sha256_file(p)}</code> <span class='sm'>{escape(str(p))}</span></li>" for n, p in shas if p and Path(p).is_file())
FOOT = (f"<hr><p><b>Regenerate</b> (from the repo root): <code>{escape(cmd)}</code></p>"
        f"<p class='sm'><a href=\"{escape(START_LINK)}\">Back to the start page</a> &middot; generated {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} by {escape(rel(HERE / 'trace_page.py'))}. Everything above is computed from the files below; no model text.</p>"
        f"<p class='sm'>Input sha256:</p><ul class='dl sm'>{srows}</ul>")

CSS = """
*{box-sizing:border-box}
body{margin:0 auto;padding:14px;background:#fff;color:#1b1f24;font:15px/1.45 system-ui,Segoe UI,Arial,sans-serif;max-width:1240px}
h1{font-size:1.4rem;margin:.2rem 0}h2{font-size:1.15rem;margin:1.8rem 0 .5rem;border-bottom:1px solid #d5dbe1;padding-bottom:.2rem}h3{font-size:1rem;margin:1.1rem 0 .3rem}
a{color:#1f5fbf}code{background:#f1f3f5;padding:0 3px;border-radius:3px;font-size:.85em;word-break:break-all}
.sm{color:#5b6570;font-size:.8rem}.bl{font-size:1.05rem;margin:.4rem 0;padding:8px 10px;background:#f4f6f8;border-left:4px solid #1f5fbf}
.b{display:inline-block;padding:1px 7px;border-radius:10px;font-size:.72rem;font-weight:600;white-space:nowrap}
.b.ok{background:#dcfce7;color:#1a7f37}.b.warn{background:#fff1c2;color:#7a5200}.b.bad{background:#fee4e2;color:#b42318}.b.nb{background:#e8e8ee;color:#444}
.flow{display:flex;flex-wrap:wrap;align-items:stretch;gap:4px;margin:.6rem 0}.ar{align-self:center;color:#5b6570;font-size:1.3rem}
.fb{display:flex;flex-direction:column;gap:2px;width:150px;padding:8px;border-radius:8px;border:2px solid;text-decoration:none;color:#1b1f24;font-size:.8rem}
.fb .n{font-size:.7rem;color:#5b6570}.fb b{font-size:.88rem}.fb .t{font-weight:700;text-transform:uppercase;font-size:.68rem}.fb .x{color:#5b6570;font-size:.72rem}
.fb.worked{background:#dcfce7;border-color:#1a7f37}.fb.standin{background:#fff1c2;border-color:#b07d00}.fb.broken{background:#fee4e2;border-color:#b42318}.fb.notbuilt{background:#ececf1;border-color:#777;border-style:dashed}
table{border-collapse:collapse;width:100%;margin:.4rem 0}th,td{border:1px solid #d5dbe1;padding:4px 7px;text-align:left;vertical-align:top;font-size:.83rem}thead th,tfoot th{background:#f4f6f8}
table.kv th{width:170px;background:#f4f6f8;font-weight:600}.num{text-align:right}.ctr{text-align:center}.scroll{overflow-x:auto}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:10px}.card{border:1px solid #d5dbe1;border-radius:8px;padding:8px 10px;background:#fbfcfd}
.row{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}.tag{color:#1f5fbf}
blockquote{margin:.4rem 0;padding:6px 10px;border-left:3px solid #1f5fbf;background:#f4f6f8;font-size:.9rem}
.mtx th,.mtx td{padding:2px 4px}.mx{text-align:center;width:28px;font-weight:700}.mx.empty{color:#cfd5db}.mx.st-EXISTS{background:#dcfce7;color:#1a7f37}.mx.st-UNUSED{background:#fff1c2;color:#7a5200}.mx.st-BUILD{background:#fee4e2;color:#b42318}.mx.st-PROP{background:#e3edff;color:#1f5fbf}.b.info{background:#e3edff;color:#1f5fbf}
th.rot span{writing-mode:vertical-rl;transform:rotate(180deg);font-size:.72rem}th.grp{text-align:center}.stick{white-space:nowrap}
ul.dl{margin:.3rem 0;padding-left:1.1rem}ul.dl li{margin:.25rem 0}details summary{cursor:pointer;margin:.3rem 0}
"""

nav = " &middot; ".join(f'<a href="#s{i}">{t}</a>' for i, t in enumerate(
    ["Arrive", "Extract", "Dissect", "Verify", "Numbers", "Landing", "Shown"], 1))
head = (f"<p class='sm'><a href=\"{escape(START_LINK)}\">&larr; Start page</a> &middot; run stamp {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}</p>"
        f"<h1>Document trace: {escape(DOCNAME)}</h1>"
        f"<p class='sm'>Records folder {link(DIR)} &middot; said on {escape(', '.join(SAID) or 'not stated')} &middot; ingested on {escape(', '.join(INGESTED) or 'not stated')}</p>"
        f"<p class='bl'>{escape(BOTTOM)}</p><p class='sm'>{escape(TYPE_LINE)}</p><p class='sm'>Information only. IPOS never places an order; the owner trades by hand.</p>"
        f"{FLOW}<p>{LEGEND}</p><p class='sm'>Jump: {nav}</p>")
html = (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Document trace: {escape(DOCNAME)}</title><style>{CSS}</style></head><body>{head}\n" + "\n".join(S) + FOOT + "</body></html>")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding="utf-8")
print(f"trace_page.py: wrote {OUT} ({len(html):,} bytes); {BOTTOM}")
