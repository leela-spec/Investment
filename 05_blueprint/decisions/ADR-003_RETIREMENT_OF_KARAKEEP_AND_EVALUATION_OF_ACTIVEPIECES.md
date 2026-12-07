# Architecture Decision Record (ADR-003)
## Formal Retirement of Karakeep and Evaluation of Activepieces

**Status:** APPROVED & RATIFIED  
**Date:** 2026-11-03  
**Deciders:** Principal Quantitative Systems Engineer, System Operator  
**Consulted:** `HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md`, `orchestration/work/RI-11.yaml`, `05_blueprint/research/2026-08-23-ipos-reuse-expansion-program/results/R3-evidence-kb/MCDA.json`  

---

### 1. Context & Problem Statement

In the August 2026 modular rebuild plans (`M04`–`M07`), two containerized web applications were introduced under `/home/gehma/.local/share/ipos-services/`:
1. **Karakeep (`M07`)**: Envisioned as an automated qualitative research intake and evidence custody service.
2. **Activepieces (`M04`/`M05`/`M06`):** Envisioned as an event-driven workflow automation sidecar.

During the September–October 2026 infrastructure audit and the `RI-01`/`RI-11` reality verification runs:
- The standalone `ipos-services` stack added 7 extra containers, including duplicate `postgres:14` and `redis:7` daemons, wasting ~1.2 GB to 2.0 GB of continuous RAM and breaching ADR-002 and single-edge database isolation (`D-07`, `D-10`).
- **Karakeep Functional Failure**: Karakeep proved to be a generic "read-it-later" bookmark manager. It cannot parse complex multi-column financial PDF tables, cannot transcribe audio (`WhisperX`), cannot extract chart frames (`PySceneDetect`), and produces zero structured claims. In `ipos/etl/karakeep.py` (lines 316–326), claim extraction was reduced to checking if a human operator manually typed raw JSON with `"CLM-"` into Karakeep's UI bookmark note box!
- **Activepieces Redundancy**: Governing rule `M04` explicitly forbade putting scoring, portfolio math, or LLM investment decisions into Activepieces. This reduced Activepieces to an over-engineered ~700 MB cron trigger and webhook forwarder, duplicating native Windows Task Scheduler (`scripts/register_scheduler.ps1`) and native Python scripts (`ipos/export/telegram.py`).
- In the repository's own MCDA evaluation (`R3-evidence-kb/MCDA.json`), pure Karakeep scored lowest (80/100), while Local Filesystem + SQLite FTS5 scored 92/100, and Option E (97/100) explicitly noted: *"If capture integration is not adopted, E degrades safely to D because the canonical object/manifest contract is unchanged."*

---

### 2. Decision

1. **Formally Retire Karakeep from the IPOS Production Pipeline:**
   - Decommission and remove `karakeep-web`, `karakeep-meilisearch`, and `karakeep-chrome` from autostart.
   - Freeze `ipos/etl/karakeep.py` as legacy reference. Do not extend it or build further dependencies on it.
   - Designate `data/inbox/research/` as the canonical local drop directory.
   - Adopt **IBM Docling** (`docling`), **Trafilatura** (`trafilatura`), and **Obsidian Web Clipper** as the official zero-container, 0 MB idle RAM document and web intake stack.
2. **Place Activepieces on Architectural Probation:**
   - Activepieces will NOT run 24/7 in the background (`restart: "no"`).
   - The standalone duplicate PostgreSQL and Redis containers are eliminated.
   - The primary weekly scheduling and alerting route remains **Windows Task Scheduler** (`register_scheduler.ps1`) and **native Python Telegram dispatch** (`ipos/export/telegram.py`).
   - If Activepieces is ever retained for manual external webhooks, it must run strictly on-demand against the shared `ki-basis-shared-postgres` cluster on `shared-db-net` (`ipos_activepieces` DB) and `ki-basis-valkey`.

---

### 3. Consequences

#### Positive:
- **Immediate RAM Reclamation**: Frees ~1.2 GB to 2.0 GB of memory across WSL2 and Windows host.
- **Elimination of Duplicated Daemons**: Complies with ADR-002, single-network sovereignty, and `.wslconfig` 16GB limits.
- **Higher Extraction Fidelity**: Replacing naive HTML stripping with IBM Docling preserves complex multi-column financial tables, cell coordinates, and page numbers for deterministic quote verification (`verify_pdf_quote()`).
- **Zero Idle Overhead**: All document parsing, claim extraction, and quantitative rebalancing run on-demand as transient batch processes (0 MB idle RAM).
- **Anti-Hallucination Integrity**: Deterministic Python whitespace-normalized checks (`verify_quote_grounding()`) remain the sole gateway into the Action/Watch Register.

#### Negative / Mitigations:
- **No Pinterest-Style Web Card Grid**: The visual bookmark card gallery of Karakeep is discarded. Mitigated by using Obsidian or local Markdown previews, which provide superior text search without container bloat.
- **Code Freeze**: Existing unit tests in `tests/test_karakeep_ingest.py` remain as regression fixtures but are decoupled from weekly operational gates.

---

### 4. Implementation Steps

1. Update `PROJECT_STATE.md` and `orchestration/state.yaml` to mark Karakeep as `RETIRED_ADR_003`.
2. Commit `HANDOVER_LEAN_RESEARCH_INTAKE_DOCLING.md` specifying the IBM Docling + Trafilatura + Obsidian Clipper architecture.
3. Track work packages in private OpenProject (`Investment / IPOS`).
