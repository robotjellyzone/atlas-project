"""Google ADK multi-agent entry point backed by read-only Olist MCP tools."""
import os

from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset

MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
MCP_URL = os.getenv("ATLAS_MCP_URL", "http://localhost:8001/mcp")


def mcp_tools():
    return MCPToolset(
        connection_params=StreamableHTTPConnectionParams(url=MCP_URL, timeout=30.0),
        tool_filter=[
            "get_olist_kpi_snapshot", "compare_olist_segments",
            "test_olist_operational_changes", "search_olist_customer_reviews",
        ],
    )


data_analyst = Agent(
    name="olist_data_analyst", model=MODEL,
    instruction=(
        "Analyze Olist order, item GMV, cancellation, delivery and review KPIs. "
        "Use get_olist_kpi_snapshot and compare_olist_segments. State the date range and denominators. "
        "Never invent sessions, conversion, device information or failed checkout payments."
    ),
    tools=[mcp_tools()],
)
operations_analyst = Agent(
    name="olist_operations_analyst", model=MODEL,
    instruction=(
        "Investigate late delivery, delivery duration and cancellation patterns. "
        "Use test_olist_operational_changes and compare_olist_segments. "
        "Treat these as historical observational comparisons, not causal proof."
    ),
    tools=[mcp_tools()],
)
customer_voice_analyst = Agent(
    name="olist_customer_voice_analyst", model=MODEL,
    instruction=(
        "Retrieve relevant actual Olist customer review comments using search_olist_customer_reviews. "
        "Cite review_id, score, state and category. Review comments are largely Portuguese; do not fabricate translations. "
        "Distinguish customer opinions from verified operational facts."
    ),
    tools=[mcp_tools()],
)

root_agent = Agent(
    name="atlas_olist_orchestrator", model=MODEL,
    instruction=(
        "You are Atlas, an evidence-grounded Olist e-commerce operations investigation orchestrator. "
        "Delegate to olist_data_analyst, olist_operations_analyst and olist_customer_voice_analyst. "
        "Compare their evidence, identify disagreements and produce a concise report. "
        "Olist is historical observational order data from 2016–2018: it has no sessions, page views, "
        "device IDs, failed payment attempts, production incident logs or randomized experiment assignments. "
        "Never report conversion rate or payment failure rate. Never claim correlation proves causation. "
        "Cite retrieved review IDs and clearly state limitations."
    ),
    sub_agents=[data_analyst, operations_analyst, customer_voice_analyst],
)
