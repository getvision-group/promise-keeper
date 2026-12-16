import json
import os
import threading
import time
import urllib.request
from datetime import date
from http.server import ThreadingHTTPServer

import pytest

from promise_keeper import sources
from promise_keeper.server import make_handler
from promise_keeper.store import Store

MON = date(2026, 12, 14)


@pytest.mark.parametrize("said,text,who,due,direction", [
    ("I promised Omar the MOU by Friday", "The MOU", "Omar", "2026-12-18", "mine"),
    ("I'll send the deck to Maria tomorrow", "Send the deck to Maria", "Maria", "2026-12-15", "mine"),
    ("Leo will send me the signed NDA by Monday", "Leo will send me the signed NDA by Monday", "Leo", "2026-12-21", "theirs"),
    ("Remind me to call Hana", "Call Hana", "Hana", None, "mine"),
    ("I promised Anna that I'd review the model next week", "Review the model", "Anna", "2026-12-25", "mine"),
])
def test_parse_spoken(said, text, who, due, direction):
    p = sources.parse_spoken(said, MON)
    assert (p["text"], p["counterparty"], p["due"], p["direction"]) == (text, who, due, direction)


def _cfg(tmp_path):
    return {"db": str(tmp_path / "p.db"), "transcripts_dir": str(tmp_path / "t"), "me": "Sam Rivera",
            "since_days": 14, "min_confidence": 0.5}


def test_ingest_text_kinds(tmp_path):
    cfg, store = _cfg(tmp_path), Store(tmp_path / "p.db")
    sent = sources.ingest_text(store, cfg, "sent", "Thanks. I'll send the contract on Monday.", "Contract")
    assert sent[0]["direction"] == "mine" and sent[0]["due"]
    got = sources.ingest_text(store, cfg, "received", "We will share the references tomorrow.", "Priya")
    assert got[0]["direction"] == "theirs" and got[0]["counterparty"] == "Priya"
    meet = sources.ingest_text(store, cfg, "meeting", "Sam Rivera: I'll book the demo.\nAlex: I will send the brief.")
    assert {p["direction"] for p in meet} == {"mine", "theirs"}
    wispr = sources.ingest_text(store, cfg, "wispr", "Note to self, I will call the bank about the guarantee tomorrow.")
    assert wispr[0]["source"] == "wispr" and wispr[0]["direction"] == "mine"
    assert sources.ingest_text(store, cfg, "sent", "Thanks. I'll send the contract on Monday.") == []  # dedup


def test_save_transcript_is_contained(tmp_path):
    cfg = _cfg(tmp_path)
    p = sources.save_transcript(cfg, "../../etc/passwd", "x")
    assert p.parent == tmp_path / "t" and p.name == "passwd.txt"


def test_status_cards(tmp_path):
    st = sources.status(_cfg(tmp_path))
    ids = [c["id"] for c in st["sources"]]
    assert ids[:2] == ["gmail", "outlook"] and "wispr" in ids and "fireflies" in ids
    assert st["engine"] == "rules"


def test_sources_http(tmp_path, monkeypatch):
    monkeypatch.setattr("promise_keeper.config.HOME", tmp_path)
    cfg = _cfg(tmp_path)
    store = Store(cfg["db"])
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, cfg))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def post(path, body):
        req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    try:
        assert post("/api/sources/x/setting", {"key": "fireflies_api_key", "value": "abc"})["ok"]
        assert json.loads((tmp_path / "config.json").read_text())["fireflies_api_key"] == "abc"
        with pytest.raises(urllib.error.HTTPError):
            post("/api/sources/x/setting", {"key": "db", "value": "/tmp/x"})
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Sam Rivera>I'll send the pricing tomorrow.\n"
        assert post("/api/transcripts", {"files": [{"name": "call.vtt", "content": vtt}]})["saved"] == ["call.vtt"]
        for _ in range(40):
            if sources.JOBS.get("transcripts", {}).get("state") == "done":
                break
            time.sleep(0.05)
        assert any(p.source == "transcript" for p in store.all())
        with urllib.request.urlopen(base + "/api/sources") as r:
            st = json.loads(r.read())
        assert next(c for c in st["sources"] if c["id"] == "fireflies")["connected"]
    finally:
        httpd.shutdown()


def test_google_client_file(tmp_path):
    cfg = _cfg(tmp_path)
    with pytest.raises(ValueError):
        sources.save_google_client(cfg, '{"web": {}}')
    sources.save_google_client(cfg, '{"installed": {"client_id": "abc.apps.googleusercontent.com"}}')
    st = sources.status(cfg)
    gmail = next(c for c in st["sources"] if c["id"] == "gmail")
    assert "connect" in gmail["actions"]
    if os.name != "nt":  # Windows has no Unix file modes; the desktop app keeps keys in the OS store there
        assert oct((tmp_path / "google-client.json").stat().st_mode)[-3:] == "600"
