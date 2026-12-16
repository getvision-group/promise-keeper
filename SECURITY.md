# Security and privacy

Promise Keeper reads some of the most private data you have: your mail and your meetings.
It is built so that data stays with you.

- **Read-only scopes.** Gmail `gmail.readonly`, Microsoft Graph `Mail.Read`. It cannot send,
  delete, move or label anything.
- **Local storage.** Tokens, settings and the promise database live in `~/.promise-keeper/`
  with file mode 600. The repository's `.gitignore` excludes them.
- **Local server.** The dashboard binds to `127.0.0.1`. Writes are accepted only as JSON from
  the dashboard's own origin, so another site open in your browser cannot change your data.
  The Read AI webhook can require a shared secret (`readai_webhook_secret`).
- **Your choice of engine.** The rules engine sends nothing anywhere. The Claude engine sends
  each email or transcript to the Anthropic API under your own key and your own data terms.
- **No telemetry.** Promise Keeper makes no network calls except to the sources you connect
  and, if you choose it, the Anthropic API.

## Reporting a vulnerability

Please email contact@amgetvision.com with the details instead of opening a public issue.
We aim to answer within five working days.
