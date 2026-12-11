---
type: Rulings
id: IPOS-MACHINE-C-GOOSE-RULINGS
title: "Machine C Goose runs: orchestrator rulings"
status: current
as_of: 2026-12-10
---

# Rulings

| Date | Ruling | Basis |
|---|---|---|
| 2026-12-10 | Goose is the execution route for Machine C research-to-portfolio design; several Goose jobs may run in parallel. | Owner instruction in chat, 2026-12-10 |
| 2026-12-10 | Scope = the core chain: research -> dissection into highlights -> Machine A dashboard and Machine B portfolio. Plumbing (scheduler, receipts) only where it explains a gap. | Owner instruction, 2026-12-10 |
| 2026-12-10 | The desktop session cannot start the runner itself (auto-mode permission check). The owner starts each wave from a normal PowerShell with `Start-Wave.ps1`. | Permission denial, 2026-12-10 |
| 2026-12-10 | Waves 1-3 write only into `orchestration/machine-c-runs/runs-out/`; no change to live data, the register or pipeline code until the owner approves a build. | Read-only verification contract |
| 2026-12-11 | Privacy ruling, option (c): files with e-mail quotes, trade prices, certificate codes or sender addresses move under git-ignored `data/private/machine-c/` keeping their repo-relative path (14 files: the `runs-out/R3` folder, `runs-out/AGG/aggregate.json` and `research_flow.html`, `runs-out/RUN-01_research_inventory.md`, five evidence packets, `docs/machine-c/spec.md` and `overview.html`, the saved-chat `transcript.md`). `AGG/aggregate.py` takes no path argument and reads `runs-out/R1`-`R3`; to re-run it, copy the private `R3` folder back first (steps in handover section 3.5), then move the outputs under `data/private/` again. | Owner ruling in chat, 2026-12-11: "Move them under data/" |
