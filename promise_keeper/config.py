"""Settings: environment variables first, then ~/.promise-keeper/config.json."""
from __future__ import annotations

import json
import os
from pathlib import Path

HOME = Path(os.environ.get("PROMISE_KEEPER_HOME", "~/.promise-keeper")).expanduser()

DEFAULTS = {
    "me": "",                      # your name as it appears in meeting transcripts
    "db": str(HOME / "promises.db"),
    "transcripts_dir": str(HOME / "transcripts"),
    "since_days": 14,
    "min_confidence": 0.5,
    "microsoft_client_id": "",
    "microsoft_tenant": "common",
    "fireflies_api_key": "",
    "readai_webhook_secret": "",   # optional shared secret for POST /webhooks/readai?key=...
    "port": 4747,
}


def load() -> dict:
    HOME.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULTS)
    f = HOME / "config.json"
    if f.exists():
        cfg.update(json.loads(f.read_text()))
    for k in DEFAULTS:
        v = os.environ.get(f"PROMISE_KEEPER_{k.upper()}")
        if v is not None:
            cfg[k] = type(DEFAULTS[k])(v) if not isinstance(DEFAULTS[k], str) else v
    return cfg


def save(cfg: dict) -> Path:
    f = HOME / "config.json"
    f.write_text(json.dumps({k: cfg[k] for k in DEFAULTS if k in cfg}, indent=2))
    f.chmod(0o600)
    return f
