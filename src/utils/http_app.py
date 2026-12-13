"""FastAPI application factory for the MCP Streamable HTTP server."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from .http_security import (
    MCPAPIKeyMiddleware,
    MCPTransportSecurityHeaderNormalization,
)
from .intro_page import INTRODUCTION_HTML


def _create_http_app(
    configured_server: MCPServer,
    api_key: str,
    host: str,
    *,
    stateless_http: bool = False,
    transport_security: TransportSecuritySettings | None = None,
) -> FastAPI:
    mcp_transport_app = configured_server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=stateless_http,
        transport_security=transport_security,
        host=host,
    )
    if transport_security is not None:
        mcp_transport_app = MCPTransportSecurityHeaderNormalization(mcp_transport_app)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        async with configured_server.session_manager.run():
            yield

    app = FastAPI(lifespan=lifespan)
    intro_image_path = Path(__file__).with_name("intro_image.jpeg")

    @app.get("/", response_class=HTMLResponse)
    async def introduction() -> str:
        return INTRODUCTION_HTML

    @app.get("/intro-image.jpeg", include_in_schema=False)
    async def intro_image() -> FileResponse:
        return FileResponse(intro_image_path, media_type="image/jpeg")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.mount("/", mcp_transport_app)
    app.add_middleware(
        MCPAPIKeyMiddleware,
        api_key=api_key,
        post_only=stateless_http,
    )
    return app
