from __future__ import annotations

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

_PROVIDER = TracerProvider(resource=Resource.create({"service.name": "atlas-project"}))
_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
if _endpoint:
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        _PROVIDER.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=_endpoint)))
    except ImportError:
        # The API remains functional; install the observability extra to export OTLP spans.
        pass
trace.set_tracer_provider(_PROVIDER)
tracer = trace.get_tracer("atlas")
INVESTIGATIONS_TOTAL = Counter("atlas_investigations_total", "Investigation requests", ["status"])
INVESTIGATION_SECONDS = Histogram("atlas_investigation_seconds", "Investigation wall time in seconds")
MCP_TOOL_CALLS = Counter("atlas_mcp_tool_calls_total", "MCP tool calls", ["tool", "status"])


def prometheus_payload():
    return generate_latest(), CONTENT_TYPE_LATEST
