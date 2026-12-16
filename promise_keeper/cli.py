"""promise-keeper command line."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import __version__, config
from .store import Promise, Store
from .sync import SOURCES, run


def cmd_config(args, cfg):
    if args.key is None:
        shown = {k: ("***" if ("key" in k or "secret" in k) and v else v) for k, v in cfg.items()}
        print(json.dumps(shown, indent=2))
        return
    if args.key not in config.DEFAULTS:
        sys.exit(f"Unknown setting {args.key}. Settings: {', '.join(config.DEFAULTS)}")
    cfg[args.key] = type(config.DEFAULTS[args.key])(args.value)
    print(f"Saved {config.save(cfg)}")


def cmd_sync(args, cfg):
    store = Store(cfg["db"])
    for source in (SOURCES if args.source == "all" else [args.source]):
        try:
            n, added = run(source, store, cfg)
            print(f"{source}: read {n} new item(s), added {added} promise(s)")
        except SystemExit as e:
            print(f"{source}: skipped - {e}")


def cmd_add(args, cfg):
    p = Promise(text=args.text, direction="theirs" if args.theirs else "mine",
                counterparty=args.to or "", due=args.due, made_at=date.today().isoformat())
    Store(cfg["db"]).add(p)
    print(f"Added {p.id}: {p.text}")


def cmd_list(args, cfg):
    store = Store(cfg["db"])
    for p in store.all(None if args.all else "open"):
        flag = "OVERDUE " if p.is_overdue() else ""
        arrow = "->" if p.direction == "mine" else "<-"
        print(f"{p.id}  {flag}{p.status:<8} {arrow} {p.counterparty[:20]:<20} {p.due or '':<10}  {p.text}")
    print(json.dumps(store.stats()))


def cmd_mark(args, cfg):
    p = Store(cfg["db"]).update(args.id, status=args.status)
    print(f"{p.id} is now {p.status}")


def cmd_demo(args, cfg):
    """Fill a separate demo database with fictional promises."""
    db = Path(cfg["db"]).with_name("demo.db")
    db.unlink(missing_ok=True)
    store = Store(db)
    today = date.today()
    rows = json.loads((Path(__file__).parent / "demo.json").read_text())
    for r in rows:
        made = today + timedelta(days=r.pop("made"))
        due = r.pop("due", None)
        kept = r.pop("kept", None)
        p = Promise(**r, made_at=made.isoformat(),
                    due=(today + timedelta(days=due)).isoformat() if due is not None else None)
        if kept is not None:
            p.status, p.kept_at = "kept", datetime.combine(today + timedelta(days=kept), datetime.min.time(),
                                                           timezone.utc).isoformat()
        store.add(p)
    print(f"Demo data: {len(rows)} fictional promises in {db}")
    if args.serve:
        from .server import serve
        serve(store, {**cfg, "demo": True}, port=args.port)


def cmd_serve(args, cfg):
    import os
    import threading
    import time

    from .server import serve
    token = args.token or os.environ.get("PROMISE_KEEPER_TOKEN")
    parent = os.environ.get("PROMISE_KEEPER_PARENT_PID")
    if parent and os.name != "nt":
        # Started by the desktop app: stop when the app is gone, even after a crash.
        start = os.getppid()

        def watch():
            while os.getppid() == start:
                time.sleep(2)
            os._exit(0)
        threading.Thread(target=watch, daemon=True).start()
    serve(Store(cfg["db"]), cfg, host=args.host, port=args.port, token=token)


def cmd_mcp(args, cfg):
    from .mcp_server import main
    main()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="promise-keeper", description="Track the promises you make and the ones made to you.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("config", help="show or set a setting")
    s.add_argument("key", nargs="?")
    s.add_argument("value", nargs="?")
    s.set_defaults(fn=cmd_config)

    s = sub.add_parser("sync", help="read new mail and meetings and extract promises")
    s.add_argument("source", choices=[*SOURCES, "all"])
    s.set_defaults(fn=cmd_sync)

    s = sub.add_parser("add", help="add a promise by hand")
    s.add_argument("text")
    s.add_argument("--to", help="who it was made to (or by, with --theirs)")
    s.add_argument("--due", help="YYYY-MM-DD")
    s.add_argument("--theirs", action="store_true", help="someone promised this to me")
    s.set_defaults(fn=cmd_add)

    s = sub.add_parser("list", help="list open promises")
    s.add_argument("--all", action="store_true")
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("mark", help="mark a promise kept, released or broken")
    s.add_argument("id")
    s.add_argument("status", choices=["kept", "released", "broken", "open"])
    s.set_defaults(fn=cmd_mark)

    s = sub.add_parser("serve", help="open the dashboard")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int)
    s.add_argument("--token", help="require this key (the desktop app passes one per launch)")
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser("demo", help="load fictional demo data (separate database)")
    s.add_argument("--serve", action="store_true")
    s.add_argument("--port", type=int)
    s.set_defaults(fn=cmd_demo)

    s = sub.add_parser("mcp", help="run as an MCP server (stdio)")
    s.set_defaults(fn=cmd_mcp)

    args = ap.parse_args(argv)
    args.fn(args, config.load())


if __name__ == "__main__":
    main()
