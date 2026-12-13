"""FastAPI entry point for the MCP Streamable HTTP server."""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import uvicorn
from fastapi import FastAPI

from server import server as mcp_server


MCP_HOST = os.getenv("MCP_HOST") or "127.0.0.1"

try:
    MCP_PORT = int(os.getenv("MCP_PORT", "8080"))
except ValueError:
    raise ValueError("MCP_PORT must be an integer.") from None
if not 1 <= MCP_PORT <= 65535:
    raise ValueError("MCP_PORT must be between 1 and 65535.")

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


def main() -> None:
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT)


if __name__ == "__main__":
    main()
