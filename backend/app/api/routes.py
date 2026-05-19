from fastapi import APIRouter, HTTPException

from app.domain import GROUPS
from app.schemas import CommandResult
from app.services import streams
from app.services.watchdog import run_watchdog
from app.services.workers import crash_busy_worker

router = APIRouter(prefix="/api")


@router.get("/state")
async def state() -> dict:
    return await streams.state()


@router.post("/events", response_model=CommandResult)
async def create_event() -> CommandResult:
    entry_id = await streams.create_event()
    return CommandResult(message=f"Создано событие {entry_id}")


@router.post("/events/batch", response_model=CommandResult)
async def create_batch() -> CommandResult:
    await streams.create_batch()
    return CommandResult(message="Добавлено 5 событий")


@router.post("/groups/{group_key}/read", response_model=CommandResult)
async def read_group(group_key: str) -> CommandResult:
    if group_key not in GROUPS:
        raise HTTPException(status_code=404, detail="Unknown consumer group")
    ok, message = await streams.read_group(group_key)
    return CommandResult(ok=ok, message=message)


@router.post("/workers/crash", response_model=CommandResult)
async def crash_worker() -> CommandResult:
    ok, message = await crash_busy_worker()
    return CommandResult(ok=ok, message=message)


@router.post("/groups/{group_key}/crash", response_model=CommandResult)
async def crash_group_worker(group_key: str) -> CommandResult:
    if group_key not in GROUPS:
        raise HTTPException(status_code=404, detail="Unknown consumer group")
    ok, message = await crash_busy_worker(group_key)
    return CommandResult(ok=ok, message=message)


@router.post("/watchdog", response_model=CommandResult)
async def watchdog() -> CommandResult:
    claimed = await run_watchdog()
    if claimed == 0:
        return CommandResult(ok=False, message="Нечего claim")
    return CommandResult(message=f"Claimed: {claimed}")


@router.post("/replay/fraud", response_model=CommandResult)
async def replay_fraud() -> CommandResult:
    message = await streams.replay_group("fraud")
    return CommandResult(message=message)


@router.post("/replay/billing", response_model=CommandResult)
async def replay_billing() -> CommandResult:
    message = await streams.replay_group("billing")
    return CommandResult(message=message)


@router.post("/replay/{group_key}", response_model=CommandResult)
async def replay_group(group_key: str) -> CommandResult:
    if group_key not in GROUPS:
        raise HTTPException(status_code=404, detail="Unknown consumer group")
    message = await streams.replay_group(group_key)
    return CommandResult(message=message)


@router.post("/reset", response_model=CommandResult)
async def reset() -> CommandResult:
    await streams.reset_lab()
    return CommandResult(message="Состояние очищено")
