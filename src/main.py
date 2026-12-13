"""FastAPI entry point for the MCP Streamable HTTP server."""

import os
import re
import secrets
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from mcp.server import MCPServer
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


_BEARER_TOKEN_RE = re.compile(rb"[A-Za-z0-9\-._~+/]+=*")


def _get_mcp_api_key() -> str:
    api_key = os.getenv("MCP_API_KEY")
    if not api_key or not api_key.strip():
        raise RuntimeError("MCP_API_KEY must be configured for the HTTP server.")
    return api_key


def _get_mcp_host() -> str:
    host = os.getenv("MCP_HOST") or "127.0.0.1"
    if host.casefold() not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("MCP_HOST must be a loopback host for local-only operation.")
    return host


def _load_server_configuration() -> tuple[str, MCPServer]:
    load_dotenv()
    api_key = _get_mcp_api_key()
    from server import server as configured_server

    return api_key, configured_server


MCP_API_KEY, mcp_server = _load_server_configuration()
MCP_HOST = _get_mcp_host()

try:
    MCP_PORT = int(os.getenv("MCP_PORT", "8080"))
except ValueError:
    raise ValueError("MCP_PORT must be an integer.") from None
if not 1 <= MCP_PORT <= 65535:
    raise ValueError("MCP_PORT must be between 1 and 65535.")


class MCPAPIKeyMiddleware:
    def __init__(self, app: ASGIApp, api_key: str):
        self.app = app
        self._api_key = api_key.encode("utf-8")

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or not (
            path == "/mcp" or path.startswith("/mcp/")
        ):
            await self.app(scope, receive, send)
            return

        authorization_headers = [
            value
            for name, value in scope["headers"]
            if name.lower() == b"authorization"
        ]
        token = self._bearer_token(authorization_headers)
        if token is None or not secrets.compare_digest(self._api_key, token):
            response = JSONResponse(
                {"detail": "Unauthorized"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)

    @staticmethod
    def _bearer_token(authorization_headers: list[bytes]) -> bytes | None:
        if len(authorization_headers) != 1:
            return None

        scheme, separator, token = authorization_headers[0].partition(b" ")
        if (
            scheme.lower() != b"bearer"
            or not separator
            or not token
            or _BEARER_TOKEN_RE.fullmatch(token) is None
        ):
            return None
        return token


mcp_transport_app = mcp_server.streamable_http_app(
    streamable_http_path="/mcp",
    host=MCP_HOST,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/", mcp_transport_app)
app.add_middleware(MCPAPIKeyMiddleware, api_key=MCP_API_KEY)


def main() -> None:
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT, access_log=False)


if __name__ == "__main__":
    main()
