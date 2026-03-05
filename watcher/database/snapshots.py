import uuid
from datetime import datetime, timezone


class SnapshotsMixin:
    def save_snapshot(self, target_id: str, links: list[dict]) -> str:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        snap_id = str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO snapshots (id, target_id, crawled_at) VALUES (?, ?, ?)",
            (snap_id, target_id, now),
        )

        self.db.executemany(
            "INSERT INTO snapshot_links (id, snapshot_id, url, host, path, type) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    str(uuid.uuid4()),
                    snap_id,
                    l["url"],
                    l.get("host", ""),
                    l.get("path", ""),
                    l.get("type", ""),
                )
                for l in links
            ],
        )
        self.db.commit()
        self.update_last_run(target_id)
        return snap_id

    def get_latest_snapshot(self, target_id: str) -> dict | None:
        row = self.db.execute(
            "SELECT * FROM snapshots WHERE target_id = ? ORDER BY crawled_at DESC LIMIT 1",
            (target_id,),
        ).fetchone()
        if not row:
            return None
        snap = dict(row)
        snap["links"] = self._get_snapshot_links(snap["id"])
        return snap

    def get_previous_snapshot(self, target_id: str, before_id: str) -> dict | None:
        latest = self.db.execute(
            "SELECT crawled_at FROM snapshots WHERE id = ?", (before_id,)
        ).fetchone()
        if not latest:
            return None
        row = self.db.execute(
            "SELECT * FROM snapshots WHERE target_id = ? AND crawled_at < ? ORDER BY crawled_at DESC LIMIT 1",
            (target_id, latest["crawled_at"]),
        ).fetchone()
        if not row:
            return None
        snap = dict(row)
        snap["links"] = self._get_snapshot_links(snap["id"])
        return snap

    def list_snapshots(self, target_id: str, limit: int = 20) -> list[dict]:
        rows = self.db.execute(
            "SELECT id, target_id, crawled_at FROM snapshots WHERE target_id = ? ORDER BY crawled_at DESC LIMIT ?",
            (target_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def _get_snapshot_links(self, snapshot_id: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT url, host, path, type FROM snapshot_links WHERE snapshot_id = ?",
            (snapshot_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def diff_latest(self, target_id: str) -> dict | None:
        """Compare the two most recent snapshots. Returns added/removed links."""
        latest = self.get_latest_snapshot(target_id)
        if not latest:
            return None

        previous = self.get_previous_snapshot(target_id, latest["id"])
        if not previous:
            return None

        old_urls = {l["url"] for l in previous["links"]}
        new_urls = {l["url"] for l in latest["links"]}

        added = sorted(new_urls - old_urls)
        removed = sorted(old_urls - new_urls)

        return {
            "target_id": target_id,
            "previous_snapshot": previous["id"],
            "previous_date": previous["crawled_at"],
            "latest_snapshot": latest["id"],
            "latest_date": latest["crawled_at"],
            "added": added,
            "removed": removed,
            "added_count": len(added),
            "removed_count": len(removed),
        }
