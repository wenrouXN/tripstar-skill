# TripStar Docker 镜像 - 多阶段构建
# 阶段1: 构建前端 (如果存在)
# 阶段2: Python 后端 + 前端静态文件

# ============================================
# 阶段1: 前端构建 (Node.js 18)
# ============================================
FROM node:18-alpine AS frontend-builder

WORKDIR /app/frontend

# 检查是否存在前端代码，如果有则构建
COPY frontend/package*.json ./
RUN if [ -f package.json ]; then npm install; fi

COPY frontend/ ./
RUN if [ -f package.json ]; then npm run build; else mkdir -p dist; fi

# ============================================
# 阶段2: Python 后端
# ============================================
FROM python:3.11-slim AS backend

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app \
    APP_HOME=/app \
    PORT=7860

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR $APP_HOME

# 创建非 root 用户
RUN groupadd -r tripstar && useradd -r -g tripstar -u 1000 tripstar

# 复制依赖文件
COPY requirements.txt .
COPY backend/requirements.txt ./backend/requirements.txt
RUN if [ -f requirements.web.txt ]; then cp requirements.web.txt .; fi

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r backend/requirements.txt && \
    if [ -f requirements.web.txt ]; then pip install --no-cache-dir -r requirements.web.txt; fi

# 安装 Uvicorn + Gunicorn
RUN pip install --no-cache-dir uvicorn[standard] gunicorn fastapi

# 复制应用代码
COPY backend/ ./backend/
COPY tripstar_skill/ ./tripstar_skill/
COPY scripts/ ./scripts/
COPY SKILL.md .
COPY README.md .

# 复制前端构建产物 (如果存在)
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# 创建数据目录
RUN mkdir -p /app/data /app/logs && \
    chown -R tripstar:tripstar /app

# 复制启动脚本
COPY start.sh /start.sh
RUN chmod +x /start.sh

# 切换到非 root 用户
USER tripstar

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# 暴露端口
EXPOSE ${PORT}

# 启动命令
ENTRYPOINT ["/start.sh"]
