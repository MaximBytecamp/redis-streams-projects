import asyncio
import random
import time
from typing import Any

from redis.exceptions import ResponseError

from app.config import settings
from app.domain import AMOUNTS, CURRENCIES, GROUPS, MERCHANTS, LOG_KEY, META_KEY, WORKER_KEY
from app.redis_client import redis
from app.services.metadata import get_meta, reset_group_meta, set_meta
from app.services.operations_log import add_log, list_logs
from app.services.workers import ensure_workers, get_worker, idle_worker, set_worker
from app.utils import short_id

async def finish_processing(group_key: str, worker: str, entry_id: str, succeeds: bool) -> None:
    await asyncio.sleep(random.uniform(1.8, 2.8))
    current = await get_worker(group_key, worker)
    if current["pending_id"] != entry_id or current["state"] != "busy":
        return

    group_name = GROUPS[group_key]["redis_name"]
    await set_worker(group_key, worker, "idle", None)

    if succeeds:
        await redis.xack(settings.stream_name, group_name, entry_id)
        await set_meta(entry_id, {f"{group_key}_ack": True, f"{group_key}_pending": False})
        await add_log(f"XACK {group_name} {short_id(entry_id)}", "xack")
    else:
        await set_meta(entry_id, {f"{group_key}_pending": True})
        await add_log(f"{worker}: ошибка на {short_id(entry_id)} - осталось в PEL", "pending")


async def ensure_stream_lab() -> None:
    for group in GROUPS.values():
        try:
            await redis.xgroup_create(
                settings.stream_name,
                group["redis_name"],
                id="0",
                mkstream=True,
            )
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    await ensure_workers()


async def create_event() -> str:
    await ensure_stream_lab()
    event = {
        "amount": random.choice(AMOUNTS),
        "currency": random.choice(CURRENCIES),
        "user_id": random.randint(1000, 9999),
        "merchant": random.choice(MERCHANTS),
        "created_at": str(int(time.time())),
    }
    entry_id = await redis.xadd(settings.stream_name, event, maxlen=200, approximate=True)
    await set_meta(entry_id, {"billing_ack": False, "fraud_ack": False})
    await add_log(
        f"XADD {settings.stream_name} {short_id(entry_id)} amount={event['amount']} {event['currency']}",
        "xadd",
    )
    return entry_id


async def create_batch(size: int = 5) -> None:
    for _ in range(size):
        await create_event()


async def read_group(group_key: str) -> tuple[bool, str]:
    await ensure_stream_lab()
    worker = await idle_worker(group_key)
    if not worker:
        return False, "Нет idle workers"

    group_name = GROUPS[group_key]["redis_name"]
    response = await redis.xreadgroup(
        group_name,
        worker,
        {settings.stream_name: ">"},
        count=1,
        block=1,
    )
    if not response or not response[0][1]:
        await add_log(f"{group_name}: новых сообщений нет", "info")
        return False, "Новых сообщений нет"

    entry_id = response[0][1][0][0]
    await set_worker(group_key, worker, "busy", entry_id)
    await set_meta(entry_id, {f"{group_key}_pending": True})
    await add_log(f"XREADGROUP GROUP {group_name} {worker} -> {short_id(entry_id)}", "read")
    asyncio.create_task(finish_processing(group_key, worker, entry_id, random.random() > 0.25))
    return True, f"{worker} читает {entry_id}"

    #     [
    #     (
    #         "payments",
    #         [
    #             (
    #                 "1681234567890-0",
    #                 {
    #                     "amount": "100",
    #                     "currency": "USD",
    #                     "user_id": "1234",
    #                     "merchant": "shop",
    #                     "created_at": "1681234567",
    #                 },
    #             ),
    #         ],
    #     ),
    # ]


    
async def replay_group(group_key: str) -> str:
    await ensure_stream_lab()
    group = GROUPS[group_key]
    await redis.xgroup_setid(settings.stream_name, group["redis_name"], "0")

    for worker in group["workers"]:
        await set_worker(group_key, worker, "idle", None)

    await reset_group_meta(group_key)
    await add_log(f"XGROUP SETID {settings.stream_name} {group['redis_name']} 0 - replay {group_key}", "replay")
    return f"{group['redis_name']} перемотана на начало"


async def state() -> dict[str, Any]:
    await ensure_stream_lab()
    entries = await redis.xrevrange(settings.stream_name, count=30)
    normalized_entries = []
    for entry_id, fields in entries:
        meta = await get_meta(entry_id)
        billing_ack = bool(meta.get("billing_ack"))
        fraud_ack = bool(meta.get("fraud_ack"))
        pending_groups = [
            key for key in GROUPS if meta.get(f"{key}_pending") and not meta.get(f"{key}_ack")
        ]
        normalized_entries.append(
            {
                "id": entry_id,
                "amount": int(fields.get("amount", 0)),
                "currency": fields.get("currency", "RUB"),
                "userId": fields.get("user_id", "0"),
                "merchant": fields.get("merchant", "market"),
                "billingAck": billing_ack,
                "fraudAck": fraud_ack,
                "acked": billing_ack and fraud_ack,
                "pendingGroups": pending_groups,
            }
        )

    group_cards = []
    for group_key, group in GROUPS.items():
        pending_summary = await redis.xpending(settings.stream_name, group["redis_name"])
        workers = []
        for worker in group["workers"]:
            worker_state = await get_worker(group_key, worker)
            workers.append(
                {
                    "name": worker,
                    "state": worker_state["state"],
                    "pendingId": worker_state["pending_id"],
                }
            )
        group_cards.append(
            {
                "key": group_key,
                "name": group["redis_name"],
                "label": group["label"],
                "pending": pending_summary["pending"],
                "lastDeliveredId": pending_summary.get("max") or "0-0",
                "workers": workers,
            }
        )

    acked = sum(1 for entry in normalized_entries if entry["acked"])
    return {
        "stream": settings.stream_name,
        "entries": normalized_entries,
        "groups": group_cards,
        "stats": {
            "total": await redis.xlen(settings.stream_name),
            "acked": acked,
            "pending": sum(group["pending"] for group in group_cards),
            "dead": sum(1 for group in group_cards for worker in group["workers"] if worker["state"] == "dead"),
        },
        "logs": await list_logs(),
    }


async def reset_lab() -> None:
    await redis.delete(settings.stream_name, WORKER_KEY, META_KEY, LOG_KEY)
    await ensure_stream_lab()
    await add_log("Лаборатория очищена.", "info")




    