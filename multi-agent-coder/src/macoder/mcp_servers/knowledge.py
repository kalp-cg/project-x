"""MCP server: search the project's internal documents (guidelines, architecture, past PRs)."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ..rag.retrieve import Retriever, format_passages
from .errors import expected_errors


def build(retriever: Retriever, collections: list[str]) -> MCPServer:
    server = MCPServer("knowledge", instructions="Internal project documents with citable sources.")

    @server.tool()
    @expected_errors
    def search_docs(query: str, k: int = 4) -> str:
        """Search the project's guidelines, architecture notes and past pull requests.
        Each passage comes with its source; cite it as [source] when you rely on it."""
        return format_passages(retriever.search(query, collections, max(1, min(k, 8))))

    return server
