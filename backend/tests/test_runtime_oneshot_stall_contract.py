import asyncio
from importlib import import_module
from pathlib import Path
import sys

import httpx
import pytest


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


database = import_module("backend.app.db.database")
trip_planner_agent = import_module("tripstar_skill.agents.trip_planner_agent")
schemas = import_module("tripstar_skill.models.schemas")

Location = schemas.Location
POIInfo = schemas.POIInfo
TripRequest = schemas.TripRequest
WeatherInfo = schemas.WeatherInfo


class _FakeSettings:
    vite_amap_web_key = "fake-key"
    database_url = "sqlite:///app/data/tripstar.db"
    database_echo = False
    agent_step_timeout_seconds = 30.0
    openai_api_key = "fake-llm-key"
    openai_base_url = "https://llm.example.test/v1"
    openai_model = "fake-model"


class _RecordingAmapService:
    def __init__(self):
        self.search_calls = []
        self.weather_calls = []

    async def search_poi(self, keywords: str, city: str, citylimit: bool = True):
        self.search_calls.append((keywords, city, citylimit))
        if "酒店" in keywords:
            return [
                POIInfo(
                    id="hotel-1",
                    name="北京示例酒店",
                    type="酒店服务",
                    address="北京市东城区酒店路1号",
                    location=Location(longitude=116.41, latitude=39.91),
                    tel="010-12345678",
                )
            ]

        return [
            POIInfo(
                id="poi-1",
                name="故宫博物院",
                type="风景名胜",
                address="北京市东城区景山前街4号",
                location=Location(longitude=116.397, latitude=39.918),
                tel="010-85007421",
            )
        ]

    async def get_weather(self, city: str):
        self.weather_calls.append(city)
        return [
            WeatherInfo(
                date="2025-06-01",
                day_weather="晴",
                night_weather="多云",
                day_temp=28,
                night_temp=18,
                wind_direction="东北风",
                wind_power="3级",
            )
        ]


class _FakePlannerAsyncClient:
    last_url = ""
    last_payload = {}
    last_headers = {}

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json=None, headers=None):
        type(self).last_url = url
        type(self).last_payload = json
        type(self).last_headers = headers
        return _FakePlannerResponse()


class _FakePlannerResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {
            "choices": [
                {
                    "message": {
                        "content": """```json
{
  "city": "北京",
  "start_date": "2025-06-01",
  "end_date": "2025-06-03",
  "days": [
    {
      "date": "2025-06-01",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "公共交通",
      "accommodation": "经济型酒店",
      "hotel": {
        "name": "北京示例酒店",
        "address": "北京市东城区酒店路1号",
        "location": {"longitude": 116.41, "latitude": 39.91},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离景点2公里",
        "type": "经济型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "故宫博物院",
          "address": "北京市东城区景山前街4号",
          "location": {"longitude": 116.397, "latitude": 39.918},
          "visit_duration": 120,
          "description": "明清皇家宫殿博物馆",
          "category": "历史文化",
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
      "date": "2025-06-01",
      "day_weather": "晴",
      "night_weather": "多云",
      "day_temp": 28,
      "night_temp": 18,
      "wind_direction": "东北风",
      "wind_power": "3级"
    }
  ],
  "overall_suggestions": "总体建议",
  "budget": {
    "total_attractions": 60,
    "total_hotels": 400,
    "total_meals": 160,
    "total_transportation": 50,
    "total": 670
  }
}
```"""
                    }
                }
            ]
        }


class _TimeoutPlannerAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json=None, headers=None):
        raise httpx.TimeoutException("planner timeout")


class _SlowSuccessfulPlannerAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json=None, headers=None):
        await asyncio.sleep(0.03)
        return _FakePlannerResponse()


class _ProgressRecorder:
    def __init__(self):
        self.events = []

    async def __call__(self, progress: int, message: str):
        self.events.append((progress, message))


async def _fake_generation_sleep(_seconds: float):
    return None


async def _real_short_sleep(seconds: float):
    await asyncio.sleep(0.001 if seconds > 0 else 0)


