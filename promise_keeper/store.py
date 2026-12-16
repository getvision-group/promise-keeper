"""Local SQLite store for promises. Nothing leaves the machine."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

STATUSES = ("open", "kept", "released", "broken")
DIRECTIONS = ("mine", "theirs")  # mine = I promised; theirs = someone promised me


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Promise:
    text: str                      # the commitment, short and actionable
    direction: str = "mine"        # mine | theirs
    counterparty: str = ""         # who it was made to (mine) or by (theirs)
    due: str | None = None         # ISO date, if one was given or implied
    due_text: str = ""             # the words used ("by Friday", "next week")
    quote: str = ""                # evidence: the sentence it came from
    source: str = "manual"         # gmail | outlook | readai | fireflies | transcript | mcp | manual
    source_ref: str = ""           # message id / meeting id
    source_title: str = ""         # subject or meeting title
    source_url: str = ""
    made_at: str = ""              # when the promise was made
    confidence: float = 1.0
    status: str = "open"
    kept_at: str | None = None
    note: str = ""
    id: str = ""
    created_at: str = field(default_factory=now_iso)

    def __post_init__(self) -> None:
        if self.direction not in DIRECTIONS:
            raise ValueError(f"direction must be one of {DIRECTIONS}")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        if not self.id:
            # Stable id: the same promise from the same source is stored once.
            key = f"{self.source}|{self.source_ref}|{self.direction}|{self.text.strip().lower()}"
            self.id = hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()[:12]

    def is_overdue(self, today: date | None = None) -> bool:
        today = today or date.today()
        return self.status == "open" and bool(self.due) and date.fromisoformat(self.due[:10]) < today

    def to_dict(self) -> dict:
        d = asdict(self)
        d["overdue"] = self.is_overdue()
        return d


SCHEMA = """
CREATE TABLE IF NOT EXISTS promises (
  id TEXT PRIMARY KEY,
  data TEXT NOT NULL,
  status TEXT NOT NULL,
  due TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_state (
  source TEXT PRIMARY KEY,
  cursor TEXT,
  updated_at TEXT
);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()  # the dashboard server is threaded

    # -- writes ---------------------------------------------------------------
    def add(self, p: Promise) -> bool:
        """Insert a promise. Returns False if it was already stored (dedup)."""
        with self.lock:
            return self._add(p)

    def _add(self, p: Promise) -> bool:
        cur = self.db.execute(
            "INSERT OR IGNORE INTO promises (id, data, status, due, created_at) VALUES (?,?,?,?,?)",
            (p.id, json.dumps(asdict(p)), p.status, p.due, p.created_at),
        )
        self.db.commit()
        return cur.rowcount == 1

    def add_many(self, items: Iterable[Promise]) -> int:
        return sum(1 for p in items if self.add(p))

    def update(self, pid: str, **changes) -> Promise:
        p = self.get(pid)
        if p is None:
            raise KeyError(pid)
        for k, v in changes.items():
            if not hasattr(p, k) or k in ("id", "created_at"):
                raise ValueError(f"cannot change {k}")
            setattr(p, k, v)
        if changes.get("status") == "kept" and not p.kept_at:
            p.kept_at = now_iso()
        if p.status != "kept":
            p.kept_at = None
        p.__post_init__()  # re-validate (id is kept, it is already set)
        with self.lock:
            self.db.execute(
                "UPDATE promises SET data=?, status=?, due=? WHERE id=?",
                (json.dumps(asdict(p)), p.status, p.due, pid),
            )
            self.db.commit()
        return p

    # -- reads ----------------------------------------------------------------
    def get(self, pid: str) -> Promise | None:
        row = self.db.execute("SELECT data FROM promises WHERE id=?", (pid,)).fetchone()
        return Promise(**json.loads(row[0])) if row else None

    def all(self, status: str | None = None, direction: str | None = None) -> list[Promise]:
        rows = self.db.execute("SELECT data FROM promises").fetchall()
        out = [Promise(**json.loads(r[0])) for r in rows]
        if status:
            out = [p for p in out if p.status == status]
        if direction:
            out = [p for p in out if p.direction == direction]
        return sorted(out, key=lambda p: (p.status != "open", p.due or "9999", p.made_at))

    def stats(self, today: date | None = None) -> dict:
        today = today or date.today()
        ps = self.all()
        mine = [p for p in ps if p.direction == "mine"]
        due_mine = [p for p in mine if p.due and date.fromisoformat(p.due[:10]) <= today and p.status != "released"]
        kept_on_time = [
            p for p in due_mine
            if p.status == "kept" and p.kept_at and p.kept_at[:10] <= p.due[:10]
        ]
        week = [
            p for p in mine
            if p.status == "open" and p.due and 0 <= (date.fromisoformat(p.due[:10]) - today).days <= 7
        ]
        return {
            "score": round(100 * len(kept_on_time) / len(due_mine)) if due_mine else None,
            "kept_on_time": len(kept_on_time),
            "came_due": len(due_mine),
            "open_mine": sum(1 for p in mine if p.status == "open"),
            "due_this_week": len(week),
            "overdue_mine": sum(1 for p in mine if p.is_overdue(today)),
            "owed_to_me": sum(1 for p in ps if p.direction == "theirs" and p.status == "open"),
            "overdue_theirs": sum(1 for p in ps if p.direction == "theirs" and p.is_overdue(today)),
        }

    # -- sync cursors ---------------------------------------------------------
    def cursor(self, source: str) -> str | None:
        row = self.db.execute("SELECT cursor FROM sync_state WHERE source=?", (source,)).fetchone()
        return row[0] if row else None

    def set_cursor(self, source: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO sync_state (source, cursor, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(source) DO UPDATE SET cursor=excluded.cursor, updated_at=excluded.updated_at",
            (source, value, now_iso()),
        )
        self.db.commit()
