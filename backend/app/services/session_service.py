"""Session management service"""

from typing import Optional, List
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, delete
from sqlalchemy.orm import selectinload

from backend.app.models.trip_models import (
    TripSession,
    TripPlan,
    TripTask,
    TripChatMessage,
    SessionStatus,
)
from tripstar_skill.models.schemas import (
    TripRequest,
    TripPlan as TripPlanSchema,
    DayPlan,
    WeatherInfo,
    Budget,
    KnowledgeGraphData,
    GraphNode,
    GraphEdge,
    GraphCategory,
)


class SessionService:
    """Service for managing trip sessions"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_session(self, request: TripRequest) -> TripSession:
        """Create a new session from request"""
        session = TripSession(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            travel_days=request.travel_days,
            transportation=request.transportation,
            accommodation=request.accommodation,
            preferences=request.preferences or [],
            free_text_input=request.free_text_input or "",
            status=SessionStatus.CREATED,
            progress=0,
        )

        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)

        return session

    async def get_session(self, session_id: str) -> Optional[TripSession]:
        """Get session by ID"""
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id)
        )
        return result.scalar_one_or_none()

    async def get_session_with_details(self, session_id: str) -> Optional[TripSession]:
        """Get session with all related data"""
        result = await self.db.execute(
            select(TripSession)
            .where(TripSession.id == session_id)
            .options(
                selectinload(TripSession.plan),
                selectinload(TripSession.tasks),
                selectinload(TripSession.messages),
            )
        )
        return result.scalar_one_or_none()

    async def list_sessions(
        self,
        status: Optional[SessionStatus] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[TripSession]:
        """List sessions with optional filtering"""
        query = select(TripSession).order_by(desc(TripSession.created_at))

        if status:
            query = query.where(TripSession.status == status)

        query = query.limit(limit).offset(offset)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def update_session_status(
        self,
        session_id: str,
        status: SessionStatus,
        progress: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> Optional[TripSession]:
        """Update session status"""
        session = await self.get_session(session_id)
        if not session:
            return None

        session.status = status

        if progress is not None:
            session.progress = progress

        if error_message is not None:
            session.error_message = error_message

        await self.db.commit()
        await self.db.refresh(session)

        return session

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and all related data"""
        session = await self.get_session(session_id)
        if not session:
            return False

        await self.db.delete(session)
        await self.db.commit()

        return True

    async def cleanup_old_sessions(self, days: int = 30) -> int:
        """Clean up sessions older than specified days"""
        cutoff_date = datetime.utcnow() - timedelta(days=days)

        result = await self.db.execute(
            delete(TripSession).where(TripSession.created_at < cutoff_date)
        )
        await self.db.commit()

        return result.rowcount

    async def get_session_stats(self) -> dict:
        """Get session statistics"""
        from sqlalchemy import func

        # Total sessions
        total_result = await self.db.execute(select(func.count(TripSession.id)))
        total = total_result.scalar()

        # Sessions by status
        status_result = await self.db.execute(
            select(TripSession.status, func.count(TripSession.id)).group_by(
                TripSession.status
            )
        )
        by_status = {status.value: count for status, count in status_result.all()}

        # Recent sessions (last 24 hours)
        recent_cutoff = datetime.utcnow() - timedelta(hours=24)
        recent_result = await self.db.execute(
            select(func.count(TripSession.id)).where(
                TripSession.created_at >= recent_cutoff
            )
        )
        recent = recent_result.scalar()

        return {
            "total": total,
            "by_status": by_status,
            "recent_24h": recent,
        }

    async def to_dict(self, session: TripSession, include_plan: bool = False) -> dict:
        """Convert session to dictionary"""
        data = {
            "id": session.id,
            "created_at": session.created_at.isoformat()
            if session.created_at
            else None,
            "updated_at": session.updated_at.isoformat()
            if session.updated_at
            else None,
            "city": session.city,
            "start_date": session.start_date,
            "end_date": session.end_date,
            "travel_days": session.travel_days,
            "transportation": session.transportation,
            "accommodation": session.accommodation,
            "preferences": session.preferences or [],
            "free_text_input": session.free_text_input,
            "status": session.status.value,
            "progress": session.progress,
            "error_message": session.error_message,
            "extra_data": session.extra_data or {},
        }

        if include_plan and session.plan:
            data["plan"] = {
                "id": session.plan.id,
                "city": session.plan.city,
                "days_count": len(session.plan.days_data)
                if session.plan.days_data
                else 0,
            }

        return data

    async def to_result_payload(self, session: TripSession) -> dict:
        """Convert a session into the frontend-compatible result payload."""
        result = None
        graph_data = None

        if session.plan:
            result = TripPlanSchema(
                city=session.plan.city,
                start_date=session.plan.start_date,
                end_date=session.plan.end_date,
                days=[DayPlan.model_validate(day) for day in (session.plan.days_data or [])],
                weather_info=[
                    WeatherInfo.model_validate(item)
                    for item in (session.plan.weather_info or [])
                ],
                overall_suggestions=session.plan.overall_suggestions or "",
                budget=Budget.model_validate(session.plan.budget)
                if session.plan.budget
                else None,
            ).model_dump(mode="json")

            graph_data = KnowledgeGraphData(
                nodes=[GraphNode.model_validate(node) for node in (session.plan.graph_nodes or [])],
                edges=[GraphEdge.model_validate(edge) for edge in (session.plan.graph_edges or [])],
                categories=[
                    GraphCategory.model_validate(category)
                    for category in (session.plan.graph_categories or [])
                ],
            ).model_dump(mode="json")

        return {
            "session_id": session.id,
            "status": session.status.value,
            "result": result,
            "graph_data": graph_data,
            "error": session.error_message,
        }


class SessionNotFoundError(Exception):
    """Raised when session is not found"""

    pass


class SessionInvalidStateError(Exception):
    """Raised when session is in invalid state for operation"""

    pass
