from importlib import import_module
from pathlib import Path
from types import ModuleType

import pytest
import sys
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.mark.asyncio
async def test_get_trip_chat_history_returns_success_flag(monkeypatch):
    from backend.app.db.database import get_db

    class FakeChatService:
        def __init__(self, db):
            self.db = db

        async def get_chat_history(self, session_id, limit, offset):
            assert session_id == "session-123"
            assert limit == 50
            assert offset == 0
            return [
                type(
                    "Msg",
                    (),
                    {
                        "id": "msg-1",
                        "role": type("Role", (), {"value": "assistant"})(),
                        "content": "你好",
                        "created_at": None,
                        "message_metadata": {"source": "test"},
                    },
                )()
            ]

        def message_to_dict(self, msg):
            return {
                "id": msg.id,
                "role": msg.role.value,
                "content": msg.content,
                "created_at": None,
                "metadata": msg.message_metadata,
            }

    fake_trip_service_module = ModuleType("backend.app.services.trip_service")

    async def fake_plan_trip(request, db):
        raise AssertionError("planning route is out of scope for this test")

    setattr(fake_trip_service_module, "TripPlanningService", object)
    setattr(fake_trip_service_module, "plan_trip", fake_plan_trip)

    fake_session_service_module = ModuleType("backend.app.services.session_service")
    setattr(fake_session_service_module, "SessionService", object)

    fake_chat_service_module = ModuleType("backend.app.services.chat_service")
    setattr(fake_chat_service_module, "ChatService", FakeChatService)

    fake_progress_service_module = ModuleType("backend.app.services.progress_service")
    setattr(fake_progress_service_module, "get_progress_publisher", lambda: None)

    fake_models_module = ModuleType("backend.app.models.trip_models")
    setattr(fake_models_module, "SessionStatus", str)

    monkeypatch.setitem(
        sys.modules, "backend.app.services.trip_service", fake_trip_service_module
    )
    monkeypatch.setitem(
        sys.modules,
        "backend.app.services.session_service",
        fake_session_service_module,
    )
    monkeypatch.setitem(
        sys.modules, "backend.app.services.chat_service", fake_chat_service_module
    )
    monkeypatch.setitem(
        sys.modules,
        "backend.app.services.progress_service",
        fake_progress_service_module,
    )
    monkeypatch.setitem(
        sys.modules, "backend.app.models.trip_models", fake_models_module
    )

    sys.modules.pop("backend.app.api.routes.trip", None)
    trip_routes = import_module("backend.app.api.routes.trip")

    app = FastAPI()
    api_router = APIRouter(prefix="/api")
    api_router.include_router(trip_routes.router)
    app.include_router(api_router)

    async def fake_db():
        yield object()

    app.dependency_overrides[get_db] = fake_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/trip/session-123/chat/history")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "messages": [
            {
                "id": "msg-1",
                "role": "assistant",
                "content": "你好",
                "created_at": None,
                "metadata": {"source": "test"},
            }
        ],
        "total": 1,
    }
    app.dependency_overrides.clear()
