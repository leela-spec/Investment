URL: https://docs.arc42.org/section-5/
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# arc42 section 5 Building Block View (extraction)
- Purpose: static decomposition of the system into building blocks and dependencies; mandatory in every architecture documentation; "floor plan" analogy.
- Form: hierarchy of white-box and black-box descriptions. Level 1 = white box of overall system + black boxes of direct blocks. Level 2/3 only for selected blocks.
- White box overall system: overview diagram, motivation for decomposition, black-box descriptions as one overview table (name, responsibility, optionally interfaces and code location). No fixed template for interfaces; examples or simple signatures usually enough.
- Black-box template: purpose/responsibility; interfaces incl. relevant quality characteristics; optional: file location, fulfilled requirements, open issues/risks.
- Level 2: refine only blocks that are important, surprising, risky, complex, or volatile. Relevance over completeness.
- Tips: always describe Level 1 (5-3); use tables to document black boxes (5-7); hide inner workings (5-6); document internal interfaces with minimal effort (5-21), ideally via unit tests (5-22) or runtime scenarios (5-23); align mapping with directory/file structure (5-15).
