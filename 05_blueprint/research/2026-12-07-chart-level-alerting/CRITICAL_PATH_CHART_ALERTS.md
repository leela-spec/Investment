---
okf_version: "0.2"
type: CriticalPathSubPath
id: IPOS-CP-CHART-ALERTS
title: "Chart-line and playbook-rule alerts to an hourly Telegram digest"
epic_id: "no WP"
critical: true
status: proposed
as_of: 2026-12-09
tags: [ipos, critical-path, chart-alerting]
---

# Critical path: chart-line alerts

Format follows the IPOS critical-path sub-path contract (`HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md` §7; tracker rules in the `apex-research-cycle` skill, EM-15). No OpenProject work package exists yet, so every row says `no WP`; this file holds planning only. Decisions, facts and assumptions live in `ASSUMPTIONS.md` (IDs D, F, A below refer there). Status is not stored here.

## Goal

Every hour during market hours, you get one Telegram message listing which of your drawn lines (horizontal or sloped, normal daily charts) were approached, touched or crossed, and which playbook rules changed state, for your 40-50 symbols. It is built in the shared Docker environment on this PC, moves unchanged to the Kubuntu server, uses existing tools wherever they work, and never trades. Module contracts: [specs/chart-alerts/](../../specs/chart-alerts/index.md).

## Outputs

| # | Output | In plain words | Files / sample | Operator | To define | Done when | Evidence | Kind | WP |
|---|---|---|---|---|---|---|---|---|---|
| O0 | Verified specs | Gemini Deep Research checks every claim in the spec bundle against primary sources | `DEEP_RESEARCH_VERIFICATION_PROMPT.md`; Gemini report saved to `findings/E1_gemini_verification.md`; spec fixes | You run the prompt in Gemini | Nothing | Every CONTRADICTED claim is fixed in its spec or moved to `ASSUMPTIONS.md` as an open risk (A9) | Verdict table | Verified specs | no WP |
| O1 | Owner setup | Database, Telegram bot and symbol list exist | Postgres DB `priv_ipos_alerts` and role (house psql pattern); bot token and chat id in an env file outside Git; `configs/alert_universe.yaml` | You create DB, bot and list; agent prepares the SQL and the YAML skeleton | Your 40-50 symbols | The three exist and no secret is in Git | `git status` clean of secrets; DB connect test | Setup | no WP |
| O2 | Drawing tool plus line read | TickView runs in a container; IPOS reads your lines | `tickview` service; LINES and LINEEVAL code; check command printing each line's value today | You draw lines on NVDA, SAP.DE, ^GDAXI | Nothing | IPOS line values match the chart on 3 dates, one after a weekend (A1, A2, A8) | Printed values vs chart | Code + test | no WP |
| O3 | First digest end to end | Prices, line states, events and one real Telegram message for 3 symbols | PRICE, EVENTS, DIGEST code | You read the message | Message layout (template in `digest-sender.md`) | One real message arrives; a re-run sends nothing (A5) | Message on your phone | Code + message | no WP |
| O4 | Playbook rules in the digest | Per-symbol playbook rules added to the same message | RULES code; rule catalogue in `rule-evaluator.md` | You check 3 rule lines against the playbook | Thresholds the playbook leaves open | 3 rule lines match the playbook text | Your verdict | Code + message | no WP |
| O5 | Runs on its own | Hourly schedule, stale-data warnings, daily “still running” message | OPS code; compose project `ipos-alerts` | None | Nothing | One week in the WSL2 environment with a heartbeat every day | 5 heartbeats | Running service | no WP |
| O6 | All symbols live | Your 40-50 symbols with lines and rules | Lines drawn in TickView | You draw the lines | Nothing | One real week; you rate the digests useful; Yahoo failures counted (A3) | Week report | Operating result | no WP |
| O7 | Server handover | Server engineer moves the compose project to Kubuntu | Compose files, env template, runbook in `operations.md` | Server engineer | Server access | The heartbeat arrives from the Kubuntu server for 3 days (A4) | Heartbeats | Running service | no WP |

## Relations

- O0 → O1 → O2 → O3 → O4 → O5 → O6 → O7. Each starts only when the previous one is done. O4 may run in parallel with O5.
- O0-O7 write to no IPOS register and read no holdings, so they do not wait for the macro critical path (`HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md` §5).
- Residuals, not on this path:
  - Writing alerts into the IPOS evidence register as WATCH rows (follows macro step 3).
  - The 126 macro rules (weekly report, D10).
  - Script-proposed lines (parked).

## Next action

You run `DEEP_RESEARCH_VERIFICATION_PROMPT.md` in Gemini Deep Research with the files it lists attached, and save the report to `findings/E1_gemini_verification.md`.
