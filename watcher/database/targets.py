import uuid
from datetime import datetime, timezone


class TargetsMixin:
    def add_target(self, url: str, frequency: str = "1h") -> dict:
        target_id = str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO targets (id, url, frequency) VALUES (?, ?, ?)",
            (target_id, url, frequency),
        )
        self.db.commit()
        return self.get_target(target_id)

    def get_target(self, target_id: str) -> dict | None:
        row = self.db.execute(
            "SELECT * FROM targets WHERE id = ?", (target_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_target_by_url(self, url: str) -> dict | None:
        row = self.db.execute("SELECT * FROM targets WHERE url = ?", (url,)).fetchone()
        return dict(row) if row else None

    def list_targets(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM targets ORDER BY created_at").fetchall()
        return [dict(r) for r in rows]

    def update_target(self, target_id: str, **kwargs) -> dict | None:
        allowed = {"url", "frequency", "active"}
        fields = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not fields:
            return self.get_target(target_id)
        sets = ", ".join(f"{k} = ?" for k in fields)
        vals = list(fields.values()) + [target_id]
        self.db.execute(f"UPDATE targets SET {sets} WHERE id = ?", vals)
        self.db.commit()
        return self.get_target(target_id)

    def delete_target(self, target_id: str):
        self.db.execute("DELETE FROM targets WHERE id = ?", (target_id,))
        self.db.commit()

    def update_last_run(self, target_id: str):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        self.db.execute(
            "UPDATE targets SET last_run = ? WHERE id = ?", (now, target_id)
        )
        self.db.commit()
