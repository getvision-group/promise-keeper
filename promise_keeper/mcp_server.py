"""Promise Keeper as an MCP server.

Lets any MCP client (Claude Desktop, Claude Code, Cursor, ChatGPT with MCP) work
with your promises. The AI-native path needs no OAuth app of your own: the client
already has Gmail / Outlook / Read AI / Fireflies connected as MCP servers, reads
the mail or the meeting there, and saves what it finds here with `record_promises`.

    promise-keeper mcp      # stdio transport
"""
from __future__ import annotations

from . import config
from .store import Promise, Store


def build():
    try:  # mcp 2.x
        from mcp.server.mcpserver import MCPServer as Server
    except ImportError:  # mcp 1.x
        from mcp.server.fastmcp import FastMCP as Server

    cfg = config.load()
    store = Store(cfg["db"])
    mcp = Server("promise-keeper", instructions=(
        "Tracks promises made in email and meetings. To capture promises, read the user's "
        "recent sent mail, inbox and meeting transcripts with the user's other connectors, then "
        "call record_promises once per conversation. direction is 'mine' when the user made the "
        "promise and 'theirs' when someone made it to the user. Only record specific commitments. "
        "Never mark a promise kept or released unless the user says so."))

    @mcp.tool()
    def record_promises(promises: list[dict], source: str = "mcp", source_ref: str = "",
                        source_title: str = "", made_at: str = "") -> dict:
        """Save promises found in one email or meeting.

        Each promise: {text, direction: "mine"|"theirs", counterparty, due (YYYY-MM-DD or null),
        due_text, quote, confidence (0-1)}. source is where it came from (gmail, outlook,
        readai, fireflies, otter, zoom, teams, meet, granola), source_ref the message or
        meeting id, so the same promise is never stored twice.
        """
        added = 0
        for raw in promises:
            p = Promise(
                text=raw["text"], direction=raw.get("direction", "mine"),
                counterparty=raw.get("counterparty", ""), due=raw.get("due") or None,
                due_text=raw.get("due_text", ""), quote=raw.get("quote", ""),
                confidence=float(raw.get("confidence", 0.8)), source=source, source_ref=source_ref,
                source_title=source_title, made_at=made_at or raw.get("made_at", ""),
            )
            added += store.add(p)
        return {"received": len(promises), "added": added}

    @mcp.tool()
    def list_promises(status: str = "open", direction: str = "") -> list[dict]:
        """List promises. status: open | kept | released | broken | all. direction: mine | theirs | ''."""
        ps = store.all(None if status == "all" else status, direction or None)
        return [p.to_dict() for p in ps]

    @mcp.tool()
    def overdue() -> dict:
        """Promises past their due date: the ones I owe and the ones owed to me."""
        ps = [p.to_dict() for p in store.all("open") if p.is_overdue()]
        return {"i_owe": [p for p in ps if p["direction"] == "mine"],
                "owed_to_me": [p for p in ps if p["direction"] == "theirs"]}

    @mcp.tool()
    def update_promise(id: str, status: str = "", due: str = "", note: str = "") -> dict:
        """Change a promise: status kept | released | broken | open, a new due date, or a note."""
        changes = {k: v for k, v in {"status": status, "due": due, "note": note}.items() if v}
        return store.update(id, **changes).to_dict()

    @mcp.tool()
    def score() -> dict:
        """Promise-keeping score: share of my promises that came due and were kept on time."""
        return store.stats()

    return mcp


def main() -> None:
    build().run()
