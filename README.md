# Promise Keeper

**Every promise you make in email and meetings, tracked until it is kept.**

"I'll send it by Friday." "Let me introduce you next week." "We will get back to you tomorrow."
Most broken promises aren't broken on purpose. They get lost. Promise Keeper reads your mail
and your meeting recordings, finds the commitments, both the ones you made and the ones made to
you, and puts them on one dashboard with a single number: your **promise-keeping score**.

It runs on your own machine. Your mail and transcripts never touch a Promise Keeper server,
because there isn't one.

<p align="center"><img src="docs/dashboard.png" alt="Promise Keeper dashboard" width="860"></p>

## What it connects to

| Source | How | What it reads |
|---|---|---|
| **Gmail / Google Workspace** | Google OAuth, read-only (`gmail.readonly`) | Sent mail (your promises) and inbox (promises to you) |
| **Outlook / Microsoft 365** | Microsoft Graph, read-only (`Mail.Read`), device-code sign-in | Sent items and inbox |
| **Read AI** | Meeting-end webhook into your local server, or saved JSON | Transcript, speakers, Read AI's action items |
| **Fireflies.ai** | GraphQL API key | Transcripts, speakers, action items |
| **Otter, Zoom, Microsoft Teams, Google Meet, Granola, Fathom, tl;dv** | Drop the transcript export (`.vtt`, `.srt`, `.txt`, `.md`, `.json`) into a folder | Speaker lines |
| **Wispr Flow** | Dictate promises into Add a promise; paste Wispr Flow notes into Sources | Your own spoken commitments |
| **Any MCP client** (Claude, Cursor, ChatGPT) | Promise Keeper is an MCP server | Whatever your AI already reads through its own Gmail, Outlook or meeting connectors |

<p align="center"><img src="docs/sources.png" alt="Sources tab" width="760"></p>

All of this is in the dashboard: open the **Sources** tab to connect a mailbox, paste a recorder key,
drop transcript files, paste an email or a Wispr Flow note, and press **Sync now**. **+ Add a
promise** takes your voice: press the mic (or dictate with Wispr Flow) and say "I promised Omar
the MOU by Friday"; the person and the date fill themselves.

The last row is the AI-native route. If your assistant already has your mailbox and your meeting
notes connected, you don't need an OAuth app at all. Ask it:

> Read my sent mail and meeting notes from this week and record every promise in Promise Keeper.

and it calls `record_promises`. Ask "what do I owe people this week?" and it calls `overdue`.

## How promises are found

Two engines, picked automatically:

- **Claude** (`claude-opus-5-5`, structured output) when `ANTHROPIC_API_KEY` is set and the `claude`
  extra is installed. It tells a real commitment ("I'll send the model by Friday") from a polite
  intention ("we should grab coffee sometime"), resolves "next Tuesday" to a date, and keeps the
  exact sentence as evidence. Mail is sent to the Anthropic API for this step, under your own key.
- **Rules**, offline, no key, nothing leaves the machine. A pattern matcher for first-person
  commitments and deadline phrases. Less precise, fully private. Force it with
  `PROMISE_KEEPER_ENGINE=rules`.

Direction comes from who spoke: your sent mail and your lines in a transcript are **your**
promises; everyone else's commitments to you go to **Promised to me**.

## The score

**Promise-keeping score = promises kept on or before their due date ÷ promises that came due.**
Promises released by the other side don't count against you. Promises with no date stay open
until you close them; they aren't scored. That's the whole formula, and it's deliberately
strict: a promise kept late still counts as broken.

## Quick start

```bash
pipx install "promise-keeper[all]"        # or: pip install -e ".[all]" from a clone

promise-keeper demo --serve               # fictional data, opens http://127.0.0.1:4747
```

Then your own data:

```bash
promise-keeper config me "Your Name"      # how you appear in meeting transcripts
promise-keeper sync gmail                 # first run opens Google sign-in
promise-keeper sync outlook               # first run prints a device code
promise-keeper sync fireflies
promise-keeper sync transcripts           # reads ~/.promise-keeper/transcripts/
promise-keeper serve                      # the dashboard
```

Run `promise-keeper sync all` on a schedule (cron, launchd, Task Scheduler) to stay current.
Already-read messages and meetings are skipped, and the same promise is never stored twice.

Setup for each connector (Google OAuth client, Entra app registration, Read AI webhook,
Fireflies key): [docs/connectors.md](docs/connectors.md).

### As an MCP server

```json
{
  "mcpServers": {
    "promise-keeper": { "command": "promise-keeper", "args": ["mcp"] }
  }
}
```

Tools: `record_promises`, `list_promises`, `overdue`, `update_promise`, `score`.

## Add it to your own dashboard

Everything the dashboard shows comes from a small local JSON API, so you can pull it into a
company dashboard, Notion, a Slack bot or your own AI OS:

| Endpoint | Returns |
|---|---|
| `GET /api/stats` | score, open, due this week, overdue, owed to you |
| `GET /api/promises?status=open&direction=mine` | the promises, with evidence and source links |
| `POST /api/promises/{id}` `{"status": "kept"}` | close one (JSON, same origin only) |
| `GET /api/sources` | what is connected and what each sync found |
| `POST /api/ingest` `{"kind": "sent", "text": "..."}` | find promises in any pasted text |
| `POST /webhooks/readai?key=...` | Read AI's meeting-end webhook |

The store is a single SQLite file (`~/.promise-keeper/promises.db`). Architecture and data model:
[docs/architecture.md](docs/architecture.md).

## Privacy and security

- Read-only scopes everywhere. Promise Keeper cannot send, delete or label mail.
- Tokens and the database live in `~/.promise-keeper/`, file mode 600, git-ignored.
- The dashboard binds to `127.0.0.1` and refuses cross-site writes.
- Quoted replies are stripped before reading, so old threads don't produce duplicate promises.
- With the rules engine, nothing leaves your machine. With the Claude engine, each message is
  sent to the Anthropic API under your key and your data terms.

See [SECURITY.md](SECURITY.md).

## Roadmap

- [ ] Calendar: promises with a meeting attached ("let's pick this up on Thursday's call")
- [ ] Slack and Microsoft Teams chat
- [ ] Weekly digest email: what you owe, what you are owed, the score trend
- [ ] Kept detection: notice when the promised attachment was actually sent
- [ ] Team view: shared promises across a deal team

Contributions welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Product names and logos (Gmail, Outlook, Microsoft Teams, Read AI, Fireflies, Zoom, Google Meet,
Otter, Granola, Wispr Flow, Claude) are trademarks of their owners and appear only to show which
services Promise Keeper connects to. No endorsement is implied.


MIT. Built and maintained by [GETVISION](https://amgetvision.com/?utm_source=promise-keeper&utm_medium=oss&utm_campaign=readme).

<p align="center">
  <a href="https://amgetvision.com/?utm_source=promise-keeper&utm_medium=oss&utm_campaign=powered-by">
    <sub>Powered by</sub><br>
    <img src="promise_keeper/dashboard/getvision-blue.svg" alt="GETVISION" height="16">
  </a>
</p>
