"""Tests for backend services"""

import pytest
import asyncio
from datetime import datetime

from backend.app.services.session_service import SessionService
from backend.app.services.progress_service import ProgressPublisher, ProgressEvent
from backend.app.services.chat_service import ChatService
from backend.app.models.trip_models import SessionStatus, TaskStatus, MessageRole


# Mock database session for testing
class MockAsyncSession:
    """Mock async session for testing"""

    def __init__(self):
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self.added = []

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True

    async def close(self):
        self.closed = True

    def add(self, obj):
        self.added.append(obj)

    async def refresh(self, obj):
        pass


class TestProgressPublisher:
    """Test progress publisher"""

    @pytest.mark.asyncio
    async def test_publish_event(self):
        publisher = ProgressPublisher()

        # Subscribe to events
        queue = publisher.subscribe("test_session")

        # Publish event
        await publisher.publish("test_session", 50, "Test message")

        # Get event from queue
        event = await queue.get()

        assert event.session_id == "test_session"
        assert event.progress == 50
        assert event.message == "Test message"
        assert event.timestamp is not None

    @pytest.mark.asyncio
    async def test_multiple_subscribers(self):
        publisher = ProgressPublisher()

        queue1 = publisher.subscribe("test_session")
        queue2 = publisher.subscribe("test_session")

        await publisher.publish("test_session", 75, "Progress update")

        event1 = await queue1.get()
        event2 = await queue2.get()

        assert event1.progress == 75
        assert event2.progress == 75

    @pytest.mark.asyncio
    async def test_unsubscribe(self):
        publisher = ProgressPublisher()

        queue = publisher.subscribe("test_session")
        publisher.unsubscribe("test_session", queue)

        # Should not raise error
        await publisher.publish("test_session", 100, "Complete")


class TestProgressTracker:
    """Test progress tracker"""

    @pytest.mark.asyncio
    async def test_progress_tracking(self):
        publisher = ProgressPublisher()
        tracker = ProgressTracker("test_session", publisher, total_steps=10)

        events = []
        queue = publisher.subscribe("test_session")

        # Track steps
        await tracker.step("Step 1")
        await tracker.step("Step 2")

        # Get events
        event1 = await queue.get()
        event2 = await queue.get()

        assert event1.progress == 10  # 1/10 * 100
        assert event2.progress == 20  # 2/10 * 100

    @pytest.mark.asyncio
    async def test_set_progress(self):
        publisher = ProgressPublisher()
        tracker = ProgressTracker("test_session", publisher)

        queue = publisher.subscribe("test_session")

        await tracker.set_progress(50, "Halfway")

        event = await queue.get()
        assert event.progress == 50
        assert event.message == "Halfway"

    @pytest.mark.asyncio
    async def test_complete(self):
        publisher = ProgressPublisher()
        tracker = ProgressTracker("test_session", publisher)

        queue = publisher.subscribe("test_session")

        await tracker.complete()

        event = await queue.get()
        assert event.progress == 100


# Import ProgressTracker for tests
from backend.app.services.progress_service import ProgressTracker


class TestSessionService:
    """Test session service"""

    def test_session_creation(self):
        # This is a basic test structure
        # In real tests, you'd use a proper test database
        pass


class TestChatService:
    """Test chat service"""

    def test_chat_service_creation(self):
        # Basic test structure
        pass


# Run tests with: pytest backend/tests/test_services.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
