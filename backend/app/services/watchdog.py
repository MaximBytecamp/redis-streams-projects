import asyncio

from app.config import settings
from app.domain import GROUPS
from app.redis_client import redis
from app.services.operations_log import add_log
from app.services.streams import finish_processing
from app.services.workers import dead_worker, get_worker, idle_worker, set_worker
from app.utils import short_id


async def run_watchdog() -> int:
    claimed = 0

    for group_key, group in GROUPS.items():
        group_name = group["redis_name"]
        pending = await redis.xpending_range(settings.stream_name, group_name, "-", "+", 10)
        if not pending:
            continue

        #pending = [
        #     {
        #         "message_id": "1681234567890-0",
        #         "consumer": "worker-1",
        #         "time_since_delivered": 5000,  # миллисекунд
        #         "times_delivered": 1, #сколько раз задача уже выдавалась на выполнение 
        #     },
        #     {
        #         "message_id": "1681234567891-0",
        #         "consumer": "worker-2",
        #         "time_since_delivered": 3000,
        #         "times_delivered": 1,
        #     },
        #     {
        #         "message_id": "1681234567892-0",
        #         "consumer": "worker-3",
        #         "time_since_delivered": 120000,  # 2 МИНУТЫ! — зависла
        #         "times_delivered": 1,
        #     },
        # ]

        target = pending[0]["message_id"]
        claimer = await idle_worker(group_key)

        if not claimer:
            dead = await dead_worker(group_key)
            if dead:
                claimer = dead[0]
                await set_worker(group_key, claimer, "idle", None)

        if not claimer:
            await add_log(f"XPENDING {group_name}: нет worker для XCLAIM", "pending")
            continue

        await redis.xclaim(settings.stream_name, group_name, claimer, min_idle_time=0, message_ids=[target])
        # Убеждаемся, что предыдущие stale-владельцы задачи очищены.
        # Если другой worker всё ещё держит pending_id == target, он уже потерял ownership.
        for worker in group["workers"]:
            if worker == claimer:
                continue
            worker_state = await get_worker(group_key, worker)
            if worker_state["pending_id"] == target:
                await set_worker(group_key, worker, "idle", None)
                
        await set_worker(group_key, claimer, "busy", target)
        await add_log(f"XCLAIM {group_name} {claimer} <- {short_id(target)}", "pending")
        asyncio.create_task(finish_processing(group_key, claimer, target, True))
        claimed += 1

    if claimed == 0:
        await add_log("XPENDING: зависших сообщений для claim нет", "info")

    return claimed
