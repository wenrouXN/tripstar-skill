"""TripStar Skill - 智能旅行规划"""

__version__ = "1.0.0"

from .agents.trip_planner_agent import MultiAgentTripPlanner, get_trip_planner_agent
from .services.amap_service import AmapService, get_amap_service
from .services.llm_service import get_llm
from .services.chat_service import chat_with_trip_context
from .services.knowledge_graph_service import build_knowledge_graph
from .services.unsplash_service import UnsplashService, get_unsplash_service
from .models.schemas import (
    TripRequest,
    TripPlan,
    DayPlan,
    Attraction,
    Meal,
    Hotel,
    WeatherInfo,
    Location,
    Budget,
    POIInfo,
)


# 主入口类
class TripStarSkill:
    """TripStar Skill 主类"""

    def __init__(self):
        """初始化 TripStar Skill"""
        self.planner = None
        self.amap_service = None
        self.llm = None
        self.unsplash_service = None

    async def initialize(self):
        """异步初始化所有服务"""
        from .config import validate_config

        # 验证配置
        validate_config()

        # 初始化规划器
        self.planner = get_trip_planner_agent()

        # 初始化服务
        from .services.amap_service import get_amap_service
        from .services.llm_service import get_llm
        from .services.unsplash_service import get_unsplash_service

        self.amap_service = get_amap_service()
        self.llm = get_llm()
        self.unsplash_service = get_unsplash_service()

    async def plan_trip(self, request: TripRequest) -> TripPlan:
        """
        规划旅行

        Args:
            request: 旅行请求

        Returns:
            旅行计划
        """
        if self.planner is None:
            await self.initialize()

        return await self.planner.plan_trip(request)


__all__ = [
    "TripStarSkill",
    "MultiAgentTripPlanner",
    "get_trip_planner_agent",
    "AmapService",
    "get_amap_service",
    "get_llm",
    "chat_with_trip_context",
    "build_knowledge_graph",
    "UnsplashService",
    "get_unsplash_service",
    "TripRequest",
    "TripPlan",
    "DayPlan",
    "Attraction",
    "Meal",
    "Hotel",
    "WeatherInfo",
    "Location",
    "Budget",
    "POIInfo",
]
