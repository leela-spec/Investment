URL: https://developers.openai.com/api/docs/guides/deep-research
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# OpenAI deep research guide (extraction)
- Sample prompt shape: clear specific topic statement; a "Do:" list (specific figures/trends/measurable outcomes; prioritise reliable up-to-date sources such as peer-reviewed research, regulators, earnings reports; inline citations and return all source metadata); closing analytical standard (no generalities, data-backed reasoning).
- Source controls: state source priorities; allowed_domains / blocked_domains (up to 100 each); the sources field lists every URL consulted, not only cited ones.
- Long runs: background mode; high/xhigh reasoning effort for multi-step research.
- Safety: run public web search and private MCP lookups in separate requests (prompt-injection exposure).
- The page describes no clarifying/rewrite step.
