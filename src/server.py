
from dotenv import load_dotenv
from mcp.server import MCPServer

if __package__:
    from src.tools.scrape_providers.scrapegraph_provider import (
        register_scrape_tool as package_register_scrape_tool,
    )
    from src.tools.search_providers.tavily_provider import (
        register_search_tool as package_register_search_tool,
    )

    tool_registrars = (package_register_search_tool, package_register_scrape_tool)
else:
    from tools.scrape_providers.scrapegraph_provider import (
        register_scrape_tool as script_register_scrape_tool,
    )
    from tools.search_providers.tavily_provider import (
        register_search_tool as script_register_search_tool,
    )

    tool_registrars = (script_register_search_tool, script_register_scrape_tool)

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
for register_tool in tool_registrars:
    register_tool(server)

# Start MCP Server
if __name__ == "__main__":
    server.run(transport="stdio")
