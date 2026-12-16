<!--
Read CONTRIBUTING.md first. One problem per pull request.
Title in conventional-commit form, in plain language, for example:
"fix(outlook): read Sent Items in shared mailboxes"
-->

## Problem

<!-- What is wrong or missing, in a sentence or two. Link the issue or discussion. -->

## Change

<!-- How this fixes it. If it touches several parts, say why they belong together. -->

## Verification

<!-- What you ran and what you saw. "Tests pass" alone is not enough.
For UI changes, add before/after screenshots, including a 390 px wide view and dark mode. -->

- [ ] `PROMISE_KEEPER_ENGINE=rules pytest -q` passes
- [ ] New behaviour has a test, with fictional data only
- [ ] Connectors stay read-only, and no data goes anywhere new

<!-- If an AI agent did the work, name the model and the tool here. -->
