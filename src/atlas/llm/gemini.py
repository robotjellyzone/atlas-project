from __future__ import annotations

import json

from atlas.config import GEMINI_API_KEY, GEMINI_MODEL

_CLIENT = None


def synthesize_with_gemini(question: str, evidence: dict) -> tuple[str, str]:
    """Synthesize a report from deterministic Olist evidence; fall back locally."""
    if not GEMINI_API_KEY:
        return deterministic_summary(evidence), "local_fallback"
    try:
        from google import genai
        global _CLIENT
        if _CLIENT is None:
            _CLIENT = genai.Client(
                api_key=GEMINI_API_KEY,
                http_options={"timeout": 180_000},
            )
        client = _CLIENT
        prompt = f"""You are Atlas, an evidence-grounded Olist e-commerce operations analyst.
Use ONLY the supplied evidence JSON. Do not invent metrics, events, causes, incidents or release notes.
Olist contains historical order, item, payment, delivery and customer review data. It has no sessions,
page views, device identifiers, failed checkout authorizations, production incident logs or randomized
experiment assignments. Never report conversion rate or payment failure rate. Distinguish observed
correlations from causal explanations. Clearly state when no review evidence supports a hypothesis.
Cite retrieved review evidence using review_id and quote only short excerpts. Explain data coverage and
limitations. Produce Markdown sections: Executive summary, KPI evidence, Segment findings, Customer
voice evidence, Limitations, Recommended next investigations.
User question: {question}
Evidence JSON:\n{json.dumps(evidence, default=str)}"""
        response = client.interactions.create(model=GEMINI_MODEL, input=prompt)
        text = getattr(response, "output_text", None) or str(response)
        return str(text), GEMINI_MODEL
    except Exception as exc:  # noqa: BLE001 - Gemini errors should preserve deterministic fallback
        return deterministic_summary(evidence) + f"\n\n_Gemini unavailable; local report used ({type(exc).__name__})._", "local_fallback"


def deterministic_summary(evidence: dict) -> str:
    snapshot = evidence.get("snapshot", {})
    current = snapshot.get("current_period", {})
    previous = snapshot.get("previous_period", {})
    knowledge = evidence.get("knowledge", {})
    data_agent = evidence.get("data_analysis", {})
    segments = data_agent.get("segments_by_dimension", {}).get("customer_state", [])
    top_segment = segments[0] if segments else None
    def fmt(value, suffix=""):
        return "not available" if value is None else f"{value:,.2f}{suffix}"

    lines = [
        "## Executive summary",
        f"This investigation uses the Olist historical dataset. The comparison covers the latest {snapshot.get('window_days', 'selected')} days in the dataset against the preceding equally sized period.",
        "",
        "## KPI evidence",
        f"- Orders: {current.get('orders', 0):,} vs {previous.get('orders', 0):,} in the previous period.",
        f"- Item GMV: {fmt(current.get('item_gmv'))} vs {fmt(previous.get('item_gmv'))} (includes orders regardless of final status; freight is separate).",
        f"- Delivered item GMV: {fmt(current.get('delivered_item_gmv'))} for orders marked delivered in the current period.",
        f"- Late-delivery rate: {(current['late_delivery_rate'] * 100):.2f}% vs {(previous['late_delivery_rate'] * 100):.2f}%" if current.get("late_delivery_rate") is not None and previous.get("late_delivery_rate") is not None else "- Late-delivery rate: not available for one or both periods.",
        f"- Cancellation/unavailable rate: {(current['cancellation_rate'] * 100):.2f}% vs {(previous['cancellation_rate'] * 100):.2f}%" if current.get("cancellation_rate") is not None and previous.get("cancellation_rate") is not None else "- Cancellation/unavailable rate: not available for one or both periods.",
        f"- Average review score: {fmt(current.get('average_review_score'))} vs {fmt(previous.get('average_review_score'))} out of 5.",
        "",
        "## Segment findings",
    ]
    if top_segment:
        lines.append(
            f"- The highest-ranked state by late-delivery-rate change is {top_segment['segment']}; "
            f"change: {fmt(top_segment.get('late_delivery_rate_change_pp'), ' percentage points')}."
        )
    else:
        lines.append("- No comparable state segment was available for both periods.")
    lines += ["", "## Customer voice evidence"]
    matches = knowledge.get("matches", [])
    if matches:
        for item in matches[:3]:
            lines.append(
                f"- Review {item.get('review_id')}: score {item.get('review_score')}; "
                f"state {item.get('customer_state')}; category {item.get('product_category')}; "
                f"text: {str(item.get('review_text', ''))[:220]}"
            )
    else:
        lines.append("- No relevant customer review text was retrieved for this query.")
    lines += [
        "",
        "## Limitations",
        "- Olist is historical observational data (2016–2018), not live telemetry.",
        "- It does not contain sessions, page views, device identifiers or failed checkout attempts; conversion and payment failure rates are not calculated.",
        "- Differences between periods and review comments do not establish causation. Olist does not provide production incident logs or experiment assignment data.",
        "",
        "## Recommended next investigations",
        "- Drill into state, primary product category, payment type and seller segments.",
        "- Compare actual delivery dates with estimated delivery dates and inspect customer review text for recurring service issues.",
        "- Validate any operational hypothesis with additional primary-source operational data before assigning cause.",
    ]
    return "\n".join(lines)
