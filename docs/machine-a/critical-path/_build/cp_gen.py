import sys, os, json, re
sys.path.insert(0, os.path.dirname(__file__))
import importlib
cp = importlib.import_module("cp_data")
EPICS, LINES, LINKS, RESIDUALS = cp.EPICS, cp.LINES, cp.LINKS, cp.RESIDUALS

ROOT = r"C:\GitDev\Investment"
OUT = ROOT + r"\docs\machine-a\critical-path"
by = {e["id"]: e for e in EPICS}

# schedule: start = max end of deps; critical chain = longest path
def end(e):
    return e["start"] + e["est"]
for e in EPICS: e["start"] = None
def sched(e):
    if e["start"] is None:
        e["start"] = max([sched(by[d]) + by[d]["est"] for d in e["deps"]] or [0])
    return e["start"]
for e in EPICS: sched(e)
# longest chain
best = {}
def longest(eid):
    if eid in best: return best[eid]
    e = by[eid]
    pre = [longest(d) for d in e["deps"]]
    chain = max(pre, key=lambda c: sum(by[x]["est"] for x in c), default=[])
    best[eid] = chain + [eid]
    return best[eid]
chain = max((longest(e["id"]) for e in EPICS), key=lambda c: sum(by[x]["est"] for x in c))
for e in EPICS: e["critical"] = e["id"] in chain
total = max(end(e) for e in EPICS)
down = {e["id"]: [] for e in EPICS}
for e in EPICS:
    for d in e["deps"]: down[d].append(e["id"])
# add cross-line soft links to relations
rel_up = {e["id"]: [] for e in EPICS}; rel_down = {e["id"]: [] for e in EPICS}
for a, b, kind, state, note in LINKS:
    rel_up[b].append((a, kind, state, note)); rel_down[a].append((b, kind, state, note))

def slug(e):
    return e["id"].lower() + "-" + re.sub(r"[^a-z0-9]+", "-", e["title"].lower()).strip("-")[:40].strip("-")

def rel(path, depth):
    return "../" * depth + path

# ---------- sub-path files ----------
os.makedirs(OUT + r"\sub-paths", exist_ok=True)
os.makedirs(OUT + r"\visuals", exist_ok=True)
for e in EPICS:
    L = []
    L.append("---")
    L.append(f"type: Specification")
    L.append(f"id: CP-MA-{e['id']}")
    L.append(f"title: \"{e['title']}\"")
    L.append(f"description: \"Critical-path step {e['id']} of Machine A: {e['goal'][:110].rstrip('.')}.\"")
    L.append(f"epic_id: \"{e['op']}\"")
    L.append(f"critical: {'true' if e['critical'] else 'false'}")
    L.append(f"line: {e['line']}")
    L.append(f"tags: [ipos, machine-a, critical-path, {e['line']}]")
    L.append("status: draft")
    L.append("---")
    L.append("")
    L.append(f"# {e['id']} {e['title']}")
    L.append("")
    L.append("## Goal")
    L.append("")
    L.append(f"- [P0] {e['goal']}")
    L.append(f"- Done when: {e['done_when']}")
    L.append("")
    L.append("## Outputs")
    for o in e["outputs"]:
        L.append("")
        L.append(f"### {o['name']}")
        L.append("")
        L.append("| Field | Value |")
        L.append("|---|---|")
        L.append(f"| Output kind | {o['kind']} |")
        L.append(f"| What | {o['what']} |")
        L.append(f"| In plain words | {o['plain']} |")
        L.append("| Files | " + "<br>".join(f"[{t}]({rel(p, 4)})" for t, p in o["files"]) + " |")
        L.append(f"| Sample | {o['sample'] if o['sample'] else 'sample missing'} |")
        L.append("| Operator | " + "<br>".join(f"{i+1}. {s}" for i, s in enumerate(o["operator"])) + " |")
        L.append(f"| Done when | {o['done']} |")
        L.append(f"| Evidence | {o['evidence']} |")
        L.append(f"| Repository state | {o['repo']} |")
    L.append("")
    L.append("## Relations")
    L.append("")
    L.append("All relations are proposed. No OpenProject relation was read or written (`[OP-OFFLINE]`).")
    L.append("")
    L.append("| Direction | Step | Kind | State |")
    L.append("|---|---|---|---|")
    ups = [(a, k, s) for a, k, s, n in rel_up[e["id"]]]
    dns = [(b, k, s) for b, k, s, n in rel_down[e["id"]]]
    for a, k, s in ups: L.append(f"| upstream | {a} {by[a]['title']} | {k} | {s} |")
    for b, k, s in dns: L.append(f"| downstream | {b} {by[b]['title']} | {k} | {s} |")
    if not ups and not dns: L.append("| none | | | |")
    L.append("")
    L.append("## Next action and exit criteria")
    L.append("")
    L.append(f"- Next action: {e['next']}.")
    L.append(f"- Exit: {e['done_when']}")
    L.append(f"- Estimate: {e['est']} days [EST], not written to OpenProject.")
    L.append("")
    L.append("## Failure guards")
    L.append("")
    L.append("- Do not mark this step done without its evidence.")
    L.append("- Do not store a status in this file. The status comes from OpenProject once an Epic exists.")
    L.append("- Do not fill a missing sample with invented content.")
    open(OUT + r"\sub-paths\\" + slug(e) + ".md", "w", encoding="utf-8").write("\n".join(L) + "\n")

