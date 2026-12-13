import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from mcp.types import LATEST_PROTOCOL_VERSION

with (
    patch.dict(
        os.environ,
        {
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

    def test_mcp_endpoint_initializes_and_registers_existing_tools(self):
        headers = {"Accept": "application/json, text/event-stream"}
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
