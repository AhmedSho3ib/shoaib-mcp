# ScrapeGraph Tool


import json
import logging
import os
import time
from typing import List, NoReturn, Optional

import httpx
from pydantic import BaseModel, Field, ValidationError
from scrapegraph_py import ScrapeGraphAI as ScrapeGraphClient

if __package__ and __package__.startswith("src."):
    from src.utils.url_validation import validate_public_http_url
else:
    from utils.url_validation import validate_public_http_url

logger = logging.getLogger(__name__)

MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS = 55

# Product schemas

class ProductSpec(BaseModel):
    specification_name: str
    specification_value: str


class SingleExtractedProduct(BaseModel):
    page_url: str = Field(
        ...,
        title="The original url of the product page"
    )

    product_title: str = Field(
        ...,
        title="The title of the product"
    )

    product_image_url: Optional[str] = Field(
        default=None,
        title="The URL of the product image, if available"
    )

    product_url: Optional[str] = Field(
        default=None,
        title="The URL of the product, if available"
    )

    product_current_price: Optional[float] = Field(
        default=None,
        ge=0,
        title="The current price of the product, if available"
    )

    product_original_price: Optional[float] = Field(
        default=None,
        ge=0,
        title="The original price before discount"
    )

    product_discount_percentage: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
        title="The discount percentage"
    )

    product_specs: List[ProductSpec] = Field(
        default_factory=list,
        title="Important product specifications",
        max_length=5
    )


class AllExtractedProducts(BaseModel):
    products: List[SingleExtractedProduct] = Field(
        default_factory=list,
        max_length=10,
    )


def _scrape_error_message(error: str | None) -> tuple[str, str]:
    text = (error or "").casefold()
    if "timed out" in text or "timeout" in text:
        return (
            "timeout",
            "ScrapeGraph request timed out. Retry later or use a direct product page.",
        )
    if "invalid or missing api key" in text or "authentication" in text:
        return "authentication", "ScrapeGraph authentication failed. Check SCRAPEGRAPH_API_KEY."
    if "insufficient credits" in text:
        return "credits", "ScrapeGraph credits are insufficient. Check your account billing."
    if "rate limit" in text or "rate limited" in text:
        return "rate limit", "ScrapeGraph rate limit reached. Retry later."
    if "invalid parameters" in text or text.startswith("http 422"):
        return (
            "request rejected",
            "ScrapeGraph rejected the extraction request. Check the URL and retry.",
        )
    if "unexpected response format" in text:
        return (
            "unexpected response",
            "ScrapeGraph returned an unexpected response format. Retry later.",
        )
    if text.startswith("http 401"):
        return "authentication", "ScrapeGraph authentication failed. Check SCRAPEGRAPH_API_KEY."
    if text.startswith("http 403"):
        return "access denied", "ScrapeGraph denied the request. Check account permissions."
    if text.startswith("http 402"):
        return "credits", "ScrapeGraph credits are insufficient. Check your account billing."
    if text.startswith("http 429"):
        return "rate limit", "ScrapeGraph rate limit reached. Retry later."
    if "server error" in text or text.startswith("http 5"):
        return "provider server error", "ScrapeGraph is temporarily unavailable. Retry later."
    if any(
        term in text
        for term in ("connection", "connecterror", "network", "getaddrinfo", "name resolution")
    ):
        return "connection", "Could not connect to ScrapeGraph. Check network connectivity and retry."
    return "provider error", "ScrapeGraph extraction failed. Retry later."


def _raise_scrape_error(
    tool_name: str,
    error: str | None,
    exception: Exception | None = None,
) -> NoReturn:
    category, message = _scrape_error_message(error)
    exception_type = (
        type(exception).__name__ if exception is not None else "provider response"
    )
    logger.warning(
        "ScrapeGraph %s failed (%s; diagnostic type: %s)",
        tool_name,
        category,
        exception_type,
    )
    raise RuntimeError(message) from None


