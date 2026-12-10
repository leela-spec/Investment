URL: https://www.anthropic.com/engineering/multi-agent-research-system
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# Anthropic: how we built our multi-agent research system (extraction)
Prompt principles: give each subagent an objective, output format, tool/source guidance and firm task boundaries (vague briefs caused duplicated searches and gaps); scale effort to query complexity with explicit rules; source-quality heuristics (prefer primary sources over SEO content farms); start wide then narrow; parallelise; separate citation pass so every claim is attributed.
Evaluation: start with ~20 realistic queries; judge outcomes not fixed paths; LLM judge with rubric (factual accuracy, citation accuracy, completeness, source quality, tool efficiency); keep human review.
