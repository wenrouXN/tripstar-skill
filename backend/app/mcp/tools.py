"""MCP Tools for TripStar"""

import json
from typing import Optional

from fastmcp import FastMCP
import httpx

from backend.app.core.config import get_settings
from tripstar_skill.models.schemas import TripRequest
from tripstar_skill.services.amap_service import AmapService
from tripstar_skill.services.llm_service import get_llm


def _get_backend_base_url() -> str:
    settings = get_settings()
    host = settings.host
    if host in {"0.0.0.0", "::", ""}:
        host = "127.0.0.1"
    return f"http://{host}:{settings.port}"


async def _submit_oneshot_plan_request(payload: dict) -> dict:
    async with httpx.AsyncClient(
        base_url=_get_backend_base_url(), timeout=30.0
    ) as client:
        response = await client.post("/api/trip/plan", json=payload)
        response.raise_for_status()
        return response.json()


def _build_plan_handoff_payload(response_payload: dict) -> dict:
    session_id = response_payload.get("session_id")
    if not session_id:
        raise ValueError("oneshot API response missing session_id")

    return {
        "success": response_payload.get("success", True),
        "message": response_payload.get("message", ""),
        "session_id": session_id,
        "status_url": f"/api/trip/{session_id}/status",
        "result_url": f"/api/trip/{session_id}",
        "events_url": f"/api/events/{session_id}",
    }


# Tool implementations
async def plan_trip_tool(
    city: str,
    start_date: str,
    end_date: str,
    travel_days: int,
    transportation: str = "公共交通",
    accommodation: str = "经济型酒店",
    preferences: Optional[list] = None,
    free_text_input: str = "",
) -> str:
    """
    Plan a trip to the specified city.

    Args:
        city: Destination city name
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        travel_days: Number of travel days
        transportation: Transportation preference
        accommodation: Accommodation preference
        preferences: List of travel preferences/tags
        free_text_input: Additional requirements

    Returns:
        JSON string with trip plan details
    """
    try:
        request = TripRequest(
            city=city,
            start_date=start_date,
            end_date=end_date,
            travel_days=travel_days,
            transportation=transportation,
            accommodation=accommodation,
            preferences=preferences or [],
            free_text_input=free_text_input,
        )
        response = await _submit_oneshot_plan_request(request.model_dump())
        handoff_payload = _build_plan_handoff_payload(response)
        return json.dumps(handoff_payload, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps(
            {
                "success": False,
                "message": f"行程规划失败: {str(e)}",
            },
            ensure_ascii=False,
        )


async def search_attractions_tool(
    city: str,
    keywords: str = "景点",
) -> str:
    """
    Search for attractions in a city.

    Args:
        city: City name
        keywords: Search keywords (default: "景点")

    Returns:
        JSON string with attraction list
    """
    try:
        amap = AmapService()
        pois = await amap.search_poi(keywords=keywords, city=city)

        return json.dumps(
            {
                "success": True,
                "city": city,
                "keywords": keywords,
                "count": len(pois),
                "attractions": [
                    {
                        "name": poi.name,
                        "address": poi.address,
                        "location": {
                            "longitude": poi.location.longitude,
                            "latitude": poi.location.latitude,
                        }
                        if poi.location
                        else None,
                    }
                    for poi in pois[:10]  # Limit to 10 results
                ],
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps(
            {
                "success": False,
                "message": f"搜索失败: {str(e)}",
            },
            ensure_ascii=False,
        )


async def get_weather_tool(city: str) -> str:
    """
    Get weather information for a city.

    Args:
        city: City name

    Returns:
        JSON string with weather information
    """
    try:
        amap = AmapService()
        weather_info = await amap.get_weather(city=city)

        return json.dumps(
            {
                "success": True,
                "city": city,
                "weather": [
                    {
                        "date": w.date,
                        "day_weather": w.day_weather,
                        "night_weather": w.night_weather,
                        "day_temp": w.day_temp,
                        "night_temp": w.night_temp,
                    }
                    for w in weather_info
                ],
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps(
            {
                "success": False,
                "message": f"查询天气失败: {str(e)}",
            },
            ensure_ascii=False,
        )


async def chat_about_trip_tool(
    message: str,
    trip_plan_json: str,
    history_json: Optional[str] = None,
) -> str:
    """
    Chat about a trip plan.

    Args:
        message: User's question
        trip_plan_json: JSON string of the trip plan
        history_json: Optional JSON string of chat history

    Returns:
        AI response string
    """
    try:
        trip_plan = json.loads(trip_plan_json)
        history = json.loads(history_json) if history_json else []

        from tripstar_skill.services.chat_service import chat_with_trip_context

        reply = await chat_with_trip_context(
            message=message,
            trip_plan_dict=trip_plan,
            history=history,
        )

        return reply

    except Exception as e:
        return f"抱歉，聊天服务出现问题: {str(e)}"


def register_tools(mcp: FastMCP):
    """Register all tools with the MCP server"""

    @mcp.tool()
    async def plan_trip(
        city: str,
        start_date: str,
        end_date: str,
        travel_days: int,
        transportation: str = "公共交通",
        accommodation: str = "经济型酒店",
        preferences: Optional[list] = None,
        free_text_input: str = "",
    ) -> str:
        return await plan_trip_tool(
            city,
            start_date,
            end_date,
            travel_days,
            transportation,
            accommodation,
            preferences,
            free_text_input,
        )

    @mcp.tool()
    async def search_attractions(
        city: str,
        keywords: str = "景点",
    ) -> str:
        return await search_attractions_tool(city, keywords)

    @mcp.tool()
    async def get_weather(city: str) -> str:
        return await get_weather_tool(city)

    @mcp.tool()
    async def chat_about_trip(
        message: str,
        trip_plan_json: str,
        history_json: Optional[str] = None,
    ) -> str:
        return await chat_about_trip_tool(message, trip_plan_json, history_json)

    print(f"✅ Registered {4} MCP tools")
