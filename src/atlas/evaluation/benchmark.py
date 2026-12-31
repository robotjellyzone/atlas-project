from __future__ import annotations

from atlas.agents.specialists import KnowledgeAgent, MLInvestigationAgent, StatisticsAgent
from atlas.analytics.kpis import get_snapshot
from atlas.data.load import load_data_quality, load_order_facts, load_review_documents


def run_benchmark() -> dict:
    """Run reproducible pipeline checks on the downloaded Olist dataset.

    These are system/data-quality checks, not root-cause accuracy scores: Olist
    does not contain labelled incidents or known causal ground truth.
    """
    orders = load_order_facts()
    reviews = load_review_documents()
    quality = load_data_quality()
    snapshot = get_snapshot(orders, 30)
    stats = StatisticsAgent().run(orders, 30)
    ml = MLInvestigationAgent().run(orders, 30)
    knowledge = KnowledgeAgent().run(
        "entrega atraso produto pedido atendimento", reviews, top_k=5
    )
    checks = {
        "one_row_per_order": bool(orders["order_id"].is_unique),
        "source_metadata_present": quality.get("source") == "Olist Brazilian E-Commerce Public Dataset",
        "both_comparison_periods_nonempty": snapshot["current_period"]["orders"] > 0 and snapshot["previous_period"]["orders"] > 0,
        "delivery_metric_has_denominator": snapshot["current_period"]["eligible_delivered_orders"] > 0,
        "statistical_agent_schema_valid": "late_delivery_test" in stats and "cancellation_test" in stats,
        "ml_agent_schema_valid": "detected_anomalies" in ml,
        "review_retrieval_schema_valid": "matches" in knowledge,
        "review_evidence_has_source_ids": all("review_id" in item for item in knowledge.get("matches", [])),
    }
    return {
        "benchmark": "atlas_olist_pipeline_checks_v1",
        "data_source": "Olist Brazilian E-Commerce Public Dataset",
        "dataset_date_range": [quality.get("purchase_date_min"), quality.get("purchase_date_max")],
        "checks": checks,
        "passed_checks": sum(bool(value) for value in checks.values()),
        "total_checks": len(checks),
        "pass_rate": sum(bool(value) for value in checks.values()) / max(len(checks), 1),
        "warning": (
            "Olist has no labelled incident/root-cause ground truth. This benchmark checks data and system "
            "readiness; it does not measure causal accuracy or general agent reasoning quality."
        ),
    }
