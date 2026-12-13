# shoaib-mcp

A Python Model Context Protocol (MCP) server that exposes Tavily web search and ScrapeGraph product extraction tools to MCP-compatible clients.

## Features

- `tavily_search` - Search the web with Tavily.
- `web_scraping_tool` - Extract structured product details from a single product page.
- `web_scraping_products_tool` - Extract structured product details from a category or listing page.

All provider responses are returned as JSON text.

## Requirements

- Windows
- Python 3.10 or later
- A Tavily API key
- A ScrapeGraph API key

## Installation

From the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create a `.env` file in the repository root:

```dotenv
TAVILY_API_KEY=your_tavily_api_key
SCRAPEGRAPH_API_KEY=your_scrapegraph_api_key
```

Both environment variables are required. The server raises a configuration error during startup if either key is missing.
ScrapeGraph requests are capped at a 55-second HTTP timeout to leave a small buffer before the MCP Inspector's default 60-second request deadline. A lower `SGAI_TIMEOUT` value is respected.

## Run the server

```powershell
$env:PYTHONPATH = "src"
python -m shoaib_mcp.server
```

The server communicates over the MCP stdio transport.

## MCP client configuration

Example configuration for an MCP client that uses a JSON configuration file:

```json
{
  "mcpServers": {
    "shoaib-mcp": {
      "command": "D:\\03 - Projects\\shoaib-mcp\\.venv\\Scripts\\python.exe",
      "args": [
        "-m",
        "shoaib_mcp.server"
      ],
      "cwd": "D:\\03 - Projects\\shoaib-mcp",
      "env": {
        "PYTHONPATH": "src",
        "TAVILY_API_KEY": "your_tavily_api_key",
        "SCRAPEGRAPH_API_KEY": "your_scrapegraph_api_key"
      }
    }
  }
}
```

Using an MCP client to launch the server is recommended because MCP stdio servers should be kept running by the client rather than used as an interactive terminal application.

## Available tools

### `tavily_search`

Searches the web using Tavily.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `query` | string | Required | Search query. |
| `max_results` | integer | `5` | Number of results, from 1 to 10. |

Example input:

```json
{
  "query": "latest AI MCP server updates",
  "max_results": 5
}
```

### `web_scraping_tool`

Extracts factual product information from one product page.

| Parameter | Type | Description |
| --- | --- | --- |
| `page_url` | string | URL of the product page. |

The response may include:

- Product title
- Product image URL
- Product page URL
- Current price
- Original price
- Discount percentage
- Up to five relevant specifications

Example input:

```json
{
  "page_url": "https://example.com/products/example-product"
}
```

### `web_scraping_products_tool`

Extracts factual product information for up to 10 items on a category or listing page. If the page contains more products, the first visible items are prioritized.

| Parameter | Type | Description |
| --- | --- | --- |
| `page_url` | string | URL of the category or listing page. |

Example input:

```json
{
  "page_url": "https://example.com/categories/example-category"
}
```

## Project structure

```text
src/
  shoaib_mcp/
    server.py                         # MCP server entry point
    tools/
      search_providers/
        tavily_provider.py            # Tavily search tool
      scrape_providers/
        scrapegraph_provider.py       # ScrapeGraph extraction tools
CrewAI.ipynb                        # Additional experiment notebook
requirements.txt                    # Python dependencies
```

## Development notes

- API keys are loaded from environment variables through `python-dotenv`.
- Product extraction uses Pydantic schemas to request structured results.
- Missing or unavailable product fields are left empty rather than being generated.