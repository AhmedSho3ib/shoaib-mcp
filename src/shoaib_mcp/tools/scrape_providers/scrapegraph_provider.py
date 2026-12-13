# ScrapeGraph Tool


import json
import os
import time
import logging
from typing import List, Optional

from pydantic import BaseModel, Field
from scrapegraph_py import ScrapeGraphAI as ScrapeGraphClient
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


def register_scrape_tool(server):

    api_key = os.getenv("SCRAPEGRAPH_API_KEY")

    if not api_key:
        raise ValueError("SCRAPEGRAPH_API_KEY is not configured.")

    configured_timeout = int(os.getenv("SGAI_TIMEOUT", "120"))
    if configured_timeout > MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS:
        logger.warning(
            "Capping SGAI_TIMEOUT at %s seconds so MCP callers receive a response "
            "before the 60-second Inspector timeout.",
            MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS,
        )
        os.environ["SGAI_TIMEOUT"] = str(MAX_SCRAPE_REQUEST_TIMEOUT_SECONDS)

    # Initialize ScrapeGraph client once
    scrape_client = ScrapeGraphClient(api_key=api_key)


    @server.tool()
    def web_scraping_tool(page_url: str) -> str:
        """
        Extract product details from a single product page.

        Args:
            page_url: The URL of the product page.
        """

        start_time = time.perf_counter()
        
        result = scrape_client.extract(
            prompt=(
                "Extract factual product information directly from the page. "
                "Include the product title, image URL, product URL, current price, "
                "original price if available, discount percentage if available, "
                "and important product specifications. "
                "Do not generate recommendations, rankings, opinions, or evaluations. "
                "Do not invent missing information."
            ),
            url=page_url,
            schema=SingleExtractedProduct.model_json_schema(),
        )

        elapsed_time = time.perf_counter() - start_time

        logger.info(
        "Single-product extraction finished in %.2f seconds",
        elapsed_time
        )

        response = {
            "page_url": page_url,
            "details": (
                result.data.json_data
                if result.data
                else result.error
            ),
        }

        return json.dumps(
            response,
            ensure_ascii=False,
            indent=2,
            default=str
        )




    @server.tool()
    def web_scraping_products_tool(page_url: str) -> str:
        """
        Extract multiple products from a category or listing page.

        Args:
            page_url: The URL of the category or listing page.
        """
        logger.info("Starting multi-product extraction")

        result = scrape_client.extract(
            prompt=(
                "Extract up to 10 products available on this listing page. "
                "Prioritize products visible near the top of the page. "
                "For each product, extract its title, image URL, product URL, "
                "current price, original price if available, discount percentage "
                "if available, and factual product specifications when available. "
                "Do not generate recommendations, rankings, opinions, or evaluations. "
                "Do not invent missing information."
            ),
            url=page_url,
            schema=AllExtractedProducts.model_json_schema(),
        )

        logger.info("Multi-product extraction finished")

        response = {
            "page_url": page_url,
            "details": (
                result.data.json_data
                if result.data
                else result.error
            ),
        }

        return json.dumps(
            response,
            ensure_ascii=False,
            indent=2,
            default=str
        )

