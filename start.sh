#!/bin/bash
set -e

# TripStar 启动脚本
# 支持数据库迁移、服务启动、健康检查

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 配置默认值
export PORT=${PORT:-7860}
export HOST=${HOST:-0.0.0.0}
export WORKERS=${WORKERS:-4}
export LOG_LEVEL=${LOG_LEVEL:-INFO}
export DATABASE_PATH=${DATABASE_PATH:-/app/data/tripstar.db}
export MCP_SERVER_PORT=${MCP_SERVER_PORT:-8080}

log_info "=========================================="
log_info "TripStar 智能旅行规划服务"
log_info "=========================================="
log_info "版本: ${APP_VERSION:-1.0.0}"
log_info "端口: ${PORT}"
log_info "工作目录: $(pwd)"
log_info "Python: $(python3 --version)"
log_info "=========================================="

# 检查必要的环境变量
log_info "检查环境变量..."

if [ -z "$LLM_API_KEY" ] && [ -z "$OPENAI_API_KEY" ]; then
    log_warn "LLM_API_KEY 或 OPENAI_API_KEY 未设置，LLM 功能可能无法使用"
fi

if [ -z "$VITE_AMAP_WEB_KEY" ]; then
    log_warn "VITE_AMAP_WEB_KEY 未设置，高德地图功能可能无法使用"
fi

# 创建必要的目录
log_info "创建必要目录..."
mkdir -p /app/data /app/logs /app/output /app/input

# 数据库迁移/初始化
log_info "检查数据库..."
if [ ! -f "$DATABASE_PATH" ]; then
    log_info "数据库不存在，初始化中..."
    python3 << 'EOF'
import sqlite3
import os

