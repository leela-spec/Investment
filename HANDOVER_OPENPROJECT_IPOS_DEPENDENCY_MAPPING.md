# Handover: IPOS Project OpenProject Dependency & Implementation Mapping

```yaml
handover:
  id: IPOS-OP-DEPENDENCY-MAPPING-20261106
  target_project: "Investment / IPOS (OpenProject Project ID: 16)"
  target_repo: "C:\\GitDev\\Investment"
  openproject_endpoint: "http://127.0.0.1:8083"
  canonical_client: "C:\\GitDev\\agent-skills\\skills\\openproject\\client\\opCall.js"
  date: "2026-11-07"
  status: EXECUTED_AND_VERIFIED_IN_OPENPROJECT
```

---

## 1. Executive Summary & Purpose

This handover provides the incoming agent in the **Investment / IPOS** chat with the exact, grounded context required to:
1. Map, structure, and create the missing work packages and dependencies for **Investment / IPOS (Project ID: 16)** in OpenProject.
2. Align the live OpenProject work packages with the active codebase developments (`ADR-003`, IBM Docling, Trafilatura, Hermes Telegram Digest, and FRED macro pipeline).
3. Execute safe, gated OpenProject mutations via the canonical Node client (`opCall.js`).

---

## 2. Live OpenProject Baseline for Project 16

The private OpenProject instance (`http://127.0.0.1:8083`) currently has **6 enrolled work packages** under Project 16:

```
[OP-WP#223] IPOS — Research Intake & Evidence Operations (Parent Container)
  │
  ├─ [OP-WP#224] ADR-003: Formalize Karakeep Retirement & Code Deprecation
  │              Status: New | Priority: Normal
  │
  ├─ [OP-WP#225] Activepieces Probation: Benchmark Native Python/Hermes Cron vs AP Container
  │              Status: New | Priority: Normal
  │
  ├─ [OP-WP#226] RI-11: Implement IBM Docling & Trafilatura Ingestion Adapter
  │              Status: New | Priority: Normal
  │
  ├─ [OP-WP#227] Mission 2: Verify Hermes Weekly Telegram Digest Dispatch (ipos/export/telegram.py)
  │              Status: New | Priority: Normal
  │
  └─ [OP-WP#228] BMAD Handover: Research-to-Portfolio Operator Clarity & Architecture Inventory
                 Status: New | Priority: Normal
```

---

## 3. Grounding in the Investment Repository (`C:\GitDev\Investment`)

The specialized work packages above correspond to actual, highly detailed architectural files in the `Investment` repository:

1. **`[OP-WP#224]` & `[OP-WP#225]` (Architecture Decision Record 003):**
   - File: `05_blueprint/decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md`
   - Purpose: Eliminating Karakeep and Activepieces containers (~2 GB idle RAM savings); transitioning to on-demand Python batch intake.

2. **`[OP-WP#226]` (Lean Research Intake Pipeline):**
   - File: `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md`
   - Purpose: Implementing IBM Docling (for institutional financial PDFs and tables) + Trafilatura (for web articles) with 0 idle RAM.

3. **`[OP-WP#227]` (Weekly Telegram Digest):**
   - Implementation: `ipos/export/telegram.py`
   - Purpose: Automated summary dispatch of synthesized research and macro indicators to Telegram via Hermes.

4. **`[OP-WP#228]` (BMAD Architecture Clarity):**
   - File: `HANDOVER_CODEX_BMAD_ORCHESTRATION.md`
   - Purpose: Grounding research intake into portfolio allocation without drift.

---

## 4. Key Decisions & Missing Work Packages to Formulate

The incoming agent must resolve the following dependency graph and missing work packages:

### A. Sequential & Prerequisite Chains (`follows` / `requires`)
1. **Intake to Export Dependency:**
   - Does **`[OP-WP#227]`** (Weekly Telegram Digest) require **`[OP-WP#226]`** (Docling/Trafilatura ingestion) to be active first?
   - *Command candidate:* `node opCall.js relation.create --from 227 --to 226 --type follows`
2. **Deprecation vs Implementation:**
   - Does **`[OP-WP#226]`** require **`[OP-WP#224]`** (Karakeep deprecation) to clean up legacy dependencies first?
   - *Command candidate:* `node opCall.js relation.create --from 226 --to 224 --type requires`
