"""多智能体旅行规划系统"""

import os
import json
import asyncio
from typing import Awaitable, Callable, List, Optional
import httpx
from tripstar_skill.services.amap_service import get_amap_service
from tripstar_skill.models.schemas import (
    TripRequest,
    TripPlan,
    DayPlan,
    Attraction,
    Meal,
    WeatherInfo,
    Location,
    Hotel,
    POIInfo,
)
from tripstar_skill.config import get_settings

# ============ Agent提示词 ============

PLANNER_AGENT_PROMPT = """你是行程规划专家。你的任务是根据景点信息和天气信息,生成详细的旅行计划。

请严格按照以下JSON格式返回旅行计划:
```json
{
  "city": "城市名称",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {
      "date": "YYYY-MM-DD",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "交通方式",
      "accommodation": "住宿类型",
      "hotel": {
        "name": "酒店名称",
        "address": "酒店地址",
        "location": {"longitude": 116.397128, "latitude": 39.916527},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离景点2公里",
        "type": "经济型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "景点名称",
          "address": "详细地址",
          "location": {"longitude": 116.397128, "latitude": 39.916527},
          "visit_duration": 120,
          "description": "景点详细描述",
          "category": "景点类别",
          "ticket_price": 60
        }
      ],
      "meals": [
        {"type": "breakfast", "name": "早餐推荐", "description": "早餐描述", "estimated_cost": 30},
        {"type": "lunch", "name": "午餐推荐", "description": "午餐描述", "estimated_cost": 50},
        {"type": "dinner", "name": "晚餐推荐", "description": "晚餐描述", "estimated_cost": 80}
      ]
    }
  ],
  "weather_info": [
    {
      "date": "YYYY-MM-DD",
      "day_weather": "晴",
      "night_weather": "多云",
      "day_temp": 25,
      "night_temp": 15,
      "wind_direction": "南风",
      "wind_power": "1-3级"
    }
  ],
  "overall_suggestions": "总体建议",
  "budget": {
    "total_attractions": 180,
    "total_hotels": 1200,
    "total_meals": 480,
    "total_transportation": 200,
    "total": 2060
  }
}
```

**重要提示:**
1. weather_info数组必须包含每一天的天气信息
2. 温度必须是纯数字(不要带°C等单位)
3. 每天安排2-3个景点
4. 考虑景点之间的距离和游览时间
5. 每天必须包含早中晚三餐
6. 提供实用的旅行建议
7. **必须包含预算信息**:
   - 景点门票价格(ticket_price)
   - 餐饮预估费用(estimated_cost)
   - 酒店预估费用(estimated_cost)
   - 预算汇总(budget)包含各项总费用
8. 不要在最终输出中解释推理过程、日期映射过程、数据缺口处理过程
9. 如果天气信息是预测参考,直接把它当作出行期间的天气参考来安排建议,不要写“日期不一致”“映射”“参考映射”等元说明
"""