# ---------- META ----------
M = []
M.append("---")
M.append("okf_version: \"0.2\"")
M.append("type: Specification")
M.append("id: CP-MA-META")
M.append("title: \"Machine A critical path\"")
M.append("description: \"Answers: where is Machine A, which steps remain, in which order, and what is the next action?\"")
M.append("tags: [ipos, machine-a, critical-path, meta]")
M.append("status: draft")
M.append("---")
M.append("")
M.append("# Machine A critical path")
M.append("")
M.append("## Position")
M.append("")
M.append("- [P0] Machine A works and its arithmetic is verified. 9 of 22 series are still placeholders. Built on 2026-12-10 and not yet in the weekly report: module and regime history for 240 weeks (verified 128 of 128), the rule map, the shadow rule-hit history, the research history and a dashboard prototype (data/exports/machine-a/dashboard.html, local). The playbook rules change no number.")
M.append(f"- [P0] The longest chain is {' -> '.join(chain)}: {sum(by[x]['est'] for x in chain)} days [EST]. It ends with the decision on widening the inputs.")
M.append("- [P0] The owner has answered none of the 16 open decisions as of 2026-12-11 ([decision sheet](../operator/04-owner-decisions.md)): D1 to D6, MAP, PH, HZ, HIST, Q3, Q4, E8R and, new, HVF, ARF and ARQ. The prototype shows labelled defaults, not decisions. E3 report integration and E6 promotion wait for D3, D5 and D4; E5 waits for D2 and D6; E2 closes when the owner answers MAP.")
M.append("- [P0] Data integrity first (MA-24 to MA-29, [note](../data-integrity-2026-12-11.md)): seed values sit in the warehouse under real vintage ids because the archive replay serves seed files when live sources fail; 8 holiday-Friday weeks are wrong in the stored history and the same can recur on any normal Friday. Three open decisions, defaults \"do not apply until the 2026-12-11 run is reviewed\": HVF (holiday-vintage fix, before 2026-12-25), ARF (archive-replay fix), ARQ (move 13 seed files out of data/archive). They sit in E8 and touch E3 and E6 numbers. Nothing is applied.")
M.append("- [P0] Then the owner answers D3, D5 and MAP in one reply, then D4. Setting the FRED key (E8) is an action, not a decision, and can happen today. How the 9 series get real data (the key, or a no-key fallback) is open as E8R on the sheet. A real-data shadow (not used) puts the latest scaled budget at 23.18 against 26.92 with placeholders.")
M.append("")
M.append("Page: [critical-path.html](visuals/critical-path.html). Dependency graph: [critical-path.mmd](visuals/critical-path.mmd).")
M.append("")
M.append("## Steps")
M.append("")
M.append("| Step | Line | Output | OpenProject | Repository state | Estimate [EST] | Next action | Critical |")
M.append("|---|---|---|---|---|---|---|---|")
for e in EPICS:
    s = f"[{e['id']}](sub-paths/{slug(e)}.md)"
    M.append(f"| {s} {e['title']} | {LINES[e['line']]} | {e['outputs'][0]['name']} | {e['op']} | {e['outputs'][0]['repo']} | {e['est']} d | {e['next']} | {'yes' if e['critical'] else 'no'} |")
