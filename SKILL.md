# TripStar Skill

TripStar 智能旅行规划 Skill - 基于多智能体协作的行程规划服务

## 概述

TripStar 是一个智能旅行规划 Skill，通过多智能体协作（景点搜索、天气查询、酒店推荐、行程规划）生成详细的旅行计划。集成高德地图 MCP 服务，支持 POI 搜索、路线规划、天气查询等功能。

## 输入参数

| 参数名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| city | string | 是 | 目的地城市 | "北京" |
| start_date | string | 是 | 开始日期 (YYYY-MM-DD) | "2025-06-01" |
| end_date | string | 是 | 结束日期 (YYYY-MM-DD) | "2025-06-03" |
| travel_days | integer | 是 | 旅行天数 (1-30) | 3 |
| transportation | string | 是 | 交通方式 | "公共交通" |
| accommodation | string | 是 | 住宿偏好 | "经济型酒店" |
| preferences | array | 否 | 旅行偏好标签 | ["历史文化", "美食"] |
| free_text_input | string | 否 | 额外要求 | "希望多安排一些博物馆" |
| budget_level | string | 否 | 预算等级 (low/medium/high) | "medium" |
| travelers | integer | 否 | 旅行人数 | 2 |

## 输出结果

```json
{
  "success": true,
  "message": "旅行计划生成成功",
  "data": {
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
          "name": "酒店名称",
          "address": "酒店地址",
          "location": {"longitude": 116.397128, "latitude": 39.916527},
          "price_range": "300-500元",
          "rating": "4.5",
          "estimated_cost": 400
        },
        "attractions": [
          {
            "name": "景点名称",
            "address": "详细地址",
            "location": {"longitude": 116.397128, "latitude": 39.916527},
            "visit_duration": 120,
            "description": "景点描述",
            "category": "景点类别",
            "ticket_price": 60
          }
        ],
        "meals": [
          {"type": "breakfast", "name": "早餐推荐", "estimated_cost": 30},
          {"type": "lunch", "name": "午餐推荐", "estimated_cost": 50},
          {"type": "dinner", "name": "晚餐推荐", "estimated_cost": 80}
        ]
      }
    ],
    "weather_info": [
      {
        "date": "2025-06-01",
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
  },
  "graph_data": {
    "nodes": [...],
    "edges": [...],
    "categories": [...]
  }
}
```

## 调用方式

### 1. Python API

```python
from tripstar_skill import TripStarSkill

# 初始化 Skill
skill = TripStarSkill()

# 创建请求
request = {
    "city": "北京",
    "start_date": "2025-06-01",
    "end_date": "2025-06-03",
    "travel_days": 3,
    "transportation": "公共交通",
    "accommodation": "经济型酒店",
    "preferences": ["历史文化", "美食"]
}

# 调用规划
result = await skill.plan_trip(request)
print(result)
```

### 2. CLI 命令行

```bash
# 基础用法
python scripts/plan_trip.py --city 北京 --days 3

# 完整参数
python scripts/plan_trip.py \
  --city 北京 \
  --start-date 2025-06-01 \
  --end-date 2025-06-03 \
  --days 3 \
  --transportation 公共交通 \
  --accommodation 经济型酒店 \
  --preferences "历史文化,美食" \
  --output result.json

# 从 JSON 文件输入
python scripts/plan_trip.py --input request.json --output result.json
```

### 3. Docker

```bash
# 构建并启动
docker-compose -f docker-compose.skill.yaml up -d

# 查看日志
docker-compose -f docker-compose.skill.yaml logs -f

# 停止
docker-compose -f docker-compose.skill.yaml down
```

## 环境变量

| 变量名 | 说明 | 必填 |
|--------|------|------|
| LLM_API_KEY | LLM API 密钥 | 是 |
| LLM_BASE_URL | LLM API 基础 URL | 否 |
| LLM_MODEL_ID | LLM 模型 ID | 否 |
| LLM_TIMEOUT | LLM 超时时间(秒) | 否 |
| VITE_AMAP_WEB_KEY | 高德地图 Web API Key | 是 |
| UNSPLASH_ACCESS_KEY | Unsplash API Key | 否 |
| UNSPLASH_SECRET_KEY | Unsplash API Secret | 否 |
| LOG_LEVEL | 日志级别 (DEBUG/INFO/WARNING/ERROR) | 否 |

## 依赖

- Python >= 3.10
- hello-agents >= 0.2.4
- fastapi >= 0.115.0
- pydantic >= 2.0.0
- uvicorn >= 0.32.0
- httpx >= 0.27.0

## 核心功能

1. **多智能体协作规划**
   - 景点搜索 Agent：搜索目的地景点信息
   - 天气查询 Agent：获取旅行期间天气
   - 酒店推荐 Agent：推荐合适住宿
   - 行程规划 Agent：整合信息生成完整行程

2. **高德地图 MCP 集成**
   - POI 搜索与详情查询
   - 路线规划（步行/驾车/公交）
   - 天气查询
   - 地理编码

3. **知识图谱生成**
   - 从行程数据构建知识图谱
   - 包含节点：城市、日程、景点、酒店、餐饮、天气、预算
   - 支持可视化展示

4. **预算计算**
   - 自动计算景点门票费用
   - 酒店住宿费用估算
   - 餐饮费用预估
   - 交通费用估算

## 错误处理

| 错误码 | 说明 | 处理方式 |
|--------|------|----------|
| MISSING_CITY | 缺少城市参数 | 检查输入参数 |
| MISSING_DATES | 缺少日期参数 | 检查日期格式 |
| INVALID_DATE_RANGE | 日期范围无效 | 确保结束日期晚于开始日期 |
| LLM_ERROR | LLM 调用失败 | 检查 LLM 配置 |
| AMAP_ERROR | 高德 API 调用失败 | 检查高德 API Key |
| TIMEOUT | 请求超时 | 增加超时时间或简化请求 |

## 示例

### 示例请求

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

### 示例响应

```json
{
  "success": true,
  "message": "旅行计划生成成功",
  "data": {
    "city": "北京",
    "start_date": "2025-06-01",
    "end_date": "2025-06-03",
    "days": [...],
    "weather_info": [...],
    "overall_suggestions": "建议提前预订热门景点门票...",
    "budget": {
      "total_attractions": 180,
      "total_hotels": 1200,
      "total_meals": 480,
      "total_transportation": 200,
      "total": 2060
    }
  },
  "graph_data": {...}
}
```

## 许可证

MIT License
