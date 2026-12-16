<p align="center">
  <a href="https://github.com/getvision-group/promise-keeper">
    <img src="./assets/icon.svg" width="80" height="80" alt="Promise Keeper logo" />
  </a>
</p>

<h1 align="center">Promise Keeper</h1>

<p align="center">Every promise you make in email and meetings, tracked until it is kept.</p>

<p align="center">
  <a href="https://github.com/getvision-group/promise-keeper/releases"><strong>Download</strong></a> ·
  <a href="#install">Install</a> ·
  <a href="./docs/README.md">Docs</a> ·
  <a href="./CONTRIBUTING.md">Contributing</a> ·
  <a href="./SECURITY.md">Security</a> ·
  <a href="https://amgetvision.com/?utm_source=promise-keeper&amp;utm_medium=oss&amp;utm_campaign=readme">GETVISION</a>
</p>

<p align="center">
  <a href="https://github.com/getvision-group/promise-keeper/actions/workflows/ci.yml"><img src="https://github.com/getvision-group/promise-keeper/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-0174e1" alt="MIT license" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-031d43" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/MCP-server-ffab0f" alt="MCP server" />
</p>

<p align="center">
  <img src="./docs/dashboard.png" width="100%" alt="Promise Keeper dashboard: a 60% promise-keeping score, open promises with due dates, and the sentence each promise came from" />
</p>

"I'll send it by Friday." "Let me introduce you next week." "We will get back to you tomorrow."
Most broken promises aren't broken on purpose. They get lost. Promise Keeper reads your mail and
your meeting recordings, finds the commitments, the ones you made and the ones made to you, and
tracks them on one dashboard with a single number: your **promise-keeping score**.

## What you get

- **One score.** Promises kept on or before their date, out of the promises that came due. Late is not kept.
- **Both directions.** What you promised, and what others promised you, so you know when to nudge.
- **Evidence, not summaries.** Every promise keeps the exact sentence it came from, with a link back to the email or meeting.
- **Your mail, your machine.** No Promise Keeper server, no account, no telemetry. Read-only access everywhere.
- **AI native.** Promise Keeper is an MCP server. Your AI assistant can record promises from the mail and meetings it already reads, and answer "what do I owe people this week?"
- **Voice.** Say "I promised Omar the MOU by Friday" (with the mic or Wispr Flow) and the person and the date fill themselves.
- **Open.** MIT licensed. Add it to your own dashboard through the local JSON API.

## Sources

| Source | How | What it reads |
| --- | --- | --- |
| **Gmail / Google Workspace** | Google sign-in, read-only (`gmail.readonly`) | Sent mail (your promises) and inbox (promises to you) |
| **Outlook / Microsoft 365** | Microsoft sign-in with a device code, read-only (`Mail.Read`) | Sent Items and Inbox |
| **Read AI** | Meeting-end webhook, or saved JSON exports | Transcript, speakers, Read AI's action items |
| **Fireflies.ai** | API key | Transcripts, speakers, action items |
| **Zoom, Teams, Google Meet, Otter, Granola, Fathom, tl;dv** | Drop the transcript export into Sources | Speaker lines |
| **Wispr Flow** | Dictate into Add a promise, or paste a Wispr Flow note | Your own spoken commitments |
| **Claude, Cursor, ChatGPT** | Promise Keeper as an MCP server | Whatever your AI reads with its own connectors |

<p align="center">
  <img src="./docs/sources.png" width="760" alt="The Sources tab: Email, Meeting recorders, Voice and notes, AI assistants, each with its status" />
</p>

Everything is connected from the **Sources** tab. Setup for each source: [docs/connectors.md](./docs/connectors.md).

## Install

### Desktop app

<p>
  <a href="https://github.com/getvision-group/promise-keeper/releases/latest"><img src="https://img.shields.io/badge/Download-macOS-031d43?style=for-the-badge&amp;logo=apple&amp;logoColor=white" alt="Download for macOS" /></a>
  <a href="https://github.com/getvision-group/promise-keeper/releases/latest"><img src="https://img.shields.io/badge/Download-Windows-0174e1?style=for-the-badge&amp;logo=windows&amp;logoColor=white" alt="Download for Windows" /></a>
  <a href="https://github.com/getvision-group/promise-keeper/releases/latest"><img src="https://img.shields.io/badge/Download-Linux-ffab0f?style=for-the-badge&amp;logo=linux&amp;logoColor=031d43" alt="Download for Linux" /></a>
</p>

| Your computer | File to download from the latest release |
| --- | --- |
| Mac with Apple Silicon (M1 and newer) | `Promise.Keeper_<version>_aarch64.dmg` |
| Mac with Intel | `Promise.Keeper_<version>_x64.dmg` |
| Windows | `Promise.Keeper_<version>_x64-setup.exe` (or the `.msi`) |
| Linux | `.AppImage`, `.deb` or `.rpm` |

The app is not code-signed yet. On a Mac, right-click it and choose **Open** the first time. On Windows,
choose **More info > Run anyway** if SmartScreen asks. The first launch takes a few seconds longer.

