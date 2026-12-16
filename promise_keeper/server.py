"""Local dashboard + JSON API + Read AI webhook. Standard library only.

Binds to 127.0.0.1 by default. Writes are accepted only as JSON from the
dashboard's own origin, so another website open in your browser cannot change
your promises.
"""
from __future__ import annotations

import hmac
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import sources
from .connectors.meetings import readai_item
from .store import Promise, Store
from .sync import ingest

DASHBOARD = Path(__file__).parent / "dashboard"


def make_handler(store: Store, cfg: dict, token: str | None = None):
    """token: when set (the desktop app sets one per launch), every request except the Read AI
    webhook must carry it, first as ?t=<token> on the opening URL, then as a cookie."""

    class Handler(BaseHTTPRequestHandler):
        server_version = "PromiseKeeper"

        def _authorised(self) -> bool:
            if not token:
                return True
            url = urlparse(self.path)
            if url.path == "/webhooks/readai":
                return True
            cookies = dict(c.strip().split("=", 1) for c in self.headers.get("Cookie", "").split(";") if "=" in c)
            if hmac.compare_digest(cookies.get("pk", ""), token):
                return True
            if hmac.compare_digest(parse_qs(url.query).get("t", [""])[0], token):
                self.send_response(302)
                self.send_header("Set-Cookie", f"pk={token}; HttpOnly; SameSite=Strict; Path=/")
                self.send_header("Location", "/" + (("#" + url.fragment) if url.fragment else ""))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return False
            self._json(401, {"error": "Open Promise Keeper from the app"})
            return False

        def log_message(self, fmt, *args):  # quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
                             "font-src https://fonts.gstatic.com; img-src 'self' data:")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj).encode())

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(min(n, 2_000_000)) or b"{}")

        def _same_origin(self) -> bool:
            origin = self.headers.get("Origin")
            host = self.headers.get("Host", "")
            return self.headers.get("Content-Type", "").startswith("application/json") and \
                (origin is None or urlparse(origin).netloc == host)

        def do_GET(self):
            if not self._authorised():
                return
            url = urlparse(self.path)
            if url.path == "/api/promises":
                q = parse_qs(url.query)
                ps = store.all(q.get("status", [None])[0], q.get("direction", [None])[0])
                return self._json(200, [p.to_dict() for p in ps])
            if url.path == "/api/stats":
                return self._json(200, store.stats())
            if url.path == "/api/sources":
                st = sources.status(cfg, f"http://{self.headers.get('Host', '127.0.0.1')}")
                st["demo"] = bool(cfg.get("demo"))
                return self._json(200, st)
            name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
            f = (DASHBOARD / name).resolve()
            if DASHBOARD.resolve() in f.parents and f.is_file():
                return self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            self._json(404, {"error": "not found"})

        def do_POST(self):
            if not self._authorised():
                return
            url = urlparse(self.path)
            if url.path == "/webhooks/readai":
                secret = cfg.get("readai_webhook_secret", "")
                key = parse_qs(url.query).get("key", [""])[0]
                if secret and not hmac.compare_digest(secret, key):
                    return self._json(401, {"error": "bad key"})
                item = readai_item(self._body(), cfg.get("me", ""))
                return self._json(200, {"added": ingest(store, [item], cfg)})
            if not self._same_origin():
                return self._json(403, {"error": "JSON from the dashboard only"})
            try:
                parts = url.path.strip("/").split("/")
                if url.path == "/api/parse":
                    return self._json(200, sources.parse_spoken(self._body().get("text", "")))
                if url.path == "/api/ingest":
                    b = self._body()
                    found = sources.ingest_text(store, cfg, b.get("kind", "sent"), b.get("text", ""), b.get("title", ""))
                    return self._json(200, {"added": found})
                if url.path == "/api/transcripts":
                    b = self._body()
                    saved = [sources.save_transcript(cfg, f.get("name", ""), f.get("content", "")).name
                             for f in b.get("files", [])]
                    sources.start_sync("transcripts", store, cfg)
                    return self._json(200, {"saved": saved})
                if len(parts) == 4 and parts[:2] == ["api", "sources"]:
                    sid, action = parts[2], parts[3]
                    if action == "sync":
                        sources.start_sync(sid, store, cfg)
                        return self._json(202, {"ok": True})
                    if action == "connect":
                        return self._json(200, sources.start_connect(sid, store, cfg))
                    if action == "client" and sid == "gmail":
                        sources.save_google_client(cfg, self._body().get("content", ""))
                        return self._json(200, {"ok": True})
                    if action == "setting":
                        b = self._body()
                        sources.set_setting(cfg, b.get("key", ""), str(b.get("value", "")))
                        return self._json(200, {"ok": True})
                if url.path == "/api/promises":
                    p = Promise(**{k: v for k, v in self._body().items()
                                   if k in Promise.__dataclass_fields__ and k not in ("id", "created_at")})
                    store.add(p)
                    return self._json(201, p.to_dict())
                if url.path.startswith("/api/promises/"):
                    pid = url.path.rsplit("/", 1)[-1]
                    allowed = {"status", "due", "note", "text", "counterparty"}
                    changes = {k: v for k, v in self._body().items() if k in allowed}
                    return self._json(200, store.update(pid, **changes).to_dict())
            except KeyError:
                return self._json(404, {"error": "no such promise"})
            except (ValueError, TypeError) as e:
                return self._json(400, {"error": str(e)})
            except ImportError as e:
                return self._json(400, {"error": f"Missing extra: {e.name}. See the card for the install line."})
            self._json(404, {"error": "not found"})

    return Handler


def serve(store: Store, cfg: dict, host: str = "127.0.0.1", port: int | None = None,
          token: str | None = None) -> None:
    port = port or int(cfg.get("port", 4747))
    httpd = ThreadingHTTPServer((host, port), make_handler(store, cfg, token))
    print(f"Promise Keeper dashboard: http://{host}:{port}", flush=True)
    httpd.serve_forever()