def _scrape_details(result: object, schema: type[BaseModel], tool_name: str) -> dict:
    status = getattr(result, "status", None)
    error = getattr(result, "error", None)
    data = getattr(result, "data", None)

    if status != "success" or data is None:
        _raise_scrape_error(tool_name, error if isinstance(error, str) else None)

    details = getattr(data, "json_data", None)
    if not isinstance(details, dict):
        _raise_scrape_error(tool_name, "unexpected response format")

    try:
        schema.model_validate(details)
    except ValidationError as exception:
        _raise_scrape_error(tool_name, "unexpected response format", exception)

    return details


def _json_response(response: dict, api_key: str) -> str:
    return json.dumps(
        response,
        ensure_ascii=False,
        indent=2,
        default=str,
    ).replace(api_key, "[REDACTED]")


def register_scrape_tool(server):

    api_key = os.getenv("SCRAPEGRAPH_API_KEY")

    if not api_key or not api_key.strip():
        raise ValueError("SCRAPEGRAPH_API_KEY is not configured.")

    try:
        configured_timeout = int(os.getenv("SGAI_TIMEOUT", "120"))
    except ValueError:
        raise ValueError("SGAI_TIMEOUT must be an integer number of seconds.") from None
    if configured_timeout < 1:
        raise ValueError("SGAI_TIMEOUT must be greater than zero.")
    if configured_timeout > MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS:
        logger.warning(
            "Capping SGAI_TIMEOUT at %s seconds.",
            MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS,
        )
        os.environ["SGAI_TIMEOUT"] = str(MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS)

    # Initialize ScrapeGraph client once
    scrape_client = ScrapeGraphClient(api_key=api_key)

    def extract(
        page_url: str,
        schema: type[BaseModel],
        prompt: str,
        tool_name: str,
    ) -> dict:
        validated_url = validate_public_http_url(page_url)
        start_time = time.perf_counter()
        try:
            result = scrape_client.extract(
                prompt=prompt,
                url=validated_url,
                schema=schema.model_json_schema(),
            )
        except httpx.TimeoutException as exception:
            _raise_scrape_error(tool_name, "Request timed out", exception)
        except httpx.NetworkError as exception:
            _raise_scrape_error(tool_name, "Connection error", exception)
        except Exception as exception:
            _raise_scrape_error(tool_name, None, exception)

        elapsed_time = time.perf_counter() - start_time
        logger.info("ScrapeGraph %s finished in %.2f seconds", tool_name, elapsed_time)
        return _scrape_details(result, schema, tool_name)


    @server.tool()
    def web_scraping_tool(page_url: str) -> str:
        """
        Extract product details from a single product page.

        Args:
            page_url: The URL of the product page.
        """

        details = extract(
            page_url,
            SingleExtractedProduct,
            (
                "Extract factual product information directly from the page. "
                "Include the product title, image URL, product URL, current price, "
                "original price if available, discount percentage if available, "
                "and important product specifications. "
                "Do not generate recommendations, rankings, opinions, or evaluations. "
                "Do not invent missing information."
            ),
            "web_scraping_tool",
        )

        response = {
            "page_url": page_url,
            "details": details,
        }

        return _json_response(response, api_key)




    @server.tool()
    def web_scraping_products_tool(page_url: str) -> str:
        """
        Extract multiple products from a category or listing page.

        Args:
            page_url: The URL of the category or listing page.
        """
        details = extract(
            page_url,
            AllExtractedProducts,
            (
                "Extract up to 10 products available on this listing page. "
                "Prioritize products visible near the top of the page. "
                "For each product, extract its title, image URL, product URL, "
                "current price, original price if available, discount percentage "
                "if available, and factual product specifications when available. "
                "Do not generate recommendations, rankings, opinions, or evaluations. "
                "Do not invent missing information."
            ),
            "web_scraping_products_tool",
        )

        response = {
            "page_url": page_url,
            "details": details,
        }

        return _json_response(response, api_key)

