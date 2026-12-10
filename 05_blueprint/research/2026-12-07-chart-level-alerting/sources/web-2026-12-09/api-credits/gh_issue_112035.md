URL: https://github.com/anthropics/claude-code/issues/112035 (UNVERIFIED community report)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

URL: https://github.com/anthropics/claude-code/issues/112035
TITLE: [BUG]Identity verification unrecoverable — "Try again" non-functional, 3 help-form submissions unanswered, plan-included API credits expiring unused each cycle
STATE: OPEN

### Preflight Checklist

- [x] I have searched [existing issues](https://github.com/anthropics/claude-code/issues?q=is%3Aissue%20state%3Aopen%20label%3Abug) and this hasn't been reported yet
- [x] This is a single bug report (please file separate reports for different bugs)
- [x] I am using the latest version of Claude Code

### What's Wrong?

My Console organisation is blocked by identity verification and there is no working
recovery path.

The Console shows the banner "Complete identity verification to continue using the
Claude API." Clicking Verify opens a dialog reading "Verification unsuccessful.
Identity verification was unsuccessful. If this seems like an error, contact support."

The "Try again" button in that dialog does nothing when clicked — no new verification
flow opens, no error appears, nothing happens. My attempts appear to be exhausted and
the verification session is in a permanently stuck state.

I have submitted the identity verification help form three times between September and
November 2026 and received no response of any kind.

Impact: I am on a $200/month plan that includes monthly API credits ($415/cycle).
Those credits expire at the end of each billing cycle and do not roll over, so the full
allocation has now been lost for two consecutive cycles while the subscription continues
to be charged.

### What Should Happen?

When verification attempts are exhausted, the UI should say so explicitly and provide a
working escalation path, rather than presenting a "Try again" button that does nothing
when clicked.

Separately, plan-included API credits should not silently expire while the account is
blocked by the provider from using them.

### Error Messages/Logs

```shell
Verification unsuccessful
Identity verification was unsuccessful. If this seems like an error, contact support.

No error code, no reference ID. "Try again" produces no visible response.
```

### Steps to Reproduce

1. Log in to platform.claude.com with a Console organisation flagged for identity
   verification
2. Click "Verify" in the "Complete identity verification to continue using the Claude
   API" banner
3. Complete the verification flow and have it fail, repeatedly, until attempts are
   exhausted
4. Observe the "Verification unsuccessful" dialog
5. Click "Try again" — nothing happens, no new flow opens
6. Submit the identity verification help form — no response received

### Claude Model

None

### Is this a regression?

No, this never worked

### Last Working Version

_No response_

### Claude Code Version

N/A — Console issue, not Claude Code CLI

### Platform

Anthropic API

### Operating System

Windows

### Terminal/Shell

Other

### Additional Information

Note on the preflight checklist: this is a Console / Anthropic API identity verification
issue, not a Claude Code CLI defect. The "latest version" item does not apply.

Timeline:
- September 2026 — verification block first appeared
- September–November 2026 — identity verification help form submitted 3 times
- No response received to any submission
- Two full billing cycles of plan-included API credits lost to expiry

Screenshot attached showing the banner, the "Verification unsuccessful" dialog and the
blocked API keys page.

COMMENTS:
- (Lukus6 2026-11-26T02:08:07Z): @wa5ab the $200 a month still going out while the console is locked, that's where i'd start. ask them to pause billing until verification is unstuck, two full cycles of credits gone is a hard reason for them to refuse.
