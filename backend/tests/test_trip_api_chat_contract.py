from importlib import import_module
from types import ModuleType
from unittest.mock import AsyncMock

import pytest
import sys
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_post_trip_chat_accepts_message_only_body(monkeypatch):
    from backend.app.db.database import get_db

    mock_chat_service = AsyncMock()
    mock_chat_service.send_message.return_value = {
        "success": True,
        "reply": "当然可以，我来帮你看看这一天的安排。",
    }

    fake_trip_service_module = ModuleType("backend.app.services.trip_service")

    async def fake_plan_trip(request, db):
        raise AssertionError("planning route is out of scope for this test")

    setattr(fake_trip_service_module, "TripPlanningService", object)
    setattr(fake_trip_service_module, "plan_trip", fake_plan_trip)

    fake_session_service_module = ModuleType("backend.app.services.session_service")
    setattr(fake_session_service_module, "SessionService", object)

    fake_chat_service_module = ModuleType("backend.app.services.chat_service")
    setattr(fake_chat_service_module, "ChatService", lambda db: mock_chat_service)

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
        response = await client.post(
            "/api/trip/session-123/chat",
            json={"message": "帮我看看第一天适合几点出发？"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "reply": "当然可以，我来帮你看看这一天的安排。",
    }
    mock_chat_service.send_message.assert_awaited_once_with(
        "session-123", "帮我看看第一天适合几点出发？"
    )
    app.dependency_overrides.clear()
