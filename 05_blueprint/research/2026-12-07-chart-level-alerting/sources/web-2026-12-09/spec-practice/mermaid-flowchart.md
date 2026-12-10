URL: https://mermaid.js.org/syntax/flowchart.html
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# Mermaid flowchart syntax (extraction)
- flowchart LR|TB. Shapes: id[rect], id(round), id([stadium]), id[(database cylinder)], id{rhombus}.
- Links: A-->B solid, A-.->B dotted, A==>B thick; labels A-->|text|B.
- subgraph id [Title] ... end. Styling: classDef name fill:#f96; class nodeId name. A lowercase word "end" inside a label breaks the parser.
