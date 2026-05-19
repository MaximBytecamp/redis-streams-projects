# Redis Streams Lab

Интерактивный учебный проект по Redis Streams: frontend показывает stream, consumer groups, workers, pending list и replay, а backend выполняет реальные команды Redis Streams.

## Что внутри

- `backend/` - FastAPI API поверх Redis Streams.
- `frontend/` - React + Vite интерфейс.
- `docker-compose.yml` - локальный Redis.

## Backend-архитектура

- `backend/app/main.py` - создание FastAPI app, CORS, startup.
- `backend/app/api/routes.py` - HTTP endpoints.
- `backend/app/services/streams.py` - `XADD`, `XREADGROUP`, `XACK`, replay через `XGROUP SETID`, сбор state.
- `backend/app/services/watchdog.py` - `XPENDING` + `XCLAIM` для зависших сообщений.
- `backend/app/services/workers.py` - состояние workers и имитация падения.
- `backend/app/services/metadata.py` - учебная meta-информация по ACK/pending для UI.
- `backend/app/services/operations_log.py` - лог команд для терминала во frontend.
- `backend/app/domain.py` - consumer groups, workers и Redis keys.
- `backend/app/redis_client.py` - Redis connection.

## Быстрый старт

```bash
docker compose up -d redis
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Во втором терминале:

```bash
cd frontend
npm install
npm run dev
```

Откройте `http://localhost:5173`.

## API

- `GET /api/state` - текущее состояние stream/groups/workers.
- `POST /api/events` - `XADD` одного события.
- `POST /api/events/batch` - пачка событий.
- `POST /api/groups/{group}/read` - `XREADGROUP`.
- `POST /api/groups/{group}/crash` - уронить busy worker в конкретной group.
- `POST /api/workers/crash` - имитация падения busy worker.
- `POST /api/watchdog` - `XPENDING` + `XCLAIM` + `XACK`.
- `POST /api/replay/billing` - перемотка billing group через `XGROUP SETID`.
- `POST /api/replay/fraud` - перемотка fraud group через `XGROUP SETID`.
- `POST /api/replay/{group}` - универсальная перемотка group.
- `POST /api/reset` - очистка лаборатории.
