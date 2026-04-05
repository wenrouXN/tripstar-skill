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
export WORKERS=${WORKERS:-1}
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
    log_info "数据库文件不存在，将在应用启动时按 SQLAlchemy 模型初始化"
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

    log_success "Web 服务启动中..."
    exec gunicorn "backend.app.api.main:app" \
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
