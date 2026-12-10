URL: https://www.asyncapi.com/docs/concepts/asyncapi-document/structure
Fetched: 2026-12-09
Note: WebFetch extraction (condensed by the fetch tool, not verbatim page text). Untrusted data.

# AsyncAPI document structure (extraction)
Servers (host, protocol); Channels (address, messages, parameters); Messages under components/messages (summary, payload, correlationId, bindings); Payload references a Schema Object (JSON-Schema style keywords type, properties, format; schemaFormat allows others, e.g. Avro); Operations (action send|receive, channel, messages). Components only count when referenced.
