# G1: Team API credits and agentic-coding routes (web research, accessed 2026-12-09)

Scope: which routes spend the Team organization's monthly API credits on agentic coding in a local repo; why `claude -p` was refused.
All sources saved under `sources/web-2026-12-09/api-credits/` (file names in brackets below). Nothing was installed or run except read-only `curl`/`gh api` fetches and `env` name checks.
Status key: VERIFIED = Anthropic or the tool's own docs/repo, read in full or in the relevant section. UNVERIFIED = community report, third-party site, or inference.

## 1. Bottom line

- Anthropic's Team-credit pages name the Messages API, Managed Agents, the Agent SDK and (support FAQ only) `claude -p` with a key from the linked org as covered. They name interactive Claude Code as NOT covered.
- The exact measured error text is documented for "an organization holds only these credits" plus a request the credits "don't cover, such as a Claude Code session". Your Console state (credits only, $0.00 purchased) matches that case.
- Strongest candidate cause (UNVERIFIED, testable): the CLI call was classified as Claude Code usage, not Agent-SDK usage. The support FAQ says runs started by the desktop app count as Claude Code usage "even with `-p`". The orchestrator's own shell has `CLAUDE_CODE_ENTRYPOINT=claude-desktop`.
- Routes that call the Messages API directly with the key (Aider, Hermes with `ANTHROPIC_API_KEY`, Goose, opencode API-key path, OpenHands SDK, a hand-written tool loop) should draw on the credits like your direct call did. None is measured yet on your key; verify with one tiny call each. Top two: Aider (simplest, `--message --yes`) and Hermes Agent (richest, API server) -- see Section 3 for caveats.
- Agent SDK (Python/TS) bundles and runs the Claude Code binary; it is listed as covered, but whether it avoids your refusal depends on the same entrypoint classification. Test it from a plain terminal first.

## 2. Credit rules (Q1)

| Topic | Rule (quote, max 15 words) | Source |
|---|---|---|
| Covered products | "The Claude API (Messages API and Message Batches API)"; also Playground, "Claude Managed Agents", "The Claude Agent SDK" | support 17154008 [support_17154008_monthly_api_credits.md] |
| Not covered | "Interactive Claude Code in the terminal, IDE, desktop, or web" | same |
| Not covered (cont.) | "Extra usage in Claude, Claude Code, or Claude Cowork"; Bedrock/Vertex/Foundry; third-party apps via linked billing | same |
| `claude -p` | "run them yourself with an API key from your linked Claude Console organization" (covered; "billed as Agent SDK usage") | same, FAQ "Does this cover `claude -p`?" |
| `claude -p` exclusions | "count as Claude Code usage, so API credits don't cover them, even with `-p`" (GitHub Action, IDE extension, Claude desktop app runs) | same |
| Signed-in `-p` | "still draw from your plan's usage limits and don't use your API credits" | same |
| Platform-docs table | Claude Agent SDK: Yes. "Claude Code | No" | platform docs api-credits-for-subscribers [anthropic_api_credits_for_subscribers.md] |
| Exact refusal text | "If an organization holds only these credits and sends a request they don't cover" -> Claude Code shows "Credit balance too low · Add funds" | same, "When credits run out" |
| Who can spend | "Everyone with an API key in the linked organization draws from the same balance." | support 17154008 |
| Spend limits | "Usage paid with credits counts toward your organization's monthly spend cap." (workspace limits also apply) | platform docs [anthropic_api_credits_for_subscribers.md] |
| Order | Monthly credits spent first, then purchased credits; "Auto-reload is based only on your purchased balance." | platform docs |
| Expiry | "Unused credits expire at the end of each billing cycle." | support 17154008 |
| Team amount | $20 per Standard seat, $100 per Premium seat, pooled, capped at $500/month | support 17154008 |
| June Agent SDK credit | "That credit isn't available." (separate from API credits) | support 17154008 FAQ; support 15036540 [support_15036540.md] |
| Plan sign-in | "still draw from your subscription limits" (Agent SDK and `claude -p` when signed in with plan) | support 15036540, update Oct 7 2026 |
| Claude Code error doc | "Your Console organization has run out of prepaid credits" or a Console key is used where a subscription was meant | code.claude.com/docs/en/errors [cc_errors.md] |

