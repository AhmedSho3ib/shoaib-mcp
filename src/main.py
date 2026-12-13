"""FastAPI entry point for the MCP Streamable HTTP server."""

import os

import uvicorn
from dotenv import load_dotenv
from mcp.server import MCPServer

if __package__:
    from .utils.http_app import _create_http_app
    from .utils.http_security import (
        _get_mcp_api_key,
        _get_mcp_host,
        _get_vercel_transport_security,
    )
else:
    from utils.http_app import _create_http_app
    from utils.http_security import (
        _get_mcp_api_key,
        _get_mcp_host,
        _get_vercel_transport_security,
    )


def _load_server_configuration() -> tuple[str, MCPServer]:
    load_dotenv()
    api_key = _get_mcp_api_key()
    if __package__:
        from .server import server as configured_server
    else:
        from server import server as configured_server

    return api_key, configured_server


MCP_API_KEY, mcp_server = _load_server_configuration()
MCP_HOST = _get_mcp_host()
VERCEL_DEPLOYMENT = os.getenv("VERCEL") == "1"
MCP_TRANSPORT_SECURITY = (
    _get_vercel_transport_security() if VERCEL_DEPLOYMENT else None
)

try:
    MCP_PORT = int(os.getenv("MCP_PORT", "8080"))
except ValueError:
    raise ValueError("MCP_PORT must be an integer.") from None
if not 1 <= MCP_PORT <= 65535:
    raise ValueError("MCP_PORT must be between 1 and 65535.")

app = _create_http_app(
    mcp_server,
    MCP_API_KEY,
    MCP_HOST,
    stateless_http=VERCEL_DEPLOYMENT,
    transport_security=MCP_TRANSPORT_SECURITY,
)


def main() -> None:
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT, access_log=False)


if __name__ == "__main__":
    main()
