"""Trip planning service - core planning logic"""

import json
import asyncio
from typing import Optional, Dict, Any, List, Callable
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from tripstar_skill.models.schemas import (
    TripRequest,
    TripPlan as TripPlanSchema,
    TripPlanResponse,
    KnowledgeGraphData,
)
from tripstar_skill.agents.trip_planner_agent import get_trip_planner_agent
from tripstar_skill.services.knowledge_graph_service import build_knowledge_graph

from backend.app.models.trip_models import (
    TripSession,
    TripTask,
    TripPlan,
    SessionStatus,
    TaskStatus,
)
from backend.app.services.progress_service import ProgressPublisher


class TripPlanningService:
    """Service for managing trip planning operations"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.planner = get_trip_planner_agent()
        self.progress_publisher = ProgressPublisher()

    async def create_planning_session(self, request: TripRequest) -> TripSession:
        """Create a new trip planning session"""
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

    async def create_planning_tasks(self, session_id: str) -> List[TripTask]:
        """Create tasks for the planning workflow"""
        tasks = [
            TripTask(
                session_id=session_id,
                name="search_attractions",
                description="搜索景点信息",
                status=TaskStatus.PENDING,
                progress=0,
            ),
            TripTask(
                session_id=session_id,
                name="query_weather",
                description="查询天气信息",
                status=TaskStatus.PENDING,
                progress=0,
            ),
            TripTask(
                session_id=session_id,
                name="search_hotels",
                description="搜索酒店信息",
                status=TaskStatus.PENDING,
                progress=0,
            ),
            TripTask(
                session_id=session_id,
                name="generate_plan",
                description="生成行程计划",
                status=TaskStatus.PENDING,
                progress=0,
            ),
            TripTask(
                session_id=session_id,
                name="generate_graph",
                description="生成知识图谱",
                status=TaskStatus.PENDING,
                progress=0,
            ),
        ]

        for task in tasks:
            self.db.add(task)

        await self.db.commit()

        # Refresh all tasks to get their IDs
        for task in tasks:
            await self.db.refresh(task)

        return tasks

    async def execute_planning(
        self,
        session_id: str,
        progress_callback: Optional[Callable[[str, int, str], None]] = None,
    ) -> TripPlanResponse:
        """
        Execute the full planning workflow.

        Supports external weather data injection via store_weather_data().
        """

        # Get session
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id)
        )
        session = result.scalar_one_or_none()

        if not session:
            return TripPlanResponse(
                success=False,
                message=f"Session {session_id} not found",
            )

        # Update session status
        session.status = SessionStatus.PLANNING
        await self.db.commit()

        # Create tasks
        tasks = await self.create_planning_tasks(session_id)
        task_map = {task.name: task for task in tasks}

        try:
            # Build request
            request = TripRequest(
                city=session.city,
                start_date=session.start_date,
                end_date=session.end_date,
                travel_days=session.travel_days,
                transportation=session.transportation,
                accommodation=session.accommodation,
                preferences=session.preferences or [],
                free_text_input=session.free_text_input or "",
            )

            # Check if weather data was injected by Agent
            injected_weather = await self.get_injected_weather(session_id)
            if injected_weather:
                print(
                    f"✅ Using Agent-injected weather data: {len(injected_weather)} days"
                )
                # Store in request for planner to use
                request.injected_weather = injected_weather

            # Publish initial progress
            await self._publish_progress(
                session_id, 0, "开始规划行程...", progress_callback
            )

            # Execute planning with progress tracking
            trip_plan = await self._execute_with_progress(
                request, session_id, task_map, progress_callback
            )

            # Generate knowledge graph
            await self._update_task_status(
                task_map["generate_graph"], TaskStatus.RUNNING, 0
            )
            await self._publish_progress(
                session_id, 85, "生成知识图谱...", progress_callback
            )

            graph_data = build_knowledge_graph(trip_plan)

            await self._update_task_status(
                task_map["generate_graph"],
                TaskStatus.COMPLETED,
                100,
                result_data={
                    "nodes_count": len(graph_data.nodes),
                    "edges_count": len(graph_data.edges),
                },
            )

            # Save plan to database
            await self._save_plan(session_id, trip_plan, graph_data)

            # Update session status
            session.status = SessionStatus.COMPLETED
            session.progress = 100
            await self.db.commit()

            await self._publish_progress(
                session_id, 100, "行程规划完成!", progress_callback
            )

            return TripPlanResponse(
                success=True,
                message="行程规划成功",
                data=trip_plan,
                graph_data=graph_data,
            )

        except Exception as e:
            # Check if it's a weather-related error
            error_msg = str(e)
            if "weather" in error_msg.lower() or "forecast" in error_msg.lower():
                # Weather error - mark task as failed but continue
                await self._update_task_status(
                    task_map["query_weather"],
                    TaskStatus.FAILED,
                    0,
                    error_message=error_msg,
                )
                await self._publish_progress(
                    session_id,
                    session.progress,
                    f"天气查询失败: {error_msg}. 等待Agent注入天气数据...",
                    progress_callback,
                )

                # Don't fail the whole planning, wait for Agent to inject weather
                session.status = SessionStatus.WAITING_FOR_WEATHER
                session.error_message = "Weather query failed. Waiting for Agent to inject weather data via /api/trip/{session_id}/weather"
                await self.db.commit()

                return TripPlanResponse(
                    success=False,
                    message=f"天气查询失败，等待Agent注入天气数据: {error_msg}",
                    data=None,
                )
            else:
                # Other error - fail the planning
                session.status = SessionStatus.FAILED
                session.error_message = error_msg
                await self.db.commit()

                await self._publish_progress(
                    session_id,
                    session.progress,
                    f"规划失败: {error_msg}",
                    progress_callback,
                )

                return TripPlanResponse(
                    success=False,
                    message=f"行程规划失败: {error_msg}",
                )
        session = result.scalar_one_or_none()

        if not session:
            return TripPlanResponse(
                success=False,
                message=f"Session {session_id} not found",
            )

        # Update session status
        session.status = SessionStatus.PLANNING
        await self.db.commit()

        # Create tasks
        tasks = await self.create_planning_tasks(session_id)
        task_map = {task.name: task for task in tasks}

        try:
            # Build request
            request = TripRequest(
                city=session.city,
                start_date=session.start_date,
                end_date=session.end_date,
                travel_days=session.travel_days,
                transportation=session.transportation,
                accommodation=session.accommodation,
                preferences=session.preferences or [],
                free_text_input=session.free_text_input or "",
            )

            # Publish initial progress
            await self._publish_progress(
                session_id, 0, "开始规划行程...", progress_callback
            )

            # Execute planning with progress tracking
            trip_plan = await self._execute_with_progress(
                request, session_id, task_map, progress_callback
            )

            # Generate knowledge graph
            await self._update_task_status(
                task_map["generate_graph"], TaskStatus.RUNNING, 0
            )
            await self._publish_progress(
                session_id, 85, "生成知识图谱...", progress_callback
            )

            graph_data = build_knowledge_graph(trip_plan)

            await self._update_task_status(
                task_map["generate_graph"],
                TaskStatus.COMPLETED,
                100,
                result_data={
                    "nodes_count": len(graph_data.nodes),
                    "edges_count": len(graph_data.edges),
                },
            )

            # Save plan to database
            await self._save_plan(session_id, trip_plan, graph_data)

            # Update session status
            session.status = SessionStatus.COMPLETED
            session.progress = 100
            await self.db.commit()

            await self._publish_progress(
                session_id, 100, "行程规划完成!", progress_callback
            )

            return TripPlanResponse(
                success=True,
                message="行程规划成功",
                data=trip_plan,
                graph_data=graph_data,
            )

        except Exception as e:
            # Update session with error
            session.status = SessionStatus.FAILED
            session.error_message = str(e)
            await self.db.commit()

            await self._publish_progress(
                session_id, session.progress, f"规划失败: {str(e)}", progress_callback
            )

            return TripPlanResponse(
                success=False,
                message=f"行程规划失败: {str(e)}",
            )

    async def _execute_with_progress(
        self,
        request: TripRequest,
        session_id: str,
        task_map: Dict[str, TripTask],
        progress_callback: Optional[Callable[[str, int, str], None]],
    ) -> TripPlanSchema:
        """Execute planning with progress updates"""

        # This wraps the planner's execution with progress tracking
        # We'll simulate progress updates based on the agent's execution

        total_steps = 4
        current_step = 0

        # Step 1: Search attractions
        await self._update_task_status(
            task_map["search_attractions"], TaskStatus.RUNNING, 0
        )
        await self._publish_progress(
            session_id, 10, "正在搜索景点...", progress_callback
        )

        # Execute actual planning
        trip_plan = await self.planner.plan_trip(request)

        await self._update_task_status(
            task_map["search_attractions"], TaskStatus.COMPLETED, 100
        )
        current_step += 1

        # Step 2: Query weather
        await self._update_task_status(task_map["query_weather"], TaskStatus.RUNNING, 0)
        await self._publish_progress(
            session_id, 30, "正在查询天气...", progress_callback
        )
        await self._update_task_status(
            task_map["query_weather"], TaskStatus.COMPLETED, 100
        )
        current_step += 1

        # Step 3: Search hotels
        await self._update_task_status(task_map["search_hotels"], TaskStatus.RUNNING, 0)
        await self._publish_progress(
            session_id, 50, "正在搜索酒店...", progress_callback
        )
        await self._update_task_status(
            task_map["search_hotels"], TaskStatus.COMPLETED, 100
        )
        current_step += 1

        # Step 4: Generate plan
        await self._update_task_status(task_map["generate_plan"], TaskStatus.RUNNING, 0)
        await self._publish_progress(
            session_id, 70, "正在生成行程...", progress_callback
        )
        await self._update_task_status(
            task_map["generate_plan"], TaskStatus.COMPLETED, 100
        )

        return trip_plan

    async def _update_task_status(
        self,
        task: TripTask,
        status: TaskStatus,
        progress: int,
        result_data: Optional[Dict] = None,
        error_message: Optional[str] = None,
    ):
        """Update task status"""
        task.status = status
        task.progress = progress

        if status == TaskStatus.RUNNING and not task.started_at:
            task.started_at = datetime.utcnow()

        if status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            task.completed_at = datetime.utcnow()

        if result_data:
            task.result_data = result_data

        if error_message:
            task.error_message = error_message

        await self.db.commit()

    async def _publish_progress(
        self,
        session_id: str,
        progress: int,
        message: str,
        callback: Optional[Callable[[str, int, str], None]],
    ):
        """Publish progress update"""
        # Update session progress
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if session:
            session.progress = progress
            await self.db.commit()

        # Publish via SSE
        await self.progress_publisher.publish(session_id, progress, message)

        # Call custom callback if provided
        if callback:
            callback(session_id, progress, message)

    async def _save_plan(
        self,
        session_id: str,
        trip_plan: TripPlanSchema,
        graph_data: KnowledgeGraphData,
    ):
        """Save plan to database"""
        plan = TripPlan(
            session_id=session_id,
            city=trip_plan.city,
            start_date=trip_plan.start_date,
            end_date=trip_plan.end_date,
            days_data=[day.model_dump() for day in trip_plan.days],
            weather_info=[w.model_dump() for w in trip_plan.weather_info]
            if trip_plan.weather_info
            else [],
            overall_suggestions=trip_plan.overall_suggestions,
            budget=trip_plan.budget.model_dump() if trip_plan.budget else None,
            graph_nodes=[n.model_dump() for n in graph_data.nodes],
            graph_edges=[e.model_dump() for e in graph_data.edges],
            graph_categories=[c.model_dump() for c in graph_data.categories],
        )

        self.db.add(plan)
        await self.db.commit()

    async def get_plan_by_session(self, session_id: str) -> Optional[TripPlan]:
        """Get plan by session ID"""
        result = await self.db.execute(
            select(TripPlan).where(TripPlan.session_id == session_id)
        )
        return result.scalar_one_or_none()

    async def get_session_with_plan(self, session_id: str) -> Optional[TripSession]:
        """Get session with plan loaded"""
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id).outerjoin(TripPlan)
        )
        return result.scalar_one_or_none()

    async def store_weather_data(
        self, session_id: str, weather_data: List[Dict[str, Any]]
    ) -> bool:
        """
        Store weather data from external source (e.g., Agent).

        This allows an Agent to inject weather data when the internal
        MCP weather query fails.

        Args:
            session_id: The session ID
            weather_data: List of weather data

        Returns:
            True if stored successfully, False otherwise
        """
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id)
        )
        session = result.scalar_one_or_none()

        if not session:
            return False

        # Store weather data in session's extra_data field
        if not session.extra_data:
            session.extra_data = {}

        session.extra_data["weather_injected"] = True
        session.extra_data["weather_data"] = weather_data
        session.extra_data["weather_injected_at"] = datetime.utcnow().isoformat()

        await self.db.commit()

        print(
            f"✅ Weather data stored for session {session_id}: {len(weather_data)} days"
        )
        return True

    async def get_injected_weather(
        self, session_id: str
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Get injected weather data for a session.

        Returns:
            Weather data if available, None otherwise
        """
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id)
        )
        session = result.scalar_one_or_none()

        if not session or not session.extra_data:
            return None

        return session.extra_data.get("weather_data")


async def plan_trip(
    request: TripRequest,
    db: AsyncSession,
    progress_callback: Optional[Callable[[str, int, str], None]] = None,
) -> TripPlanResponse:
    """High-level function to plan a trip"""
    service = TripPlanningService(db)

    # Create session
    session = await service.create_planning_session(request)

    # Execute planning
    return await service.execute_planning(session.id, progress_callback)
