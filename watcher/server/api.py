from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from watcher.database import Database
from watcher.server.scheduler import Scheduler

app = FastAPI(title="Watcher", version="0.1.0")
db: Database = None
scheduler: Scheduler = None
api_key: str | None = None


def init(database: Database, sched: Scheduler, key: str | None = None):
    global db, scheduler, api_key
    db = database
    scheduler = sched
    api_key = key


@app.middleware("http")
async def check_api_key(request: Request, call_next):
    if api_key and request.url.path != "/health":
        provided = request.headers.get("X-API-Key")
        if provided != api_key:
            return JSONResponse(status_code=401, content={"detail": "invalid api key"})
    return await call_next(request)


# --- Request models ---


class AddTarget(BaseModel):
    url: str
    frequency: str = "1h"


class UpdateTarget(BaseModel):
    url: str | None = None
    frequency: str | None = None
    active: bool | None = None


# --- Routes ---


@app.get("/health")
def health():
    return {"status": "ok", "active_jobs": scheduler.active_jobs()}


@app.get("/api/targets")
def list_targets():
    return db.list_targets()


@app.post("/api/target", status_code=201)
def add_target(body: AddTarget):
    existing = db.get_target_by_url(body.url)
    if existing:
        raise HTTPException(409, "target already exists")
    target = db.add_target(body.url, body.frequency)
    scheduler.schedule(target["id"], immediate=True)
    return target


@app.put("/api/target/{target_id}")
def update_target(target_id: str, body: UpdateTarget):
    target = db.get_target(target_id)
    if not target:
        raise HTTPException(404, "target not found")
    kwargs = {}
    if body.url is not None:
        kwargs["url"] = body.url
    if body.frequency is not None:
        kwargs["frequency"] = body.frequency
    if body.active is not None:
        kwargs["active"] = int(body.active)
    updated = db.update_target(target_id, **kwargs)
    if body.frequency is not None or body.active is not None:
        if updated["active"]:
            scheduler.schedule(target_id)
        else:
            scheduler.remove(target_id)
    return updated
