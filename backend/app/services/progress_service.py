"""Progress publishing service with SSE support"""

import asyncio
import json
from typing import Dict, List, Callable, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class ProgressEvent:
    """Progress event data"""

    session_id: str
    progress: int  # 0-100
    message: str
    timestamp: str
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "progress": self.progress,
            "message": self.message,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }

    def to_sse(self) -> str:
        """Convert to SSE format"""
        return f"data: {json.dumps(self.to_dict(), ensure_ascii=False)}\n\n"


class ProgressPublisher:
    """Publisher for progress events"""

    def __init__(self):
        self._subscribers: Dict[str, List[asyncio.Queue]] = {}
        self._callbacks: Dict[str, List[Callable[[ProgressEvent], None]]] = {}

    async def publish(
        self,
        session_id: str,
        progress: int,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Publish a progress event"""
        event = ProgressEvent(
            session_id=session_id,
            progress=progress,
            message=message,
            timestamp=datetime.utcnow().isoformat(),
            metadata=metadata,
        )

        # Send to SSE subscribers
        if session_id in self._subscribers:
            for queue in self._subscribers[session_id]:
                try:
                    await queue.put(event)
                except Exception:
                    pass

        # Call registered callbacks
        if session_id in self._callbacks:
            for callback in self._callbacks[session_id]:
                try:
                    callback(event)
                except Exception:
                    pass

    def subscribe(self, session_id: str) -> asyncio.Queue:
        """Subscribe to progress events for a session"""
        if session_id not in self._subscribers:
            self._subscribers[session_id] = []

        queue = asyncio.Queue()
        self._subscribers[session_id].append(queue)
        return queue

    def unsubscribe(self, session_id: str, queue: asyncio.Queue):
        """Unsubscribe from progress events"""
        if session_id in self._subscribers:
            if queue in self._subscribers[session_id]:
                self._subscribers[session_id].remove(queue)

            if not self._subscribers[session_id]:
                del self._subscribers[session_id]

    def register_callback(
        self,
        session_id: str,
        callback: Callable[[ProgressEvent], None],
    ):
        """Register a callback for progress events"""
        if session_id not in self._callbacks:
            self._callbacks[session_id] = []

        self._callbacks[session_id].append(callback)

    def unregister_callback(
        self,
        session_id: str,
        callback: Callable[[ProgressEvent], None],
    ):
        """Unregister a callback"""
        if session_id in self._callbacks:
            if callback in self._callbacks[session_id]:
                self._callbacks[session_id].remove(callback)

            if not self._callbacks[session_id]:
                del self._callbacks[session_id]

    async def event_generator(
        self,
        session_id: str,
        timeout: Optional[float] = None,
    ):
        """Generate SSE events for a session"""
        queue = self.subscribe(session_id)

        try:
            while True:
                try:
                    event = await asyncio.wait_for(
                        queue.get(),
                        timeout=timeout,
                    )
                    yield event.to_sse()
                except asyncio.TimeoutError:
                    # Send keepalive
                    yield ":\n\n"
        finally:
            self.unsubscribe(session_id, queue)


# Global progress publisher instance
_progress_publisher: Optional[ProgressPublisher] = None


def get_progress_publisher() -> ProgressPublisher:
    """Get global progress publisher singleton"""
    global _progress_publisher
    if _progress_publisher is None:
        _progress_publisher = ProgressPublisher()
    return _progress_publisher


class ProgressTracker:
    """Helper class for tracking progress within a task"""

    def __init__(
        self,
        session_id: str,
        publisher: Optional[ProgressPublisher] = None,
        total_steps: int = 100,
    ):
        self.session_id = session_id
        self.publisher = publisher or get_progress_publisher()
        self.total_steps = total_steps
        self.current_step = 0
        self.current_progress = 0

    async def step(self, message: str, increment: int = 1):
        """Advance one step and publish progress"""
        self.current_step += increment
        self.current_progress = min(
            int((self.current_step / self.total_steps) * 100),
            100,
        )

        await self.publisher.publish(
            self.session_id,
            self.current_progress,
            message,
        )

    async def set_progress(self, progress: int, message: str):
        """Set specific progress value"""
        self.current_progress = max(0, min(100, progress))

        await self.publisher.publish(
            self.session_id,
            self.current_progress,
            message,
        )

    async def complete(self, message: str = "完成"):
        """Mark as complete"""
        await self.publisher.publish(
            self.session_id,
            100,
            message,
        )

    async def error(self, message: str):
        """Mark as error"""
        await self.publisher.publish(
            self.session_id,
            self.current_progress,
            f"错误: {message}",
            metadata={"error": True},
        )
