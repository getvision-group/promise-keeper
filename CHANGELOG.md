# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org).

## [0.2.0] - 2026-12-16

### Added
- **Desktop app** for macOS (Apple Silicon and Intel), Windows and Linux, built with Tauri v2. The engine
  runs inside the app on a private local port with a key that changes on every launch; closing the window
  keeps Promise Keeper in the menu bar. Installers are attached to the GitHub Release.
- **Sources tab**: connect Gmail and Outlook from the dashboard, save Fireflies and Read AI keys,
  Sync now per source, status per source, official logos, Set up and Close on each source.
- Paste an email, meeting notes or a Wispr Flow note to find promises; drop transcript files.
- Voice for Add a promise (mic or Wispr Flow): the person and the date fill themselves.
- Add a promise opens as a drop-down and closes with the same button or Escape.
- Choose the Google OAuth client file in the page.
- Copyable MCP configuration for Claude, Cursor and ChatGPT.
- Project documentation: docs index, AGENTS.md, CONTRIBUTING, TRADEMARK, issue and pull request templates.

### Changed
- Dashboard files are sent with `Cache-Control: no-cache`, so updates show immediately.
- Copyright holder is AM GETVISION Limited. The installers carry `THIRD-PARTY-NOTICES.txt` with the
  licences of every bundled open-source component; TRADEMARK.md states that the service logos and the
  GETVISION wordmark are not covered by the MIT License.

## [0.1.0] - 2026-12-16

### Added
- First public release: Gmail, Outlook, Read AI, Fireflies and transcript connectors; Claude and
  offline rules engines; local dashboard with the promise-keeping score; MCP server; JSON API.

[0.2.0]: https://github.com/getvision-group/promise-keeper/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/getvision-group/promise-keeper/releases/tag/v0.1.0
