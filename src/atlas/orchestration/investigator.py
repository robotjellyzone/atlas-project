from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextvars import copy_context
from datetime import UTC, datetime

from atlas.agents.specialists import (
    DataAnalystAgent,
    KnowledgeAgent,
    MLInvestigationAgent,
    StatisticsAgent,
    ValidationAgent,
)
from atlas.analytics.kpis import get_snapshot
from atlas.data.load import load_data_quality, load_order_facts, load_review_documents
from atlas.llm.gemini import synthesize_with_gemini
from atlas.observability.telemetry import INVESTIGATION_SECONDS, INVESTIGATIONS_TOTAL, tracer


class AtlasInvestigator:
    """Coordinates Olist analytics specialists, validation and grounded reporting."""

    def __init__(self):
        self.data_agent = DataAnalystAgent()
        self.stats_agent = StatisticsAgent()
        self.ml_agent = MLInvestigationAgent()
        self.knowledge_agent = KnowledgeAgent()
        self.validator = ValidationAgent()

    def investigate(self, question: str = "Summarize Olist delivery performance changes.", window_days: int = 30) -> dict:
        investigation_id = str(uuid.uuid4())
        started = time.perf_counter()
        status = "success"
        with tracer.start_as_current_span("atlas.olist_investigation") as span:
            span.set_attribute("atlas.investigation_id", investigation_id)
            span.set_attribute("atlas.window_days", window_days)
            order_facts = load_order_facts()
            review_documents = load_review_documents()
            data_quality = load_data_quality()
            snapshot = get_snapshot(order_facts, window_days)

            def traced_agent(agent_name, function):
                with tracer.start_as_current_span(f"agent.{agent_name}") as agent_span:
                    agent_span.set_attribute("atlas.agent.name", agent_name)
                    value = function()
                    agent_span.set_attribute("atlas.agent.status", "completed")
                    return value

            tasks = {
                "data_analysis": lambda: traced_agent(
                    "data_analyst", lambda: self.data_agent.run(order_facts, window_days)
                ),
                "statistics": lambda: traced_agent(
                    "statistics_analyst", lambda: self.stats_agent.run(order_facts, window_days)
                ),
                "ml_investigation": lambda: traced_agent(
                    "ml_investigation_agent", lambda: self.ml_agent.run(order_facts, window_days)
                ),
                "knowledge": lambda: traced_agent(
                    "customer_review_knowledge_agent",
                    lambda: self.knowledge_agent.run(question, review_documents),
                ),
            }
            results = {}
            with ThreadPoolExecutor(max_workers=4) as pool:
                futures = {
                    pool.submit(copy_context().run, fn): name
                    for name, fn in tasks.items()
                }
                for future in as_completed(futures):
                    name = futures[future]
                    try:
                        results[name] = future.result()
                    except Exception as exc:  # noqa: BLE001 - one specialist failure must not abort the others
                        status = "partial"
                        results[name] = {"agent": name, "error": f"{type(exc).__name__}: {exc}"}

            validation = self.validator.run(
                results.get("data_analysis", {}),
                results.get("statistics", {}),
                results.get("ml_investigation", {}),
                results.get("knowledge", {}),
            )
            if not validation["passed"]:
                status = "partial" if status == "success" else status

            evidence = {
                "data_source": "Olist Brazilian E-Commerce Public Dataset",
                "dataset_period": {
                    "first_purchase_date": data_quality.get("purchase_date_min"),
                    "last_purchase_date": data_quality.get("purchase_date_max"),
                },
                "data_quality": data_quality,
                "snapshot": snapshot,
                **results,
                "validation": validation,
            }
            report, model_used = synthesize_with_gemini(question, evidence)
            trace = [
                {"step": "load_olist_data", "status": "completed", "detail": f"Loaded {len(order_facts):,} unique orders and {len(review_documents):,} review documents."},
                {"step": "parallel_specialist_execution", "status": status, "detail": ", ".join(results.keys())},
                {"step": "validation_gate", "status": "passed" if validation["passed"] else "warning", "detail": str(validation["checks"])},
                {"step": "report_generation", "status": "completed", "detail": f"Narrative provider: {model_used}"},
            ]
            span.set_attribute("atlas.status", status)
        elapsed = time.perf_counter() - started
        INVESTIGATIONS_TOTAL.labels(status=status).inc()
        INVESTIGATION_SECONDS.observe(elapsed)
        return {
            "investigation_id": investigation_id,
            "created_at": datetime.now(UTC).isoformat(),
            "question": question,
            "status": status,
            "duration_seconds": round(elapsed, 3),
            "model_used": model_used,
            "data_source": "Olist Brazilian E-Commerce Public Dataset",
            "snapshot": snapshot,
            **results,
            "validation": validation,
            "report_markdown": report,
            "trace": trace,
        }