Does the doc name the tools? Claude Code: yes (excluded when interactive, per above). `claude -p`: yes (covered with a linked-org key). Agent SDK: yes (covered). Third-party tools: only "linked billing" apps are excluded; plain third-party tools calling the Messages API with a key are not mentioned at all (they are ordinary API calls; "Claude API" is covered).

Match vs. measured behavior:
- Direct `POST /v1/messages` OK: MATCHES ("Messages API" covered).
- `claude -p` refused: CONTRADICTS the support FAQ if the run counted as `-p` with a linked-org key; MATCHES the platform-docs table and error text if the run counted as Claude Code usage.
- The two Anthropic pages are not fully consistent (platform table says "Claude Code | No", FAQ carves out `-p`). No Anthropic page found that defines how a request is classified. I found no documented cause beyond the exclusions above.

Documented causes to rule out (from the same pages):
1. Key not in the linked org: ruled out by the direct call working.
2. Workspace spend limit / monthly spend cap: "monthly spend cap" applies to credit usage; a cap would also hit the direct call. Not the cause (UNVERIFIED for per-model caps; third-party claimlab article says cap failures show as HTTP 400, UNVERIFIED).
3. Model exclusion: docs say credits "work with any available Claude model"; `--model sonnet` failed too, haiku direct worked. No documented model exclusion found.
4. Entry point classification (desktop/IDE/Action count as Claude Code): documented; matches symptoms; see Section 4.

## 3. Route comparison (Q2)

Stats measured with `gh api` on 2026-12-09. "Credits?" assesses whether requests go to api.anthropic.com with the key. Only your direct call is measured; each route is UNVERIFIED until one tiny call is run.

