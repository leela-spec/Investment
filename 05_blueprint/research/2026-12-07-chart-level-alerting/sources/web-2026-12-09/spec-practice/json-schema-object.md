URL: https://json-schema.org/understanding-json-schema/reference/object
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# JSON Schema object (extraction)
type: object; properties maps names to schemas; required lists mandatory names; additionalProperties:false rejects unknown keys.
Example: {"type":"object","properties":{"name":{"type":"string"},"email":{"type":"string"}},"required":["name","email"],"additionalProperties":false}
