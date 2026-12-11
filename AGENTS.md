# Investment (IPOS) Project Context & Authority Routing

## Current Truth and Entrypoints
- Project Overview: `README.md`
- Handover Contract: `HANDOVER.md`
- Living Index & State: `PROJECT_STATE.md`
- Master Plan: `05_blueprint/00_MASTER_PLAN.md`
- Cluster Plans: `05_blueprint/meso/`
- Playbook Rules: `04_playbook/modules/`
- Extraction Runbook: `00_runbook/extraction_process.md`
- Infrastructure Architecture Handover: `HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md`
- Consolidated Pipeline & Cross-Stack Alignment: `06_modular_pipeline_alignment/00_INDEX.md`
- Research-to-Portfolio Decision Flow: `00_runbook/WF07_RESEARCH_TO_PORTFOLIO_DECISION_FLOW.md`
- Pipeline Audit Contract: `HANDOVER_RESEARCH_TO_PORTFOLIO_AUDIT.md`
- Initial Plan Control Handover: `HANDOVER_INITIAL_PLAN_CONTROL.md`
- Stage Implementation Handover: `HANDOVER_STAGE_IMPLEMENTATION.md`
- Active Research Intake Product Handover: `HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md`
- WEB.DE Research Email Integration Handover: `HANDOVER_WEB_DE_EMAIL_INTEGRATION.md`
- Chart-Line and Playbook-Rule Alerts Handover: `HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md` (specs in `05_blueprint/specs/chart-alerts/`)
- Machine A (market data to risk budget) Continuation Handover, read first (supersedes the 2026-12-10 file): `HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md`; then the data-integrity note (seed data stored as real data; decisions HVF, ARF, ARQ open; two draft patches not applied): `docs/machine-a/data-integrity-2026-12-11.md`; index of all Machine A files `docs/machine-a/README.md`; critical path `docs/machine-a/critical-path/index.md`; dashboard reasoning `docs/machine-a/dashboard/index.md`; evidence `docs/machine-a/findings.md`
- Machine A operator view and owner decision sheet: `docs/machine-a/operator/index.md`, `docs/machine-a/operator/04-owner-decisions.md` (html twin `owner-decisions.html`); input availability of the 9 placeholder series `docs/machine-a/input-availability.md`; dashboard generator `.venv\Scripts\python.exe -I -m ipos.history.dashboard` (writes `data/exports/machine-a/dashboard.html`, git-ignored); Machine A runs via `orchestration/machine-a-runs/run.sh`
- Machine B (portfolio to BUY/TRIM/HOLD) Continuation Handover: `HANDOVER_MACHINE_B_CONTINUATION_2026-12-10.md`; local operator pages under `data/exports/verify_b/` (not in git)
- Machine C (research to highlight records and landings in Machine A, Machine B and the report; design and 3-route demonstration done, nothing built into the weekly run): Continuation Handover `HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md` (replaces `HANDOVER_VERIFY_C_RESEARCH_ALERTS_2026-12-07.md`); record and landing contract `orchestration/machine-c-runs/CONTRACT.md`; owner page `data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/research_flow.html`; owner launcher for Goose runs `orchestration/machine-c-runs/Start-Wave.ps1` (the desktop session does not start Goose); evidence `data/private/machine-c/docs/machine-c/evidence/W2_verification.md`; saved chat `05_blueprint/research/2026-12-10-machine-c-research-routes/`
- Old and superseded files cleanup (for another AI): `HANDOVER_ARCHIVE_SUPERSEDED_2026-12-10.md` (index of kept files: `archive/README.md`)
- Approved Research Sources Mandate: `configs/research_sources.yaml`
- Machine Orchestration State: `orchestration/state.yaml` (then read only its active packet)
- OpenProject API Skill: global `openproject` skill; canonical source `C:/GitDev/agent-skills/skills/openproject/SKILL.md` (never vendor it; private API v3 only; never browser automation)

## Codebase Modules
- Pipeline & Core Engine: `ipos/`
- Macro Rule Advisor Engine: `ipos/advisor/rule_engine.py` (evaluates 126 seminar rules & 44 process steps)
- Backtest & Simulation Engine: `ipos/backtest/engine.py` (regime accuracy & drawdown suppression)
- Active 22-Indicator Registry: `configs/registry.yaml`
- Expanded 120-Indicator Registry Candidate: `configs/registry_120.yaml`
- Research Email Intake Engine: `scripts/fetch_research_emails.py` (30m Windows scheduler via `scripts/register_email_scheduler.ps1`)
- Automation Scripts: `scripts/register_scheduler.ps1` (Windows), `scripts/run_weekly_cron.sh` (Linux)
- Research Archive: `docs/architecture/openclaw_research/` (April 2026 multi-analyst reference)

## Invariants & Exclusions
- Raw Sources: `Sources/` is read-only input material; do not mutate directly.
- Canonical Branch: `main` (commit directly; no feature branches).
- Governing Axiom: *Code computes everything numeric; the LLM only narrates.*
- Public Repository (2026-12-10): `leela-spec/Investment` on GitHub is PUBLIC. A push publishes. Owner ruling 2026-12-11: holdings, instrument names and codes, amounts and trade recommendations may be committed; do not hold files back for them. Never commit credentials (`.env`, API keys, passwords) or account/depot numbers. `data/` stays git-ignored.
- No Automated Trading (owner rule, 2026-12-09): IPOS never buys, sells or sends an order. Only the owner places trades, by hand at the broker. Alerts, signals and order tickets are information only; never build broker order routing, auto-execution or a trading bot.
- Infrastructure Sovereignty & Single Edge Security: IPOS code, policies, and investment logic remain 100% sovereign and local. Supporting container services (Karakeep, Activepieces) run in a unified, lean Docker environment sharing a single internal network and single Edge Gateway (Nginx/Caddy) to eliminate memory bloat and port friction. Do not invent artificial subnets or duplicate database containers on the local workstation.
