"""SSE events API routes for progress streaming"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.database import get_db
from backend.app.services.session_service import SessionService
from backend.app.services.progress_service import get_progress_publisher


router = APIRouter(prefix="/events", tags=["events"])


@router.get("/{session_id}")
async def subscribe_to_progress(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Subscribe to progress events for a trip planning session.

    This endpoint uses Server-Sent Events (SSE) to stream progress updates
    in real-time. The client should handle the event stream appropriately.

    Example JavaScript:
    ```javascript
    const eventSource = new EventSource('/api/events/{session_id}');
    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log(`Progress: ${data.progress}% - ${data.message}`);
    };
    ```
    """
    # Verify session exists
    service = SessionService(db)
    session = await service.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Get progress publisher
    publisher = get_progress_publisher()

    # Create SSE response
    async def event_generator():
        async for event in publisher.event_generator(session_id, timeout=30.0):
            yield event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


@router.get("/{session_id}/latest")
async def get_latest_progress(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the latest progress for a session (non-streaming)"""
    service = SessionService(db)
    session = await service.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session.id,
        "progress": session.progress,
        "status": session.status.value,
        "message": session.error_message or "Processing...",
        "timestamp": session.updated_at.isoformat() if session.updated_at else None,
    }
