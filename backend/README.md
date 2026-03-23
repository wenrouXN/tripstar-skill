# TripStar Backend

TripStar 后端服务层和持久化实现。

## 架构概览

```
backend/
├── app/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── trip.py          # 行程规划 API
│   │   │   └── events.py        # SSE 进度流
│   │   └── main.py              # FastAPI 主应用
│   ├── core/
│   │   └── config.py            # 配置管理
│   ├── db/
│   │   └── database.py          # 数据库配置 (SQLAlchemy 2.0)
│   ├── models/
│   │   └── trip_models.py       # 数据库模型
│   ├── services/
│   │   ├── trip_service.py      # 规划核心逻辑
│   │   ├── session_service.py   # 会话管理
│   │   ├── progress_service.py  # 进度发布
│   │   └── chat_service.py      # 聊天服务
│   └── mcp/
│       ├── server.py            # FastMCP 挂载
│       ├── tools.py             # MCP 工具定义
│       └── resources.py         # MCP 资源定义
├── tests/
│   ├── test_services.py         # 服务层测试
│   └── test_database.py         # 数据库模型测试
└── requirements.txt             # 依赖
```

## 数据库模型

### trip_sessions 表
- 会话信息（ID、城市、日期、状态、进度等）
- 关联 tasks、plan、messages

### trip_tasks 表
- 任务状态（景点搜索、天气查询、酒店搜索、行程生成、知识图谱）
- 进度追踪、结果存储

### trip_plans 表
- 规划结果（JSON 格式存储）
- 知识图谱数据

### trip_chat_messages 表
- 聊天历史
- 角色（user/assistant/system）

## API 端点

### 行程规划
- `POST /api/trip/plan` - 异步创建行程
- `POST /api/trip/plan/sync` - 同步创建行程
- `GET /api/trip/{session_id}` - 获取行程详情
- `GET /api/trip/{session_id}/status` - 获取状态
- `GET /api/trip/` - 列出行程
- `DELETE /api/trip/{session_id}` - 删除行程

### 聊天
- `POST /api/trip/{session_id}/chat` - 发送消息
- `GET /api/trip/{session_id}/chat/history` - 获取历史

### 进度流 (SSE)
- `GET /api/events/{session_id}` - SSE 进度流
- `GET /api/events/{session_id}/latest` - 最新进度

### MCP
- `GET /mcp` - MCP 端点
- `GET /mcp/sse` - MCP SSE 流

## 快速开始

### 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 运行服务

```bash
python -m app.api.main
```

或

```bash
uvicorn app.api.main:app --reload
```

### 运行测试

```bash
pytest tests/ -v
```

## MCP 工具

- `plan_trip` - 规划行程
- `search_attractions` - 搜索景点
- `get_weather` - 获取天气
- `chat_about_trip` - 行程问答

## MCP 资源

- `trip://{session_id}` - 行程详情
- `session://list` - 会话列表
- `config://api` - API 配置
- `help://planning` - 规划帮助

## 技术栈

- **框架**: FastAPI + SQLAlchemy 2.0
- **数据库**: SQLite (aiosqlite for async)
- **MCP**: FastMCP 2.0+
- **Python**: >= 3.10
