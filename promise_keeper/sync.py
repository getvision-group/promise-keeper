"""Run connectors, extract promises, store them."""
from __future__ import annotations

from pathlib import Path

from . import extract as ex
from .connectors import email, meetings
from .connectors.base import SourceItem
from .store import Store

SOURCES = ("gmail", "outlook", "fireflies", "transcripts")


def ingest(store: Store, items: list[SourceItem], cfg: dict) -> int:
    added = 0
    for item in items:
        added += store.add_many(ex.extract(item, cfg.get("me", ""), cfg.get("min_confidence", 0.5)))
        store.set_cursor(f"seen:{item.source}:{item.ref}", "1")
    return added


def _unseen(store: Store, items: list[SourceItem]) -> list[SourceItem]:
    return [i for i in items if not store.cursor(f"seen:{i.source}:{i.ref}")]


def run(source: str, store: Store, cfg: dict) -> tuple[int, int]:
    """Returns (items read, promises added)."""
    home = Path(cfg["db"]).parent
    days = int(cfg.get("since_days", 14))
    if source == "gmail":
        items = email.gmail_items(email.gmail_token(home), days)
    elif source == "outlook":
        if not cfg.get("microsoft_client_id"):
            raise SystemExit("Set microsoft_client_id first: promise-keeper config microsoft_client_id <id>")
        items = email.outlook_items(email.outlook_token(home, cfg["microsoft_client_id"], cfg["microsoft_tenant"]), days)
    elif source == "fireflies":
        if not cfg.get("fireflies_api_key"):
            raise SystemExit("Set fireflies_api_key first (Fireflies > Integrations > Fireflies API).")
        items = meetings.fireflies_items(cfg["fireflies_api_key"], cfg.get("me", ""))
    elif source == "transcripts":
        folder = Path(cfg["transcripts_dir"]).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        items = meetings.transcript_items(folder, cfg.get("me", ""))
    else:
        raise SystemExit(f"Unknown source {source}. Choose from {', '.join(SOURCES)}.")
    items = _unseen(store, items)
    return len(items), ingest(store, items, cfg)
