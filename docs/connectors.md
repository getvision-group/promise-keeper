# Connecting your sources

Everything is read-only, and every token stays in `~/.promise-keeper/` (mode 600).
You don't need every connector. Start with one mailbox and one recorder.

## The shortcut: through your AI client (no setup)

If Claude, Cursor or ChatGPT already has your Gmail, Outlook, Read AI, Fireflies or Granola
connected as MCP servers, add Promise Keeper as one more MCP server (`promise-keeper mcp`) and ask:

> Go through my sent mail and meeting notes since Monday and record every promise in Promise Keeper.

The client reads through its own connectors and calls `record_promises`. You skip the OAuth
setup below completely. The direct connectors are for running unattended on a schedule.

## Gmail / Google Workspace

1. In Google Cloud Console, create a project, enable the **Gmail API**.
2. OAuth consent screen: External (or Internal for Workspace), add yourself as a test user,
   scope `https://www.googleapis.com/auth/gmail.readonly`.
3. Credentials > Create OAuth client ID > **Desktop app**. Download the JSON.
4. Save it as `~/.promise-keeper/google-client.json`.
5. `promise-keeper sync gmail`. A browser opens once for consent; the token is cached.

Reads the last `since_days` (default 14) of mail, skipping Promotions and Social. Sent mail
becomes your promises; everything else, promises made to you.

## Outlook / Microsoft 365

1. In the Entra admin center (portal.azure.com > App registrations), **New registration**.
   Supported accounts: the option that fits you (any org + personal is fine).
2. Authentication > Advanced > **Allow public client flows: Yes**.
3. API permissions > Microsoft Graph > Delegated > **Mail.Read**.
4. Copy the Application (client) ID:
   `promise-keeper config microsoft_client_id <id>`
   (single-tenant apps also: `promise-keeper config microsoft_tenant <tenant id>`)
5. `promise-keeper sync outlook`. It prints a code and a URL; sign in once.

Reads Sent Items (yours) and Inbox (theirs).

## Read AI

Read AI sends a webhook when a meeting report is ready.

1. `promise-keeper config readai_webhook_secret <a long random string>`
2. `promise-keeper serve` and expose it with a tunnel you trust (for example `cloudflared tunnel
   --url http://127.0.0.1:4747`). Only `/webhooks/readai` needs to be reachable.
3. In Read AI > Integrations > Webhooks, add
   `https://<your tunnel>/webhooks/readai?key=<your secret>`.

No tunnel? Save the webhook JSON (or Read AI's export) into the transcripts folder and run
`promise-keeper sync transcripts`; JSON files in Read AI's shape are recognised.

Payload fields used: `session_id`, `title`, `start_time`, `report_url`,
`transcript.speaker_blocks[].speaker.name` and `.words`, `action_items[].text`. If Read AI
changes its payload, please open an issue with an anonymised sample.

## Fireflies.ai

1. Fireflies > Integrations > **Fireflies API** > copy your API key.
2. `promise-keeper config fireflies_api_key <key>`
3. `promise-keeper sync fireflies` reads your 20 most recent transcripts.

## Otter, Zoom, Teams, Google Meet, Granola, Fathom, tl;dv

Export the transcript and drop it in `~/.promise-keeper/transcripts/`:

| Recorder | Export |
|---|---|
| Zoom | Cloud recording > Audio transcript (`.vtt`) |
| Microsoft Teams | Recording > Transcript > Download (`.vtt` or `.docx` saved as `.txt`) |
| Google Meet | Transcript doc in Drive > Download as `.txt` |
| Otter | Export > `.txt` or `.srt` |
| Granola, Fathom, tl;dv | Copy transcript > `.txt` |

Supported line formats: WebVTT voice tags (`<v Name>text`), `Name: text`, and
`[00:12] Name: text`. Set your name so your own lines count as your promises:
`promise-keeper config me "Your Name"`.

## Engine

- `ANTHROPIC_API_KEY` set and `pip install "promise-keeper[claude]"`: Claude extracts.
- Otherwise, or with `PROMISE_KEEPER_ENGINE=rules`: the offline rules engine.
- `PROMISE_KEEPER_MODEL` picks another Claude model (default `claude-opus-5-5`).
