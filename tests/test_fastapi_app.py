import asyncio
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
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
        },
    ),
    patch("dotenv.load_dotenv"),
):
    import main as app_module


class FastApiMCPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session_manager = app_module.mcp_server.session_manager
        cls.client = TestClient(app_module.app, base_url="http://127.0.0.1:8080")
        cls.client.__enter__()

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
        for value in (None, "", "   "):
            with self.subTest(value=value):
                environment = {} if value is None else {"MCP_API_KEY": value}
                with patch.dict(os.environ, environment, clear=True):
                    with self.assertRaisesRegex(
                        RuntimeError,
                        "MCP_API_KEY must be configured for the HTTP server",
                    ) as raised:
                        app_module._get_mcp_api_key()
                self.assertNotIn(TEST_MCP_API_KEY, str(raised.exception))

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

    def test_mcp_endpoint_initializes_and_registers_existing_tools(self):
        headers = {
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {TEST_MCP_API_KEY}",
        }
        with (
            self.assertLogs(level="INFO") as captured,
            patch(
                "main.secrets.compare_digest",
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
