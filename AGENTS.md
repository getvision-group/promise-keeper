# Promise Keeper: guide for AI coding agents

Promise Keeper reads a person's email and meeting recordings, finds the promises in them (the
ones they made and the ones made to them) and tracks each one until it is kept. It runs on the
user's own computer. A small Python engine (connectors, extraction, SQLite store, JSON API,
MCP server) serves a plain HTML/CSS/JS dashboard on 127.0.0.1.

## What we never compromise on

1. **Privacy.** This tool reads people's mail. Access is read-only, data stays on the user's
   machine, nothing is sent anywhere the user did not choose (only the sources they connect, and
   the Anthropic API when they pick the Claude engine). No telemetry, no analytics, no remote
   logging. Never add a connector that can send, delete, move or label anything at the source.
2. **Evidence.** Every promise keeps the exact sentence it came from. Do not replace evidence with
   a summary.
3. **A small core.** The core package has no dependencies; integrations live in optional extras
   (`claude`, `google`, `microsoft`, `mcp`). The dashboard is hand-written HTML, CSS and JavaScript
   with no build step and no framework.
4. **A strict score.** Kept on or before the due date, out of the promises that came due. Late is
   not kept. Do not soften the formula.

## Map

| Path | What it is |
| --- | --- |
| `promise_keeper/store.py` | `Promise` model, SQLite store, dedup, the score |
| `promise_keeper/extract.py` | Claude structured-output engine, offline rules engine, deadline parsing |
| `promise_keeper/connectors/` | Gmail, Outlook (`email.py`), Fireflies, Read AI, transcript files (`meetings.py`) |
| `promise_keeper/sources.py` | The Sources tab: status, connect, sync jobs, paste, file drop, voice parsing |
| `promise_keeper/server.py` | Dashboard, JSON API, Read AI webhook (standard library only) |
| `promise_keeper/mcp_server.py` | MCP tools for AI clients (works with `mcp` 1.x and 2.x) |
| `promise_keeper/dashboard/` | The web UI: `index.html`, `app.js`, `style.css`, logos |
| `desktop/` | Tauri desktop app that bundles the engine (on the desktop branch) |
| `tests/` | pytest, fictional data only |

## Working rules

- Run `PROMISE_KEEPER_ENGINE=rules pytest -q` before you finish. Add a test for each behaviour you change.
- Test data is fictional. Never commit real names, mail, transcripts, tokens or a `promises.db`.
- Server writes accept JSON from the dashboard's own origin only; keep that check.
- Every file a user uploads lands inside the transcripts folder; keep the file-name cleaning.
- UI: no em dashes in any copy, plain hyphens only. Check new UI at 390 px wide and in dark mode.
- Brand: GETVISION navy `#031d43`, blue `#0174e1`, amber `#ffab0f`, Raleway. Keep "Powered by
  GETVISION" in the dashboard footer.
- Keep changes small and focused. Prefer extending an existing function over adding a parallel one.
