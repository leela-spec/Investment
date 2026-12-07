---
type: Specification
id: IPOS-SPEC-TELEGRAM-001
title: "Telegram weekly digest"
description: "Contract of the dispatcher that condenses the weekly report.md into one Telegram message for the operator."
tags: [ipos, spec, delivery, telegram]
status: draft
---

# Telegram weekly digest

**Bottom line:** The digest copies already computed lines from `report.md` into one message under 4,000 characters and sends it to the operator's private chat. It adds no number. It is a delivery channel. It is worth keeping only if the operator reads it and it reveals nothing the operator did not choose to send.

| Field | In one line | Go to |
|---|---|---|
| Purpose | Put the weekly stance and the week's action summary where the operator will see it without opening the report | |
| Open | Whether order tickets and cash totals may leave the machine. Whether the dispatcher joins the weekly run. Both are operator decisions. | [COMPONENT_LEDGER.md](COMPONENT_LEDGER.md) row TELEGRAM |
| User stories | none recorded | |
| Owns / Does not own | Owns section extraction, message assembly, length bound, API call. Does not own any number in the message. | [report writer](../../ipos/report/) |
| Neighbours | Reads `report.md` of the latest snapshot folder. Calls the Telegram Bot API. | [ADR-003](../decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md) names it the primary alert route |
| Build | Code path and test status: see ledger. | [telegram.py](../../ipos/export/telegram.py) |
| Verified by | none recorded | |

## Rules

- **[P0] Operator controls what leaves the machine:** Order tickets (instrument, quantity, limit, value) and cash totals reach Telegram only when the operator has switched that on. The default message carries stance, regime and contradictions.
- **[P0] Dry run first:** The first send in any new environment is a dry run that the operator inspects.
- **[P0] No secrets in the repo:** `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` come from the environment. Placeholders only in `.env.example`.
- **[P0] Never fail the weekly run:** A delivery error is logged and reported. It does not change the status of the weekly run.
- **[P1] No new numbers:** Every figure in the message appears verbatim in `report.md`.
- **[P1] Length bound:** The message stays under the configured maximum (3,900 characters), below Telegram's 4,096 limit.
- **[P1] Fail loud on a missing section:** When an expected `report.md` section is absent, the message says so. It never prints an empty or default value as if it were data.

## Input contract

| Input | Meaning |
|---|---|
| `report.md` of the newest dated snapshot folder, or of a given `as_of` | Source of every line |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, optional `TELEGRAM_THREAD_ID` | Destination |
| `dry_run` | When true, build the digest and send nothing |

## Output contract

| Output | Meaning |
|---|---|
| Telegram message | Stance (risk budget, confidence, breadth, regime, scaler), tilts, contradictions, order-ticket summary, execution reminder |
| Result dict | `status` (`DRY_RUN` or `SENT`), report file, message length, API response |
| Exceptions | Config error (missing token or chat), dispatch error (network, HTTP, `ok=false`) |

## Assumptions

1. **[P1]** `report.md` keeps its current section headings. The extractor matches headings and table shapes by regular expression.
2. **[P1]** The Telegram Bot API stays reachable, and the operator's chat is private.
3. **[P1]** Telegram stores message content on its servers. A sent message cannot be recalled from there.
4. **[P2]** The legacy `Markdown` parse mode accepts the report's formatting characters. Unescaped formatting characters can make Telegram reject a message.

## Value test

Target criteria. Measured answers go to the ledger.

| Criterion | Target |
|---|---|
| Adds value? | The operator acts on a week sooner or more reliably because of the message. Convenience alone is low value. |
| Ceremony? | A second channel that duplicates a report the operator already opens every week is ceremony. |
| Efficient? | One regex pass and one HTTP call. |
| Integrated? | A scheduled call exists, with a recorded send. A function nobody calls is not integrated. |
| Architecture fit | Last step after `report.md` is written. It reads files and calls one external API. |

## Failure guard

[P0] Never send holdings, quantities or cash amounts to an external service by default. Delivery convenience does not outrank the operator's own decision about what leaves the machine.
