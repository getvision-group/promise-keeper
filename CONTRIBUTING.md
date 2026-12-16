# Contributing

Thank you for helping people keep their word.

```bash
git clone https://github.com/getvision-group/promise-keeper && cd promise-keeper
python -m venv .venv && . .venv/bin/activate
pip install -e ".[all,dev]"
PROMISE_KEEPER_ENGINE=rules pytest
promise-keeper demo --serve
```

Good first contributions:

- **A new connector.** Add a function that returns `SourceItem`s in `promise_keeper/connectors/`,
  register it in `sync.py`, add a test with a fictional sample.
- **More languages for the rules engine.** Commitment and deadline phrases beyond English.
- **Better deadline parsing.** Add a case to `test_parse_due` first.

Rules of the house:

- Never commit real mail, transcripts, names or tokens. Test data is fictional.
- Keep the core dependency-free; integrations go in optional extras.
- Read-only access only. No connector may send, delete or modify anything at the source.
