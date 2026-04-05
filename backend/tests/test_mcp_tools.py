import json
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_plan_trip_tool_returns_thin_handoff_payload(monkeypatch):
    from backend.app.mcp import tools as mcp_tools

    captured: dict = {}

    async def fake_submit(payload: dict) -> dict:
        captured["payload"] = payload
        return {
            "success": True,
            "message": "行程规划已开始，会话ID: session-123",
            "session_id": "session-123",
            "data": None,
        }

    def forbidden_planner_factory():
        raise AssertionError("planner should not be called directly")

    monkeypatch.setattr(
        mcp_tools,
        "_submit_oneshot_plan_request",
        fake_submit,
        raising=False,
    )
    monkeypatch.setitem(
        sys.modules,
        "tripstar_skill.agents.trip_planner_agent",
        SimpleNamespace(get_trip_planner_agent=forbidden_planner_factory),
    )

    result = await mcp_tools.plan_trip_tool(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        travel_days=3,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化", "美食"],
        free_text_input="希望节奏轻松一些",
    )

    assert captured["payload"] == {
        "city": "北京",
        "start_date": "2025-06-01",
        "end_date": "2025-06-03",
        "travel_days": 3,
        "transportation": "公共交通",
        "accommodation": "经济型酒店",
        "preferences": ["历史文化", "美食"],
        "free_text_input": "希望节奏轻松一些",
    }
    assert json.loads(result) == {
        "success": True,
        "message": "行程规划已开始，会话ID: session-123",
        "session_id": "session-123",
        "status_url": "/api/trip/session-123/status",
        "result_url": "/api/trip/session-123",
        "events_url": "/api/events/session-123",
    }