| Route | Draws on API credits? | Edits files + shell, non-interactive | Install (Win / WSL Ubuntu) | License, maturity | Fit for Python + Docker in WSL2 | Main risk |
|---|---|---|---|---|---|---|
| a. Claude Agent SDK (Py/TS) | Listed "Yes" in platform table. UNVERIFIED for your case: it runs the Claude Code binary ("A library that runs the Claude Code binary"), so the CLI refusal may recur if classification is by entrypoint. [agentsdk_overview.md, anthropic_api_credits_for_subscribers.md] | Yes: Read/Edit/Bash tools, `permission_mode="acceptEdits"`, `allowed_tools=["Bash"]` [agentsdk_quickstart.md] | `pip install claude-agent-sdk` / `npm i @anthropic-ai/claude-agent-sdk`; "bundle a native Claude Code binary" | Python SDK MIT, v0.2.190 (2026-12-04), 8,757 stars; TS SDK v0.3.340 (2026-12-08), 1,931 stars | Good; same tool set as Claude Code | Same binary as the refusing CLI; docs also warn it reads `~/.claude`, CLAUDE.md, hooks unless disabled |
| b. Hermes Agent (NousResearch) | Expected yes with `ANTHROPIC_API_KEY`: "requests are billed pay-per-token against that key's organization". OAuth path "routes as Claude Code" -- do not use it. UNVERIFIED which headers it sends [hermes_integrations_providers.md] | Yes: tools `terminal`, `process`, `read_file`, `patch`; `hermes chat --oneshot -q "..."` or `--query-file`, `--format stream-json`; `--yolo`/`approvals.mode`; `-q` sessions use `approvals.single_query_mode: deny` for dangerous commands; `terminal.cwd`; `HERMES_WRITE_SAFE_ROOT=/path/to/project` limits writes [hermes_reference_cli-commands.md, hermes_user-guide_security.md, hermes_user-guide_features_tools.md] | `curl -fsSL https://hermes-agent.nousresearch.com/install.sh \| bash` (Linux/WSL2); native PowerShell `install.ps1` also exists [hermes_readme.md] | LICENSE file is MIT (GitHub API reports NOASSERTION). v1.0.0 published 2026-12-08 (one day old); 269,597 stars (unusually high; treat as unverified popularity) | Good: Docker terminal backend, WSL2 guide. API server: `API_SERVER_ENABLED=true`, `API_SERVER_KEY=...`, `POST http://localhost:8642/v1/chat/completions` with Bearer key, also `/v1/runs`, `/v1/responses`; "full toolset (terminal, file operations...)" [hermes_user-guide_features_api-server.md] | Very large surface (memory, gateway, messaging, skills self-creation); `curl \| bash` installer; fresh 1.0.0 |
| c. Aider | Yes expected: Anthropic via `ANTHROPIC_API_KEY` env var or `--anthropic-api-key`. Direct API call, no Claude Code headers [aider_anthropic.md] | Edits files: yes. `aider --message "..." files` ("process reply then exit") plus `--yes` ("Always say yes to every confirmation") [aider_scripting.md, aider_options.md]. Shell: `--test-cmd`/`--auto-test`, `--lint-cmd`, `--suggest-shell-commands`; auto-execution of LLM shell suggestions under `--yes` UNVERIFIED (not found in pages read). Auto-commits to git by default (UNVERIFIED in pages read; check `--no-auto-commits`) | `python -m pip install aider-install; aider-install` [aider_anthropic.md]; WSL pip/pipx fine | Apache-2.0; 50,409 stars; latest release v0.86.0 (2025-08-09), last commit 2026-05-22: slow maintenance; Anthropic doc page still names Claude 3.7 Sonnet (stale) | Good for edit-and-test loops; not a free-roaming agent | Stale model defaults (set `--model` explicitly with a current model id); weaker shell autonomy |
| d. OpenHands | Expected yes via LLM API key; SDK uses `LLM(api_key=os.getenv("LLM_API_KEY") ...)`. Anthropic model-string config UNVERIFIED [openhands_sdk_readme.md] | CLI: `openhands --headless -t "task"`, "always-approve" (cannot be changed). But "The OpenHands CLI is no longer actively maintained." Maintained path is Agent Canvas (npm `@openhands/agent-canvas`, Docker) or Python SDK [openhands_cli_headless.md, openhands_readme.md] | npm / Docker (Docker Desktop on Win) | OpenHands MIT, v1.51.0 (2026-12-08), 95,224 stars; software-agent-sdk MIT v1.67.0, 1,476 stars | Heavy (Docker sandbox, canvas server) | CLI deprecated; always-approve; more moving parts than needed |
| e. Goose (now aaif-goose, Linux Foundation AAIF) | Expected yes: provider "Anthropic" with `ANTHROPIC_API_KEY`/`ANTHROPIC_HOST` default https://api.anthropic.com; `goose run --provider anthropic --model ... -t "..."` [goose_providers.md, goose_running_tasks.md] | Yes: "`goose run` ... exits the session automatically once the task is complete"; developer extension edits files/runs shell; `GOOSE_MODE=auto` "allows for non-interactive execution"; `--output-format stream-json` [goose_headless_tutorial.md, goose_cli_commands.md] | `curl -fsSL https://github.com/aaif-goose/goose/releases/download/stable/download_cli.sh \| bash`; Windows desktop app exists [goose_readme.md] | Apache-2.0; v1.62.0 (2026-12-04); 57,484 stars | Good; Rust binary; MCP extensions | A community PR comment says `goose run` alone may exit asking for input on 1.50.0 (UNVERIFIED); set `GOOSE_MODE=auto` and test |
| f. opencode (anomalyco/opencode; formerly sst) | Provider catalog from models.dev; credentials via `/connect` (interactive). Non-interactive API-key env path for Anthropic NOT confirmed in pages read (UNVERIFIED). Avoid its "Claude Agent" provider: it "runs Claude Code on your machine" and would hit the same refusal [opencode_providers.md] | `opencode run "prompt"` ("designed for scripts, CI jobs"); permission rules `allow/ask/deny` for `shell`, "If no rule matches, OpenCode uses `ask`" (set explicit allows for unattended runs) [opencode_cli_docs.md, opencode_permissions.md] | `curl -fsSL https://opencode.ai/v2/install \| bash` or `npm i -g @opencode/cli@latest` [opencode_readme.md] | MIT; v2.5.0 (2026-12-09); 232,021 stars; a V1 to V2 rename (config schema changed) | Good (CLI + background server) | V2 churn; shared background server owns tool execution; docs for key-based headless auth thin |
| f2. Cline CLI (mention only) | Unverified; not researched beyond README [cline_readme.md] | README: CLI "fully headless" (UNVERIFIED details) | npm | Apache-2.0; v4.1.28 (2026-11-26); 72,150 stars | Unknown | Not researched |
| g. Own script, Anthropic Python SDK tool loop | Yes: plain Messages API, same as your measured direct call | Only what you write (bash tool, file tool) | `pip install anthropic` | Anthropic publishes a tutorial "Build a tool-using agent": "Each ring is a complete, runnable program" (five rings; hand-written loop, then SDK tool runner `client.beta.messages.tool_runner`, beta) [anthropic_build_tool_using_agent.md]. `anthropics/claude-agent-sdk-demos` (2,834 stars, no release) are Agent SDK demos, not a bare-API loop | Fine for a minimal vertical slice | You own safety (path jail, command allowlist), retries, context limits |

