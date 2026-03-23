"""Main API router and application setup"""

from fastapi import FastAPI, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.app.core.config import get_settings
from backend.app.db.database import create_tables, close_db_connections
from backend.app.api.routes import trip, events
from backend.app.mcp.server import mcp


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler"""
    # Startup
    print(f"🚀 Starting {settings.app_name}...")

    # Create database tables
    await create_tables()

    yield

    # Shutdown
    print("🛑 Shutting down...")
    await close_db_connections()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application"""

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="TripStar - Intelligent Trip Planning API",
        lifespan=lifespan,
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Create main API router
    api_router = APIRouter(prefix="/api")

    # Include sub-routers
    api_router.include_router(trip.router)
    api_router.include_router(events.router)

    # Include main API router
    app.include_router(api_router)

    # Mount MCP server
    from backend.app.mcp.server import create_mcp_app

    mcp_app = create_mcp_app()
    app.mount("/mcp", mcp_app)

    # Root endpoint
    @app.get("/")
    async def root():
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "status": "running",
            "endpoints": {
                "api": "/api",
                "mcp": "/mcp",
                "docs": "/docs",
            },
        }

    # Health check
    @app.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "version": settings.app_version,
        }

    return app


# Create the application instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.app.api.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
