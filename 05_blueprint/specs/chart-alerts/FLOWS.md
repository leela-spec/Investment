---
type: Specification
id: IPOS-SPEC-ALERT-FLOWS-001
title: "Chart alerts: runtime flows"
description: "Four runtime scenarios of the hourly alert pipeline: normal run, stale or missing prices, Telegram failure, missed run or heartbeat."
tags: [ipos, spec, chart-alerts, flows]
status: draft
version: "0.1.0"
as_of: 2026-12-09
---

# Runtime flows

**Bottom line:** Four scenarios cover every path. Each branch ends in exactly one terminal state: `SENT`, `SUPPRESSED`, `DEGRADED`, `SKIPPED` or `HEARTBEAT-MISS`.

## Conventions [P0]

- **FL-01** [P0] Participants are module names from [index.md](index.md). Each message carries its edge ID from [INTERACTIONS.md](INTERACTIONS.md).
- **FL-02** [P0] A solid arrow `->>` is normal data. A dotted arrow `-->>` is a failure, stale or suppressed return.
- **FL-03** [P0] Each `alt` header names a failure-mode ID owned by a module spec, except a normal-path branch that carries the comment `%% normal path, no failure ID`.
- **FL-04** [P0] Stale means older than the producer's declared max age. The consumer MUST mark it stale and MUST NOT drop it silently.

| Terminal state | Meaning | Owner sees |
|---|---|---|
| `SENT` | Digest delivered (2xx) | Telegram message |
| `SUPPRESSED` | Nothing new after dedupe | Nothing (correct) |
| `DEGRADED` | Digest sent with a stale or partial marker | Telegram message with a SYSTEM line |
| `SKIPPED` | Run did not evaluate; logged | SYSTEM line in the next digest |
| `HEARTBEAT-MISS` | No heartbeat at 18:00 Europe/Berlin | Missing daily message |

## S1 Hourly run, normal [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant PRICE
  participant LINES
  participant LINEEVAL
  participant RULES
  participant EVENTS
  participant DIGEST
  OPS->>PRICE: E12 run (session open per calendar)
  PRICE->>PRICE: E15 read universe
  PRICE->>PRICE: E01+E02 bars stored (1d, 1h)
  PRICE->>OPS: E17 step result
  OPS->>OPS: stale check (E20 bar freshness), stale set to LINEEVAL and RULES
  OPS->>LINES: E12 run
  LINES->>OPS: E17 step result
  OPS->>LINEEVAL: E12 run
  LINES->>LINEEVAL: E03+E04 lines
  LINEEVAL->>EVENTS: E05 bars in, E07 CHART_LINE events (state changes only)
  LINEEVAL->>OPS: E17 step result
  opt exchange session closed since last RULES run
    OPS->>RULES: E12 run
    RULES->>EVENTS: E06 daily bars in, E08 SYMBOL_RULE events
    RULES->>OPS: E17 step result
  end
  OPS->>DIGEST: E12 run
  DIGEST->>EVENTS: E10 read unsent events
  alt no unsent events
    %% normal path, no failure ID
    DIGEST-->>OPS: E17 step result, SUPPRESSED
  else events pending
    DIGEST->>DIGEST: E11 sendMessage
    DIGEST->>EVENTS: E18 mark_sent on 2xx
    DIGEST->>OPS: E17 step result, SENT
  end
```

## S2 Prices stale or missing [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant PRICE
  participant LINEEVAL
  participant EVENTS
  participant DIGEST
  OPS->>PRICE: E12 run
  alt F-PRICE-01 rate limited / F-PRICE-02 empty frame
    PRICE-->>OPS: E17 failure IDs, no new bars
    OPS-->>EVENTS: E09 SYSTEM event
    OPS-->>LINEEVAL: affected symbols flagged stale, before evaluation
    LINEEVAL-->>EVENTS: no market events for stale symbols
    DIGEST->>DIGEST: E11 send with SYSTEM line
    DIGEST-->>OPS: DEGRADED
  else F-PRICE-03 partial frame
    PRICE->>PRICE: E02 bars stored for returned symbols
    PRICE-->>OPS: E17 missing symbols
    OPS-->>EVENTS: E09 SYSTEM event listing missing symbols
    DIGEST-->>OPS: DEGRADED
  end
```

## S3 Telegram send fails [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant DIGEST
  participant EVENTS
  OPS->>DIGEST: E12 run
  DIGEST->>EVENTS: E10 read unsent events
  alt F-DIGEST-01 non-2xx or timeout
    DIGEST-->>EVENTS: digest_id stays NULL
    DIGEST-->>OPS: SKIPPED (events carried to next hour)
  else 2xx
    DIGEST->>EVENTS: E18 mark_sent
    DIGEST->>OPS: SENT
  end
```

## S4 Missed run or heartbeat [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant EVENTS
  participant DIGEST
  OPS->>OPS: start-up, read last RunRecord
  alt F-OPS-02 gap larger than one scheduled run
    OPS-->>EVENTS: E09 SYSTEM event "runs missed since <time>"
  end
  OPS->>OPS: 18:00 Europe/Berlin heartbeat job
  alt F-OPS-04 service down at 18:00
    OPS-->>OPS: HEARTBEAT-MISS (owner notices the missing daily message)
  else running
    OPS->>EVENTS: E09 SYSTEM heartbeat event
    OPS->>DIGEST: E12 run, heartbeat sent even with no other events
  end
```

## Failure guard

[P0] A run MUST end in exactly one terminal state recorded in its `RunRecord`. A run with no terminal state is treated as a crash and reported at the next start-up (S4).
