"""The Sources panel: what is connected, connecting, syncing, pasting and voice.

Every action runs on your own machine. Sign-ins open in your own browser and
tokens are written to ~/.promise-keeper/ (mode 600).
"""
from __future__ import annotations

import re
import threading
from datetime import date, datetime, timezone
from pathlib import Path

from . import config, extract
from .connectors.base import SourceItem
from .connectors.meetings import parse_transcript
from .store import Store
from .sync import ingest, run

JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()


def _home(cfg: dict) -> Path:
    return Path(cfg["db"]).expanduser().parent


def _has(module: str) -> bool:
    try:
        __import__(module)
        return True
    except ImportError:
        return False


def _job(source: str, **fields) -> None:
    with _LOCK:
        JOBS[source] = {**JOBS.get(source, {}), **fields,
                        "at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}


# ------------------------------------------------------------------ status --
def status(cfg: dict, base_url: str = "") -> dict:
    home = _home(cfg)
    folder = Path(cfg["transcripts_dir"]).expanduser()
    files = [f for f in folder.glob("*") if f.suffix.lower() in {".vtt", ".srt", ".txt", ".md", ".json"}] \
        if folder.exists() else []

    def card(sid, name, group, blurb, connected, needs="", detail="", actions=()):
        return {"id": sid, "name": name, "group": group, "blurb": blurb, "connected": connected,
                "needs": needs, "detail": detail, "actions": list(actions), "job": JOBS.get(sid)}

    gmail_ready = (home / "google-client.json").exists()
    ms_id = bool(cfg.get("microsoft_client_id"))
    cards = [
        card("gmail", "Gmail", "email", "Google Workspace and Gmail. Read-only.",
             (home / "google-token.json").exists(),
             needs="" if _has("google_auth_oauthlib") else 'pip install "promise-keeper[google]"',
             detail=("Sent mail becomes your promises, the inbox becomes promises to you. "
                     "Connect opens Google sign-in in a new tab.") if gmail_ready else
                    ("One-time setup: in Google Cloud, create an OAuth client of type Desktop app with the "
                     "Gmail API enabled, download its JSON and choose it here."),
             actions=["connect", "sync", "guide"] if gmail_ready else ["client_json", "guide"]),
        card("outlook", "Outlook", "email", "Microsoft 365 and Outlook.com. Read-only.",
             (home / "ms-token-cache.json").exists(),
             needs="" if _has("msal") else 'pip install "promise-keeper[microsoft]"',
             detail=("Sent Items become your promises, the Inbox becomes promises to you. "
                     "Connect shows a code to enter at Microsoft.") if ms_id else
                    "One-time setup: register an app in Microsoft Entra with Mail.Read and paste its Application (client) ID.",
             actions=["connect", "sync", "client_id", "guide"] if ms_id else ["client_id", "guide"]),
        card("readai", "Read AI", "meetings", "Meeting reports sent here when a call ends.",
             bool(cfg.get("readai_webhook_secret")),
             detail=(f"Webhook URL: {base_url}/webhooks/readai?key=<your secret>. It must be reachable from "
                     "the internet through a tunnel. No tunnel? Drop Read AI JSON exports in the files box."),
             actions=["secret", "guide"]),
        card("fireflies", "Fireflies.ai", "meetings", "Transcripts and action items through the API.",
             bool(cfg.get("fireflies_api_key")),
             detail="Find the key in Fireflies > Integrations > Fireflies API.",
             actions=["sync", "api_key"] if cfg.get("fireflies_api_key") else ["api_key"]),
        card("transcripts", "Transcript files", "meetings",
             f"Zoom, Teams, Google Meet, Otter, Granola. {len(files)} file(s) so far.", True,
             detail=f"Files are kept in {folder}.", actions=["drop", "sync"]),
        card("wispr", "Wispr Flow", "voice", "Say your promises, or paste a Wispr Flow note.", True,
             detail=("Dictate into + Add a promise with Wispr Flow or the mic. For Wispr Flow meeting notes, "
                     "paste them below, or connect Wispr Flow in Claude next to Promise Keeper."),
             actions=["paste"]),
        card("claude", "Claude, Cursor, ChatGPT", "ai", "Your AI reads mail and meetings with its own connectors.",
             True, detail=("Add this to your AI client's MCP settings, then ask: \"Read my sent mail and meetings "
                           "from this week and record every promise in Promise Keeper.\""),
             actions=["mcp"]),
    ]
    return {
        "me": cfg.get("me", ""),
        "engine": "claude" if extract.claude_available() else "rules",
        "transcripts_dir": str(folder),
        "mcp_command": str(Path(__import__("sys").executable).with_name("promise-keeper")),
        "sources": cards,
    }


# ----------------------------------------------------------------- actions --
def set_setting(cfg: dict, key: str, value: str) -> None:
    allowed = {"me", "microsoft_client_id", "microsoft_tenant", "fireflies_api_key", "readai_webhook_secret"}
    if key not in allowed:
        raise ValueError(f"{key} cannot be set here")
    cfg[key] = value.strip()
    config.save(cfg)


def start_sync(source: str, store: Store, cfg: dict) -> None:
    if JOBS.get(source, {}).get("state") == "running":
        return

    def work():
        _job(source, state="running", message="Reading new mail and meetings...")
        try:
            n, added = run(source, store, cfg)
            _job(source, state="done", message=f"Read {n} new item(s), found {added} new promise(s).", added=added)
        except SystemExit as e:
            _job(source, state="error", message=str(e))
        except Exception as e:  # network, auth, API changes
            _job(source, state="error", message=f"{type(e).__name__}: {e}")

    threading.Thread(target=work, daemon=True).start()


def start_connect(source: str, store: Store, cfg: dict) -> dict:
    home = _home(cfg)
    if source == "gmail":
        def work():
            _job("gmail", state="running", message="Finish the Google sign-in in the browser tab that opened.")
            try:
                from .connectors.email import gmail_token
                gmail_token(home)
                _job("gmail", state="done", message="Connected. Reading mail now.")
                start_sync("gmail", store, cfg)
            except SystemExit as e:
                _job("gmail", state="error", message=str(e))
            except Exception as e:
                _job("gmail", state="error", message=f"{type(e).__name__}: {e}")
        threading.Thread(target=work, daemon=True).start()
        return {"ok": True}

    if source == "outlook":
        import msal

        cache_file = home / "ms-token-cache.json"
        cache = msal.SerializableTokenCache()
        if cache_file.exists():
            cache.deserialize(cache_file.read_text())
        app = msal.PublicClientApplication(
            cfg["microsoft_client_id"],
            authority=f"https://login.microsoftonline.com/{cfg.get('microsoft_tenant') or 'common'}",
            token_cache=cache)
        flow = app.initiate_device_flow(scopes=["Mail.Read"])
        if "user_code" not in flow:
            raise ValueError(flow.get("error_description", "Microsoft sign-in could not start"))
        _job("outlook", state="waiting", code=flow["user_code"], url=flow["verification_uri"],
             message=f"Open {flow['verification_uri']} and enter the code {flow['user_code']}.")

        def finish():
            result = app.acquire_token_by_device_flow(flow)
            if "access_token" in result:
                cache_file.write_text(cache.serialize())
                cache_file.chmod(0o600)
                _job("outlook", state="done", code=None, message="Connected. Reading mail now.")
                start_sync("outlook", store, cfg)
            else:
                _job("outlook", state="error", code=None, message=result.get("error_description", "Sign-in failed"))
        threading.Thread(target=finish, daemon=True).start()
        return {"code": flow["user_code"], "url": flow["verification_uri"]}

    raise ValueError(f"{source} has no sign-in; use its key or files instead")


def save_google_client(cfg: dict, content: str) -> None:
    """Store the Google OAuth Desktop client JSON the user chose."""
    import json
    data = json.loads(content)
    if "installed" not in data or "client_id" not in data["installed"]:
        raise ValueError("That is not a Desktop app OAuth client file. Create one of type Desktop app in Google Cloud.")
    target = _home(cfg) / "google-client.json"
    target.write_text(json.dumps(data))
    target.chmod(0o600)


# ------------------------------------------------------- paste and files --
SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")


def save_transcript(cfg: dict, name: str, content: str) -> Path:
    folder = Path(cfg["transcripts_dir"]).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    clean = SAFE_NAME.sub("_", Path(name).name)[:120] or "transcript.txt"
    if Path(clean).suffix.lower() not in {".vtt", ".srt", ".txt", ".md", ".json"}:
        clean += ".txt"
    target = folder / clean
    target.write_text(content[:5_000_000])
    return target


def ingest_text(store: Store, cfg: dict, kind: str, text: str, title: str = "") -> list[dict]:
    """Paste an email you sent or received, meeting notes, or a Wispr Flow note."""
    if not text.strip():
        raise ValueError("Nothing to read")
    me = cfg.get("me", "")
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    ref = f"paste-{abs(hash(text)) % 10**10}"
    source = "wispr" if kind == "wispr" else "paste"
    item = SourceItem(source=source, ref=ref, title=title or "Pasted text", date=now, text=text[:20000])
    if kind == "received":
        item.author = title or "Sender"
    elif kind in ("meeting", "wispr"):
        utterances = parse_transcript(text, me)
        if len(utterances) >= 2:
            item.kind, item.utterances, item.text = "meeting", utterances, ""
        else:
            item.author_is_me = True  # your own notes or dictation
    else:  # sent
        item.author_is_me = True
    before = {p.id for p in store.all()}
    ingest(store, [item], cfg)
    return [p.to_dict() for p in store.all() if p.id not in before]


# ------------------------------------------------------------------- voice --
THEIRS = re.compile(r"^\s*([A-Z][\w'-]+(?: [A-Z][\w'-]+)?) (?:promised|will|is going to|said (?:she|he|they)(?:'ll| would))\b[^.]*\bme\b")
TO_WHOM = re.compile(r"\b(?:promised|told|to|for|with|call|email|ping|meet|text|introduce) ([A-Z][\w'-]+(?: [A-Z][\w'-]+)?)\b")
LEAD = re.compile(r"^\s*(?:[Ii] (?:promised|told) [A-Z][\w'-]+(?: [A-Z][\w'-]+)?(?: (?:that [Ii]'?d|that [Ii] will|[Ii]'?d|to))?|[Ii]'?ll|[Ii] will|[Ii] need to|[Rr]emind me to)\s+")


def parse_spoken(text: str, today: date | None = None) -> dict:
    """Turn a dictated sentence into Add-a-promise fields."""
    today = today or date.today()
    text = text.strip().rstrip(".")
    due, due_text = extract.parse_due(text, today)
    m = THEIRS.match(text)
    if m:
        return {"text": text, "direction": "theirs", "counterparty": m.group(1), "due": due, "due_text": due_text}
    who = TO_WHOM.search(text)
    counterparty = who.group(1) if who and who.group(1) not in ("I", "Monday", "Tuesday", "Wednesday",
                                                               "Thursday", "Friday", "Saturday", "Sunday") else ""
    what = LEAD.sub("", text)
    if due_text:
        what = re.sub(r"\s*\b(?:by |on |this |next )?" + re.escape(due_text.split()[-1]) + r"\b.*$", "", what,
                      flags=re.I) or what
    what = what[:1].upper() + what[1:]
    return {"text": what or text, "direction": "mine", "counterparty": counterparty, "due": due, "due_text": due_text}