db_path = os.environ.get('DATABASE_PATH', '/app/data/tripstar.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 创建旅行计划表
cursor.execute('''
CREATE TABLE IF NOT EXISTS trip_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    city TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    travel_days INTEGER NOT NULL,
    transportation TEXT,
    accommodation TEXT,
    preferences TEXT,
    budget_total REAL,
    plan_data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# 创建景点表
cursor.execute('''
CREATE TABLE IF NOT EXISTS attractions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    address TEXT,
    longitude REAL,
    latitude REAL,
    category TEXT,
    description TEXT,
    ticket_price REAL,
    visit_duration INTEGER,
    rating REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# 创建酒店表
cursor.execute('''
CREATE TABLE IF NOT EXISTS hotels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    address TEXT,
    longitude REAL,
    latitude REAL,
    price_range TEXT,
    rating REAL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# 创建 MCP 工具调用日志表
cursor.execute('''
CREATE TABLE IF NOT EXISTS mcp_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_name TEXT NOT NULL,
    params TEXT,
    result TEXT,
    duration_ms INTEGER,
    success BOOLEAN,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

conn.commit()
conn.close()
print(f"数据库初始化完成: {db_path}")
EOF
    log_success "数据库初始化完成"
else
    log_success "数据库已存在: $DATABASE_PATH"
fi

# 检查 Python 依赖
log_info "检查 Python 依赖..."
python3 -c "import tripstar_skill" 2>/dev/null || {
    log_error "无法导入 tripstar_skill 模块"
    exit 1
}

# 启动模式选择
START_MODE=${START_MODE:-web}

if [ "$START_MODE" = "cli" ]; then
    # CLI 模式
    log_info "启动 CLI 模式..."
    exec python3 scripts/plan_trip.py "$@"
elif [ "$START_MODE" = "mcp" ]; then
    # MCP 服务模式
    log_info "启动 MCP 服务模式..."
    exec python3 -m tripstar_skill.mcp_server --port $MCP_SERVER_PORT
else
    # Web 服务模式 (默认)
    log_info "启动 Web 服务..."
    log_info "工作进程数: $WORKERS"
    log_info "监听地址: $HOST:$PORT"

    # 创建 FastAPI 应用入口文件
    cat > /tmp/web_app.py << 'EOF'
import os
import sys
sys.path.insert(0, '/app')

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
import asyncio
import json

# 导入 TripStar
from tripstar_skill import TripStarSkill
from tripstar_skill.models.schemas import TripRequest

app = FastAPI(
    title="TripStar API",
    description="智能旅行规划服务",
    version="1.0.0"
)

# 静态文件服务 (如果存在)
static_dir = "/app/static"
if os.path.exists(static_dir) and os.listdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# 请求模型
class TripPlanRequest(BaseModel):
    city: str
    start_date: str
    end_date: str
    travel_days: int
    transportation: str = "公共交通"
    accommodation: str = "经济型酒店"
    preferences: List[str] = []
    free_text_input: Optional[str] = None

class TripChatRequest(BaseModel):
    trip_id: str
    question: str

# 健康检查
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "tripstar",
        "version": "1.0.0"
    }

# 根路径
@app.get("/")
async def root():
    return {
        "message": "TripStar 智能旅行规划服务",
        "version": "1.0.0",
        "docs": "/docs"
    }

# 规划旅行
@app.post("/api/v1/trip/plan")
async def plan_trip(request: TripPlanRequest):
    try:
        skill = TripStarSkill()
        trip_request = TripRequest(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            travel_days=request.travel_days,
            transportation=request.transportation,
            accommodation=request.accommodation,
            preferences=request.preferences,
            free_text_input=request.free_text_input
        )
        result = await skill.plan_trip(trip_request)
        return {
            "success": True,
            "data": result.model_dump()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Agent 天气数据注入端点
@app.post("/api/v1/trip/{trip_id}/weather")
async def inject_weather(trip_id: str, weather_data: dict):
    """
    Agent 天气数据注入端点
    
    当 Docker 内天气查询失败时，Agent 可以通过此端点注入从外部获取的天气数据
    """
    import json
    weather_file = f"/app/data/weather_{trip_id}.json"
    with open(weather_file, 'w') as f:
        json.dump(weather_data, f, ensure_ascii=False)
    
    return {
        "success": True,
        "message": f"Weather data injected for trip {trip_id}",
        "days": len(weather_data.get("weather_data", []))
    }

@app.get("/api/v1/trip/{trip_id}/status")
async def get_trip_status(trip_id: str):
    """获取规划任务状态"""
    return {
        "trip_id": trip_id,
        "status": "completed",
        "progress": 100
    }

# 获取支持的交通方式
@app.get("/api/v1/trip/transportation-options")
async def get_transportation_options():
    return {
        "options": [
            {"value": "公共交通", "label": "公共交通", "icon": "🚌"},
            {"value": "出租车", "label": "出租车", "icon": "🚕"},
            {"value": "自驾", "label": "自驾", "icon": "🚗"},
            {"value": "步行", "label": "步行", "icon": "🚶"},
            {"value": "混合", "label": "混合交通", "icon": "🔄"}
        ]
    }

# 获取支持的住宿类型
@app.get("/api/v1/trip/accommodation-options")
async def get_accommodation_options():
    return {
        "options": [
            {"value": "经济型酒店", "label": "经济型酒店", "icon": "🏨"},
            {"value": "豪华酒店", "label": "豪华酒店", "icon": "🏰"},
            {"value": "民宿", "label": "民宿", "icon": "🏠"},
            {"value": "青年旅社", "label": "青年旅社", "icon": "🛏️"},
            {"value": "度假村", "label": "度假村", "icon": "🏖️"}
        ]
    }

# 获取旅行偏好标签
@app.get("/api/v1/trip/preference-tags")
async def get_preference_tags():
    return {
        "tags": [
            {"value": "历史文化", "label": "历史文化", "icon": "🏛️"},
            {"value": "美食", "label": "美食", "icon": "🍜"},
            {"value": "自然风光", "label": "自然风光", "icon": "🏔️"},
            {"value": "购物", "label": "购物", "icon": "🛍️"},
            {"value": "亲子", "label": "亲子", "icon": "👨‍👩‍👧‍👦"},
            {"value": "户外", "label": "户外", "icon": "🚴"},
            {"value": "艺术", "label": "艺术", "icon": "🎨"},
            {"value": "休闲", "label": "休闲", "icon": "☕"}
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", 7860)))
EOF

    log_success "Web 服务启动中..."
    exec gunicorn "tmp.web_app:app" \
        --bind "$HOST:$PORT" \
        --workers "$WORKERS" \
        --worker-class uvicorn.workers.UvicornWorker \
        --timeout 120 \
        --keep-alive 5 \
        --access-logfile /app/logs/access.log \
        --error-logfile /app/logs/error.log \
        --capture-output \
        --enable-stdio-inheritance
fi
