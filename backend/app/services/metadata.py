import json
from typing import Any

from app.domain import META_KEY
from app.redis_client import redis

async def get_meta(entry_id: str) -> dict[str, Any]:
    raw = await redis.hget(META_KEY, entry_id)
    return json.loads(raw) if raw else {}


async def set_meta(entry_id: str, patch: dict[str, Any]) -> None:
    meta = await get_meta(entry_id)
    meta.update(patch)
    await redis.hset(META_KEY, entry_id, json.dumps(meta, ensure_ascii=False))


async def reset_group_meta(group_key: str) -> None:
    for entry_id in await redis.hkeys(META_KEY):
        meta = await get_meta(entry_id)
        meta[f"{group_key}_ack"] = False
        meta[f"{group_key}_pending"] = False
        await redis.hset(META_KEY, entry_id, json.dumps(meta, ensure_ascii=False))



