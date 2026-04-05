from importlib import import_module
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
import sys
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.mark.asyncio
async def test_get_trip_session_returns_frontend_compatible_result_shape(monkeypatch):
    from backend.app.db.database import get_db

    plan = SimpleNamespace(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        days_data=[
            {
                "date": "2025-06-01",
                "day_index": 0,
                "description": "第一天",
                "transportation": "公共交通",
                "accommodation": "经济型酒店",
                "attractions": [],
                "meals": [],
            }
        ],
        weather_info=[],
        overall_suggestions="轻松节奏",
        budget={
            "total_attractions": 0,
            "total_hotels": 0,
            "total_meals": 0,
            "total_transportation": 0,
            "total": 0,
        },
        graph_nodes=[{"id": "n1", "name": "故宫", "category": 0, "symbolSize": 30}],
        graph_edges=[],
        graph_categories=[{"name": "景点"}],
    )
    session = SimpleNamespace(
        id="session-123",
        status=SimpleNamespace(value="completed"),
        progress=100,
        error_message=None,
        plan=plan,
    )

    class FakeSessionService:
        def __init__(self, db):
            self.db = db

        async def get_session_with_details(self, session_id):
            assert session_id == "session-123"
            return session

        async def to_result_payload(self, session_obj):
            assert session_obj is session
            return {
                "session_id": "session-123",
                "status": "completed",
                "result": {
                    "city": "北京",
                    "start_date": "2025-06-01",
                    "end_date": "2025-06-03",
                    "days": [
                        {
                            "date": "2025-06-01",
                            "day_index": 0,
                            "description": "第一天",
                            "transportation": "公共交通",
                            "accommodation": "经济型酒店",
                            "attractions": [],
                            "meals": [],
                        }
                    ],
                    "weather_info": [],
                    "overall_suggestions": "轻松节奏",
                    "budget": {
                        "total_attractions": 0,
                        "total_hotels": 0,
                        "total_meals": 0,
                        "total_transportation": 0,
                        "total": 0,
                    },
                },
                "graph_data": {
                    "nodes": [
                        {"id": "n1", "name": "故宫", "category": 0, "symbolSize": 30}
                    ],
                    "edges": [],
                    "categories": [{"name": "景点"}],
                },
                "error": None,
            }

    fake_trip_service_module = ModuleType("backend.app.services.trip_service")

    async def fake_plan_trip(request, db):
        raise AssertionError("planning route is out of scope for this test")

    setattr(fake_trip_service_module, "TripPlanningService", object)
    setattr(fake_trip_service_module, "plan_trip", fake_plan_trip)

    fake_session_service_module = ModuleType("backend.app.services.session_service")
    setattr(fake_session_service_module, "SessionService", FakeSessionService)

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
        response = await client.get("/api/trip/session-123")

    assert response.status_code == 200
    assert response.json() == {
        "session_id": "session-123",
        "status": "completed",
        "result": {
            "city": "北京",
            "start_date": "2025-06-01",
            "end_date": "2025-06-03",
            "days": [
                {
                    "date": "2025-06-01",
                    "day_index": 0,
                    "description": "第一天",
                    "transportation": "公共交通",
                    "accommodation": "经济型酒店",
                    "attractions": [],
                    "meals": [],
                }
            ],
            "weather_info": [],
            "overall_suggestions": "轻松节奏",
            "budget": {
                "total_attractions": 0,
                "total_hotels": 0,
                "total_meals": 0,
                "total_transportation": 0,
                "total": 0,
            },
        },
        "graph_data": {
            "nodes": [{"id": "n1", "name": "故宫", "category": 0, "symbolSize": 30}],
            "edges": [],
            "categories": [{"name": "景点"}],
        },
        "error": None,
    }
    app.dependency_overrides.clear()
