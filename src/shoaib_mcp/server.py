
from dotenv import load_dotenv
from mcp.server import MCPServer

from shoaib_mcp.tools.search_providers.tavily_provider import (
    register_search_tool,
)
from shoaib_mcp.tools.scrape_providers.scrapegraph_provider import (
    register_scrape_tool
)


# Load environment variables
load_dotenv()


# Initialize MCP Server
server = MCPServer(
    name="shoaib-mcp",
    instructions=(
        "shoaib-mcp is a custom MCP server "
        "that provides tools for web search, "
        "web scraping, and other AI-related tasks."
    )
)


# Register Tools
register_search_tool(server)
register_scrape_tool(server)

# Start MCP Server
if __name__ == "__main__":
    server.run(transport="stdio")
