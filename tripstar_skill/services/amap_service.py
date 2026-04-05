"""高德地图 HTTP 服务封装"""

import os
from typing import Any, Dict, List, Optional

import httpx

from tripstar_skill.config import get_settings
from tripstar_skill.models.schemas import Location, POIInfo, WeatherInfo


class AmapService:
    """高德地图 Web Service HTTP 封装类"""

    def __init__(self):
        settings = get_settings()

        if not settings.vite_amap_web_key:
            raise ValueError(
                "高德地图API Key未配置,请在.env文件中设置VITE_AMAP_WEB_KEY"
            )

        self.api_key = settings.vite_amap_web_key
        self.base_url = os.getenv(
            "AMAP_WEB_SERVICE_BASE_URL", "https://restapi.amap.com"
        )
        self.timeout = float(os.getenv("AMAP_WEB_SERVICE_TIMEOUT_SECONDS", "20"))

    async def _request_json(self, path: str, params: Dict[str, Any]) -> Dict[str, Any]:
        query_params = {"key": self.api_key, "output": "json", **params}

        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=self.timeout
        ) as client:
            response = await client.get(path, params=query_params)
            response.raise_for_status()

        data = response.json()
        if str(data.get("status", "")) != "1":
            info = data.get("info") or data.get("message") or "未知错误"
            infocode = data.get("infocode") or ""
            raise ValueError(f"{info} {infocode}".strip())

        return data

    @staticmethod
    def _parse_location(raw_location: Any) -> Optional[Location]:
        if not raw_location:
            return None

        if isinstance(raw_location, dict):
            longitude = raw_location.get("longitude")
            latitude = raw_location.get("latitude")
            if longitude is None or latitude is None:
                return None
            return Location(longitude=float(longitude), latitude=float(latitude))

        if isinstance(raw_location, str) and "," in raw_location:
            longitude, latitude = raw_location.split(",", 1)
            return Location(longitude=float(longitude), latitude=float(latitude))

        return None

    @staticmethod
    def _build_poi_address(poi: Dict[str, Any]) -> str:
        parts: List[str] = []
        for field in ("pname", "cityname", "adname", "address"):
            value = poi.get(field)
            if value and value not in parts:
                parts.append(str(value))
        return "".join(parts) or str(poi.get("name") or "")

    @classmethod
    def _parse_pois(cls, raw_pois: List[Dict[str, Any]]) -> List[POIInfo]:
        pois: List[POIInfo] = []
        for raw_poi in raw_pois:
            location = cls._parse_location(raw_poi.get("location"))
            if location is None:
                continue

            poi_id = str(raw_poi.get("id") or "")
            name = str(raw_poi.get("name") or "")
            if not poi_id or not name:
                continue

            pois.append(
                POIInfo(
                    id=poi_id,
                    name=name,
                    type=str(raw_poi.get("type") or raw_poi.get("typecode") or ""),
                    address=cls._build_poi_address(raw_poi),
                    location=location,
                    tel=raw_poi.get("tel") or None,
                )
            )

        return pois

    async def resolve_city_adcode(self, city: str) -> Optional[str]:
        try:
            data = await self._request_json(
                "/v3/geocode/geo", {"address": city, "city": city}
            )
            geocodes = data.get("geocodes") or []
            if not geocodes:
                return None
            return geocodes[0].get("adcode") or geocodes[0].get("citycode")
        except Exception as e:
            print(f"❌ 城市编码解析失败: {str(e)}")
            return None

    async def search_poi(
        self, keywords: str, city: str, citylimit: bool = True
    ) -> List[POIInfo]:
        search_attempts = [
            (
                "/v5/place/text",
                {
                    "keywords": keywords,
                    "region": city,
                    "city_limit": "true" if citylimit else "false",
                    "page_size": 10,
                },
            ),
            (
                "/v3/place/text",
                {
                    "keywords": keywords,
                    "city": city,
                    "citylimit": "true" if citylimit else "false",
                    "offset": 10,
                },
            ),
        ]

        errors: List[str] = []
        for path, params in search_attempts:
            try:
                data = await self._request_json(path, params)
                pois = self._parse_pois(data.get("pois") or [])
                if pois or str(data.get("count", "0")) == "0":
                    return pois
            except Exception as e:
                errors.append(f"{path}: {str(e)}")

        print(f"❌ POI搜索失败: {' | '.join(errors)}")
        return []

    async def get_weather(self, city: str) -> List[WeatherInfo]:
        try:
            adcode = await self.resolve_city_adcode(city)
            if not adcode:
                return []

            data = await self._request_json(
                "/v3/weather/weatherInfo", {"city": adcode, "extensions": "all"}
            )
            forecasts = data.get("forecasts") or []
            if not forecasts:
                return []

            casts = forecasts[0].get("casts") or []
            return [
                WeatherInfo(
                    date=str(cast.get("date") or ""),
                    day_weather=str(cast.get("dayweather") or ""),
                    night_weather=str(cast.get("nightweather") or ""),
                    day_temp=cast.get("daytemp") or 0,
                    night_temp=cast.get("nighttemp") or 0,
                    wind_direction=str(
                        cast.get("daywind") or cast.get("nightwind") or ""
                    ),
                    wind_power=str(
                        cast.get("daypower") or cast.get("nightpower") or ""
                    ),
                )
                for cast in casts
            ]
        except Exception as e:
            print(f"❌ 天气查询失败: {str(e)}")
            return []

    async def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking",
    ) -> Dict[str, Any]:
        print(
            f"⚠️  纯HTTP行程主线未使用路线规划能力: {origin_address} -> {destination_address} ({route_type})"
        )
        return {}

    async def geocode(
        self, address: str, city: Optional[str] = None
    ) -> Optional[Location]:
        try:
            params: Dict[str, Any] = {"address": address}
            if city:
                params["city"] = city

            data = await self._request_json("/v3/geocode/geo", params)
            geocodes = data.get("geocodes") or []
            if not geocodes:
                return None
            return self._parse_location(geocodes[0].get("location"))
        except Exception as e:
            print(f"❌ 地理编码失败: {str(e)}")
            return None

    async def get_poi_detail(self, poi_id: str) -> Dict[str, Any]:
        print(f"⚠️  纯HTTP行程主线未使用POI详情能力: {poi_id}")
        return {}


_amap_service = None


def get_amap_service() -> AmapService:
    """获取高德地图服务实例(单例模式)"""
    global _amap_service

    if _amap_service is None:
        _amap_service = AmapService()

    return _amap_service