### Command line and dashboard

```bash
pipx install "promise-keeper[all]"        # or, from a clone: pip install -e ".[all]"

promise-keeper demo --serve               # fictional data at http://127.0.0.1:4747
promise-keeper serve                      # your own promises
```

Open the **Sources** tab, connect a mailbox or a recorder, and press **Sync now**. From the
command line: `promise-keeper sync all`. Run it on a schedule (cron, launchd, Task Scheduler) to
stay current. Messages and meetings already read are skipped, and no promise is stored twice.

### As an MCP server

```json
{
  "mcpServers": {
    "promise-keeper": { "command": "promise-keeper", "args": ["mcp"] }
  }
}
```

Then ask your assistant: *"Read my sent mail and meetings from this week and record every promise
in Promise Keeper."* Tools: `record_promises`, `list_promises`, `overdue`, `update_promise`, `score`.

## How promises are found

- **Claude** (`claude-opus-5-5`, structured output) when `ANTHROPIC_API_KEY` is set and the `claude`
  extra is installed. It tells a commitment ("I'll send the model by Friday") from a polite
  intention ("we should grab coffee sometime") and resolves "next Tuesday" to a date. Each message
  goes to the Anthropic API under your own key.
- **Rules**, offline. A pattern matcher for first-person commitments and deadline phrases. Less
  precise, fully private. Force it with `PROMISE_KEEPER_ENGINE=rules`.

Your sent mail and your lines in a transcript are **your** promises; everyone else's commitments go
to **Promised to me**.

## Add it to your own dashboard

| Endpoint | Returns |
| --- | --- |
| `GET /api/stats` | Score, open, due this week, overdue, owed to you |
| `GET /api/promises?status=open&direction=mine` | Promises with evidence and source links |
| `POST /api/promises/{id}` `{"status": "kept"}` | Close one (JSON, same origin only) |
| `GET /api/sources` | What is connected and what each sync found |
| `POST /api/ingest` `{"kind": "sent", "text": "..."}` | Find promises in any text |
| `POST /webhooks/readai?key=...` | Read AI's meeting-end webhook |

The store is one SQLite file, `~/.promise-keeper/promises.db`. See [docs/architecture.md](./docs/architecture.md).

## Roadmap

- [x] Desktop app for macOS, Windows and Linux
- [ ] Reminders, background sync and launch at login in the desktop app
- [ ] Signed and notarised installers, with automatic updates
- [ ] Calendar: promises tied to a follow-up meeting
- [ ] Slack and Microsoft Teams chat
- [ ] Weekly digest: what you owe, what you are owed, the score trend
- [ ] Kept detection: notice when the promised attachment was actually sent
- [ ] Mobile app

Ideas and requests go to [Discussions](https://github.com/getvision-group/promise-keeper/discussions).

## Documentation

| Guide | What it covers |
| --- | --- |
| [Docs index](./docs/README.md) | Where everything is |
| [Connecting sources](./docs/connectors.md) | Gmail, Outlook, Read AI, Fireflies, transcript files, Wispr Flow, MCP |
| [Architecture](./docs/architecture.md) | Modules, the data model, design choices |
| [Security](./SECURITY.md) | What Promise Keeper can and cannot touch, and how to report a vulnerability |
| [Agents guide](./AGENTS.md) | How AI coding agents should work in this repository |

## Contributing

Bug fixes and new source connectors are the most useful contributions. Read
[CONTRIBUTING.md](./CONTRIBUTING.md) before opening a pull request: it explains what we accept, how
to run the tests, and the privacy rules every change must keep.

## License

The source code is released under the [MIT License](./LICENSE), Copyright (c) 2026 AM GETVISION Limited.
The desktop installers also contain open-source components under their own licences, listed in the
`THIRD-PARTY-NOTICES.txt` file inside each installer.

The MIT License covers the code only. It does not grant rights to the Promise Keeper or GETVISION
names, logos or branding; see [Trademarks and forks](#trademarks-and-forks).

Product names and logos of the services Promise Keeper connects to (Gmail, Outlook, Microsoft
Teams, Read AI, Fireflies, Zoom, Google Meet, Otter, Granola, Wispr Flow, Claude) are trademarks of
their owners. They appear only to show what Promise Keeper connects to; no endorsement is implied.
Those logo files (`promise_keeper/dashboard/logos/`) and the GETVISION wordmark are not covered by
the MIT License.

## Trademarks and forks

You are welcome to fork Promise Keeper, change it, and run or publish your own version under the
MIT License. If you publish a fork, give it your own name and logo, and do not present it as the
official Promise Keeper or as made or endorsed by GETVISION. Keeping a line such as "Based on
Promise Keeper by GETVISION" is appreciated. Details: [TRADEMARK.md](./TRADEMARK.md).

<p align="center">
  <a href="https://amgetvision.com/?utm_source=promise-keeper&amp;utm_medium=oss&amp;utm_campaign=powered-by">
    <sub>Powered by</sub><br>
    <img src="./promise_keeper/dashboard/getvision-blue.svg" alt="GETVISION" height="16" />
  </a>
</p>
