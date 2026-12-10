URL: https://github.com/anthropics/claude-code/issues/106458 (UNVERIFIED community report)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

URL: https://github.com/anthropics/claude-code/issues/106458
TITLE: [BUG] Individual API plan: interactive Claude Code returns "Credit balance too low" despite $199 credit; claude -p works
STATE: OPEN

## Summary

On an **Individual API plan** organization with ~$200 of prepaid credit, interactive Claude Code using API-key auth fails every prompt with:

```
Credit balance too low · Add funds: https://platform.claude.com/settings/billing
```

The same key works for plain Messages API calls and for `claude -p`. The Console shows $199.61 in organization credits.

## Reproduction

Claude Code v2.1.316, Linux, `ANTHROPIC_API_KEY` set. The key starts with `sk-ant-usr-`, the standard prefix for Individual API plan keys.

- `claude` (interactive), prompt `ping` → `Credit balance too low`
- `claude -p ping` → works

Isolated with curl. The only variable is the entrypoint in Claude Code's billing marker:

```bash
curl https://api.anthropic.com/v1/messages \
  -H "x-api-key: $KEY" -H 'anthropic-version: 2023-06-01' \
  -H 'anthropic-beta: claude-code-20250219' -H 'content-type: application/json' \
  -d '{"model":"claude-opus-5-5","max_tokens":5,
       "system":"x-anthropic-billing-header: cc_version=2.1.316.2e4; cc_entrypoint=cli;",
       "messages":[{"role":"user","content":"ping"}]}'
```

| Request | Result |
|---|---|
| `cc_entrypoint=cli` (interactive) | **400** `invalid_request_error`: "Your credit balance is too low to access the Anthropic API" |
| `cc_entrypoint=sdk-cli` (`-p` / Agent SDK) | 200 |
| No `claude-code-20250219` beta | 200 |

Reproduced on **3 different API keys** created at different times, so this is not the stale-key issue from anthropics/claude-code-action#1053.

Request IDs:
- Refused: `req_011Cgb86Dr6f6CN9468fiMsJ`, `req_011Cgb83BkFZwWWmqgH6Exgy`, `req_011Cgb6T6jooXXUUdnH9AZcx`
- Succeeded: `req_011Cgb86Fofi5P2hTzU9EqZg`, `req_011Cgb83E1RmcFfwu2Atwrwb`

## Expected

Interactive Claude Code bills against the org's prepaid API credits. If Individual API plans can't use interactive Claude Code, the error should say that instead of reporting a low credit balance.


COMMENTS:
- (Runeword 2026-11-07T22:11:52Z):   Same here, on Claude Code v2.1.318 (Linux).

  - Individual API plan, one personal key (`sk-ant-usr-…`) in the Default workspace, $200 of prepaid credit
  - Interactive `claude`: every prompt fails with `400 invalid_request_error`, "Your credit balance is too low to access the Anthropic API"
  - `claude -p` with the same key: works
  - Direct `POST /v1/messages` with the same key and `claude-opus-5-5`: works

  With `--debug-file`, the logs differ only in the billing marker: `cc_entrypoint=cli` on the refused interactive request, `cc_entrypoint=sdk-cli` on the `-p` request that works. Fast mode was unavailable throughout, and turning off Fast mode and Dynamic workflows in the Console's Claude Code settings changed nothing.

  Claude Code ran in a sandbox whose proxy adds the key to requests. `-p` through that same proxy works, and so does a direct call from the host, so the proxy isn't the variable.

  Refused:
  - `req_011CgpJ441umbYSRxb43D217` (x-client-request-id `c08aa7b1-ff89-46b8-8dcf-969ba7c622d3`)
  - `req_011CgpJvDV4fQZ2bGVmWy5Ut` (x-client-request-id `d63e474a-08ce-457b-af73-3f5ac51bb31e`)

  Succeeded (direct call): message `msg_011CgpHjTW1gFqjSgrcEqrNu`.
- (Runeword 2026-11-07T22:33:07Z):   Found the cause, at least in my case: the organization's balance was the monthly API credit that comes with a Claude subscription (Max, Ultra and Teamvplans put it in a linked Console organization).

  Per Anthropic's docs, those credits cover the Claude API, Managed Agents, the Claude Agent SDK and the playground, but not Claude Code. That matches the split here: `cc_entrypoint=sdk-cli` (`claude -p`, Agent SDK) is covered, `cc_entrypoint=cli` (interactive Claude Code) isn't. The docs quote this exact message for that case, and purchased credits do cover it ("If the organization has other credits, requests continue using purchased credits"): https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers

  So it's expected behaviour rather than a billing bug, though the error could say that these credits don't apply to Claude Code instead of reporting a low balance.
- (github-actions 2026-12-06T22:09:48Z): This issue has been automatically marked as stale due to inactivity. This issue will be closed automatically if there's no activity within 14 days.
