
import json
import os

from tavily import TavilyClient


def register_search_tool(server):

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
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

        if not 1 <= max_results <= 10:
            raise ValueError("max_results must be between 1 and 10.")

        response = client.search(
            query=query,
            max_results=max_results,
            search_depth="basic"
        )

        return json.dumps(
            response,
            ensure_ascii=False,
            indent=2
        )
