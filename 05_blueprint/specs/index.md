---
okf_version: "0.2"
title: "IPOS component specs"
description: "Specifications and measured-state ledger for the built-but-unwired IPOS components: rule advisor, backtester and Telegram digest."
tags: [ipos, index, spec]
---

# IPOS component specs

Each spec states the contract of one component: input, output, assumptions, and the value test. The ledger holds measured state. Specs never carry state.

| File | Holds |
|---|---|
| [advisor-rule-engine.md](advisor-rule-engine.md) | Contract of the macro rule advisor |
| [backtester.md](backtester.md) | Contract of the regime backtester |
| [telegram-digest.md](telegram-digest.md) | Contract of the Telegram weekly digest |
| [COMPONENT_LEDGER.md](COMPONENT_LEDGER.md) | Wired or not, tested or not, value verdicts, dispositions, including the retired Karakeep connector |
