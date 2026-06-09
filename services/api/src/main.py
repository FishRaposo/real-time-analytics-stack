import time

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from shared_core.database import DatabaseManager
from shared_core.errors import BaseApplicationError, application_error_handler
from shared_core.health import check_health
from shared_core.logging import setup_logging
from shared_core.redis import RedisManager

from .config import AppConfig
from .persistence import FileEventStore
from .stream import event_buffer, ws_manager

config = AppConfig()
setup_logging(level=config.LOG_LEVEL, service_name=config.APP_NAME)

app = FastAPI(title=config.APP_NAME, version="0.1.0")
db_manager = DatabaseManager(config.DATABASE_URL)
redis_manager = RedisManager(config.REDIS_URL)
event_store = FileEventStore()

app.add_exception_handler(BaseApplicationError, application_error_handler)


class EventPayload(BaseModel):
    event_name: str
    user_id: str
    properties: dict = {}
    timestamp: float = 0.0


@app.post("/events")
def post_event(payload: EventPayload):
    ts = payload.timestamp or time.time()
    event = {
        "event_name": payload.event_name,
        "user_id": payload.user_id,
        "properties": payload.properties,
        "timestamp": ts,
    }
    event_buffer.push(event)
    event_store.append(event)
    return {"status": "event_ingested", "event": payload.event_name}


@app.websocket("/ws/live")
async def live_dashboard_ws(websocket: WebSocket):
    await websocket.accept()
    await ws_manager.add(websocket)
    try:
        while True:
            _ = await websocket.receive_text()
            aggregates = event_buffer.get_aggregates()
            await websocket.send_json({
                "live_users": aggregates["total_events"],
                "events_received": aggregates["total_events"],
                "unique_users": aggregates["unique_users"],
                "timestamp": time.time(),
            })
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.remove(websocket)


@app.get("/query/aggregates")
def query_aggregates():
    return event_buffer.get_aggregates()


@app.get("/query/recent")
def query_recent(limit: int = 100):
    return {"events": event_buffer.get_recent(limit)}


@app.get("/query/events/{event_name}")
def query_by_type(event_name: str):
    events = [e for e in event_buffer.events[-1000:] if e.get("event_name") == event_name]
    return {"event_name": event_name, "count": len(events), "events": events}


@app.get("/health")
def health_check():
    return check_health(db_manager, redis_manager, config.APP_NAME)
