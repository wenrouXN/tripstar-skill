from importlib import import_module
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


amap_service = import_module("tripstar_skill.services.amap_service")


class _FakeSettings:
    vite_amap_web_key = "fake-key"


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def _make_async_client(response_map):
    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            self.response_map = response_map

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, path, params=None):
            return _FakeResponse(self.response_map[path])

    return _FakeAsyncClient


@pytest.mark.asyncio
async def test_search_poi_maps_amap_http_response(monkeypatch):
    monkeypatch.setattr(amap_service, "get_settings", lambda: _FakeSettings())
    monkeypatch.setattr(
        amap_service.httpx,
        "AsyncClient",
        _make_async_client(
            {
                "/v5/place/text": {
                    "status": "1",
                    "count": "1",
                    "pois": [
                        {
                            "id": "B000A1",
                            "name": "故宫博物院",
                            "type": "风景名胜",
                            "pname": "北京市",
                            "cityname": "北京市",
                            "adname": "东城区",
                            "address": "景山前街4号",
                            "location": "116.397,39.918",
                            "tel": "010-85007421",
                        }
                    ],
                }
            }
        ),
    )

    service = amap_service.AmapService()
    pois = await service.search_poi("历史文化", "北京")

    assert len(pois) == 1
    assert pois[0].name == "故宫博物院"
    assert pois[0].address == "北京市东城区景山前街4号"
    assert pois[0].location.longitude == 116.397
    assert pois[0].location.latitude == 39.918


@pytest.mark.asyncio
async def test_get_weather_maps_amap_http_response(monkeypatch):
    monkeypatch.setattr(amap_service, "get_settings", lambda: _FakeSettings())
    monkeypatch.setattr(
        amap_service.httpx,
        "AsyncClient",
        _make_async_client(
            {
                "/v3/geocode/geo": {
                    "status": "1",
                    "geocodes": [{"adcode": "110101", "location": "116.397,39.918"}],
                },
                "/v3/weather/weatherInfo": {
                    "status": "1",
                    "forecasts": [
                        {
                            "casts": [
                                {
                                    "date": "2025-06-01",
                                    "dayweather": "晴",
                                    "nightweather": "多云",
                                    "daytemp": "28",
                                    "nighttemp": "18",
                                    "daywind": "东北风",
                                    "daypower": "3级",
                                }
                            ]
                        }
                    ],
                },
            }
        ),
    )

    service = amap_service.AmapService()
    weather = await service.get_weather("北京")

    assert len(weather) == 1
    assert weather[0].date == "2025-06-01"
    assert weather[0].day_weather == "晴"
    assert weather[0].night_weather == "多云"
    assert weather[0].day_temp == 28
    assert weather[0].wind_direction == "东北风"
