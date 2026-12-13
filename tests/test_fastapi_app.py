import asyncio
import json
import os
import secrets
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import mcp_types
from fastapi.testclient import TestClient
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.server import MCPServer
from mcp.types import LATEST_PROTOCOL_VERSION

TEST_MCP_API_KEY = "test-mcp-api-key"

with (
    patch.dict(
        os.environ,
        {
            "MCP_API_KEY": TEST_MCP_API_KEY,
            "TAVILY_API_KEY": "test-tavily-key",
            "SCRAPEGRAPH_API_KEY": "test-scrapegraph-key",
            "SGAI_TIMEOUT": "30",
            "VERCEL": "",
        },
    ),
    patch("dotenv.load_dotenv"),
):
    import main as app_module


def create_vercel_test_app(environ):
    server = MCPServer(
        name="vercel-test-server",
        instructions="Test server for Vercel-compatible HTTP behavior.",
    )

    @server.tool()
    def test_tool(value: str) -> str:
        return value

    transport_security = app_module._get_vercel_transport_security(environ)
    app = app_module._create_http_app(
        server,
        TEST_MCP_API_KEY,
        "127.0.0.1",
        stateless_http=True,
        transport_security=transport_security,
    )
    return app, server


class FastApiMCPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session_manager = app_module.mcp_server.session_manager
        cls.client = TestClient(app_module.app, base_url="http://127.0.0.1:8080")
        cls.client.__enter__()

    def test_uvicorn_is_declared_as_a_production_dependency(self):
        requirements_path = Path(__file__).resolve().parents[1] / "requirements.txt"
        declared_dependencies = {
            line.split("==", 1)[0].strip().casefold()
            for line in requirements_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }

        self.assertIn("uvicorn", declared_dependencies)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.client.__exit__(None, None, None)
        finally:
            if cls.session_manager._task_group is not None:
                raise AssertionError("MCP session manager did not shut down.")

    def test_health_endpoint(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_public_introduction_page_explains_mcp_connection(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/html"))
        self.assertIn("https://shoaib-mcp.vercel.app/mcp", response.text)
        self.assertIn("Authorization: Bearer YOUR_MCP_API_KEY", response.text)
        self.assertIn("tavily_search", response.text)
        self.assertIn("web_scraping_tool", response.text)
        self.assertIn("web_scraping_products_tool", response.text)
        self.assertIn('class="topology-grid"', response.text)
        self.assertIn('data-topology-node="server"', response.text)
        self.assertIn('id="topology-description"', response.text)
        self.assertIn("01 / Architecture", response.text)
        self.assertNotIn('class="visual-card"', response.text)
        self.assertNotIn("YOUR PROVIDER KEYS STAY PRIVATE", response.text)
        self.assertNotIn('src="/intro-image.jpeg"', response.text)
        self.assertIn('href="/intro.css"', response.text)
        self.assertIn('src="/intro.js"', response.text)
        self.assertIn(
            'href="https://github.com/AhmedSho3ib/shoaib-mcp"',
            response.text,
        )

    def test_intro_image_is_served_as_jpeg(self):
        response = self.client.get("/intro-image.jpeg")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "image/jpeg")
        self.assertTrue(response.content.startswith(b"\xff\xd8"))

    def test_intro_styles_and_scripts_are_served(self):
        stylesheet = self.client.get("/intro.css")
        script = self.client.get("/intro.js")

        self.assertEqual(stylesheet.status_code, 200)
        self.assertTrue(stylesheet.headers["content-type"].startswith("text/css"))
        self.assertIn(".site-header", stylesheet.text)
        self.assertEqual(script.status_code, 200)
        self.assertTrue(script.headers["content-type"].startswith("application/javascript"))
        self.assertIn("updateRequestPreview", script.text)

    def test_mcp_rejects_missing_invalid_and_malformed_authorization(self):
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"):
            with self.subTest(method=method):
                response = self.client.request(method, "/mcp")
                self.assertEqual(response.status_code, 401)

        invalid_headers = (
            "Basic invalid",
            "Bearer",
            "Bearer  invalid",
            "Bearer invalid token",
            "Bearer invalid",
        )
        for authorization in invalid_headers:
            with self.subTest(authorization=authorization):
                response = self.client.get(
                    "/mcp",
                    headers={"Authorization": authorization},
                )
                self.assertEqual(response.status_code, 401)
                self.assertNotIn(TEST_MCP_API_KEY, response.text)

        with patch("logging.Logger.info"):
            query_response = self.client.get(
                f"/mcp?api_key={TEST_MCP_API_KEY}",
            )
            path_response = self.client.get(f"/mcp/{TEST_MCP_API_KEY}")
        self.assertEqual(query_response.status_code, 401)
        self.assertEqual(path_response.status_code, 401)
        self.assertNotIn(TEST_MCP_API_KEY, query_response.text)
        self.assertNotIn(TEST_MCP_API_KEY, path_response.text)

    def test_http_startup_requires_a_nonempty_api_key(self):
        for value in (None, "", "   ", "\t \n"):
            with self.subTest(value=value):
                environment = {} if value is None else {"MCP_API_KEY": value}
                with patch.dict(os.environ, environment, clear=True):
                    with self.assertRaisesRegex(
                        RuntimeError,
                        "MCP_API_KEY must be configured for the HTTP server",
                    ) as raised:
                        app_module._get_mcp_api_key()
                self.assertNotIn(TEST_MCP_API_KEY, str(raised.exception))

    def test_http_startup_strips_surrounding_api_key_whitespace(self):
        with patch.dict(
            os.environ,
            {"MCP_API_KEY": f" \t{TEST_MCP_API_KEY}\r\n "},
            clear=True,
        ):
            self.assertEqual(app_module._get_mcp_api_key(), TEST_MCP_API_KEY)

    def test_http_host_is_limited_to_loopback(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(app_module._get_mcp_host(), "127.0.0.1")

        with patch.dict(os.environ, {"MCP_HOST": "0.0.0.0"}):
            with self.assertRaisesRegex(RuntimeError, "must be a loopback host"):
                app_module._get_mcp_host()

    def test_http_startup_fails_before_provider_setup_when_key_is_missing(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment.pop("MCP_API_KEY", None)
        environment.pop("TAVILY_API_KEY", None)
        environment.pop("SCRAPEGRAPH_API_KEY", None)
        environment.update(
            {
                "PYTHONPATH": str(project_root / "src"),
                "PYTHON_DOTENV_DISABLED": "1",
            }
        )
        result = subprocess.run(
            [sys.executable, "-c", "import main"],
            cwd=project_root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "MCP_API_KEY must be configured for the HTTP server",
            result.stderr,
        )
        self.assertNotIn(TEST_MCP_API_KEY, result.stderr)

    def test_stdio_mode_initializes_without_http_api_key(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment.pop("MCP_API_KEY", None)
        environment.update(
            {
                "PYTHONPATH": str(project_root / "src"),
                "PYTHON_DOTENV_DISABLED": "1",
                "TAVILY_API_KEY": "stdio-test-tavily-key",
                "SCRAPEGRAPH_API_KEY": "stdio-test-scrapegraph-key",
                "SGAI_TIMEOUT": "30",
            }
        )
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "server"],
            env=environment,
            cwd=project_root,
        )

        async def initialize_stdio_server():
            async with stdio_client(parameters) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    return {tool.name for tool in result.tools}

        tool_names = asyncio.run(initialize_stdio_server())
        self.assertEqual(
            tool_names,
            {
                "tavily_search",
                "web_scraping_tool",
                "web_scraping_products_tool",
            },
        )

    def test_stdio_direct_script_entrypoint_imports_server(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment.pop("PYTHONPATH", None)
        environment.update(
            {
                "PYTHON_DOTENV_DISABLED": "1",
                "TAVILY_API_KEY": "direct-script-test-tavily-key",
                "SCRAPEGRAPH_API_KEY": "direct-script-test-scrapegraph-key",
            }
        )
        result = subprocess.run(
            [sys.executable, "src/server.py"],
            cwd=project_root,
            env=environment,
            input="",
            capture_output=True,
            check=False,
            text=True,
            timeout=15,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_http_entrypoint_imports_server_from_src_directory(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment.update(
            {
                "PYTHON_DOTENV_DISABLED": "1",
                "MCP_API_KEY": TEST_MCP_API_KEY,
                "TAVILY_API_KEY": "http-test-tavily-key",
                "SCRAPEGRAPH_API_KEY": "http-test-scrapegraph-key",
            }
        )
        result = subprocess.run(
            [sys.executable, "-c", "import main"],
            cwd=project_root / "src",
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=15,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mcp_endpoint_initializes_and_registers_existing_tools(self):
        headers = {
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {TEST_MCP_API_KEY}",
        }
        with (
            self.assertLogs(level="INFO") as captured,
            patch(
                "utils.http_security.secrets.compare_digest",
                wraps=secrets.compare_digest,
            ) as compare_digest,
        ):
            initialize_response = self.client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": LATEST_PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": "unit-test-client", "version": "1.0"},
                    },
                },
            )
        compare_digest.assert_called_once_with(
            TEST_MCP_API_KEY.encode("utf-8"),
            TEST_MCP_API_KEY.encode("ascii"),
        )
        self.assertNotIn(TEST_MCP_API_KEY, "\n".join(captured.output))

        self.assertEqual(initialize_response.status_code, 200)
        initialize_message = self._read_json_rpc_response(initialize_response)
        negotiated_version = initialize_message["result"]["protocolVersion"]
        self.assertTrue(negotiated_version)
        session_id = initialize_response.headers.get("mcp-session-id")
        self.assertIsNotNone(session_id)

        session_headers = {
            **headers,
            "MCP-Protocol-Version": negotiated_version,
            "Mcp-Session-Id": session_id,
        }
        notification_response = self.client.post(
            "/mcp",
            headers=session_headers,
            json={
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
            },
        )
        self.assertEqual(notification_response.status_code, 202)

        tools_response = self.client.post(
            "/mcp",
            headers=session_headers,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {},
            },
        )

        self.assertEqual(tools_response.status_code, 200)
        tools_message = self._read_json_rpc_response(tools_response)
        tools = {tool["name"]: tool for tool in tools_message["result"]["tools"]}
        self.assertEqual(
            set(tools),
            {
                "tavily_search",
                "web_scraping_tool",
                "web_scraping_products_tool",
            },
        )
        self.assertEqual(
            set(tools["tavily_search"]["inputSchema"]["properties"]),
            {"query", "max_results"},
        )
        self.assertEqual(
            set(tools["web_scraping_tool"]["inputSchema"]["properties"]),
            {"page_url"},
        )
        self.assertEqual(
            set(tools["web_scraping_products_tool"]["inputSchema"]["properties"]),
            {"page_url"},
        )

    def test_lifespan_starts_mcp_session_manager(self):
        self.assertIsNotNone(self.session_manager._task_group)

    @staticmethod
    def _read_json_rpc_response(response):
        if response.headers.get("content-type", "").startswith("application/json"):
            return response.json()

        data_line = next(
            line for line in response.text.splitlines() if line.startswith("data: ")
        )
        return json.loads(data_line.removeprefix("data: "))


class VercelFastApiMCPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        environment = {
            "VERCEL": "1",
            "VERCEL_URL": "deployment.shoaib-mcp.vercel.app",
            "VERCEL_BRANCH_URL": "branch.shoaib-mcp.vercel.app",
            "VERCEL_PROJECT_PRODUCTION_URL": "shoaib-mcp.example.com",
            "MCP_ALLOWED_HOSTS": "mcp.example.com,localhost:3000",
            "MCP_ALLOWED_ORIGINS": (
                "https://console.example.com,http://localhost:6274"
            ),
        }
        cls.app, cls.server = create_vercel_test_app(environment)
        cls.client = TestClient(
            cls.app,
            base_url="https://deployment.shoaib-mcp.vercel.app",
        )
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.client.__exit__(None, None, None)
        finally:
            if cls.server.session_manager._task_group is not None:
                raise AssertionError("Vercel MCP session manager did not shut down.")

    def test_vercel_and_explicit_custom_hosts_are_accepted(self):
        for host in (
            "deployment.shoaib-mcp.vercel.app",
            "mcp.example.com",
            "MCP.EXAMPLE.COM",
        ):
            with self.subTest(host=host):
                response = self.client.post(
                    "/mcp",
                    headers=self._headers(host=host),
                    json=self._initialize_request(),
                )
                self.assertEqual(response.status_code, 200)

    def test_vercel_package_entrypoint_imports_server(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = {
            "PATH": os.environ.get("PATH", ""),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "TEMP": os.environ.get("TEMP", ""),
            "TMP": os.environ.get("TMP", ""),
            "PYTHONPATH": str(project_root),
            "PYTHON_DOTENV_DISABLED": "1",
            "VERCEL": "1",
            "VERCEL_URL": "deployment.shoaib-mcp.vercel.app",
            "MCP_API_KEY": TEST_MCP_API_KEY,
            "TAVILY_API_KEY": "test-tavily-key",
            "SCRAPEGRAPH_API_KEY": "test-scrapegraph-key",
        }
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import src.main as main; assert main.VERCEL_DEPLOYMENT; "
                    "assert hasattr(main, 'mcp_server')"
                ),
            ],
            cwd=project_root,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=30,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_vercel_environment_activates_stateless_global_app(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = {
            "PATH": os.environ.get("PATH", ""),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "TEMP": os.environ.get("TEMP", ""),
            "TMP": os.environ.get("TMP", ""),
            "PYTHONPATH": str(project_root / "src"),
            "PYTHON_DOTENV_DISABLED": "1",
            "VERCEL": "1",
            "VERCEL_URL": "deployment.shoaib-mcp.vercel.app",
            "MCP_API_KEY": TEST_MCP_API_KEY,
            "TAVILY_API_KEY": "test-tavily-key",
            "SCRAPEGRAPH_API_KEY": "test-scrapegraph-key",
        }
        script = """
import json
from fastapi.testclient import TestClient
import main

assert main.VERCEL_DEPLOYMENT
headers = {
    "Accept": "application/json, text/event-stream",
    "Authorization": "Bearer test-mcp-api-key",
}
with TestClient(
    main.app,
    base_url="https://deployment.shoaib-mcp.vercel.app",
) as client:
    initialize = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "deployment-test", "version": "1"},
            },
        },
    )
    assert initialize.status_code == 200, initialize.text
    assert "mcp-session-id" not in initialize.headers
    initialize_message = (
        initialize.json()
        if initialize.headers["content-type"].startswith("application/json")
        else json.loads(
            next(
                line.removeprefix("data: ")
                for line in initialize.text.splitlines()
                if line.startswith("data: ")
            )
        )
    )
    session_headers = {
        **headers,
        "MCP-Protocol-Version": initialize_message["result"]["protocolVersion"],
    }
    notification = client.post(
        "/mcp",
        headers=session_headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    tools = client.post(
        "/mcp",
        headers=session_headers,
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        },
    )
    assert notification.status_code == 202, notification.text
    assert tools.status_code == 200, tools.text
    tools_message = (
        tools.json()
        if tools.headers["content-type"].startswith("application/json")
        else json.loads(
            next(
                line.removeprefix("data: ")
                for line in tools.text.splitlines()
                if line.startswith("data: ")
            )
        )
    )
    names = {tool["name"] for tool in tools_message["result"]["tools"]}
    assert {"tavily_search", "web_scraping_tool", "web_scraping_products_tool"} <= names
    assert main.mcp_server.session_manager._server_instances == {}
"""
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=project_root,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=30,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unrecognized_host_is_rejected(self):
        response = self.client.post(
            "/mcp",
            headers=self._headers(host="unrecognized.example.net"),
            json=self._initialize_request(),
        )
        self.assertEqual(response.status_code, 421)

    def test_configured_origin_is_accepted_and_unrecognized_origin_rejected(self):
        accepted = self.client.post(
            "/mcp",
            headers=self._headers(origin="HTTPS://CONSOLE.EXAMPLE.COM"),
            json=self._initialize_request(),
        )
        rejected = self.client.post(
            "/mcp",
            headers=self._headers(origin="https://unrecognized.example.net"),
            json=self._initialize_request(),
        )

        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(rejected.status_code, 403)

    def test_health_is_public_but_mcp_requires_a_valid_bearer_token(self):
        health_response = self.client.get("/health")
        self.assertEqual(health_response.status_code, 200)
        self.assertEqual(health_response.json(), {"status": "ok"})

        for authorization in (None, "Bearer invalid"):
            headers = self._headers()
            if authorization is None:
                headers.pop("Authorization")
            else:
                headers["Authorization"] = authorization

            response = self.client.post(
                "/mcp",
                headers=headers,
                json=self._initialize_request(),
            )
            self.assertEqual(response.status_code, 401)

    def test_vercel_accepts_2025_03_26_initialize_request(self):
        response = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {TEST_MCP_API_KEY}"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "manual-test", "version": "1.0"},
                },
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        initialize_message = FastApiMCPTests._read_json_rpc_response(response)
        self.assertEqual(
            initialize_message["result"]["protocolVersion"],
            "2025-03-26",
        )
        self.assertIsNone(response.headers.get("mcp-session-id"))

    def test_stateless_initialize_and_tool_listing_do_not_create_a_session(self):
        headers = self._headers()
        initialize_response = self.client.post(
            "/mcp",
            headers=headers,
            json=self._initialize_request(),
        )

        self.assertEqual(initialize_response.status_code, 200)
        self.assertIsNone(initialize_response.headers.get("mcp-session-id"))
        initialize_message = FastApiMCPTests._read_json_rpc_response(
            initialize_response
        )
        negotiated_version = initialize_message["result"]["protocolVersion"]

        session_headers = {
            **headers,
            "MCP-Protocol-Version": negotiated_version,
        }
        notification_response = self.client.post(
            "/mcp",
            headers=session_headers,
            json={
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
            },
        )
        tools_response = self.client.post(
            "/mcp",
            headers=session_headers,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {},
            },
        )

        self.assertEqual(notification_response.status_code, 202)
        self.assertEqual(tools_response.status_code, 200)
        tools_message = FastApiMCPTests._read_json_rpc_response(tools_response)
        self.assertEqual(
            {tool["name"] for tool in tools_message["result"]["tools"]},
            {"test_tool"},
        )
        self.assertEqual(self.server.session_manager._server_instances, {})

    def test_modern_per_request_protocol_discovers_and_lists_tools(self):
        version = "2026-07-28"
        headers = {
            **self._headers(),
            "MCP-Protocol-Version": version,
            "MCP-Method": "server/discover",
        }
        discover_response = self.client.post(
            "/mcp",
            headers=headers,
            json=self._modern_request("server/discover", 1, version),
        )

        self.assertEqual(discover_response.status_code, 200)
        self.assertIsNone(discover_response.headers.get("mcp-session-id"))
        discover_message = FastApiMCPTests._read_json_rpc_response(discover_response)
        self.assertIn(version, discover_message["result"]["supportedVersions"])

        headers["MCP-Method"] = "tools/list"
        tools_response = self.client.post(
            "/mcp",
            headers=headers,
            json=self._modern_request("tools/list", 2, version),
        )

        self.assertEqual(tools_response.status_code, 200)
        tools_message = FastApiMCPTests._read_json_rpc_response(tools_response)
        self.assertEqual(
            {tool["name"] for tool in tools_message["result"]["tools"]},
            {"test_tool"},
        )

    def test_stateless_transport_rejects_non_post_methods(self):
        headers = self._headers()
        for method in ("GET", "DELETE"):
            with self.subTest(method=method):
                response = self.client.request(
                    method,
                    "/mcp",
                    headers=headers,
                )
                self.assertEqual(response.status_code, 405)
                self.assertEqual(response.headers.get("allow"), "POST")

    def test_vercel_host_and_origin_configuration_rejects_wildcards_and_bad_values(
        self,
    ):
        base_environment = {"VERCEL_URL": "deployment.shoaib-mcp.vercel.app"}

        for key, value in (
            ("MCP_ALLOWED_HOSTS", "*.example.com"),
            ("MCP_ALLOWED_HOSTS", "https://example.com"),
            ("MCP_ALLOWED_ORIGINS", "https://*.example.com"),
            ("MCP_ALLOWED_ORIGINS", "http://example.com"),
            ("MCP_ALLOWED_ORIGINS", "https://user@example.com"),
            ("MCP_ALLOWED_ORIGINS", "https://example.com:"),
            ("MCP_ALLOWED_ORIGINS", "https://example.com:0"),
        ):
            with (
                self.subTest(key=key, value=value),
                self.assertRaises(ValueError),
            ):
                app_module._get_vercel_transport_security(
                    {**base_environment, key: value}
                )

    def _headers(self, *, host=None, origin=None):
        headers = {
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {TEST_MCP_API_KEY}",
        }
        if host is not None:
            headers["Host"] = host
        if origin is not None:
            headers["Origin"] = origin
        return headers

    @staticmethod
    def _initialize_request():
        return {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "vercel-test-client", "version": "1.0"},
            },
        }

    @staticmethod
    def _modern_request(method, request_id, version):
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": {
                "_meta": {
                    mcp_types.PROTOCOL_VERSION_META_KEY: version,
                    mcp_types.CLIENT_INFO_META_KEY: {
                        "name": "vercel-test-client",
                        "version": "1.0",
                    },
                    mcp_types.CLIENT_CAPABILITIES_META_KEY: {},
                }
            },
        }
