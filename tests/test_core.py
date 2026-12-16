import json
import threading
import urllib.error
import urllib.request
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from promise_keeper.connectors.base import SourceItem, strip_quoted
from promise_keeper.connectors.meetings import parse_transcript, readai_item, transcript_items
from promise_keeper.extract import extract_rules, parse_due
from promise_keeper.server import make_handler
from promise_keeper.store import Promise, Store

MON = date(2026, 12, 14)  # a Monday
EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.mark.parametrize("text,expected", [
    ("I'll send it tomorrow", "2026-12-15"),
    ("by Friday", "2026-12-18"),
    ("next Friday", "2026-12-25"),
    ("by end of day", "2026-12-14"),
    ("in 2 weeks", "2026-12-28"),
    ("by 20 Dec", "2026-12-20"),
    ("by January 5th", "2027-01-05"),
    ("end of the month", "2026-12-31"),
    ("no date at all", None),
])
def test_parse_due(text, expected):
    assert parse_due(text, MON)[0] == expected


def test_rules_sent_email_is_mine():
    item = SourceItem(source="gmail", ref="m1", title="Deck", date="2026-12-14T10:00:00+00:00",
                      author="Me", author_is_me=True, recipients=["Maria"],
                      text=strip_quoted("Thanks Maria. I'll send the deck by Friday. Maybe we could meet in Jan.\n\n"
                                        "On Mon, Maria wrote:\n> I will pay the invoice today"))
    found = extract_rules(item)
    assert len(found) == 1  # the "maybe" and the quoted reply are ignored
    p = found[0]
    assert p.direction == "mine" and p.due == "2026-12-18" and p.counterparty == "Maria"


def test_rules_received_email_is_theirs():
    item = SourceItem(source="outlook", ref="m2", title="NDA", date="2026-12-14T10:00:00+00:00",
                      author="Leo", text="We will send the signed NDA back by Monday.")
    [p] = extract_rules(item)
    assert p.direction == "theirs" and p.counterparty == "Leo" and p.due == "2026-12-21"


def test_strip_quoted():
    assert strip_quoted("Hi\n> old\nOn Tue, X wrote:\nold promise") == "Hi"


def test_vtt_transcript(tmp_path):
    (tmp_path / "call.vtt").write_text((EXAMPLES / "discovery-call.vtt").read_text())
    [item] = transcript_items(tmp_path, me="Sam Rivera")
    found = extract_rules(item)
    mine = sorted(p.text for p in found if p.direction == "mine")
    theirs = [p.text for p in found if p.direction == "theirs"]
    assert len(mine) == 2  # the intro and the pricing; the "maybe" workshop is skipped
    assert len(theirs) == 1 and "security questionnaire" in theirs[0]


def test_plain_transcript_speakers():
    us = parse_transcript("Anna: I'll draft the MOU.\ncontinued line\nBen: ok", "Anna")
    assert [u.speaker for u in us] == ["Anna", "Ben"] and us[0].is_me and "continued" in us[0].text


def test_readai_payload():
    item = readai_item({"session_id": "abc", "title": "Sync", "start_time": "2026-12-14T09:00:00Z",
                        "transcript": {"speaker_blocks": [{"speaker": {"name": "Dee"}, "words": "I'll call you back tomorrow."}]},
                        "action_items": [{"text": "Dee to call back"}]}, me="Dee")
    assert item.utterances[0].is_me and item.action_items == ["Dee to call back"]
    assert extract_rules(item)[0].due == "2026-12-15"


def test_store_dedup_score_and_update(tmp_path):
    s = Store(tmp_path / "p.db")
    today = date.today()
    p = Promise(text="Send deck", due=(today - timedelta(days=1)).isoformat(), source="gmail", source_ref="x")
    assert s.add(p) and not s.add(Promise(text="send deck ", source="gmail", source_ref="x"))
    assert s.stats()["overdue_mine"] == 1
    s.update(p.id, status="kept")
    st = s.stats()
    assert st["came_due"] == 1 and st["kept_on_time"] == 0 and st["score"] == 0  # kept, but late
    s.update(p.id, status="open")
    assert s.get(p.id).kept_at is None
    with pytest.raises(ValueError):
        s.update(p.id, status="maybe")


@pytest.fixture
def server(tmp_path):
    store = Store(tmp_path / "s.db")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, {"readai_webhook_secret": "k"}))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield store, f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _req(url, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req) as r:
        return r.status, json.loads(r.read() or b"null") if "json" in r.headers["Content-Type"] else r.read()


def test_api_and_dashboard(server):
    store, base = server
    code, p = _req(base + "/api/promises", {"text": "Ship v1", "direction": "mine"})
    assert code == 201
    assert _req(base + f"/api/promises/{p['id']}", {"status": "kept"})[1]["status"] == "kept"
    code, html = _req(base + "/")
    assert b"Powered by" in html and b"getvision-blue.svg" in html
    with pytest.raises(urllib.error.HTTPError) as e:  # cross-site write is refused
        _req(base + "/api/promises", {"text": "x"}, {"Origin": "https://evil.example"})
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError):  # path traversal
        _req(base + "/../store.py")


def test_readai_webhook(server):
    store, base = server
    payload = {"session_id": "s1", "title": "Call", "start_time": "2026-12-14T09:00:00Z",
               "transcript": {"speaker_blocks": [{"speaker": {"name": "Kim"}, "words": "We will send the lease next week."}]}}
    with pytest.raises(urllib.error.HTTPError):
        _req(base + "/webhooks/readai?key=wrong", payload)
    assert _req(base + "/webhooks/readai?key=k", payload)[1]["added"] == 1


def test_token_guard(tmp_path):
    store = Store(tmp_path / "t.db")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, {}, token="s3cret"))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/api/stats")
        assert e.value.code == 401

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        opener = urllib.request.build_opener(NoRedirect)
        with pytest.raises(urllib.error.HTTPError) as e:
            opener.open(base + "/?t=s3cret")
        cookie = e.value.headers["Set-Cookie"]
        # Lax, not Strict: the desktop window arrives from the app's own start page (another site),
        # and a Strict cookie would not be sent on the redirect that follows.
        assert e.value.code == 302 and "pk=s3cret" in cookie and "SameSite=Lax" in cookie and "HttpOnly" in cookie
        req = urllib.request.Request(base + "/api/stats", headers={"Cookie": "pk=s3cret"})
        with urllib.request.urlopen(req) as r:
            assert r.status == 200
    finally:
        httpd.shutdown()