M.append("")
M.append("## Gates")
M.append("")
M.append("| Gate | Opens when | Step |")
M.append("|---|---|---|")
M.append("| Design decided | D3, D5 and D4 are made | E1, E4 |")
M.append("| Numbers trusted | 22 of 22 series current | E8 |")
M.append("| Playbook gate | D2 decided on shadow and backtest evidence | E7 |")
M.append("")
M.append("## Deviations from the Layer 0 specification")
M.append("")
M.append("| Item | Reason |")
M.append("|---|---|")
M.append("| No OpenProject read or write | owner instruction on 2026-12-10; every row shows `no Epic yet` or `[OP-OFFLINE]` |")
M.append("| Every connector is dashed | no relation is stored in OpenProject |")
M.append("| Estimates tagged [EST] | no dates and no estimatedTime exist; they are the author's estimates |")
M.append("| `layer0-export.json` not produced | no OpenProject ids to export |")
M.append("| Verification game (L0-10) not played | draft; the owner reads the page first |")
M.append("")
M.append("Specification: `apexai-os-meta/apex-meta/informatics/final/specs/critical-path-layer0/SPEC-LAYER0-CRITICAL-PATH.okf.md` (read-only, other repository).")
M.append("")
M.append("## Failure guards")
M.append("")
M.append("- Do not read this file as a status report. Status lives in OpenProject once Epics exist.")
M.append("- Do not promote the E6 prototype into the weekly report before D3, D5 and D4 are decided.")
M.append("- Do not wire the playbook into the budget before E7 passes.")
open(OUT + r"\META-CRITICAL-PATH.okf.md", "w", encoding="utf-8").write("\n".join(M) + "\n")

# ---------- mermaid ----------
G = ["flowchart LR"]
for ln, nm in LINES.items():
    G.append(f"  subgraph {ln}[\"{nm}\"]")
    for e in EPICS:
        if e["line"] == ln: G.append(f"    {e['id']}[\"{e['id']} {e['title']}\"]")
    G.append("  end")
for a, b, k, s, n in LINKS: G.append(f"  {a} -.-> {b}")
open(OUT + r"\visuals\critical-path.mmd", "w", encoding="utf-8").write("\n".join(G) + "\n")

# ---------- HTML ----------
data = dict(
    lines=LINES, total=total, chain=chain,
    epics=[dict(e, slug=slug(e), files_pref="../../../../") for e in EPICS],
    links=[dict(a=a, b=b, kind=k, state=s, note=n) for a, b, k, s, n in LINKS],
    residuals=[dict(t=t, who=w, f=f) for t, w, f in RESIDUALS],
)
tmpl = open(os.path.join(os.path.dirname(__file__), "cp_template.html"), encoding="utf-8").read()
html = tmpl.replace("/*DATA*/", "const D = " + json.dumps(data, ensure_ascii=False) + ";")
open(OUT + r"\visuals\critical-path.html", "w", encoding="utf-8").write(html)
print("chain", chain, "total", total)
print({e["id"]: (e["start"], e["est"], e["critical"]) for e in EPICS})
