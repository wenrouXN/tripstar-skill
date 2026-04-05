from importlib import import_module
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import sys
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_post_trip_plan_returns_session_id(monkeypatch):
    from backend.app.db.database import get_db

    mock_service = AsyncMock()
    mock_service.create_planning_session.return_value = SimpleNamespace(
        id="api-session-123"
    )
    mock_service.execute_planning = AsyncMock()

    fake_trip_service_module = ModuleType("backend.app.services.trip_service")
    setattr(fake_trip_service_module, "TripPlanningService", lambda db: mock_service)

    async def fake_plan_trip(request, db):
        raise AssertionError("sync planner route is out of scope for this test")

    setattr(fake_trip_service_module, "plan_trip", fake_plan_trip)

    fake_session_service_module = ModuleType("backend.app.services.session_service")
    setattr(fake_session_service_module, "SessionService", object)

    fake_chat_service_module = ModuleType("backend.app.services.chat_service")
    setattr(fake_chat_service_module, "ChatService", object)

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
            "/api/trip/plan",
            json={
                "city": "北京",
                "start_date": "2025-06-01",
                "end_date": "2025-06-03",
                "travel_days": 3,
                "transportation": "公共交通",
                "accommodation": "经济型酒店",
                "preferences": ["历史文化", "美食"],
                "free_text_input": "希望节奏轻松一些",
            },
        )

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "行程规划已开始，会话ID: api-session-123",
        "data": None,
        "graph_data": None,
        "session_id": "api-session-123",
    }
    mock_service.create_planning_session.assert_awaited_once()
    app.dependency_overrides.clear()
