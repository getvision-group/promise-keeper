"""Meeting recorder connectors.

- Fireflies.ai: pulls transcripts through its GraphQL API (API key).
- Read AI: receives the "meeting end" webhook (`promise-keeper serve` exposes
  POST /webhooks/readai) or imports saved webhook JSON files.
- Any other recorder (Otter, Zoom, Microsoft Teams, Google Meet, Granola, tl;dv,
  Fathom, Avoma): drop its transcript export (.vtt, .srt, .txt, .md, .json) into the
  transcripts folder and run `promise-keeper sync transcripts`.

Payload shapes vary between vendors and versions, so parsing is defensive. If a
field moved, open an issue with an anonymised sample.
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .base import SourceItem, Utterance


def _is_me(name: str, me: str) -> bool:
    if not me or not name:
        return False
    n, m = name.strip().lower(), me.strip().lower()
    return n == m or n.split()[0] == m.split()[0] and len(m.split()) == 1 or n in m or m in n


# --------------------------------------------------------------- Fireflies --
FIREFLIES_API = "https://api.fireflies.ai/graphql"
FIREFLIES_QUERY = """
query Recent($limit: Int) {
  transcripts(limit: $limit) {
    id title date transcript_url
    sentences { speaker_name text }
    summary { action_items }
  }
}"""


def fireflies_items(api_key: str, me: str, limit: int = 20) -> list[SourceItem]:
    body = json.dumps({"query": FIREFLIES_QUERY, "variables": {"limit": limit}}).encode()
    req = urllib.request.Request(FIREFLIES_API, data=body, headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    if data.get("errors"):
        raise SystemExit(f"Fireflies: {data['errors'][0].get('message')}")
    items = []
    for t in data.get("data", {}).get("transcripts", []) or []:
        when = t.get("date")
        if isinstance(when, (int, float)):  # epoch milliseconds
            when = datetime.fromtimestamp(when / 1000, timezone.utc).isoformat()
        actions = (t.get("summary") or {}).get("action_items") or ""
        items.append(SourceItem(
            source="fireflies", ref=t["id"], title=t.get("title") or "Meeting", date=when or "",
            kind="meeting", url=t.get("transcript_url", ""),
            utterances=[Utterance(s.get("speaker_name") or "Speaker", s.get("text", ""),
                                  _is_me(s.get("speaker_name", ""), me))
                        for s in t.get("sentences") or []],
            action_items=[a.strip("-• ").strip() for a in str(actions).splitlines() if a.strip()],
        ))
    return items


# ----------------------------------------------------------------- Read AI --
def readai_item(payload: dict, me: str) -> SourceItem:
    """Turn a Read AI meeting webhook payload into a SourceItem."""
    utterances = []
    transcript = payload.get("transcript") or {}
    for block in transcript.get("speaker_blocks") or []:
        speaker = (block.get("speaker") or {}).get("name") or "Speaker"
        utterances.append(Utterance(speaker, block.get("words", ""), _is_me(speaker, me)))
    actions = [a.get("text", a) if isinstance(a, dict) else str(a) for a in payload.get("action_items") or []]
    return SourceItem(
        source="readai", ref=str(payload.get("session_id") or payload.get("id") or payload.get("title")),
        title=payload.get("title") or "Meeting", date=payload.get("start_time") or payload.get("end_time") or "",
        kind="meeting", url=payload.get("report_url", ""), utterances=utterances,
        text=payload.get("summary", "") if not utterances else "", action_items=actions,
    )


# ---------------------------------------------------- transcript exports --
VTT_VOICE = re.compile(r"<v\s+([^>]+)>(.*?)(?:</v>)?$")
SPEAKER_LINE = re.compile(r"^\s*(?:\[?\d{1,2}:\d{2}(?::\d{2})?\]?\s*)?([A-Z][\w .'\-]{0,40}?)\s*[:：]\s+(.+)$")
TIMING = re.compile(r"^\d{2}:\d{2}[:.,\d]*\s*-->")


def parse_transcript(text: str, me: str) -> list[Utterance]:
    out: list[Utterance] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line == "WEBVTT" or line.isdigit() or TIMING.match(line):
            continue
        m = VTT_VOICE.match(line) or SPEAKER_LINE.match(line)
        if m:
            out.append(Utterance(m.group(1).strip(), m.group(2).strip(), _is_me(m.group(1), me)))
        elif out:
            out[-1].text += " " + line
    return out


def transcript_items(folder: Path, me: str, seen: set[str] | None = None) -> list[SourceItem]:
    items, seen = [], seen or set()
    for f in sorted(folder.expanduser().glob("*")):
        if f.suffix.lower() not in {".vtt", ".srt", ".txt", ".md", ".json"} or f.name in seen:
            continue
        when = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat()
        if f.suffix.lower() == ".json":
            payload = json.loads(f.read_text())
            if "speaker_blocks" in json.dumps(payload)[:20000] or "session_id" in payload:
                item = readai_item(payload, me)
                item.source, item.ref = "readai", item.ref or f.name
                items.append(item)
                continue
            text = payload.get("transcript") if isinstance(payload.get("transcript"), str) else json.dumps(payload)
        else:
            text = f.read_text(errors="replace")
        items.append(SourceItem(source="transcript", ref=f.name, title=f.stem.replace("_", " "), date=when,
                                kind="meeting", url=f.resolve().as_uri(), utterances=parse_transcript(text, me)))
    return items
