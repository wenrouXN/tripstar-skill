"""Main API router and application setup"""

from pathlib import Path
from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from backend.app.core.config import get_settings
from backend.app.db.database import create_tables, close_db_connections
from backend.app.api.routes import trip, events
from backend.app.mcp.server import mcp


settings = get_settings()
ROOT_DIR = Path(__file__).resolve().parents[3]
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"
STATIC_DIR = ROOT_DIR / "static"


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

    # Health check
    @app.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "version": settings.app_version,
        }

    frontend_directory = None
    for candidate in (FRONTEND_DIST_DIR, STATIC_DIR):
        if candidate.exists():
            frontend_directory = candidate
            break

    if frontend_directory is not None:
        assets_dir = frontend_directory / "assets"
        if assets_dir.exists():
            app.mount(
                "/assets",
                StaticFiles(directory=assets_dir),
                name="frontend-assets",
            )

        index_file = frontend_directory / "index.html"
        if index_file.exists():

            @app.get("/", include_in_schema=False)
            async def frontend_index():
                return FileResponse(index_file)

            @app.get("/{full_path:path}", include_in_schema=False)
            async def spa_fallback(full_path: str):
                if full_path.startswith(("api/", "mcp", "health")):
                    raise HTTPException(status_code=404, detail="Not found")

                candidate = (frontend_directory / full_path).resolve()
                try:
                    candidate.relative_to(frontend_directory.resolve())
                except ValueError as exc:
                    raise HTTPException(status_code=404, detail="Not found") from exc

                if candidate.is_file():
                    return FileResponse(candidate)

                return FileResponse(index_file)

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
