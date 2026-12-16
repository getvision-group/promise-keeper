"""Email connectors: Gmail / Google Workspace and Outlook / Microsoft 365.

Both are read-only. Tokens are stored locally in the config folder and never leave
the machine. Each run reads sent mail (promises you made) and the inbox (promises
made to you) since the last sync.
"""
from __future__ import annotations

import base64
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import getaddresses, parseaddr, parsedate_to_datetime
from pathlib import Path

from .base import SourceItem, strip_quoted


def _get(url: str, token: str, headers: dict | None = None) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


# ------------------------------------------------------------------- Gmail --
GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


def gmail_token(config_dir: Path) -> str:
    """OAuth for an installed app. Needs `pip install promise-keeper[google]` and a
    Desktop OAuth client JSON from Google Cloud saved as <config>/google-client.json."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_file = config_dir / "google-token.json"
    creds = Credentials.from_authorized_user_file(str(token_file), GMAIL_SCOPES) if token_file.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        client = config_dir / "google-client.json"
        if not client.exists():
            raise SystemExit(f"Put your Google OAuth Desktop client JSON at {client} (see docs/connectors.md).")
        creds = InstalledAppFlow.from_client_secrets_file(str(client), GMAIL_SCOPES).run_local_server(port=0)
    token_file.write_text(creds.to_json())
    token_file.chmod(0o600)
    return creds.token


def _gmail_body(payload: dict) -> str:
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"] + "==").decode("utf-8", "replace")
    for part in payload.get("parts", []) or []:
        text = _gmail_body(part)
        if text:
            return text
    return ""


def gmail_items(token: str, since_days: int = 14, limit: int = 200) -> list[SourceItem]:
    q = urllib.parse.quote(f"newer_than:{since_days}d -category:promotions -category:social")
    ids, page = [], ""
    while len(ids) < limit:
        res = _get(f"{GMAIL_API}/messages?q={q}&maxResults=100{page}", token)
        ids += [m["id"] for m in res.get("messages", [])]
        if not res.get("nextPageToken"):
            break
        page = f"&pageToken={res['nextPageToken']}"
    items = []
    for mid in ids[:limit]:
        m = _get(f"{GMAIL_API}/messages/{mid}?format=full", token)
        h = {x["name"].lower(): x["value"] for x in m["payload"].get("headers", [])}
        name, addr = parseaddr(h.get("from", ""))
        try:
            when = parsedate_to_datetime(h.get("date", "")).isoformat()
        except (TypeError, ValueError):
            when = datetime.now(timezone.utc).isoformat()
        items.append(SourceItem(
            source="gmail", ref=mid, title=h.get("subject", "(no subject)"), date=when,
            url=f"https://mail.google.com/mail/u/0/#all/{m['threadId']}",
            author=name or addr, author_is_me="SENT" in m.get("labelIds", []),
            recipients=[n or a for n, a in getaddresses([h.get("to", "")])],
            text=strip_quoted(_gmail_body(m["payload"]))[:8000],
        ))
    return items


# ----------------------------------------------------------------- Outlook --
GRAPH = "https://graph.microsoft.com/v1.0/me"
MS_SCOPES = ["Mail.Read"]


def outlook_token(config_dir: Path, client_id: str, tenant: str = "common") -> str:
    """Device-code sign-in. Needs `pip install promise-keeper[microsoft]` and an Entra
    app registration (public client, delegated Mail.Read). See docs/connectors.md."""
    import msal

    cache_file = config_dir / "ms-token-cache.json"
    cache = msal.SerializableTokenCache()
    if cache_file.exists():
        cache.deserialize(cache_file.read_text())
    app = msal.PublicClientApplication(client_id, authority=f"https://login.microsoftonline.com/{tenant}",
                                       token_cache=cache)
    accounts = app.get_accounts()
    result = app.acquire_token_silent(MS_SCOPES, account=accounts[0]) if accounts else None
    if not result:
        flow = app.initiate_device_flow(scopes=MS_SCOPES)
        print(flow["message"])
        result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        raise SystemExit(f"Microsoft sign-in failed: {result.get('error_description')}")
    if cache.has_state_changed:
        cache_file.write_text(cache.serialize())
        cache_file.chmod(0o600)
    return result["access_token"]


def outlook_items(token: str, since_days: int = 14, limit: int = 200) -> list[SourceItem]:
    since = (datetime.now(timezone.utc) - timedelta(days=since_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = []
    for folder, mine in (("sentitems", True), ("inbox", False)):
        params = urllib.parse.urlencode({
            "$top": "50",
            "$select": "id,subject,from,toRecipients,sentDateTime,body,webLink",
            "$filter": f"sentDateTime ge {since}",
            "$orderby": "sentDateTime desc",
        })
        url = f"{GRAPH}/mailFolders/{folder}/messages?{params}"
        while url and len(items) < limit:
            res = _get(url, token, {"Prefer": 'outlook.body-content-type="text"'})
            for m in res.get("value", []):
                sender = (m.get("from") or {}).get("emailAddress", {})
                items.append(SourceItem(
                    source="outlook", ref=m["id"], title=m.get("subject") or "(no subject)",
                    date=m.get("sentDateTime", ""), url=m.get("webLink", ""),
                    author=sender.get("name") or sender.get("address", ""), author_is_me=mine,
                    recipients=[r["emailAddress"].get("name") or r["emailAddress"].get("address", "")
                                for r in m.get("toRecipients", [])],
                    text=strip_quoted((m.get("body") or {}).get("content", ""))[:8000],
                ))
            url = res.get("@odata.nextLink")
    return items[:limit]
