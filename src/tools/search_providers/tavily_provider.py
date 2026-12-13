
import logging
import json
import os
from typing import NoReturn

import requests
from tavily import TavilyClient
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    MissingAPIKeyError,
    TimeoutError as TavilyTimeoutError,
    UsageLimitExceededError,
)

logger = logging.getLogger(__name__)

TAVILY_SEARCH_TIMEOUT_SECONDS = 30


def _raise_tavily_error(tool_name: str, error: Exception) -> NoReturn:
    if isinstance(error, (InvalidAPIKeyError, MissingAPIKeyError)):
        category = "authentication"
        message = "Tavily authentication failed. Check TAVILY_API_KEY."
    elif isinstance(error, UsageLimitExceededError):
        category = "rate limit or quota"
        message = "Tavily rate limit or usage quota reached. Retry later or check your plan."
    elif isinstance(error, (TavilyTimeoutError, requests.exceptions.Timeout)):
        category = "timeout"
        message = "Tavily search timed out. Retry the search."
    elif isinstance(error, ForbiddenError):
        category = "access denied"
        message = "Tavily denied this request. Check your account permissions."
    elif isinstance(error, requests.exceptions.ConnectionError):
        category = "connection"
        message = "Could not connect to Tavily. Check network connectivity and retry."
    elif isinstance(error, requests.exceptions.HTTPError):
        status = error.response.status_code if error.response is not None else None
        if status == 401:
            category = "authentication"
            message = "Tavily authentication failed. Check TAVILY_API_KEY."
        elif status == 403:
            category = "access denied"
            message = "Tavily denied this request. Check your account permissions."
        elif status == 429:
            category = "rate limit"
            message = "Tavily rate limit reached. Retry later."
        elif status is not None and status >= 500:
            category = "provider server error"
            message = "Tavily is temporarily unavailable. Retry later."
        else:
            category = "request rejected"
            message = "Tavily rejected the search request. Check the query and try again."
    elif isinstance(error, BadRequestError):
        category = "request rejected"
        message = "Tavily rejected the search request. Check the query and try again."
    else:
        category = "unexpected provider error"
        message = "Tavily search failed unexpectedly. Retry later."

    logger.warning(
        "Tavily %s failed (%s; exception type: %s)",
        tool_name,
        category,
        type(error).__name__,
    )
    raise RuntimeError(message) from None


def register_search_tool(server):

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key or not api_key.strip():
        raise ValueError("TAVILY_API_KEY is not configured.")

    client = TavilyClient(api_key=api_key)

    @server.tool()
    def tavily_search(query: str, max_results: int = 5) -> str:
        """
        Search the web using Tavily and return relevant results.

        Args:
            query: The search query.
            max_results: Maximum number of results (1-10).
        """

        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must not be empty.")
        if (
            not isinstance(max_results, int)
            or isinstance(max_results, bool)
            or not 1 <= max_results <= 10
        ):
            raise ValueError("max_results must be between 1 and 10.")

        try:
            response = client.search(
                query=query,
                max_results=max_results,
                search_depth="basic",
                timeout=TAVILY_SEARCH_TIMEOUT_SECONDS,
            )
            if not isinstance(response, dict) or not isinstance(response.get("results"), list):
                raise TypeError("Unexpected Tavily response format")
            serialized_response = json.dumps(response, ensure_ascii=False, indent=2)
        except Exception as error:
            _raise_tavily_error("tavily_search", error)

        return serialized_response.replace(api_key, "[REDACTED]")
