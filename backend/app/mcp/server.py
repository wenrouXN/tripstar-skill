"""MCP Server implementation for TripStar using FastMCP"""

import json
from typing import AsyncIterator
from contextlib import asynccontextmanager

from fastmcp import FastMCP, Context

from backend.app.core.config import get_settings
from backend.app.mcp.tools import register_tools
from backend.app.mcp.resources import register_resources


# Get settings
settings = get_settings()


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[dict]:
    """Manage application lifecycle"""
    # Startup
    print(f"🚀 Starting {settings.app_name} MCP Server...")

    # Initialize any resources here
    yield {
        "app_name": settings.app_name,
        "version": settings.app_version,
    }

    # Shutdown
    print("🛑 Shutting down MCP Server...")


# Create FastMCP instance
mcp = FastMCP(
    settings.mcp_server_name,
    instructions="""TripStar MCP Server - 智能旅行规划服务

Available tools for trip planning:
- plan_trip: Create a new trip plan
- get_trip_plan: Retrieve an existing trip plan
- search_attractions: Search for attractions in a city
- get_weather: Get weather information for a city

Available resources:
- trip://{session_id}: Get trip plan details
- session://list: List all sessions
""",
    lifespan=app_lifespan,
)


# Register tools and resources
register_tools(mcp)
register_resources(mcp)


# SSE transport for streaming
async def handle_sse(request):
    """Handle SSE connections"""
    from fastmcp.server.sse import SseServerTransport

    transport = SseServerTransport("/mcp/messages")
    async with transport.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await mcp.run(
            streams[0],
            streams[1],
            mcp.create_initialization_options(),
        )


def create_mcp_app():
    """Create ASGI app for MCP server"""
    from starlette.applications import Starlette
    from starlette.routing import Route, Mount
    from starlette.responses import JSONResponse

    async def homepage(request):
        return JSONResponse(
            {
                "name": settings.mcp_server_name,
                "version": settings.app_version,
                "status": "running",
                "protocol": "mcp",
            }
        )

    async def mcp_endpoint(request):
        """Main MCP endpoint"""
        if request.method == "GET":
            return await handle_sse(request)
        elif request.method == "POST":
            body = await request.json()
            # Handle JSON-RPC messages
            result = await mcp.handle_message(body)
            return JSONResponse(result)
        return JSONResponse({"error": "Method not allowed"}, status_code=405)

    routes = [
        Route("/", homepage),
        Route("/mcp", mcp_endpoint),
        Route("/mcp/sse", mcp_endpoint),
    ]

    return Starlette(routes=routes)


# For direct execution
if __name__ == "__main__":
    mcp.run(transport="stdio")
