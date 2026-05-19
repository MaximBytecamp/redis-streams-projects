from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.domain import LOG_KEY
from app.redis_client import redis
from app.services.operations_log import add_log
from app.services.streams import ensure_stream_lab


app = FastAPI(title="Redis Streams Lab", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.on_event("startup")
async def startup() -> None:
    await ensure_stream_lab()
    if not await redis.exists(LOG_KEY):
        await add_log("Лаборатория Redis Streams готова.", "info")
