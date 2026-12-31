from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(page_title="Atlas | Olist Intelligence", page_icon="🧭", layout="wide")
API = os.getenv("ATLAS_API_URL", "http://localhost:8000")
st.title("🧭 Atlas — Olist E-commerce Operations Intelligence")
st.caption("Investigate real historical orders, delivery performance, cancellations, product segments and customer reviews")

window_days = st.sidebar.slider("Comparison window (calendar days)", 7, 90, 30, 1)
dimension = st.sidebar.selectbox(
    "Segment dimension",
    ["customer_state", "primary_product_category", "primary_payment_type", "primary_seller_id"],
    format_func=lambda x: {
        "customer_state": "Customer state",
        "primary_product_category": "Primary product category per order",
        "primary_payment_type": "Primary payment method per order",
        "primary_seller_id": "Primary seller per order",
    }[x],
)

try:
    response = requests.get(
        f"{API}/api/kpis", params={"window_days": window_days, "dimension": dimension}, timeout=30
    )
    response.raise_for_status()
    snapshot = response.json()
except (requests.RequestException, ValueError) as exc:
    st.error(f"Could not load prepared Olist data from API at {API}. Download Olist CSVs and run `make prepare`. Details: {exc}")
    st.stop()

cur, prev = snapshot["current_period"], snapshot["previous_period"]
cols = st.columns(6)
cols[0].metric("Orders", f"{cur['orders']:,}", f"{snapshot['orders_change_pct']:+.1f}%" if snapshot["orders_change_pct"] is not None else None)
cols[1].metric("Item GMV", f"{cur['item_gmv']:,.0f}", f"{snapshot['item_gmv_change_pct']:+.1f}%" if snapshot["item_gmv_change_pct"] is not None else None)
cols[2].metric("Delivered GMV", f"{cur['delivered_item_gmv']:,.0f}")
cols[3].metric("Late-delivery rate", f"{cur['late_delivery_rate']:.1%}" if cur["late_delivery_rate"] is not None else "N/A",
               f"{snapshot['changes']['late_delivery_rate'] * 100:+.2f} pp" if snapshot["changes"]["late_delivery_rate"] is not None else None)
cols[4].metric("Cancellation rate", f"{cur['cancellation_rate']:.1%}" if cur["cancellation_rate"] is not None else "N/A",
               f"{snapshot['changes']['cancellation_rate'] * 100:+.2f} pp" if snapshot["changes"]["cancellation_rate"] is not None else None)
cols[5].metric("Average review score", f"{cur['average_review_score']:.2f}/5" if cur["average_review_score"] is not None else "N/A",
               f"{snapshot['changes']['average_review_score']:+.2f}" if snapshot["changes"]["average_review_score"] is not None else None)

st.caption(
    f"Source: Olist Brazilian E-Commerce Public Dataset · Latest purchase date in source: {snapshot['latest_data_date']} · "
    f"Comparison: latest {window_days} days in the historical data vs previous {window_days} days."
)
st.subheader("Segment comparison")
segments = pd.DataFrame(snapshot["segment_comparison"])
if segments.empty:
    st.info("No segment values found for this comparison window.")
else:
    metric = st.selectbox("Compare segment metric", ["late_delivery_rate_change_pp", "cancellation_rate_change_pp", "review_score_change"],
                          format_func=lambda x: {"late_delivery_rate_change_pp": "Late-delivery rate change (pp)",
                                                 "cancellation_rate_change_pp": "Cancellation rate change (pp)",
                                                 "review_score_change": "Average review score change"}[x])
    plot = segments.dropna(subset=[metric]).head(15)
    if not plot.empty:
        fig = px.bar(plot, x="segment", y=metric, title=f"{metric.replace('_', ' ').title()} by {dimension}")
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(segments, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Ask Atlas to investigate")
question = st.text_input(
    "Business question",
    "Why did late delivery performance change, which states or product categories are most affected, and what do customers say?",
)
if st.button("Run Olist multi-agent investigation", type="primary"):
    with st.spinner("Coordinating KPI, statistical, ML and customer-review agents..."):
        try:
            response = requests.post(
                f"{API}/api/investigate",
                json={"question": question, "window_days": window_days},
                timeout=600,
            )
            response.raise_for_status()
            report = response.json()
            st.success(f"Investigation {report['status']} in {report['duration_seconds']}s · {report['model_used']}")
            st.markdown(report["report_markdown"])
            with st.expander("Agent execution trace"):
                st.json(report["trace"])
            with st.expander("Statistical, anomaly and review evidence"):
                st.json({"statistics": report.get("statistics"),
                         "ml_investigation": report.get("ml_investigation"),
                         "knowledge": report.get("knowledge"),
                         "validation": report.get("validation")})
        except (requests.RequestException, ValueError) as exc:
            st.error(f"Investigation failed: {exc}")

st.warning(
    "Olist is historical observational transaction data (2016–2018), not live telemetry. "
    "It does not contain sessions, device IDs, failed checkout attempts or production incident logs. "
    "Do not interpret temporal/segment associations as causal proof."
)
