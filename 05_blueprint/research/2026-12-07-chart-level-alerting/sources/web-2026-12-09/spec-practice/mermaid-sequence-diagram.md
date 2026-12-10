URL: https://mermaid.js.org/syntax/sequenceDiagram.html
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# Mermaid sequence diagram syntax (extraction)
- participant A as Alice; actor J as John.
- Messages: ->> solid arrowhead, -->> dotted arrowhead (use for return/failure), -x cross, -) async.
- alt ... else ... end (branches); opt ... end; loop <label> ... end; par ... and ... end.
- Notes: Note right of X: text; Note over A,B: text. autonumber [start increment].