class MultiAgentTripPlanner:
    """多智能体旅行规划系统"""

    def __init__(self):
        """初始化多智能体系统"""
        print("🔄 开始初始化多智能体旅行规划系统...")

        try:
            settings = get_settings()
            self.settings = settings
            self.agent_step_timeout_seconds = settings.agent_step_timeout_seconds
            self.amap_service = get_amap_service()
            self.llm_api_key = (
                os.getenv("LLM_API_KEY")
                or os.getenv("OPENAI_API_KEY")
                or settings.openai_api_key
            )
            self.llm_base_url = (
                os.getenv("LLM_BASE_URL") or settings.openai_base_url
            ).rstrip("/")
            self.llm_model_id = os.getenv("LLM_MODEL_ID") or settings.openai_model

            print(f"✅ 多智能体系统初始化成功")
            print("   AMap 数据源: HTTP Web Service")
            print("   行程生成: Direct HTTP LLM")

        except Exception as e:
            print(f"❌ 多智能体系统初始化失败: {str(e)}")
            import traceback

            traceback.print_exc()
            raise

    async def _emit_progress(
        self,
        progress_callback: Optional[Callable[[int, str], Awaitable[None]]],
        progress: int,
        message: str,
    ):
        if progress_callback:
            await progress_callback(progress, message)

    async def _run_generation_heartbeat(
        self,
        progress_callback: Optional[Callable[[int, str], Awaitable[None]]],
    ):
        for progress, message in [
            (75, "正在生成行程草稿..."),
            (80, "正在优化景点与交通顺序..."),
            (85, "正在完善餐饮与预算建议..."),
            (90, "正在整理最终输出..."),
            (95, "正在校验结果结构..."),
        ]:
            await asyncio.sleep(5)
            await self._emit_progress(progress_callback, progress, message)

        while True:
            await asyncio.sleep(5)
            await self._emit_progress(
                progress_callback,
                99,
                "正在等待大模型返回最终结果...",
            )

    async def _run_planner_step(
        self,
        query: str,
        progress_callback: Optional[Callable[[int, str], Awaitable[None]]] = None,
    ) -> str:
        url = f"{self.llm_base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.llm_api_key}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }
        payload = {
            "model": self.llm_model_id,
            "messages": [
                {"role": "system", "content": PLANNER_AGENT_PROMPT},
                {"role": "user", "content": query},
            ],
            "temperature": 0.4,
            "max_tokens": 4096,
        }

        try:
            heartbeat_task = None
            async with httpx.AsyncClient(
                timeout=self.agent_step_timeout_seconds
            ) as client:
                heartbeat_task = asyncio.create_task(
                    self._run_generation_heartbeat(progress_callback)
                )
                response = await client.post(url, json=payload, headers=headers)
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"].strip()
        except httpx.TimeoutException as exc:
            raise TimeoutError(
                f"行程生成 timed out after {self.agent_step_timeout_seconds} seconds"
            ) from exc

    async def plan_trip(
        self,
        request: TripRequest,
        progress_callback: Optional[Callable[[int, str], Awaitable[None]]] = None,
    ) -> TripPlan:
        """使用 HTTP 获取基础数据后交给 LLM 生成最终旅行计划。"""
        try:
            print(f"\n{'=' * 60}")
            print(f"🚀 开始 HTTP + LLM 协作规划旅行...")
            print(f"目的地: {request.city}")
            print(f"日期: {request.start_date} 至 {request.end_date}")
            print(f"天数: {request.travel_days}天")
            print(
                f"偏好: {', '.join(request.preferences) if request.preferences else '无'}"
            )
            print(f"{'=' * 60}\n")

            print(
                "⏳ 依次执行步骤1-3: HTTP 搜索景点 -> HTTP 查询天气 -> HTTP 搜索酒店..."
            )

            attraction_keyword = self._get_attraction_keyword(request)
            hotel_keyword = self._get_hotel_keyword(request)

            await self._emit_progress(progress_callback, 10, "正在搜索景点...")
            print("  [1/3] 正在搜索景点...")
            attraction_pois = await self.amap_service.search_poi(
                keywords=attraction_keyword, city=request.city
            )
            attraction_response = self._format_pois_for_planner(
                attraction_pois, label="景点"
            )
            print(f"📍 景点搜索结果: {attraction_response[:200]}...")

            await self._emit_progress(progress_callback, 30, "正在查询天气...")
            print("  [2/3] 正在查询天气...")
            weather_info = await self.amap_service.get_weather(request.city)
            weather_response = self._format_weather_for_planner(weather_info)
            print(f"🌤️  天气查询结果: {weather_response[:200]}...")

            await self._emit_progress(progress_callback, 50, "正在搜索酒店...")
            print("  [3/3] 正在搜索酒店...")
            hotel_pois = await self.amap_service.search_poi(
                keywords=hotel_keyword, city=request.city
            )
            hotel_response = self._format_pois_for_planner(hotel_pois, label="酒店")
            print(f"🏨 酒店搜索结果: {hotel_response[:200]}...")

            print(f"\n✅ 基础信息搜集完成\n")

            # ========== 串行阶段: 步骤4 整合生成 ==========
            await self._emit_progress(progress_callback, 70, "正在生成行程...")
            print("📋 步骤4: 生成行程计划...")
            planner_query = self._build_planner_query(
                request, attraction_response, weather_response, hotel_response
            )
            planner_response = await self._run_planner_step(
                planner_query, progress_callback
            )
            print(f"行程规划结果: {planner_response[:300]}...\n")

            # 解析最终计划
            trip_plan = self._parse_response(planner_response, request)

            print(f"{'=' * 60}")
            print(f"✅ 旅行计划生成完成!")
            print(f"{'=' * 60}\n")

            return trip_plan

        except Exception as e:
            print(f"❌ 生成旅行计划失败: {str(e)}")
            import traceback

            traceback.print_exc()
            return self._create_fallback_plan(request)

    def _get_attraction_keyword(self, request: TripRequest) -> str:
        if request.preferences:
            return request.preferences[0]
        return "景点"

    def _get_hotel_keyword(self, request: TripRequest) -> str:
        return request.accommodation or "酒店"

    def _format_pois_for_planner(self, pois: List[POIInfo], label: str) -> str:
        if not pois:
            return f"未查询到{label}信息。"

        lines = []
        for poi in pois[:8]:
            lines.append(
                f"- 名称: {poi.name}; 类型: {poi.type}; 地址: {poi.address}; 坐标: {poi.location.longitude},{poi.location.latitude}; 电话: {poi.tel or '无'}"
            )
        return "\n".join(lines)

    def _format_weather_for_planner(self, weather_info: List[WeatherInfo]) -> str:
        if not weather_info:
            return "未查询到天气信息。"

        lines = []
        for weather in weather_info[: min(len(weather_info), 4)]:
            lines.append(
                f"- 日期: {weather.date}; 白天: {weather.day_weather}; 夜间: {weather.night_weather}; 白天气温: {weather.day_temp}; 夜间气温: {weather.night_temp}; 风向: {weather.wind_direction}; 风力: {weather.wind_power}"
            )
        return "\n".join(lines)

    def _build_planner_query(
        self, request: TripRequest, attractions: str, weather: str, hotels: str = ""
    ) -> str:
        """构建行程规划查询"""
        query = f"""请根据以下信息生成{request.city}的{request.travel_days}天旅行计划:

**基本信息:**
- 城市: {request.city}
- 日期: {request.start_date} 至 {request.end_date}
- 天数: {request.travel_days}天
- 交通方式: {request.transportation}
- 住宿: {request.accommodation}
- 偏好: {", ".join(request.preferences) if request.preferences else "无"}

**景点信息:**
{attractions}

**天气信息:**
{weather}

请将上述天气信息直接视为本次出行期间的天气参考,用于安排行程、穿衣和节奏建议。
不要在最终输出中解释天气日期和出行日期之间的映射过程,也不要提“日期不一致”之类的元信息。

**酒店信息:**
{hotels}

**要求:**
1. 每天安排2-3个景点
2. 每天必须包含早中晚三餐
3. 每天推荐一个具体的酒店(从酒店信息中选择)
3. 考虑景点之间的距离和交通方式
4. 返回完整的JSON格式数据
5. 景点的经纬度坐标要真实准确
"""
        if request.free_text_input:
            query += f"\n**额外要求:** {request.free_text_input}"

        return query

    def _parse_response(self, response: str, request: TripRequest) -> TripPlan:
        """
        解析Agent响应

        Args:
            response: Agent响应文本
            request: 原始请求

        Returns:
            旅行计划
        """
        try:
            # 尝试从响应中提取JSON
            # 查找JSON代码块
            if "```json" in response:
                json_start = response.find("```json") + 7
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "```" in response:
                json_start = response.find("```") + 3
                json_end = response.find("```", json_start)
                json_str = response[json_start:json_end].strip()
            elif "{" in response and "}" in response:
                # 直接查找JSON对象
                json_start = response.find("{")
                json_end = response.rfind("}") + 1
                json_str = response[json_start:json_end]
            else:
                raise ValueError("响应中未找到JSON数据")

            # 解析JSON
            data = json.loads(json_str)

            # 转换为TripPlan对象
            trip_plan = TripPlan(**data)

            return trip_plan

        except Exception as e:
            print(f"⚠️  解析响应失败: {str(e)}")
            print(f"   将使用备用方案生成计划")
            return self._create_fallback_plan(request)

    def _create_fallback_plan(self, request: TripRequest) -> TripPlan:
        """创建备用计划(当Agent失败时)"""
        from datetime import datetime, timedelta

        # 解析日期
        start_date = datetime.strptime(request.start_date, "%Y-%m-%d")

        # 创建每日行程
        days = []
        for i in range(request.travel_days):
            current_date = start_date + timedelta(days=i)

            day_plan = DayPlan(
                date=current_date.strftime("%Y-%m-%d"),
                day_index=i,
                description=f"第{i + 1}天行程",
                transportation=request.transportation,
                accommodation=request.accommodation,
                attractions=[
                    Attraction(
                        name=f"{request.city}景点{j + 1}",
                        address=f"{request.city}市",
                        location=Location(
                            longitude=116.4 + i * 0.01 + j * 0.005,
                            latitude=39.9 + i * 0.01 + j * 0.005,
                        ),
                        visit_duration=120,
                        description=f"这是{request.city}的著名景点",
                        category="景点",
                    )
                    for j in range(2)
                ],
                meals=[
                    Meal(
                        type="breakfast",
                        name=f"第{i + 1}天早餐",
                        description="当地特色早餐",
                    ),
                    Meal(type="lunch", name=f"第{i + 1}天午餐", description="午餐推荐"),
                    Meal(
                        type="dinner", name=f"第{i + 1}天晚餐", description="晚餐推荐"
                    ),
                ],
            )
            days.append(day_plan)

        return TripPlan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            days=days,
            weather_info=[],
            overall_suggestions=f"这是为您规划的{request.city}{request.travel_days}日游行程,建议提前查看各景点的开放时间。",
        )


# 全局多智能体系统实例
_multi_agent_planner = None


def get_trip_planner_agent() -> MultiAgentTripPlanner:
    """获取多智能体旅行规划系统实例(单例模式)"""
    global _multi_agent_planner

    if _multi_agent_planner is None:
        _multi_agent_planner = MultiAgentTripPlanner()

    return _multi_agent_planner