@pytest.mark.asyncio
async def test_trip_planner_uses_http_amap_service_results(monkeypatch):
    fake_service = _RecordingAmapService()
    progress_recorder = _ProgressRecorder()

    monkeypatch.setenv("LLM_API_KEY", "fake-llm-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("LLM_MODEL_ID", "fake-model")
    monkeypatch.setattr(trip_planner_agent, "get_settings", lambda: _FakeSettings())
    monkeypatch.setattr(trip_planner_agent, "get_amap_service", lambda: fake_service)
    monkeypatch.setattr(
        trip_planner_agent.httpx, "AsyncClient", _FakePlannerAsyncClient
    )

    planner = trip_planner_agent.MultiAgentTripPlanner()

    request = TripRequest(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        travel_days=3,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化"],
    )

    result = await planner.plan_trip(request, progress_recorder)

    assert fake_service.search_calls == [
        ("历史文化", "北京", True),
        ("经济型酒店", "北京", True),
    ]
    assert fake_service.weather_calls == ["北京"]
    planner_query = _FakePlannerAsyncClient.last_payload["messages"][1]["content"]
    assert (
        _FakePlannerAsyncClient.last_url
        == "https://llm.example.test/v1/chat/completions"
    )
    assert _FakePlannerAsyncClient.last_payload["model"] == "fake-model"
    assert (
        _FakePlannerAsyncClient.last_headers["Authorization"] == "Bearer fake-llm-key"
    )
    assert "故宫博物院" in planner_query
    assert "北京示例酒店" in planner_query
    assert "日期: 2025-06-01; 白天: 晴" in planner_query
    assert progress_recorder.events == [
        (10, "正在搜索景点..."),
        (30, "正在查询天气..."),
        (50, "正在搜索酒店..."),
        (70, "正在生成行程..."),
    ]
    assert result.city == "北京"
    assert result.days[0].attractions[0].name == "故宫博物院"


@pytest.mark.asyncio
async def test_trip_planner_keeps_emitting_progress_beyond_95_when_llm_is_slow(
    monkeypatch,
):
    fake_service = _RecordingAmapService()
    progress_recorder = _ProgressRecorder()

    class _SlowSettings(_FakeSettings):
        agent_step_timeout_seconds = 1.0

    monkeypatch.setenv("LLM_API_KEY", "fake-llm-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("LLM_MODEL_ID", "fake-model")
    monkeypatch.setattr(trip_planner_agent, "get_settings", lambda: _SlowSettings())
    monkeypatch.setattr(trip_planner_agent, "get_amap_service", lambda: fake_service)
    monkeypatch.setattr(
        trip_planner_agent.httpx, "AsyncClient", _SlowSuccessfulPlannerAsyncClient
    )
    original_sleep = trip_planner_agent.asyncio.sleep

    async def _patched_sleep(seconds: float):
        if seconds >= 5:
            await original_sleep(0.001)
            return
        await original_sleep(seconds)

    monkeypatch.setattr(trip_planner_agent.asyncio, "sleep", _patched_sleep)

    planner = trip_planner_agent.MultiAgentTripPlanner()
    request = TripRequest(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        travel_days=3,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化"],
    )

    result = await planner.plan_trip(request, progress_recorder)

    assert result.city == "北京"
    assert progress_recorder.events[:9] == [
        (10, "正在搜索景点..."),
        (30, "正在查询天气..."),
        (50, "正在搜索酒店..."),
        (70, "正在生成行程..."),
        (75, "正在生成行程草稿..."),
        (80, "正在优化景点与交通顺序..."),
        (85, "正在完善餐饮与预算建议..."),
        (90, "正在整理最终输出..."),
        (95, "正在校验结果结构..."),
    ]
    assert any(progress > 95 for progress, _ in progress_recorder.events)
    assert any(progress == 99 for progress, _ in progress_recorder.events)


def test_database_url_resolves_to_container_data_dir_without_double_app(monkeypatch):
    monkeypatch.setattr(database, "get_settings", lambda: _FakeSettings())
    monkeypatch.setattr(Path, "mkdir", lambda self, parents=False, exist_ok=False: None)

    assert database.get_database_url() == "sqlite+aiosqlite:////app/data/tripstar.db"


def test_sqlite_schema_lock_path_is_derived_from_database_url():
    assert database._get_sqlite_schema_lock_path(
        "sqlite+aiosqlite:////app/data/tripstar.db"
    ) == Path("/app/data/tripstar.db.schema.lock")
    assert database._get_sqlite_schema_lock_path(
        "postgresql+asyncpg://tripstar:test@db/tripstar"
    ) is None


@pytest.mark.asyncio
async def test_create_tables_serializes_sqlite_schema_init(monkeypatch):
    events = []

    class _FakeConn:
        async def run_sync(self, fn):
            events.append(("run_sync", getattr(fn, "__name__", str(fn))))

    class _FakeBegin:
        async def __aenter__(self):
            events.append(("begin_enter", None))
            return _FakeConn()

        async def __aexit__(self, exc_type, exc, tb):
            events.append(("begin_exit", exc_type.__name__ if exc_type else None))
            return False

    class _FakeEngine:
        def begin(self):
            events.append(("engine_begin", None))
            return _FakeBegin()

    class _FakeLock:
        def __enter__(self):
            events.append(("lock_enter", None))
            return self

        def __exit__(self, exc_type, exc, tb):
            events.append(("lock_exit", exc_type.__name__ if exc_type else None))
            return False

    monkeypatch.setattr(
        database,
        "get_database_url",
        lambda: "sqlite+aiosqlite:////app/data/tripstar.db",
    )
    monkeypatch.setattr(database, "init_engine", lambda: _FakeEngine())
    monkeypatch.setattr(
        database,
        "_sqlite_schema_lock",
        lambda database_url: _FakeLock(),
        raising=False,
    )

    await database.create_tables()

    assert events == [
        ("lock_enter", None),
        ("engine_begin", None),
        ("begin_enter", None),
        ("run_sync", "create_all"),
        ("begin_exit", None),
        ("lock_exit", None),
    ]


@pytest.mark.asyncio
async def test_trip_planner_times_out_stalled_planner_agent_and_returns_fallback(
    monkeypatch,
):
    class _TimeoutSettings(_FakeSettings):
        agent_step_timeout_seconds = 0.01

    monkeypatch.setenv("LLM_API_KEY", "fake-llm-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("LLM_MODEL_ID", "fake-model")
    monkeypatch.setattr(trip_planner_agent, "get_settings", lambda: _TimeoutSettings())
    monkeypatch.setattr(
        trip_planner_agent, "get_amap_service", lambda: _RecordingAmapService()
    )
    monkeypatch.setattr(
        trip_planner_agent.httpx, "AsyncClient", _TimeoutPlannerAsyncClient
    )

    planner = trip_planner_agent.MultiAgentTripPlanner()

    request = TripRequest(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        travel_days=3,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化"],
    )

    result = await planner.plan_trip(request)

    assert result.city == "北京"
    assert result.weather_info == []
    assert result.days[0].attractions[0].name == "北京景点1"