3. **Probation Benchmark:**
   - Does **`[OP-WP#225]`** (Activepieces benchmark) run independently as a research task or block cron automation?

### B. Missing Work Package Candidates
1. **FRED Macro Indicator Pipeline (High Priority):**
   - The weekly orchestration repeatedly references the FRED macro candidate indicators.
   - *Proposed New WP:* `[RI-12] Implement FRED Macro Data Ingestion & Schema Alignment` under Project 16.
2. **Email Ingestion (`email_adapter.py`):**
   - Untracked files show `ipos/evidence/email_adapter.py` and `scripts/fetch_research_emails.py`.
   - Needs a registered work package under `[OP-WP#223]` (e.g. `[RI-13] Research Email Fetch & Adapter Verification`).

---

## 5. Canonical CLI Mutation Protocol (For the Agent)

Any changes to OpenProject must follow the canonical safety rules:
1. Always test in **dry-run** first (default behavior of `opCall.js`).
2. Require explicit operator authorization before adding `--confirmed`.
3. Never write directly to PostgreSQL.

```powershell
# In PowerShell / Bash:

# 1. Preview creating a dependency relation:
node C:\GitDev\agent-skills\skills\openproject\client\opCall.js relation.create --from 227 --to 226 --type follows

# 2. Confirmed creation of relation:
node C:\GitDev\agent-skills\skills\openproject\client\opCall.js relation.create --from 227 --to 226 --type follows --confirmed

# 3. Create a new work package (e.g. FRED Macro):
node C:\GitDev\agent-skills\skills\openproject\client\opCall.js wp.create --project 16 --subject "RI-12: Implement FRED Macro Data Ingestion & Schema Alignment" --parent 223 --confirmed

# 4. Update status of an active package:
node C:\GitDev\agent-skills\skills\openproject\client\opCall.js wp.update --id 224 --status "In progress" --confirmed
```

---

## 6. Immediate Next Steps for the Dedicated Chat

1. Read this handover and open the `Investment` repository (`C:\GitDev\Investment`).
2. Review the 6 current work packages against `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md` and `ADR-003`.
3. Propose the exact relations (`follows`/`requires`) and missing work packages (`FRED`, `Email Fetch`).
4. Execute the approved changes via `opCall.js ... --confirmed`.

---

## 7. Execution Evidence & Verified Live Baseline (2026-11-07)

Mutations executed live via `node C:\GitDev\agent-skills\skills\openproject\client\opCall.js` under explicit operator `--confirmed` authorization:

### A. Created Work Packages (under Parent #223):
- **`[OP-WP#230]`**: `RI-12: Implement FRED Macro Data Ingestion & Schema Alignment` (Task, Status: New, Priority: Normal)
- **`[OP-WP#231]`**: `RI-13: Research Email Fetch & Ingestion Adapter Verification` (Task, Status: New, Priority: Normal)
- **`[OP-WP#232]`**: `RI-14: Cockpit UX & Information Architecture: Unified Multi-Tier Operator Dashboard` (Feature, Status: In specification, Priority: High)
- **`[OP-WP#233]`**: `RI-15: End-to-End Intake Pipeline Test Harness & Reality Validation` (Task, Status: New, Priority: High)

### B. Updated Work Package Status:
- **`[OP-WP#224]`**: Status updated from `New` to `In progress` (Status ID: 7) per ADR-003 active deprecation.

### C. Established Dependency Relations:
- **Relation #92**: `[#226] requires [#224]` (Docling ingestion requires Karakeep retirement)
- **Relation #93**: `[#227] follows [#226]` (Telegram dispatch follows Docling ingestion)
- **Relation #94**: `[#233] follows [#226]` (Pipeline test harness follows Docling adapter)
- **Relation #95**: `[#233] follows [#231]` (Pipeline test harness follows Email fetch adapter)
- **Relation #96**: `[#232] follows [#233]` (Unified Cockpit UX follows End-to-End test harness)
- **Relation #97**: `[#227] follows [#232]` (Telegram dispatch follows Unified Cockpit UX)

### D. Live Work Package Inventory (Project 16 Total: 10 WPs)
All 9 child packages are assigned to Parent `[OP-WP#223]`. Verification command:
`node C:\GitDev\agent-skills\skills\openproject\client\opCall.js wp.list --project 16`

