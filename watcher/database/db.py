import sqlite3
from watcher.database.targets import TargetsMixin
from watcher.database.snapshots import SnapshotsMixin


class Database(TargetsMixin, SnapshotsMixin):
    def __init__(self, path: str = "watcher.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        self._migrate()

    def close(self):
        self.db.close()

    def _migrate(self):
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS targets (
                id          TEXT PRIMARY KEY,
                url         TEXT NOT NULL UNIQUE,
                frequency   TEXT NOT NULL DEFAULT '1h',
                active      INTEGER NOT NULL DEFAULT 1,
                created_at  TEXT NOT NULL DEFAULT (datetime('now')),
                last_run    TEXT
            );

            CREATE TABLE IF NOT EXISTS snapshots (
                id          TEXT PRIMARY KEY,
                target_id   TEXT NOT NULL REFERENCES targets(id) ON DELETE CASCADE,
                crawled_at  TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS snapshot_links (
                id          TEXT PRIMARY KEY,
                snapshot_id TEXT NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                url         TEXT NOT NULL,
                host        TEXT,
                path        TEXT,
                type        TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_snapshots_target ON snapshots(target_id);
            CREATE INDEX IF NOT EXISTS idx_snapshot_links_snapshot ON snapshot_links(snapshot_id);
        """)
