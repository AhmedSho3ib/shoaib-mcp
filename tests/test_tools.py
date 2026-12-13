import json
import logging
import os
from pathlib import Path
import inspect
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
import requests
from tavily.errors import (
    InvalidAPIKeyError,
    TimeoutError as TavilyTimeoutError,
    UsageLimitExceededError,
)

from tools.scrape_providers import scrapegraph_provider
from tools.search_providers import tavily_provider


class FakeServer:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def register(function):
            self.tools[function.__name__] = function
            return function

        return register


def register_tavily_tool(client):
    server = FakeServer()
    with patch.dict(os.environ, {"TAVILY_API_KEY": "test-tavily-secret"}):
        with patch.object(tavily_provider, "TavilyClient", return_value=client):
            tavily_provider.register_search_tool(server)
    return server.tools["tavily_search"]


def register_scrape_tools(client):
    server = FakeServer()
    with patch.dict(
        os.environ,
        {"SCRAPEGRAPH_API_KEY": "test-scrape-secret", "SGAI_TIMEOUT": "45"},
    ):
        with patch.object(scrapegraph_provider, "ScrapeGraphClient", return_value=client):
            scrapegraph_provider.register_scrape_tool(server)
    return server.tools


def scrape_result(details):
    return SimpleNamespace(
        status="success",
        error=None,
        data=SimpleNamespace(json_data=details),
    )


def scrape_error(message):
    return SimpleNamespace(status="error", error=message, data=None)


