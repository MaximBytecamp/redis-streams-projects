import json
import random
from typing import Any

from app.domain import GROUPS, WORKER_KEY
from app.redis_client import redis
from app.services.operations_log import add_log
from app.utils import short_id


async def get_worker(group_key: str, worker: str) -> dict[str, Any]:
    raw = await redis.hget(WORKER_KEY, f"{group_key}:{worker}")
    if not raw:
        return {"state": "idle", "pending_id": None}
    return json.loads(raw)


async def set_worker(group_key: str, worker: str, state: str, pending_id: str | None) -> None:
    await redis.hset(
        WORKER_KEY,
        f"{group_key}:{worker}",
        json.dumps({"state": state, "pending_id": pending_id}),
    )


async def ensure_workers() -> None:
    for group_key, group in GROUPS.items():
        for worker in group["workers"]:
            field = f"{group_key}:{worker}"
            if not await redis.hexists(WORKER_KEY, field):
                await set_worker(group_key, worker, "idle", None)


async def idle_worker(group_key: str) -> str | None:
    for worker in GROUPS[group_key]["workers"]:
        state = await get_worker(group_key, worker)
        if state["state"] == "idle":
            return worker
    return None


async def dead_worker(group_key: str) -> tuple[str, str | None] | None:
    for worker in GROUPS[group_key]["workers"]:
        state = await get_worker(group_key, worker)
        if state["state"] == "dead":
            return worker, state["pending_id"]
    return None


async def crash_busy_worker(group_key_filter: str | None = None) -> tuple[bool, str]:
    busy = []
    for group_key, group in GROUPS.items():
        if group_key_filter and group_key != group_key_filter:
            continue
        for worker in group["workers"]:
            state = await get_worker(group_key, worker)
            if state["state"] == "busy":
                busy.append((group_key, worker, state["pending_id"]))

    if not busy:
        return False, "Нет busy workers"

    group_key, worker, entry_id = random.choice(busy)
    await set_worker(group_key, worker, "dead", entry_id)
    await add_log(f"kill -9 {worker}: {short_id(entry_id)} зависло в pending", "dead")
    return True, f"{worker} остановлен"
