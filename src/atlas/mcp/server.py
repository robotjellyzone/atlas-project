from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from atlas.agents.specialists import KnowledgeAgent, StatisticsAgent
from atlas.analytics.kpis import compare_segments, get_snapshot
from atlas.data.load import load_order_facts, load_review_documents
from atlas.observability.telemetry import MCP_TOOL_CALLS

mcp = FastMCP(
    "atlas-olist-intelligence",
    instructions="Read-only Olist order, delivery, segment and customer-review tools.",
    host="0.0.0.0",
    port=8001,
)


@mcp.tool()
def get_olist_kpi_snapshot(window_days: int = 30) -> dict:
    """Return Olist orders, item GMV, cancellation, delivery and review KPIs."""
    try:
        result = get_snapshot(load_order_facts(), window_days)
        MCP_TOOL_CALLS.labels(tool="get_olist_kpi_snapshot", status="success").inc()
        return result
    except Exception:
        MCP_TOOL_CALLS.labels(tool="get_olist_kpi_snapshot", status="error").inc()
        raise


@mcp.tool()
def compare_olist_segments(dimension: str = "customer_state", window_days: int = 30, limit: int = 10) -> list[dict]:
    """Compare order and operational KPIs by state, primary category, payment type or seller."""
    try:
        result = compare_segments(load_order_facts(), window_days, dimension, limit)
        MCP_TOOL_CALLS.labels(tool="compare_olist_segments", status="success").inc()
        return result
    except Exception:
        MCP_TOOL_CALLS.labels(tool="compare_olist_segments", status="error").inc()
        raise


@mcp.tool()
def test_olist_operational_changes(window_days: int = 30) -> dict:
    """Run exploratory tests for late-delivery, cancellation, review-score and delivery-time changes."""
    try:
        result = StatisticsAgent().run(load_order_facts(), window_days)
        MCP_TOOL_CALLS.labels(tool="test_olist_operational_changes", status="success").inc()
        return result
    except Exception:
        MCP_TOOL_CALLS.labels(tool="test_olist_operational_changes", status="error").inc()
        raise


@mcp.tool()
def search_olist_customer_reviews(query: str, top_k: int = 5) -> dict:
    """Retrieve relevant real Olist review comments and associated order metadata."""
    try:
        result = KnowledgeAgent().run(query, load_review_documents(), top_k)
        MCP_TOOL_CALLS.labels(tool="search_olist_customer_reviews", status="success").inc()
        return result
    except Exception:
        MCP_TOOL_CALLS.labels(tool="search_olist_customer_reviews", status="error").inc()
        raise


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
