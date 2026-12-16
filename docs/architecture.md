# Architecture

```
 Gmail ─┐                                         ┌─ Dashboard (127.0.0.1:4747)
Outlook ┤                                         │
Read AI ┼─► connectors ─► SourceItem ─► extract ─► store (SQLite) ─┼─ JSON API ─► your dashboard
Fireflies┤                              (Claude    │                │
transcripts┘                             or rules) │                └─ MCP server ─► Claude, Cursor, ...
                                                   │
 MCP clients (their own Gmail/Outlook/recorder MCP) ┘  record_promises
```

## Pieces

| Module | Job |
|---|---|
| `connectors/email.py` | Gmail API and Microsoft Graph, read-only, quoted replies stripped |
| `connectors/meetings.py` | Fireflies GraphQL, Read AI webhook payload, transcript files |
| `connectors/base.py` | `SourceItem`: one email or one meeting, with who spoke |
| `extract.py` | Claude structured output, or the offline rules; deadline parsing |
| `store.py` | `Promise` model, SQLite, dedup, the score |
| `sync.py` | runs a connector, skips what was already read, stores new promises |
| `server.py` | dashboard, JSON API, Read AI webhook (standard library only) |
| `mcp_server.py` | MCP tools for AI clients |

## The Promise

| Field | Meaning |
|---|---|
| `text` | the commitment, short ("Send Maria the Q3 model") |
| `direction` | `mine` (I promised) or `theirs` (promised to me) |
| `counterparty` | to whom, or by whom |
| `due`, `due_text` | resolved date and the words used ("by Friday") |
| `quote` | the sentence it came from: the evidence |
| `source`, `source_ref`, `source_title`, `source_url` | where to find it again |
| `status` | `open`, `kept`, `released` (the other side no longer needs it), `broken` |
| `confidence` | 0-1, from the extractor |

The id is a hash of source, message, direction and text, so re-reading a message never
duplicates a promise.

## Design choices

- **Local first.** No server, no account, no telemetry. A promise ledger is a list of
  everything you owe people; it belongs to you.
- **Evidence over summary.** Every promise keeps the sentence it came from, so you can check
  the machine instead of trusting it.
- **Strict score.** Late is not kept. The point is to see it, not to feel good.
- **Two engines.** The best extraction is a model; the most private is rules. You choose.
