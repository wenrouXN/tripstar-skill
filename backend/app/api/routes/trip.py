"""Trip planning API routes"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from tripstar_skill.models.schemas import (
    TripRequest,
    TripPlanResponse,
    TripChatRequest,
    TripChatResponse,
)

from backend.app.db.database import get_db
from backend.app.services.trip_service import TripPlanningService, plan_trip
from backend.app.services.session_service import SessionService
from backend.app.services.chat_service import ChatService
from backend.app.services.progress_service import get_progress_publisher
from backend.app.models.trip_models import SessionStatus


router = APIRouter(prefix="/trip", tags=["trip"])


@router.post("/plan", response_model=TripPlanResponse)
async def create_trip_plan(
    request: TripRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new trip plan.

    This endpoint starts the trip planning process in the background
    and returns immediately with a session ID. Use the /events/{session_id}
    endpoint to track progress.
    """
    service = TripPlanningService(db)

    # Create session
    session = await service.create_planning_session(request)

    # Start planning in background
    background_tasks.add_task(service.execute_planning, session.id)

    return TripPlanResponse(
        success=True,
        message=f"行程规划已开始，会话ID: {session.id}",
        data=None,
        session_id=session.id,
    )


@router.post("/plan/sync", response_model=TripPlanResponse)
async def create_trip_plan_sync(
    request: TripRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new trip plan synchronously.

    This endpoint waits for the planning to complete before returning.
    May take 30-60 seconds to complete.
    """
    result = await plan_trip(request, db)
    return result


@router.get("/{session_id}")
async def get_trip_plan(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get trip plan by session ID"""
    service = SessionService(db)
    session = await service.get_session_with_details(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return await service.to_result_payload(session)


@router.get("/{session_id}/status")
async def get_trip_status(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get trip planning status"""
    service = SessionService(db)
    session = await service.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session.id,
        "status": session.status.value,
        "progress": session.progress,
        "error_message": session.error_message,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
    }


@router.post("/{session_id}/chat", response_model=TripChatResponse)
async def chat_about_trip(
    session_id: str,
    request: TripChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Chat about a trip plan.

    Ask questions about the planned itinerary, attractions,
    hotels, restaurants, etc.
    """
    service = ChatService(db)
    result = await service.send_message(session_id, request.message)

    return TripChatResponse(
        success=result["success"],
        reply=result["reply"],
    )


@router.get("/{session_id}/chat/history")
async def get_chat_history(
    session_id: str,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """Get chat history for a trip session"""
    service = ChatService(db)
    messages = await service.get_chat_history(session_id, limit, offset)

    return {
        "success": True,
        "messages": [service.message_to_dict(msg) for msg in messages],
        "total": len(messages),
    }


@router.delete("/{session_id}/chat")
async def clear_chat_history(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Clear chat history for a trip session"""
    service = ChatService(db)
    success = await service.clear_chat_history(session_id)

    return {"success": success}


@router.post("/{session_id}/weather")
async def inject_weather_data(
    session_id: str,
    weather_data: dict,
    db: AsyncSession = Depends(get_db),
):
    """
    Inject weather data from external source (e.g., Agent).

    This allows an Agent to fetch weather data using alternative methods
    (e.g., direct REST API call) and inject it into the planning process
    when the internal MCP weather query fails.

    Args:
        session_id: The trip planning session ID
        weather_data: List of weather data with format:
            [
                {
                    "date": "2026-03-24",
                    "day_weather": "晴",
                    "night_weather": "多云",
                    "day_temp": 22,
                    "night_temp": 12,
                    "wind_direction": "北",
                    "wind_power": "1-3"
                }
            ]
    """
    from backend.app.services.trip_service import TripPlanningService

    service = TripPlanningService(db)

    # Store weather data in session
    success = await service.store_weather_data(
        session_id, weather_data.get("weather_data", [])
    )

    if not success:
        raise HTTPException(
            status_code=404, detail="Session not found or planning already completed"
        )

    return {
        "success": True,
        "message": f"Weather data injected for session {session_id}",
        "days_injected": len(weather_data.get("weather_data", [])),
    }


@router.get("/")
async def list_sessions(
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List all trip planning sessions"""
    service = SessionService(db)

    session_status = None
    if status:
        try:
            session_status = SessionStatus(status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

    sessions = await service.list_sessions(session_status, limit, offset)

    return {
        "sessions": [await service.to_dict(s) for s in sessions],
        "total": len(sessions),
        "limit": limit,
        "offset": offset,
    }


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a trip planning session"""
    service = SessionService(db)
    success = await service.delete_session(session_id)

    if not success:
        raise HTTPException(status_code=404, detail="Session not found")

    return {"success": True, "message": "Session deleted"}


@router.get("/stats/overview")
async def get_session_stats(
    db: AsyncSession = Depends(get_db),
):
    """Get session statistics"""
    service = SessionService(db)
    stats = await service.get_session_stats()

    return stats
