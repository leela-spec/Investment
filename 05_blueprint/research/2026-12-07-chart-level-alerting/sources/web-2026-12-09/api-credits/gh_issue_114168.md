URL: https://github.com/anthropics/claude-code/issues/114168 (UNVERIFIED community report)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

URL: https://github.com/anthropics/claude-code/issues/114168
TITLE: [BUG] claude -p silently bills ANTHROPIC_API_KEY instead of the logged-in Max subscription: $101.86 consumed unattended, no billing warning
STATE: OPEN

### Preflight Checklist

- [x] I have searched [existing issues](https://github.com/anthropics/claude-code/issues?q=is%3Aissue%20state%3Aopen%20label%3Abug) and this hasn't been reported yet
- [x] This is a single bug report (please file separate reports for different bugs)
- [x] I am using the latest version of Claude Code

### What's Wrong?

**On December 4, 2026, a batch script ran `claude -p` ten times on my Windows PC, unattended, from 6:31 PM to 10:13 PM Pacific. I'm logged in to Claude Code with a Max subscription. An `ANTHROPIC_API_KEY` environment variable was set on the machine for an unrelated tool.

All ten sessions were billed to the API key at API rates instead of my subscription. There was no prompt and no billing warning. It used all $100 of my monthly API credits plus $1.86 of prepaid balance, and my API access was turned off. I found out from the "Your Claude API access is turned off" email.

The only notice Claude Code produced was this line at the top of each session's output:

```
claude.ai connectors are disabled because ANTHROPIC_API_KEY or another auth source is set and takes precedence over your claude.ai login
```

That line is about connectors. It does not say the session will be billed to the API key. The script redirected output to a log file, so it never reached my screen either.

For context: the script was written for me by Claude in the Claude app when I asked for an unattended agent build. Claude did not warn me about this behavior, and I did not know `-p` existed.
**

### What Should Happen?

When a subscription login and an API key are both present in non-interactive mode, Claude Code should do one of these:

- refuse to start until the user states which one to bill, with a flag or a setting, or
- print a clear billing warning to stderr at startup, for example: "This session will be billed to your API key, not your subscription."

A setting to prefer the subscription login over an environment API key would also solve it. The API key is used silently. The docs say that in `-p` mode the key is always used when present, but nothing at run time tells the user that money is being spent.

### Error Messages/Logs

```shell

```

### Steps to Reproduce

## Steps to reproduce

1. Log in to Claude Code with a Claude subscription.
2. Set `ANTHROPIC_API_KEY` in the environment.
3. Run `claude -p "hello" > out.log 2>&1`
4. Check Console usage. The run is billed to the API key.

### Claude Model

Opus

### Is this a regression?

I don't know

### Last Working Version

_No response_

### Claude Code Version

2.1.337

### Platform

Anthropic API

### Operating System

Windows

### Terminal/Shell

PowerShell

### Additional Information

$101.86 consumed in 3 hours 42 minutes with nobody at the keyboard. Support (Fin AI Agent, conversation ID 215477173844722) confirmed the key took precedence "without an on-screen warning" and said the usage can't be reversed. I could not reach a person.

COMMENTS:
- (abhi12337 2026-12-05T09:27:53Z): Agree the connectors line is easy to miss as a billing signal. Until there's a clearer warning, here's how to keep unattended `claude -p` runs on the subscription, based on what the docs say about precedence. One part of it isn't obvious.

**Why it happened (documented order).** The authentication docs list the credential order, and `ANTHROPIC_API_KEY` (item 3) ranks above both `CLAUDE_CODE_OAUTH_TOKEN` (item 5) and the `/login` subscription credentials (item 7). On the key itself they say: "In interactive mode, you are prompted once to approve or decline the key, and your choice is remembered." and "In non-interactive mode (`-p`), the key is always used when present."
https://code.claude.com/docs/en/authentication

**What to change in the script:**

1. **Remove the key from the script's own environment** before calling `claude`, so the other tool can keep it. In PowerShell, `Remove-Item Env:ANTHROPIC_API_KEY -ErrorAction SilentlyContinue` near the top of the script only affects that process and its children. The docs' version of this: "Run `unset ANTHROPIC_API_KEY` to fall back to your subscription, and check `/status` to confirm which method is active."
2. **Optionally use a subscription token for scripts.** The docs say: "For CI pipelines, scripts, or other environments where interactive browser login isn't available, generate a one-year OAuth token with `claude setup-token`", then set it as `CLAUDE_CODE_OAUTH_TOKEN`. "This token authenticates with your Claude subscription". **The catch:** because the API key ranks above this token, setting the token alone would not have prevented this. Step 1 is still needed. Also, "Bare mode does not read `CLAUDE_CODE_OAUTH_TOKEN`", so don't combine it with `--bare`.
3. **Add a guard** so a future change can't silently switch billing again. For example, before each run: `if ($env:ANTHROPIC_API_KEY) { throw "ANTHROPIC_API_KEY is set; refusing to bill the API" }`.
4. **Cap each run.** The headless docs mention a `--max-budget-usd` cap per run, which stops the run when it reaches the cap.
   https://code.claude.com/docs/en/headless
5. **If the other tool needs the key,** consider setting it only in that tool's launcher or config instead of as a machine-wide user variable.

Anthropic's Pro/Max help article also says that with the variable set, Claude Code "will use this API key", which means "API usage charges rather than using your subscription's included usage." Only Anthropic support can look at the $101.86 itself.
https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan

I keep a page on Claude Code login errors, including an API key overriding the subscription and how to remove it on Windows: https://aireviewready.in/errors/claude-code-failed-to-authenticate-403/?s=ghkeybill

Disclosure: that's my site (AI Review Ready, free error-fix pages). The quotes above are from Anthropic's own pages, linked.

- (bilols 2026-12-05T10:35:03Z): Thank you for the reply. I understand now what the issue is, and I immediately just cleared my environment key.  If you look at this image, you'll see I rarely even use the API. If you go back to October and before, you'll see some usage, and it almost always happens when I run Claude from the web browser. I have a couple of API projects that ran a few calls in October, but I always have API credits left at the end of the month that are eaten. I was shocked that this happened because I never used -p, I let the desktop app string a bunch of sessions together for me and it finished at just a couple of bucks past my monthly credit (and dipped into my buffer from my subscription). 

When it comes to billing, I think it is a terrible design to allow that to happen silently and then guard all support behind cold-hearted bots who do nothing but regurgitate policy and cut the conversation in the rudest way. It's penny wise and pound stupid. I'll never put another dime of my own credit card money on that account. I'll just not use the API until I get a monthly credit. It leaves an impression of doubt to learn that I have to be so completely on guard using Claude Code locally, and so much so that I won't connect up and allow auto charging because of that knowing so. 

Turning on cruise control should feel a little more comfortable. But I don't want to even consider it now and then adding auto charges to it, especially if I can't get a human to review the charges. Any reasonable person can look at how easily it can happen, and will no doubt happen again to another person. Clearly it has happened in the past. They know it's a problem. Letting it go without a better safeguard is concerning. 

That's just my opinion. 

<img width="1078" height="536" alt="image" src="https://github.com/user-attachments/assets/23246fa4-2889-4e69-8e42-a46ed409bdd7" />