Route-level risk note for all non-Anthropic agents: they send repo contents and command output to the API under their own system prompts; none inherits your CLAUDE.md/AGENTS.md rules automatically (Hermes reads AGENTS.md/CLAUDE.md as context files per its docs index, UNVERIFIED depth).

## 4. Explanation of the measured refusal (Q1/Q3)

Cause found at doc level (VERIFIED): credits-only organizations are refused for requests the credits "don't cover"; Claude Code shows "Credit balance too low · Add funds" for exactly that case [anthropic_api_credits_for_subscribers.md]. Your Console ($79.99 promotional, $0.00 purchased) is that case.

Why `claude -p` fell on the wrong side (UNVERIFIED, candidate in priority order):
1. Entry-point classification. Support text: runs started by "the Claude desktop app count as Claude Code usage ... even with `-p`" [support_17154008_monthly_api_credits.md]. In the Claude Desktop-launched session this agent runs in, `CLAUDE_CODE_ENTRYPOINT=claude-desktop` and `CLAUDECODE=1` are set (measured 2026-12-09 with `env`; names/values of the first two only; key values not printed). A child `claude -p` started from such a shell may inherit them. A community bug report (UNVERIFIED) shows the request's billing marker carries `cc_entrypoint=cli` for interactive Claude Code and `cc_entrypoint=sdk-cli` for `-p`/Agent SDK, and that credits-only orgs get the 400 error only for `cli` [gh_issue_106458.md, anthropics/claude-code#106458, open]. A second report shows `claude -p` with an API key consuming the full $100 monthly credit of a Max org (unattended, Windows, CLI 2.1.337) [gh_issue_114168.md, #114168, open], which supports "`-p` from a plain shell is covered". I found no Anthropic doc that defines the entrypoint variable or the classification rule (`grep -n ENTRYPOINT` on the saved Claude Code docs matches only `OTEL_METRICS_INCLUDE_ENTRYPOINT`).
2. CLI 2.1.340 behavior differing from the support FAQ (docs lag). Cannot be checked from docs.
3. Not the cause per docs/measurements: wrong org (direct call works), model exclusion (docs say any model), purchased balance (docs say monthly credits are spent first).

Documented test (no workaround): run `claude -p` exactly as the FAQ describes, "yourself", from a plain Windows Terminal/WSL shell that was not spawned by the Claude desktop app or an IDE (check that `env | grep CLAUDE_CODE` shows no `CLAUDE_CODE_ENTRYPOINT`), with `--bare` plus `ANTHROPIC_API_KEY` ([cc_headless.md]: `--bare` skips hooks/CLAUDE.md and does not use the subscription login). Do not set or edit entrypoint variables by hand; that would imitate another client and is outside what Anthropic documents. If it still fails in a clean shell, the FAQ and behavior disagree: ask Anthropic support (the support article offers "contact support").
Fallback that is documented and unambiguous: buy a small purchased credit balance (Console Billing); Claude Code with a Console key is billed per token to the org [cc_costs.md, "Claude Console"], but then Claude Code usage spends purchased dollars, not the free credits.

