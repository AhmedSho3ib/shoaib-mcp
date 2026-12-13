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

## Run with Docker

Docker Desktop with Docker Compose v2 is required. Create a local `.env` file in the project root containing the generated MCP key and the two provider keys. `.env` is excluded from both Git and the Docker build context and is passed to the container only at runtime.

In PowerShell, generate the MCP key into a new `.env` file, then replace the provider-key placeholders with your own keys:

```powershell
@"
MCP_API_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
TAVILY_API_KEY=replace_with_your_tavily_api_key
SCRAPEGRAPH_API_KEY=replace_with_your_scrapegraph_api_key
"@ | Set-Content -Encoding ascii .env
```

Build and start the container from the repository root:

```powershell
docker compose up --build --detach
docker compose ps
Invoke-RestMethod http://127.0.0.1:8080/health
```

The local endpoints are:

- MCP Streamable HTTP: `http://127.0.0.1:8080/mcp`
- Health check: `http://127.0.0.1:8080/health`

The MCP API key is required at startup. The container listens on `0.0.0.0:8080` internally, but Compose publishes the port only on the host loopback interface. MCP's existing loopback host validation remains enabled.

To connect MCP Inspector, run `npx @modelcontextprotocol/inspector`, select **Streamable HTTP**, set the URL to `http://127.0.0.1:8080/mcp`, and add this custom header:

| Header | Value |
| --- | --- |
| `Authorization` | `Bearer <your MCP_API_KEY>` |

### Connect with Postman

1. Import [the Postman collection](./postman/shoaib-mcp.postman_collection.json) into Postman.
2. Open the collection's variables and set `mcpApiKey` to the `MCP_API_KEY` from your local `.env` file. Change `baseUrl` if the server is not running locally.
3. Send **Initialize**, then **Initialized notification**.
4. Send **List tools** to see available tools, or send one of the **Call ...** requests. Set `query`, `maxResults`, or `pageUrl` in the collection variables as needed.

The collection captures the negotiated protocol version and session ID automatically, omitting the session ID for stateless deployments. Tool calls use the provider API keys configured on the server; do not put those keys in Postman.

Use the key from your local `.env` file; do not put it in the URL or commit the file. To view logs or stop the container:

```powershell
docker compose logs --follow
docker compose down
```

