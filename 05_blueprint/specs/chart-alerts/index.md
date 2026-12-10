---
okf_version: "0.2"
title: "IPOS chart-line and symbol-rule alerts: spec bundle"
description: "Module specs, interaction map and runtime flows for the hourly alert pipeline: price download, drawn lines, line and rule evaluation, event store, Telegram digest, operations."
tags: [ipos, spec, chart-alerts, index]
---

# Chart-line and symbol-rule alerts

**Bottom line:** Each hour in market hours, IPOS downloads prices for the watch universe and checks the owner's drawn lines and the per-symbol playbook rules. It writes each state change once to the event store and sends one grouped Telegram message. IPOS never places an order (`AGENTS.md`, No Automated Trading).

## Bundle-wide invariants

- **INV-01** [P0] IPOS MUST NOT place, route or stage any order. Every output is information for the owner.
- **INV-02** [P0] Every module MUST make a failure visible to the owner (a `SYSTEM` event or the missing heartbeat). A silent empty result is a defect.
- **INV-03** [P0] Each data object has one owner module. Its fields are defined only in that module's output contract. Other specs link to it.
- **INV-04** [P0] Charts are normal (linear) price charts. A line is a horizontal level or a straight line through two (trading day, price) points.
- **INV-05** [P1] All timestamps are stored in UTC. Market sessions come from the exchange calendar, not from fixed clock times.
- **INV-06** [P1] The pipeline runs as containers in the shared Docker environment (WSL2 now, Kubuntu later). It uses the shared Postgres and adds no database container.

## Members

| File | Module ID | Job |
|---|---|---|
| [INTERACTIONS.md](INTERACTIONS.md) | - | Data objects, owners, edges E01-E21 |
| [FLOWS.md](FLOWS.md) | - | Runtime scenarios S1-S4 |
| [price-feed.md](price-feed.md) | PRICE | Download and store bars for the watch universe |
| [line-source.md](line-source.md) | LINES | Run TickView as the drawing tool; read drawn lines |
| [line-evaluator.md](line-evaluator.md) | LINEEVAL | Line value per trading day; approach, touch, cross states |
| [rule-evaluator.md](rule-evaluator.md) | RULES | Per-symbol playbook conditions on daily bars |
| [event-store.md](event-store.md) | EVENTS | One shared event record; dedupe; delivery status |
| [digest-sender.md](digest-sender.md) | DIGEST | Hourly grouped Telegram message |
| [operations.md](operations.md) | OPS | Schedule, market calendar, stale detection, heartbeat, deployment |
| [LEDGER.md](LEDGER.md) | - | Measured state per module (the specs hold no state) |

## Decisions and plan

- Owner decisions, facts and open assumptions: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md).
- Build order: [CRITICAL_PATH_CHART_ALERTS.md](../../research/2026-12-07-chart-level-alerting/CRITICAL_PATH_CHART_ALERTS.md).
- Research behind the specs: [findings/](../../research/2026-12-07-chart-level-alerting/findings/) (A1, A2, B1, B2, C1, C2, C3).

## Failure guard

[P0] A spec in this bundle MUST NOT restate a field list owned by another module. Copies drift and make two truths; link the owner instead.
