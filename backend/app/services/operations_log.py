import json
from datetime import datetime

from app.domain import LOG_KEY, MAX_LOG
from app.redis_client import redis


async def add_log(message: str, kind: str = "info") -> None:
    item = json.dumps(
        {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "kind": kind,
            "message": message,
        },
        ensure_ascii=False,
    )
    await redis.lpush(LOG_KEY, item)
    await redis.ltrim(LOG_KEY, 0, MAX_LOG - 1)


async def list_logs(limit: int = 40) -> list[dict]:
    return [json.loads(item) for item in await redis.lrange(LOG_KEY, 0, limit - 1)]