STDIO remains available separately outside Docker. See [Run the STDIO server](#run-the-stdio-server); it does not require `MCP_API_KEY`.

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
MCP_API_KEY=your_generated_mcp_api_key
```

The Tavily and ScrapeGraph keys are required for both transports. `MCP_API_KEY` is required only by the HTTP server and is not required for STDIO.

## Run the HTTP server

The FastAPI application is the primary entry point for Streamable HTTP. By default it binds to `127.0.0.1:8080`; this step accepts only loopback hosts.

```powershell
$env:PYTHONPATH = "src"
$env:MCP_API_KEY = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m main
```

The command above generates a random key and assigns it to the current PowerShell session without printing it. Alternatively, place `MCP_API_KEY` in the local `.env` file, which is excluded from Git. Do not commit the key or put it in a URL.

Optional configuration:

```powershell
$env:MCP_HOST = "127.0.0.1"
$env:MCP_PORT = "8080"
```

- MCP Streamable HTTP endpoint: `http://127.0.0.1:8080/mcp`
- Intro page: `http://127.0.0.1:8080/`
- Health check: `http://127.0.0.1:8080/health` (returns `{"status":"ok"}`)

`MCP_HOST` may be `127.0.0.1`, `localhost`, or `::1`; non-loopback hosts are rejected. Do not bind to a public interface in this step.

### Connect with MCP Inspector

1. Start MCP Inspector and select **Streamable HTTP**.
2. Set the server URL to `http://127.0.0.1:8080/mcp`.
3. In the connection's custom headers, add:

   | Header | Value |
   | --- | --- |
   | `Authorization` | `Bearer <your MCP_API_KEY>` |

The header must be included on every request. Do not send the key in a query parameter or URL path.

## Deploy to Vercel

Vercel runs the FastAPI app from `src/main.py` using Python 3.13. The Vercel function is limited to 90 seconds; this is a request-serving function, not an always-running MCP process.

Add these as **Secret** environment variables in the Vercel project settings for each environment where the app will run:

- `MCP_API_KEY`
- `TAVILY_API_KEY`
- `SCRAPEGRAPH_API_KEY`

Vercel's system environment variables must be enabled. The app allows the exact deployment, branch, and production hostnames supplied by Vercel. For custom domains, set `MCP_ALLOWED_HOSTS` to a comma-separated list of exact hostnames, without schemes or wildcards. If browser-based clients send an `Origin` header, set `MCP_ALLOWED_ORIGINS` to a comma-separated list of exact origins, including the scheme (for example `https://console.example.com`). Plain HTTP origins are accepted only for loopback hosts. Unconfigured hosts and origins are rejected.

The Vercel endpoint is stateless: clients should use MCP protocol 2026-07-28 (the SDK's automatic client mode negotiates it) or a compatible legacy initialize/POST flow. In the legacy flow, initialization does not return a session ID and subsequent requests are independent. GET and DELETE requests are rejected; standalone GET event streams, session persistence, and server-initiated messages over a persistent session are not supported. Use Docker or another persistent host for clients that require stateful sessions. Local HTTP and STDIO retain their existing behavior.

To deploy later, first link the project with `vercel link`, add the Secret variables in the Vercel dashboard (or with `vercel env add`), then deploy with `vercel deploy --prod`. Do not put secret values in source control or URLs.

Check `/health` without authentication at `https://<deployment-host>/health`. For `/mcp`, connect with MCP Inspector or another MCP client using Streamable HTTP and set `Authorization: Bearer <MCP_API_KEY>` as a header. The API key is required on every MCP request.

The public intro page at `https://<deployment-host>/` explains the endpoint, required authorization header, and available tools.

## Run the STDIO server

STDIO remains available for MCP Inspector and other local clients. It does not check or require `MCP_API_KEY`:

```powershell
$env:PYTHONPATH = "src"
python -m server
```

You can also start it directly from the repository root with `python src/server.py`.

## MCP client configuration

Example STDIO configuration for an MCP client that uses a JSON configuration file:

```json
{
  "mcpServers": {
    "shoaib-mcp": {
      "command": "D:\\03 - Projects\\shoaib-mcp\\.venv\\Scripts\\python.exe",
      "args": [
        "-m",
        "server"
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
  main.py                             # FastAPI / Streamable HTTP entry point
  server.py                           # MCP server entry point
  tools/
    search_providers/
      tavily_provider.py              # Tavily search tool
    scrape_providers/
      scrapegraph_provider.py         # ScrapeGraph extraction tools
  utils/
    url_validation.py                 # Shared URL validation
CrewAI.ipynb                        # Additional experiment notebook
requirements.txt                    # Python dependencies
```

## Development notes

- API keys are loaded from environment variables through `python-dotenv`.
- Product extraction uses Pydantic schemas to request structured results.
- Missing or unavailable product fields are left empty rather than being generated.

## Security and timeouts

- Both ScrapeGraph tools accept only HTTP(S) URLs with public-looking hostnames and reject local, private, link-local, and reserved IP addresses, reserved local hostnames, malformed URLs, and embedded credentials.
- URL validation does not resolve DNS. ScrapeGraph fetches pages from its own service, so this server cannot prevent DNS rebinding or a public hostname resolving to an internal address from that service. Complete SSRF protection requires egress restrictions or destination allowlisting at the fetching service/network layer.
- Tavily searches use a 30-second provider timeout. The installed ScrapeGraph SDK uses `SGAI_TIMEOUT` in seconds for its HTTP client; this server caps values above 55 seconds and respects lower values. These provider-side settings do not change the MCP client deadline and do not guarantee a 55-second total wall-clock deadline for the full tool call.
- The MCP Inspector's 60-second request timeout is controlled by the Inspector and is not changed by this server. ScrapeGraph's page-fetch `FetchConfig.timeout` is a separate setting; the current tools use the SDK default.