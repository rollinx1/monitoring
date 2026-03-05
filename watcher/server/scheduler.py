import threading
import time
import logging
from watcher.browser import fetch
from watcher.extract import extract_links
from watcher.extract.clean import clean_links
from watcher.database import Database
from watcher.notify import send_discord_diff

log = logging.getLogger("watcher.scheduler")


def _parse_frequency(freq: str) -> int:
    """Parse frequency strings like '30m', '1h', '6h', '1d' into seconds."""
    freq = freq.strip().lower()
    if freq.endswith("m"):
        return int(freq[:-1]) * 60
    elif freq.endswith("h"):
        return int(freq[:-1]) * 3600
    elif freq.endswith("d"):
        return int(freq[:-1]) * 86400
    elif freq.endswith("s"):
        return int(freq[:-1])
    return int(freq)


class Scheduler:
    def __init__(self, db: Database, proxy: str | None = None, discord_webhook: str | None = None):
        self.db = db
        self.proxy = proxy
        self.discord_webhook = discord_webhook
        self._jobs: dict[int, threading.Event] = {}
        self._threads: dict[int, threading.Thread] = {}
        self._lock = threading.Lock()

    def start(self):
        """Load all active targets and start their schedules."""
        targets = self.db.list_targets()
        active = [t for t in targets if t["active"]]
        for t in active:
            self.schedule(t["id"])
        log.info(f"Scheduler started with {len(active)} targets")

    def schedule(self, target_id: int, immediate: bool = False):
        """Start or restart the schedule for a target."""
        with self._lock:
            self.remove(target_id)

            target = self.db.get_target(target_id)
            if not target or not target["active"]:
                return

            stop_event = threading.Event()
            self._jobs[target_id] = stop_event

            t = threading.Thread(
                target=self._run_loop,
                args=(target_id, target["url"], target["frequency"], stop_event, immediate),
                daemon=True,
                name=f"watcher-{target_id}",
            )
            self._threads[target_id] = t
            t.start()

    def remove(self, target_id: int):
        """Stop monitoring a target."""
        if target_id in self._jobs:
            self._jobs[target_id].set()
            del self._jobs[target_id]
        if target_id in self._threads:
            del self._threads[target_id]

    def stop_all(self):
        with self._lock:
            for event in self._jobs.values():
                event.set()
            self._jobs.clear()
            self._threads.clear()

    def active_jobs(self) -> list[int]:
        return list(self._jobs.keys())

    def _run_loop(self, target_id: int, url: str, frequency: str, stop: threading.Event, immediate: bool = False):
        interval = _parse_frequency(frequency)
        log.info(f"Scheduled target #{target_id} ({url}) every {interval}s")

        if immediate:
            self._crawl(target_id, url)

        while not stop.wait(interval):
            self._crawl(target_id, url)

    def _crawl(self, target_id: int, url: str):
        try:
            log.info(f"Crawling target #{target_id}: {url}")
            resp = fetch(url, proxy=self.proxy)

            if resp["status"] == 0:
                log.error(f"Failed to fetch target #{target_id}")
                return

            links = clean_links(extract_links(resp["body"], resp["url"]))
            snap_id = self.db.save_snapshot(target_id, links)
            log.info(f"Target #{target_id}: snapshot #{snap_id} saved ({len(links)} links)")

            diff = self.db.diff_latest(target_id)
            if diff and (diff["added"] or diff["removed"]):
                log.info(
                    f"Target #{target_id}: {diff['added_count']} added, "
                    f"{diff['removed_count']} removed"
                )
                if self.discord_webhook:
                    try:
                        send_discord_diff(self.discord_webhook, url, diff)
                        log.info(f"Target #{target_id}: sent diff to Discord")
                    except Exception as e:
                        log.error(f"Target #{target_id}: Discord notification failed: {e}")
        except Exception as e:
            log.error(f"Target #{target_id} crawl failed: {e}")
