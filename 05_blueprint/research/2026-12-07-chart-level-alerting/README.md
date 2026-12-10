# Chart-level alerting research (2026-12-07)

Status: nothing built. Current truth: `ASSUMPTIONS.md` (owner decisions, verified facts, open assumptions). Plan: `CRITICAL_PATH_CHART_ALERTS.md`. Everything else in this folder is research history; where it mentions log scale, TradingView alerts or 10-minute polling, `ASSUMPTIONS.md` overrides it.

| Path | Content |
|---|---|
| `ASSUMPTIONS.md` | Owner decisions D1-D8, verified facts F1-F10, open assumptions A1-A7, retired assumptions |
| `CRITICAL_PATH_CHART_ALERTS.md` | Outputs O1-O5 (TickView trial to all symbols live), relations, next action |
| `findings/` | 2026-12-09 agent findings: A1 open-source line-alert tools, A2 AI skills/bots/services, B1 prior research and Gemini report, B2 playbook conditions and critical-path spec |
| `sources/web-2026-12-09/` | Fetched READMEs and pages behind A1 (`oss-tools/`) and A2 (`ai-and-services/`) |
| `archive/` | Superseded notes (TradingView and log-scale based stage-1 note) |
| `chat_record.md` | User and assistant text of the session (deterministic extract): option bake-off, Fib-channel equation, step-by-step pipeline, app survey |
| `transcript/` | Full session export (`transcript.jsonl`, metadata) |
| `evidence/NVDA_fib_channel_screenshot.webp` | Operator's chart screenshot (the log-scale fit made from it was an assistant inference, retired 2026-12-09) |
| `evidence/third_party_readmes/` | READMEs of surveyed self-hosted chart apps; TickView alert code (`tv_*_alerts.py`) showing linear-price line math |

Open decision: see `CRITICAL_PATH_CHART_ALERTS.md`, next action.
