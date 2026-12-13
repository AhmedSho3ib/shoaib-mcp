"""FastAPI entry point for the MCP Streamable HTTP server."""

import ipaddress
import os
import re
import secrets
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

_BEARER_TOKEN_RE = re.compile(rb"[A-Za-z0-9\-._~+/]+=*")
_DNS_LABEL_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


def _get_mcp_api_key() -> str:
    api_key = os.getenv("MCP_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("MCP_API_KEY must be configured for the HTTP server.")
    return api_key


def _get_mcp_host() -> str:
    host = os.getenv("MCP_HOST") or "127.0.0.1"
    if host.casefold() not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("MCP_HOST must be a loopback host for local-only operation.")
    return host


def _normalize_hostname(
    value: str, variable_name: str, *, allow_localhost: bool
) -> str:
    if (
        not value
        or value != value.strip()
        or any(char in value for char in "/\\:@*?#[]")
    ):
        raise ValueError(
            f"{variable_name} must contain exact hostnames without schemes or paths."
        )

    try:
        hostname = value.encode("idna").decode("ascii").casefold()
    except UnicodeError:
        raise ValueError(f"{variable_name} contains an invalid hostname.") from None

    if allow_localhost and hostname == "localhost":
        return hostname

    if (
        len(hostname) > 253
        or "." not in hostname
        or any(not _DNS_LABEL_RE.fullmatch(label) for label in hostname.split("."))
    ):
        raise ValueError(f"{variable_name} contains an invalid hostname.")

    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        return hostname
    raise ValueError(f"{variable_name} must contain DNS hostnames, not IP addresses.")


def _configured_values(
    variable_name: str,
    environ: Mapping[str, str],
) -> list[str]:
    configured = environ.get(variable_name, "")
    if not configured:
        return []

    values = [value.strip() for value in configured.split(",")]
    if any(not value for value in values):
        raise ValueError(
            f"{variable_name} must be a comma-separated list without empty entries."
        )
    return values


def _normalize_allowed_host(value: str, variable_name: str) -> str:
    host, separator, port_value = value.rpartition(":")
    if separator:
        if not host or not port_value.isascii() or not port_value.isdecimal():
            raise ValueError(
                f"{variable_name} entries must be exact hostnames with optional numeric ports."
            )
        port = int(port_value)
        if not 1 <= port <= 65535:
            raise ValueError(f"{variable_name} contains an invalid port.")
        port_value = str(port)
    else:
        host = value
        port_value = ""

    hostname = _normalize_hostname(host, variable_name, allow_localhost=True)
    return f"{hostname}:{port_value}" if separator else hostname


def _normalize_origin(value: str, variable_name: str) -> str:
    if "*" in value or value != value.strip():
        raise ValueError(
            f"{variable_name} must contain exact origins without wildcards."
        )

    try:
        origin = urlsplit(value)
        port = origin.port
    except ValueError:
        raise ValueError(f"{variable_name} contains an invalid origin.") from None

    if (
        origin.scheme.casefold() not in {"http", "https"}
        or not origin.hostname
        or origin.username is not None
        or origin.password is not None
        or origin.path not in {"", "/"}
        or origin.query
        or origin.fragment
        or not origin.netloc
        or origin.netloc.endswith(":")
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ValueError(
            f"{variable_name} must contain exact HTTP(S) origins without paths or credentials."
        )

    hostname = origin.hostname.casefold()
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None

    is_loopback = hostname == "localhost" or (
        address is not None and address.is_loopback
    )
    if origin.scheme.casefold() == "http" and not is_loopback:
        raise ValueError(f"{variable_name} allows HTTP only for loopback origins.")

    if address is None:
        hostname = _normalize_hostname(hostname, variable_name, allow_localhost=True)
    else:
        hostname = address.compressed
        if address.version == 6:
            hostname = f"[{hostname}]"

    default_port = 443 if origin.scheme.casefold() == "https" else 80
    port_suffix = f":{port}" if port is not None and port != default_port else ""
    return f"{origin.scheme.casefold()}://{hostname}{port_suffix}"


def _get_vercel_transport_security(
    environ: Mapping[str, str] | None = None,
) -> TransportSecuritySettings:
    environment = os.environ if environ is None else environ

    hosts = [
        _normalize_hostname(environment[name], name, allow_localhost=False)
        for name in (
            "VERCEL_URL",
            "VERCEL_BRANCH_URL",
            "VERCEL_PROJECT_PRODUCTION_URL",
        )
        if environment.get(name)
    ]
    hosts.extend(
        _normalize_allowed_host(value, "MCP_ALLOWED_HOSTS")
        for value in _configured_values("MCP_ALLOWED_HOSTS", environment)
    )
    hosts = list(dict.fromkeys(hosts))
    if not hosts:
        raise RuntimeError(
            "Vercel HTTP mode requires VERCEL_URL or an exact hostname in MCP_ALLOWED_HOSTS."
        )

    origins = [
        _normalize_origin(value, "MCP_ALLOWED_ORIGINS")
        for value in _configured_values("MCP_ALLOWED_ORIGINS", environment)
    ]

    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=hosts,
        allowed_origins=list(dict.fromkeys(origins)),
    )


def _load_server_configuration() -> tuple[str, MCPServer]:
    load_dotenv()
    api_key = _get_mcp_api_key()
    if __package__:
        from .server import server as configured_server
    else:
        from server import server as configured_server

    return api_key, configured_server


class MCPAPIKeyMiddleware:
    def __init__(self, app: ASGIApp, api_key: str, post_only: bool = False):
        self.app = app
        self._api_key = api_key.encode("utf-8")
        self._post_only = post_only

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

        if self._post_only and scope["method"] != "POST":
            response = JSONResponse(
                {"detail": "Method not allowed"},
                status_code=405,
                headers={"Allow": "POST"},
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


class MCPTransportSecurityHeaderNormalization:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] == "http":
            scope = {
                **scope,
                "headers": [
                    (
                        name,
                        value.lower()
                        if name.lower() in {b"host", b"origin"}
                        else value,
                    )
                    for name, value in scope["headers"]
                ],
            }
        await self.app(scope, receive, send)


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


MCP_API_KEY, mcp_server = _load_server_configuration()
MCP_HOST = _get_mcp_host()
VERCEL_DEPLOYMENT = os.getenv("VERCEL") == "1"
MCP_TRANSPORT_SECURITY = _get_vercel_transport_security() if VERCEL_DEPLOYMENT else None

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
