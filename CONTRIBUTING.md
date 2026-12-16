# Contributing to Promise Keeper

Thank you for helping people keep their word. Promise Keeper is maintained by GETVISION. We read
every issue and pull request, and we keep the project small on purpose, so please read this first.

## What we welcome

- **Bug fixes**, with a short way to reproduce the bug.
- **New source connectors** (a mail provider or a meeting recorder), read-only, with a test that
  uses a fictional sample.
- **Better promise and deadline detection**, especially for languages other than English. Start
  with a failing case in `tests/`.
- **Docs fixes**: setup steps that changed at Google, Microsoft, Read AI or Fireflies.

## What to discuss first

Open a [Discussion](https://github.com/getvision-group/promise-keeper/discussions) before building:

- New features or UI changes
- New dependencies in the core package
- Anything that sends data somewhere new

## Before you open a pull request

```bash
git clone https://github.com/getvision-group/promise-keeper && cd promise-keeper
python -m venv .venv && . .venv/bin/activate
pip install -e ".[all,dev]"
PROMISE_KEEPER_ENGINE=rules pytest -q
promise-keeper demo --serve        # check your change at http://127.0.0.1:4747
```

- One problem per pull request. Split unrelated changes.
- Use a plain-language title in conventional-commit form, for example
  `fix(outlook): read Sent Items in shared mailboxes` or `feat(connectors): add Fathom`.
- Fill in the pull request template: the problem, the change, and how you checked it.
- For UI changes, add before and after screenshots, including a phone-width (390 px) view.
- If an AI agent wrote the change, say which model and tool. Agents should read [AGENTS.md](./AGENTS.md).
- `main` is protected: changes arrive by pull request, the Lint and Test checks must pass, and
  every commit must be **signed**. Set it up once with an SSH key
  ([GitHub guide](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification)):
  `git config --global gpg.format ssh`, `git config --global user.signingkey ~/.ssh/<key>.pub`,
  `git config --global commit.gpgsign true`, then add the key on GitHub as a **Signing Key**.

## The rules every change keeps

- **Read-only.** No connector may send, delete, move or label anything at the source.
- **Local.** No telemetry, analytics or remote logging. Data stays in `~/.promise-keeper/`.
- **Fictional test data.** Never commit real mail, transcripts, names, tokens or databases.
- **Small core.** The core stays dependency-free; integrations go in optional extras.

## Reporting a security problem

Do not open a public issue. See [SECURITY.md](./SECURITY.md).

By contributing, you agree that your contribution is licensed under the [MIT License](./LICENSE).