## 5. Q3: auth paths for Claude Code that change billing (documented only)

| Mechanism | Documented behavior | Effect on credits |
|---|---|---|
| `ANTHROPIC_API_KEY` | "In non-interactive mode (`-p`), the key is always used when present." Sent as `X-Api-Key` [cc_authentication.md] | Billed to the key's Console org; classification then follows Section 4 |
| `ANTHROPIC_AUTH_TOKEN` | Sent as `Authorization: Bearer`; "Use this when routing through an LLM gateway" [cc_authentication.md] | Billing goes to whoever owns the credential the gateway forwards |
| `apiKeyHelper` | Script returning a key; applies to "the CLI and the surfaces that wrap it, including ... the Agent SDK" | Same as API key |
| `ANTHROPIC_BASE_URL` | "Setting only that variable, without a gateway credential, doesn't replace the subscription" [cc_llm_gateway.md] | None by itself |
| Gateway credential / helper active | Usage is "billed per token to whoever owns the credential the gateway forwards" | A gateway forwarding your key to Anthropic is still the same org billing; Anthropic does not document any setting that makes Claude Code spend the monthly credits |
| `CLAUDE_CODE_OAUTH_TOKEN` (`claude setup-token`) | Authenticates "with your Claude subscription" | Subscription limits, not API credits; ranks below the API key |
| Linked billing | For platforms billing customers' Console orgs; subscription plans "can't be linked" [support_18467110_linked_billing.md] | Not applicable |

Conclusion: Anthropic documents no auth path that routes Claude Code to the monthly credits. The documented behavior depends on how Anthropic classifies the run, not on the credential variable.

## 6. Search log

Tools: WebFetch, WebSearch, `curl`, `gh api` (read-only), accessed 2026-12-09.
1. WebFetch support.claude.com/en/articles/17154008 (summary only) then `curl ... .md` raw copy -> full text saved. Read in full.
2. WebSearch "Claude monthly API credits Team plan Claude Code claude -p Agent SDK qualifies" -> found article 15036540; fetched `.md`.
3. `curl` code.claude.com/docs/en/{authentication,costs,env-vars,headless,llm-gateway,troubleshooting,errors,agent-sdk/overview,agent-sdk/quickstart}.md; platform.claude.com api-credits-for-subscribers.md and build-a-tool-using-agent.md; grep for credit/billing/auth/entrypoint.
4. WebSearch "Credit balance is too low Claude Code -p API key promotional credits..." -> third-party pages (claudelab.net, developersdigest.tech, classmethod) and GitHub issues. claudelab.net read via WebFetch (UNVERIFIED third party; not saved). GitHub issue search -> #106458, #114168, #112035 saved as UNVERIFIED community reports.
5. `gh api` repo/release/license/readme for: NousResearch/hermes-agent, Aider-AI/aider, OpenHands/OpenHands, OpenHands/software-agent-sdk, aaif-goose/goose (block/goose redirects), anomalyco/opencode (sst/opencode redirects), cline/cline, anthropics/claude-agent-sdk-{python,typescript,demos}, anthropics/claude-code.
6. Hermes docs: llms.txt index; published pages returned HTML only; used the same docs from `apps/docs/content/en/` in the GitHub repo.
7. Aider docs pages (scripting, options, llms/anthropic, install, usage/commands) via curl, HTML stripped.
8. OpenHands docs.openhands.dev headless page (.md); Goose docs (running-tasks, cli-commands, providers, headless tutorial, env vars) via curl; one WebSearch for `GOOSE_MODE`; opencode docs (cli, providers, permissions) via curl; one WebSearch for Anthropic's official tool-use loop tutorial.
9. Not found / not verified: any Anthropic page defining how a request is classified as Claude Code vs Agent SDK; opencode non-interactive Anthropic key setup; Aider auto-execution of shell suggestions under `--yes`; Hermes request headers on the API-key path; OpenHands Anthropic model config; Goose permission page (goose-permissions URL returned 404 to curl). `goose_permissions` and the one-off Goose "modes" page were not saved.
10. Not saved: WebSearch result lists (summaries only), claudelab.net article text.
