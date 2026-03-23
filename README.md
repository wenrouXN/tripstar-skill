# TripStar Skill

TripStar 智能旅行规划 Skill - 基于多智能体协作的行程规划服务

## 概述

TripStar 是一个智能旅行规划 Skill，通过多智能体协作（景点搜索、天气查询、酒店推荐、行程规划）生成详细的旅行计划。集成高德地图 MCP 服务，支持 POI 搜索、路线规划、天气查询等功能。

## 功能特性

- **多智能体协作规划**：4 个专业 Agent 协同工作
  - 景点搜索 Agent：搜索目的地景点信息
  - 天气查询 Agent：获取旅行期间天气
  - 酒店推荐 Agent：推荐合适住宿
  - 行程规划 Agent：整合信息生成完整行程

- **高德地图 MCP 集成**：
  - POI 搜索与详情查询
  - 路线规划（步行/驾车/公交）
  - 天气查询
  - 地理编码

- **知识图谱生成**：从行程数据构建可视化知识图谱

- **预算计算**：自动计算景点、酒店、餐饮、交通费用

## 安装

### 环境要求

- Python >= 3.10
- Docker (可选)

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置环境变量

创建 `.env` 文件：

```bash
# LLM 配置
LLM_API_KEY=your_llm_api_key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL_ID=gpt-4
LLM_TIMEOUT=600

# 高德地图 API Key
VITE_AMAP_WEB_KEY=your_amap_web_key

# Unsplash API (可选)
UNSPLASH_ACCESS_KEY=your_unsplash_key
UNSPLASH_SECRET_KEY=your_unsplash_secret

# 日志级别
LOG_LEVEL=INFO
```

## 使用方法

### 1. CLI 命令行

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

# 查看帮助
python scripts/plan_trip.py --help
```

### 2. Python API

```python
import asyncio
from tripstar_skill import TripStarSkill
from tripstar_skill.models.schemas import TripRequest

async def main():
    # 初始化 Skill
    skill = TripStarSkill()

    # 创建请求
    request = TripRequest(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        travel_days=3,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化", "美食"]
    )

    # 调用规划
    result = await skill.plan_trip(request)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())
```

### 3. Docker

```bash
# 构建镜像
docker-compose -f docker-compose.skill.yaml build

# 启动服务
docker-compose -f docker-compose.skill.yaml up -d

# 执行规划
docker-compose -f docker-compose.skill.yaml exec tripstar-skill \
  python scripts/plan_trip.py --city 北京 --days 3 --output /app/output/result.json

# 查看日志
docker-compose -f docker-compose.skill.yaml logs -f

# 停止服务
docker-compose -f docker-compose.skill.yaml down
```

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
    "weather_info": [...],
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

## 项目结构

```
tripstar-skill/
├── SKILL.md                    # Skill 定义文档
├── README.md                   # 使用文档
├── requirements.txt            # Python 依赖
├── Dockerfile.skill            # Skill 专用 Dockerfile
├── docker-compose.skill.yaml   # Skill 专用编排
├── scripts/
│   └── plan_trip.py           # CLI 入口脚本
└── tripstar_skill/
    ├── __init__.py            # 包入口，TripStarSkill 类
    ├── config.py              # 配置管理
    ├── models/
    │   ├── __init__.py
    │   └── schemas.py         # Pydantic 模型
    ├── agents/
    │   ├── __init__.py
    │   └── trip_planner_agent.py  # 多智能体规划
    └── services/
        ├── __init__.py
        ├── amap_service.py        # 高德 MCP 服务
        ├── llm_service.py         # LLM 封装
        ├── knowledge_graph_service.py  # 知识图谱
        ├── chat_service.py        # 行程问答
        └── unsplash_service.py    # 图片服务
```

## 许可证

MIT License
