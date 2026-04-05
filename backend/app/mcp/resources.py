"""MCP Resources for TripStar"""

import json
from typing import Optional

from fastmcp import FastMCP


def register_resources(mcp: FastMCP):
    """Register all resources with the MCP server"""

    @mcp.resource("trip://{session_id}")
    async def get_trip_resource(session_id: str) -> str:
        """
        Get trip plan details by session ID.

        Args:
            session_id: The session ID

        Returns:
            JSON string with trip plan details
        """
        # This is a placeholder - in production, fetch from database
        return json.dumps(
            {
                "session_id": session_id,
                "status": "placeholder",
                "message": "Use the API to retrieve actual trip data",
            },
            ensure_ascii=False,
        )

    @mcp.resource("session://list")
    async def list_sessions_resource() -> str:
        """
        List all trip planning sessions.

        Returns:
            JSON string with session list
        """
        return json.dumps(
            {
                "sessions": [],
                "message": "Use the API to retrieve session list",
            },
            ensure_ascii=False,
        )

    @mcp.resource("config://api")
    async def get_api_config() -> str:
        """
        Get API configuration.

        Returns:
            JSON string with API endpoints
        """
        return json.dumps(
            {
                "endpoints": {
                    "plan_trip": "/api/trip/plan",
                    "get_plan": "/api/trip/{session_id}",
                    "chat": "/api/trip/{session_id}/chat",
                    "progress": "/api/events/{session_id}",
                },
                "version": "1.0.0",
            },
            ensure_ascii=False,
        )

    @mcp.resource("help://planning")
    async def get_planning_help() -> str:
        """
        Get help information for trip planning.

        Returns:
            Help text
        """
        return """
# TripStar 旅行规划帮助

## 快速开始

1. 使用 `plan_trip` 工具创建行程规划
2. 通过 `trip://{session_id}` 查看规划结果
3. 使用 `chat_about_trip` 询问行程相关问题

## 参数说明

### plan_trip
- city: 目的地城市（必填）
- start_date: 开始日期，格式 YYYY-MM-DD（必填）
- end_date: 结束日期，格式 YYYY-MM-DD（必填）
- travel_days: 旅行天数（必填）
- transportation: 交通方式（默认：公共交通）
- accommodation: 住宿偏好（默认：经济型酒店）
- preferences: 旅行偏好标签列表（可选）
- free_text_input: 额外要求（可选）

## 示例

```json
{
  "city": "北京",
  "start_date": "2025-06-01",
  "end_date": "2025-06-03",
  "travel_days": 3,
  "transportation": "公共交通",
  "accommodation": "经济型酒店",
  "preferences": ["历史文化", "美食"],
  "free_text_input": "希望多安排一些博物馆"
}
```
"""

    print(f"✅ Registered {4} MCP resources")
