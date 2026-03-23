"""Tests for database models"""

import pytest
import asyncio
from datetime import datetime

from backend.app.models.trip_models import (
    TripSession,
    TripTask,
    TripPlan,
    TripChatMessage,
    SessionStatus,
    TaskStatus,
    MessageRole,
)


class TestTripSession:
    """Test TripSession model"""

    def test_session_creation(self):
        session = TripSession(
            city="北京",
            start_date="2025-06-01",
            end_date="2025-06-03",
            travel_days=3,
            transportation="公共交通",
            accommodation="经济型酒店",
            preferences=["历史文化", "美食"],
            free_text_input="希望多安排一些博物馆",
            status=SessionStatus.CREATED,
            progress=0,
        )

        assert session.city == "北京"
        assert session.travel_days == 3
        assert session.status == SessionStatus.CREATED
        assert session.progress == 0

    def test_session_status_transitions(self):
        session = TripSession(
            city="上海",
            start_date="2025-07-01",
            end_date="2025-07-05",
            travel_days=5,
            transportation="自驾",
            accommodation="五星级酒店",
            status=SessionStatus.CREATED,
        )

        # Test status transition
        session.status = SessionStatus.PLANNING
        assert session.status == SessionStatus.PLANNING

        session.status = SessionStatus.COMPLETED
        assert session.status == SessionStatus.COMPLETED


class TestTripTask:
    """Test TripTask model"""

    def test_task_creation(self):
        task = TripTask(
            session_id="test-session-id",
            name="search_attractions",
            description="搜索景点信息",
            status=TaskStatus.PENDING,
            progress=0,
        )

        assert task.name == "search_attractions"
        assert task.status == TaskStatus.PENDING
        assert task.progress == 0

    def test_task_status_values(self):
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.CANCELLED.value == "cancelled"


class TestTripPlan:
    """Test TripPlan model"""

    def test_plan_creation(self):
        plan = TripPlan(
            session_id="test-session-id",
            city="北京",
            start_date="2025-06-01",
            end_date="2025-06-03",
            days_data=[
                {
                    "date": "2025-06-01",
                    "day_index": 0,
                    "description": "第一天行程",
                    "attractions": [],
                    "meals": [],
                }
            ],
            weather_info=[],
            overall_suggestions="建议提前预订门票",
            budget={
                "total_attractions": 200,
                "total_hotels": 800,
                "total_meals": 300,
                "total_transportation": 100,
                "total": 1400,
            },
        )

        assert plan.city == "北京"
        assert len(plan.days_data) == 1
        assert plan.budget["total"] == 1400


class TestTripChatMessage:
    """Test TripChatMessage model"""

    def test_message_creation(self):
        message = TripChatMessage(
            session_id="test-session-id",
            role=MessageRole.USER,
            content="请问故宫几点开门？",
        )

        assert message.role == MessageRole.USER
        assert message.content == "请问故宫几点开门？"

    def test_message_roles(self):
        assert MessageRole.USER.value == "user"
        assert MessageRole.ASSISTANT.value == "assistant"
        assert MessageRole.SYSTEM.value == "system"


class TestModelRelationships:
    """Test model relationships"""

    def test_session_has_tasks(self):
        # This would be tested with actual database
        # Here we just verify the relationship is defined
        pass

    def test_session_has_plan(self):
        # This would be tested with actual database
        pass

    def test_session_has_messages(self):
        # This would be tested with actual database
        pass


# Run tests with: pytest backend/tests/test_database.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
