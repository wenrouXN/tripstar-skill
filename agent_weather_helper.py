"""
Agent 天气数据注入模块

当 Docker 服务内天气查询失败时，Agent 可以通过此模块：
1. 从外部获取天气数据（如直接调用高德 REST API）
2. 将天气数据注入到规划流程中
3. 继续完成行程规划

使用方式：
    from agent_weather_helper import AgentWeatherHelper

    helper = AgentWeatherHelper()
    # Agent 从外部获取天气
    weather_data = helper.fetch_weather_from_api("绵阳", "2026-03-24", "2026-03-30")
    # 注入到服务
    result = helper.inject_weather_to_service("task_id", weather_data)
"""

import json
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta


class AgentWeatherHelper:
    """Agent 天气数据助手"""

    def __init__(self, service_url: str = "http://localhost:7860"):
        self.service_url = service_url

    def fetch_weather_from_api(
        self,
        city: str,
        start_date: str,
        end_date: str,
        api_key: str = "27f7d74c2cf5bd35aa14feffca9cd2b0",
    ) -> List[Dict[str, Any]]:
        """
        从高德 REST API 直接获取天气数据

        Args:
            city: 城市名称
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            api_key: 高德 API Key

        Returns:
            天气数据列表
        """
        url = f"https://restapi.amap.com/v3/weather/weatherInfo"
        params = {
            "key": api_key,
            "city": city,
            "extensions": "all",  # 获取预报数据
        }

        try:
            response = requests.get(url, params=params, timeout=10)
            data = response.json()

            if data.get("status") != "1":
                print(f"天气 API 错误: {data.get('info')}")
                return []

            # 解析预报数据
            forecasts = data.get("forecasts", [{}])[0].get("casts", [])

            # 过滤日期范围内的数据
            result = []
            start = datetime.strptime(start_date, "%Y-%m-%d")
            end = datetime.strptime(end_date, "%Y-%m-%d")

            for cast in forecasts:
                cast_date = datetime.strptime(cast["date"], "%Y-%m-%d")
                if start <= cast_date <= end:
                    result.append(
                        {
                            "date": cast["date"],
                            "day_weather": cast["dayweather"],
                            "night_weather": cast["nightweather"],
                            "day_temp": int(cast["daytemp"]),
                            "night_temp": int(cast["nighttemp"]),
                            "wind_direction": cast["daywind"],
                            "wind_power": cast["daypower"],
                        }
                    )

            print(f"✅ 成功获取 {len(result)} 天天气数据")
            return result

        except Exception as e:
            print(f"❌ 获取天气失败: {str(e)}")
            return []

    def inject_weather_to_service(
        self, task_id: str, weather_data: List[Dict[str, Any]]
    ) -> bool:
        """
        将天气数据注入到 TripStar 服务

        Args:
            task_id: 任务 ID
            weather_data: 天气数据列表

        Returns:
            是否成功
        """
        url = f"{self.service_url}/api/trip/{task_id}/weather"

        try:
            response = requests.post(
                url, json={"weather_data": weather_data}, timeout=10
            )

            if response.status_code == 200:
                print(f"✅ 天气数据注入成功")
                return True
            else:
                print(f"❌ 注入失败: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"❌ 注入请求失败: {str(e)}")
            return False

    def check_task_status(self, task_id: str) -> Dict[str, Any]:
        """检查任务状态"""
        url = f"{self.service_url}/api/trip/status/{task_id}"
        try:
            response = requests.get(url, timeout=10)
            return response.json()
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def complete_planning_with_weather(
        self,
        city: str,
        start_date: str,
        end_date: str,
        preferences: List[str],
        **kwargs,
    ) -> Dict[str, Any]:
        """
        完整的规划流程：获取天气并注入

        Returns:
            规划结果
        """
        # 1. 提交规划任务（不带天气）
        plan_url = f"{self.service_url}/api/trip/plan"
        payload = {
            "city": city,
            "start_date": start_date,
            "end_date": end_date,
            "preferences": preferences,
            **kwargs,
        }

        try:
            response = requests.post(plan_url, json=payload, timeout=10)
            result = response.json()
            task_id = result.get("task_id")

            if not task_id:
                return {"success": False, "error": "Failed to create task"}

            print(f"✅ 任务创建成功: {task_id}")

            # 2. 获取天气数据
            weather_data = self.fetch_weather_from_api(city, start_date, end_date)

            if weather_data:
                # 3. 注入天气数据
                self.inject_weather_to_service(task_id, weather_data)
            else:
                print("⚠️ 未能获取天气数据，将继续无天气规划")

            # 4. 轮询等待结果
            import time

            for i in range(30):  # 最多等150秒
                time.sleep(5)
                status = self.check_task_status(task_id)

                if status.get("status") == "completed":
                    return {
                        "success": True,
                        "task_id": task_id,
                        "result": status.get("result"),
                        "weather_injected": len(weather_data) > 0,
                    }
                elif status.get("status") == "failed":
                    return {
                        "success": False,
                        "task_id": task_id,
                        "error": status.get("error"),
                        "weather_injected": len(weather_data) > 0,
                    }

            return {
                "success": False,
                "task_id": task_id,
                "error": "Timeout waiting for result",
                "weather_injected": len(weather_data) > 0,
            }

        except Exception as e:
            return {"success": False, "error": str(e)}


# 使用示例
if __name__ == "__main__":
    helper = AgentWeatherHelper()

    # 示例：获取绵阳天气
    weather = helper.fetch_weather_from_api("绵阳", "2026-03-24", "2026-03-30")
    print(json.dumps(weather, ensure_ascii=False, indent=2))