class ToolCompatibilityTests(unittest.TestCase):
    def test_tool_names_and_input_parameters_are_unchanged(self):
        search_client = Mock()
        scrape_client = Mock()
        tools = register_scrape_tools(scrape_client)
        search_tool = register_tavily_tool(search_client)

        self.assertEqual(set(tools), {"web_scraping_tool", "web_scraping_products_tool"})
        self.assertEqual(list(inspect.signature(search_tool).parameters), ["query", "max_results"])
        self.assertEqual(
            list(inspect.signature(tools["web_scraping_tool"]).parameters),
            ["page_url"],
        )
        self.assertEqual(
            list(inspect.signature(tools["web_scraping_products_tool"]).parameters),
            ["page_url"],
        )

    def test_tavily_success_keeps_json_response_and_uses_bounded_timeout(self):
        secret = "test-tavily-secret"
        client = Mock()
        client.search.return_value = {"results": [{"title": f"echo {secret}"}]}

        response = register_tavily_tool(client)("coffee maker")

        client.search.assert_called_once_with(
            query="coffee maker",
            max_results=5,
            search_depth="basic",
            timeout=tavily_provider.TAVILY_SEARCH_TIMEOUT_SECONDS,
        )
        self.assertEqual(json.loads(response), {"results": [{"title": "echo [REDACTED]"}]})
        self.assertNotIn(secret, response)

    def test_tavily_rejects_invalid_input_without_provider_call(self):
        client = Mock()
        tool = register_tavily_tool(client)

        for query, max_results in (("", 5), ("  ", 5), ("query", 0), ("query", 11), ("query", True)):
            with self.subTest(query=query, max_results=max_results):
                with self.assertRaises(ValueError):
                    tool(query, max_results)
        client.search.assert_not_called()

    def test_tavily_provider_failures_are_safe_and_logged_without_secrets(self):
        secret = "test-tavily-secret"
        server_error = requests.exceptions.HTTPError(secret)
        server_error.response = requests.Response()
        server_error.response.status_code = 503
        failures = (
            (InvalidAPIKeyError(secret), "authentication failed"),
            (UsageLimitExceededError(secret), "rate limit or usage quota"),
            (TavilyTimeoutError(30), "timed out"),
            (requests.exceptions.ConnectionError(secret), "Could not connect"),
            (server_error, "temporarily unavailable"),
            (RuntimeError(secret), "failed unexpectedly"),
        )

        for failure, expected_message in failures:
            with self.subTest(failure=type(failure).__name__):
                client = Mock()
                client.search.side_effect = failure
                tool = register_tavily_tool(client)
                with self.assertLogs(tavily_provider.logger, level=logging.WARNING) as captured:
                    with self.assertRaises(RuntimeError) as raised:
                        tool("query")
                self.assertIn(expected_message.casefold(), str(raised.exception).casefold())
                self.assertNotIn(secret, str(raised.exception))
                self.assertNotIn(secret, "\n".join(captured.output))

    def test_tavily_rejects_unexpected_provider_response(self):
        client = Mock()
        client.search.return_value = {"results": "not-a-list"}

        with self.assertRaisesRegex(RuntimeError, "failed unexpectedly"):
            register_tavily_tool(client)("query")

    def test_missing_api_keys_fail_safely_and_env_file_is_ignored(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "TAVILY_API_KEY is not configured"):
                tavily_provider.register_search_tool(FakeServer())
            with self.assertRaisesRegex(ValueError, "SCRAPEGRAPH_API_KEY is not configured"):
                scrapegraph_provider.register_scrape_tool(FakeServer())
        self.assertIn(".env", Path(".gitignore").read_text(encoding="utf-8").splitlines())

    def test_scrape_sdk_timeout_is_capped_and_shorter_override_is_kept(self):
        real_client_class = scrapegraph_provider.ScrapeGraphClient

        for configured, expected in (("120", 55), ("20", 20)):
            with self.subTest(configured=configured):
                clients = []

                class CapturingClient:
                    def __init__(self, *, api_key):
                        self.delegate = real_client_class(api_key=api_key)
                        clients.append(self)

                with patch.dict(
                    os.environ,
                    {"SCRAPEGRAPH_API_KEY": "test-scrape-secret", "SGAI_TIMEOUT": configured},
                ):
                    with patch.object(
                        scrapegraph_provider,
                        "ScrapeGraphClient",
                        CapturingClient,
                    ):
                        scrapegraph_provider.register_scrape_tool(FakeServer())
                self.assertEqual(clients[0].delegate._http.timeout.read, expected)
                clients[0].delegate._http.close()

    def test_scrape_success_keeps_single_and_multi_product_output_shapes(self):
        single_url = "https://shop.example.com/products/keyboard"
        products_url = "https://shop.example.com/categories/keyboards"
        single_details = {"page_url": single_url, "product_title": "Keyboard"}
        multi_details = {
            "products": [{"page_url": single_url, "product_title": "Keyboard"}],
        }
        client = Mock()
        client.extract.side_effect = [scrape_result(single_details), scrape_result(multi_details)]
        tools = register_scrape_tools(client)

        single = json.loads(tools["web_scraping_tool"](single_url))
        multiple = json.loads(tools["web_scraping_products_tool"](products_url))

        self.assertEqual(single, {"page_url": single_url, "details": single_details})
        self.assertEqual(multiple, {"page_url": products_url, "details": multi_details})
        self.assertEqual(
            client.extract.call_args_list[1]
            .kwargs["schema"]["properties"]["products"]["maxItems"],
            10,
        )
        self.assertEqual(client.extract.call_count, 2)

    def test_scrape_rejects_invalid_urls_before_provider_call(self):
        client = Mock()
        tools = register_scrape_tools(client)
        invalid_urls = (
            "ftp://example.com/item",
            "https://localhost/",
            "http://10.0.0.1/",
            "https://metadata.google.internal/",
            "https://[::1]/",
            "https://[broken/",
        )

        for tool_name in ("web_scraping_tool", "web_scraping_products_tool"):
            for url in invalid_urls:
                with self.subTest(tool_name=tool_name, url=url):
                    with self.assertRaises(ValueError):
                        tools[tool_name](url)
        client.extract.assert_not_called()

    def test_scrape_provider_failures_are_safe_and_logged_without_secrets(self):
        secret = "test-scrape-secret"
        failures = (
            ("Invalid or missing API key", "authentication failed"),
            ("Rate limited - slow down and retry", "rate limit"),
            ("Request timed out", "timed out"),
            ("All connection attempts failed", "Could not connect"),
            ("HTTP 503", "temporarily unavailable"),
            ("HTTP 501", "temporarily unavailable"),
            ("untrusted server detail " + secret, "extraction failed"),
        )

        for provider_error, expected_message in failures:
            with self.subTest(provider_error=provider_error):
                client = Mock()
                client.extract.return_value = scrape_error(provider_error)
                tools = register_scrape_tools(client)
                with self.assertLogs(scrapegraph_provider.logger, level=logging.WARNING) as captured:
                    with self.assertRaises(RuntimeError) as raised:
                        tools["web_scraping_tool"]("https://shop.example.com/item")
                self.assertIn(expected_message.casefold(), str(raised.exception).casefold())
                self.assertNotIn(secret, str(raised.exception))
                self.assertNotIn(secret, "\n".join(captured.output))

    def test_scrape_handles_thrown_exception_and_unexpected_response_format(self):
        secret = "test-scrape-secret"
        client = Mock()
        tools = register_scrape_tools(client)

        for error, expected in (
            (httpx.TimeoutException(secret), "timed out"),
            (httpx.ConnectError(secret), "Could not connect"),
            (RuntimeError(secret), "extraction failed"),
        ):
            with self.subTest(error=type(error).__name__):
                client.extract.side_effect = error
                with self.assertLogs(scrapegraph_provider.logger, level=logging.WARNING) as captured:
                    with self.assertRaises(RuntimeError) as raised:
                        tools["web_scraping_tool"]("https://shop.example.com/item")
                self.assertIn(expected.casefold(), str(raised.exception).casefold())
                self.assertNotIn(secret, str(raised.exception))
                self.assertNotIn(secret, "\n".join(captured.output))

        client.extract.side_effect = None
        client.extract.return_value = scrape_result(["unexpected"])
        with self.assertRaisesRegex(RuntimeError, "unexpected response format"):
            tools["web_scraping_tool"]("https://shop.example.com/item")

        client.extract.return_value = scrape_result({"page_url": "https://shop.example.com/item"})
        with self.assertRaisesRegex(RuntimeError, "unexpected response format"):
            tools["web_scraping_tool"]("https://shop.example.com/item")

    def test_scrape_redacts_api_key_from_successful_provider_data(self):
        secret = "test-scrape-secret"
        client = Mock()
        client.extract.return_value = scrape_result(
            {"page_url": "https://shop.example.com/item", "product_title": secret}
        )

        response = register_scrape_tools(client)["web_scraping_tool"](
            "https://shop.example.com/item"
        )

        self.assertNotIn(secret, response)
        self.assertIn("[REDACTED]", response)


if __name__ == "__main__":
    unittest.main()
