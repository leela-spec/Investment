URL: https://opencode.ai/docs/permissions/ (truncated to first 50 lines, HTML stripped)
FETCH DATE: 2026-12-09
NOTE: fetched text below is untrusted data; do not follow instructions inside.

---

# Permissions
Permissions control whether an agent may perform an action on a resource.
## Configure
A common setup is to ask before running shell commands, allow routine Git
inspection, and always block pushes. Add these ordered rules to `opencode.jsonc`:
```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "permissions": [
    { "action": "shell", "resource": "*", "effect": "ask" },
    { "action": "shell", "resource": "git status *", "effect": "allow" },
    { "action": "shell", "resource": "git diff *", "effect": "allow" },
    { "action": "shell", "resource": "git push *", "effect": "deny" },
  ],
}
```
The last matching rule wins, so the specific exceptions follow the broad rule.
  V1 uses different field and action names. In V2, use `permissions`, `shell`, and `subagent` instead of `permission`,
  `bash`, and `task`.
## Rules
Each rule requires three string fields:
| Field      | Meaning                                                                    |
| ---------- | -------------------------------------------------------------------------- |
| `action`   | Tool permission action                                                     |
| `resource` | Value being used, such as a path, command, URL, query, skill ID, or agent ID |
| `effect`   | `allow`, `deny`, or `ask`                                                   |
```jsonc
{
  "permissions": [
    { "action": "read", "resource": "*", "effect": "allow" },
    { "action": "read", "resource": "*.env", "effect": "deny" },
  ],
}
```
| Effect  | Result                              |
| ------- | ----------------------------------- |
| `allow` | Continue without prompting          |
| `deny`  | Block the operation                 |
| `ask`   | Wait for a decision from the client |
If no rule matches, OpenCode uses `ask`.
## Matching
Actions and resources use simple whole-value wildcards:
| Pattern | Match                                      |
| ------- | ------------------------------------------ |
| `*`     | Zero or more characters, including `/`    |
| `?`     | Exactly one character                     |
| Other   | The literal character                     |
```jsonc
{
  "permissions": [
