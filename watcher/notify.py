import urllib.request
import urllib.error
import urllib.parse
import json
import time
from datetime import datetime, timezone


def _clean_url(url: str) -> str:
    """Strip query params for cleaner display."""
    parsed = urllib.parse.urlparse(url)
    return urllib.parse.urlunparse(parsed._replace(query="", fragment=""))


def _send_webhook(webhook_url: str, payload: dict):
    """Send a payload to Discord with rate limit handling."""
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        webhook_url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Watcher",
        },
    )
    try:
        urllib.request.urlopen(req)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            retry_after = json.loads(e.read()).get("retry_after", 1)
            time.sleep(retry_after)
            urllib.request.urlopen(req)
        else:
            raise


def send_discord(webhook_url: str, target: str, links: list[dict]):
    """Send discovered links to a Discord webhook as embeds."""
    all_urls = [l["url"] for l in links]
    ts = datetime.now(timezone.utc).isoformat()

    # Split URLs into chunks that fit Discord's 4096 char embed description limit
    embeds = []
    current_lines = []
    current_len = 0

    for url in all_urls:
        # +1 for newline
        if current_len + len(url) + 1 > 3900:
            desc = "```\n" + "\n".join(current_lines) + "\n```"
            embeds.append({"description": desc, "color": 0x5865F2})
            current_lines = []
            current_len = 0
        current_lines.append(url)
        current_len += len(url) + 1

    if current_lines:
        desc = "```\n" + "\n".join(current_lines) + "\n```"
        embeds.append({"description": desc, "color": 0x5865F2})

    # Send each embed as its own message with (1/3) style titles
    total = len(embeds)
    ts = datetime.now(timezone.utc).isoformat()
    for i, embed in enumerate(embeds):
        if total == 1:
            embed["title"] = f"{target} - {len(links)} new links found"
        else:
            embed["title"] = f"{target} - {len(links)} new links found ({i+1}/{total})"
        embed["timestamp"] = ts
        _send_webhook(webhook_url, {"embeds": [embed]})
        if i < total - 1:
            time.sleep(0.5)


def send_discord_diff(webhook_url: str, target_url: str, diff: dict):
    """Send a diff summary to Discord using description-based embeds."""
    added = diff.get("added", [])
    removed = diff.get("removed", [])

    if not added and not removed:
        return

    color = 0xFEE75C if added and removed else (0x57F287 if added else 0xED4245)
    ts = datetime.now(timezone.utc).isoformat()

    # Build all diff lines with +/- prefixes
    lines = [f"+ {u}" for u in added] + [f"- {u}" for u in removed]

    # Chunk into embeds that fit Discord's 4096 char description limit
    embeds = []
    current_lines = []
    current_len = 0

    for line in lines:
        if current_len + len(line) + 1 > 3900:
            desc = "```diff\n" + "\n".join(current_lines) + "\n```"
            embeds.append({"description": desc, "color": color})
            current_lines = []
            current_len = 0
        current_lines.append(line)
        current_len += len(line) + 1

    if current_lines:
        desc = "```diff\n" + "\n".join(current_lines) + "\n```"
        embeds.append({"description": desc, "color": color})

    # Send each embed as its own message with (1/N) numbering
    total = len(embeds)
    summary = f"{len(added)} added, {len(removed)} removed"
    for i, embed in enumerate(embeds):
        if total == 1:
            embed["title"] = f"{target_url} - {summary}"
        else:
            embed["title"] = f"{target_url} - {summary} ({i+1}/{total})"
        embed["timestamp"] = ts
        _send_webhook(webhook_url, {"embeds": [embed]})
        if i < total - 1:
            time.sleep(0.5)
