import argparse
import os
import sys
from pathlib import Path
from watcher.database import Database


def _load_env():
    """Load .env file from project root if it exists."""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key and value and key not in os.environ:
            os.environ[key] = value


_load_env()


def _default_db_path() -> str:
    data_dir = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "watcher"
    data_dir.mkdir(parents=True, exist_ok=True)
    return str(data_dir / "watcher.db")


def main():
    db_path = _default_db_path()
    parser = argparse.ArgumentParser(description="Stealth HTTP fetch & extract")
    parser.add_argument("--db", default=db_path, help=f"database path (default: {db_path})")
    sub = parser.add_subparsers(dest="command")

    # --- target commands ---
    add_p = sub.add_parser("add", help="add a target to monitor")
    add_p.add_argument("url")
    add_p.add_argument("--frequency", default="1h", help="crawl frequency (e.g. 30m, 1h, 6h, 1d)")

    sub.add_parser("targets", help="list all targets")

    rm_p = sub.add_parser("rm", help="remove a target")
    rm_p.add_argument("id")

    # --- scan command ---
    scan_p = sub.add_parser("scan", help="fetch a URL and send discovered links to Discord")
    scan_p.add_argument("url")
    scan_p.add_argument("discord", help="Discord webhook URL")
    scan_p.add_argument("--proxy", help="proxy URL")
    scan_p.add_argument("--timeout", type=int, default=30)
    scan_p.add_argument("--wait", type=int, default=5)

    # --- snapshots command ---
    snap_p = sub.add_parser("snapshots", help="list snapshots for a target")
    snap_p.add_argument("id", help="target ID")

    # --- serve command ---
    serve_p = sub.add_parser("serve", help="start the monitoring server (API + scheduler)")
    serve_p.add_argument("--host", default="0.0.0.0", help="bind address")
    serve_p.add_argument("--port", type=int, default=8585, help="port")
    serve_p.add_argument("--proxy", help="proxy for all crawls")
    serve_p.add_argument("--discord", help="Discord webhook URL for change notifications")
    serve_p.add_argument("--debug", action="store_true")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "scan": cmd_scan,
        "add": cmd_add,
        "targets": cmd_targets,
        "rm": cmd_rm,
        "snapshots": cmd_snapshots,
        "serve": cmd_serve,
    }
    commands[args.command](args)


def cmd_scan(args):
    from watcher.browser import fetch
    from watcher.extract import extract_links
    from watcher.extract.clean import clean_links
    from watcher.notify import send_discord

    try:
        resp = fetch(args.url, proxy=args.proxy, timeout=args.timeout, wait=args.wait)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"[{resp['status']}] {resp['url']} ({len(resp['body'])} bytes)", file=sys.stderr)
    links = clean_links(extract_links(resp["body"], resp["url"]))
    print(f"{len(links)} links found", file=sys.stderr)

    send_discord(args.discord, args.url, links)
    print(f"Sent to Discord", file=sys.stderr)


# --- target management ---

def cmd_add(args):
    db = Database(args.db)
    existing = db.get_target_by_url(args.url)
    if existing:
        print(f"Target already exists: id={existing['id']}")
        db.close()
        return
    target = db.add_target(args.url, args.frequency)
    print(f"Added target #{target['id']}: {target['url']} (every {target['frequency']})")
    db.close()


def cmd_targets(args):
    db = Database(args.db)
    targets = db.list_targets()
    if not targets:
        print("No targets.")
        db.close()
        return
    for t in targets:
        status = "active" if t["active"] else "paused"
        last = t["last_run"] or "never"
        print(f"  #{t['id']}  [{status}]  every {t['frequency']}  last: {last}  {t['url']}")
    db.close()


def cmd_rm(args):
    db = Database(args.db)
    target = db.get_target(args.id)
    if not target:
        print(f"Target #{args.id} not found.")
        db.close()
        sys.exit(1)
    db.delete_target(args.id)
    print(f"Removed target #{args.id}: {target['url']}")
    db.close()


def cmd_snapshots(args):
    db = Database(args.db)
    snaps = db.list_snapshots(args.id)
    if not snaps:
        print("No snapshots.")
        db.close()
        return
    for s in snaps:
        link_count = len(db._get_snapshot_links(s["id"]))
        print(f"  #{s['id']}  {s['crawled_at']}  {link_count} links")
    db.close()


# --- serve command ---

def cmd_serve(args):
    import logging
    import uvicorn
    from watcher.server import Scheduler, app, init

    level = logging.DEBUG if args.debug else logging.INFO
    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(level=level, format=log_format, datefmt="%H:%M:%S")
    # Force uvicorn to use the same format
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_logger = logging.getLogger(name)
        uv_logger.handlers.clear()
        uv_logger.propagate = True

    db = Database(args.db)
    discord = getattr(args, "discord", None) or os.environ.get("WATCHER_DISCORD_WEBHOOK") or None
    scheduler = Scheduler(db, proxy=getattr(args, "proxy", None), discord_webhook=discord)
    api_key = os.environ.get("WATCHER_API_KEY", "a7b2559e-fff3-4687-ac79-0dba7429288a")
    logging.getLogger("watcher").info(f"API key: {api_key}")
    init(db, scheduler, key=api_key)
    scheduler.start()

    logging.getLogger("watcher").info(f"Watcher server on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
