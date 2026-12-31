from __future__ import annotations

import pandas as pd


def _rate(numerator: float, denominator: float) -> float | None:
    return float(numerator / denominator) if denominator else None


def aggregate_orders(df: pd.DataFrame) -> dict:
    """Aggregate one-row-per-order facts. No sessions/conversion are inferred."""
    orders = int(df["order_id"].nunique()) if not df.empty else 0
    delivered = df[df["is_delivered"].astype(bool)] if not df.empty else df
    cancelled = int(df["is_cancelled_or_unavailable"].astype(bool).sum()) if not df.empty else 0
    eligible_delivery = df[df["is_late"].notna()] if not df.empty else df
    late = int(eligible_delivery["is_late"].eq(1).sum()) if not eligible_delivery.empty else 0
    item_gmv = float(df["item_gmv"].sum()) if not df.empty else 0.0
    return {
        "orders": orders,
        "delivered_orders": int(delivered["order_id"].nunique()) if not delivered.empty else 0,
        "cancelled_or_unavailable_orders": cancelled,
        "cancellation_rate": _rate(cancelled, orders),
        "item_gmv": round(item_gmv, 2),
        "delivered_item_gmv": round(float(delivered["item_gmv"].sum()), 2) if not delivered.empty else 0.0,
        "payment_value": round(float(df["payment_value"].sum()), 2) if "payment_value" in df else None,
        "freight_value": round(float(df["freight_value"].sum()), 2) if "freight_value" in df else None,
        "average_order_value": _rate(item_gmv, orders),
        "eligible_delivered_orders": int(eligible_delivery["order_id"].nunique()) if not eligible_delivery.empty else 0,
        "late_delivered_orders": late,
        "late_delivery_rate": _rate(late, len(eligible_delivery)),
        "average_delivery_days": round(float(delivered["delivery_days"].dropna().mean()), 2) if not delivered.empty and delivered["delivery_days"].notna().any() else None,
        "average_review_score": round(float(df["avg_review_score"].dropna().mean()), 3) if not df.empty and df["avg_review_score"].notna().any() else None,
        "repeat_customer_order_share": _rate(int(df["is_repeat_customer"].astype(bool).sum()), orders) if "is_repeat_customer" in df else None,
    }


def period_windows(df: pd.DataFrame, window_days: int = 30):
    if not 7 <= int(window_days) <= 90:
        raise ValueError("window_days must be between 7 and 90")
    if df.empty or df["purchase_date"].dropna().empty:
        raise ValueError("No valid Olist purchase dates. Check the prepared Olist data.")
    max_date = pd.Timestamp(df["purchase_date"].max()).normalize()
    current_start = max_date - pd.Timedelta(days=window_days - 1)
    previous_start = current_start - pd.Timedelta(days=window_days)
    previous_end = current_start - pd.Timedelta(days=1)
    current = df[(df["purchase_date"] >= current_start) & (df["purchase_date"] <= max_date)].copy()
    previous = df[(df["purchase_date"] >= previous_start) & (df["purchase_date"] <= previous_end)].copy()
    return previous, current, current_start, max_date


def _segment_aggregate(df: pd.DataFrame) -> dict:
    return aggregate_orders(df)


def compare_segments(
    df: pd.DataFrame, window_days: int = 30, dimension: str = "customer_state", limit: int = 15
) -> list[dict]:
    allowed = {"customer_state", "primary_product_category", "primary_payment_type", "primary_seller_id"}
    if dimension not in allowed:
        raise ValueError(f"dimension must be one of {sorted(allowed)}")
    if not 1 <= int(limit) <= 50:
        raise ValueError("limit must be between 1 and 50")
    previous, current, _, _ = period_windows(df, window_days)
    values = sorted(set(df[dimension].dropna().astype(str)))
    rows = []
    for value in values:
        old = _segment_aggregate(previous[previous[dimension].astype(str) == value])
        new = _segment_aggregate(current[current[dimension].astype(str) == value])
        late_old, late_new = old["late_delivery_rate"], new["late_delivery_rate"]
        cancel_old, cancel_new = old["cancellation_rate"], new["cancellation_rate"]
        review_old, review_new = old["average_review_score"], new["average_review_score"]
        rows.append({
            "dimension": dimension, "segment": value,
            "previous_orders": old["orders"], "current_orders": new["orders"],
            "previous_item_gmv": old["item_gmv"], "current_item_gmv": new["item_gmv"],
            "previous_late_delivery_rate": late_old, "current_late_delivery_rate": late_new,
            "late_delivery_rate_change_pp": (late_new - late_old) * 100 if late_old is not None and late_new is not None else None,
            "previous_cancellation_rate": cancel_old, "current_cancellation_rate": cancel_new,
            "cancellation_rate_change_pp": (cancel_new - cancel_old) * 100 if cancel_old is not None and cancel_new is not None else None,
            "previous_review_score": review_old, "current_review_score": review_new,
            "review_score_change": review_new - review_old if review_old is not None and review_new is not None else None,
        })
    rows.sort(key=lambda row: (row["late_delivery_rate_change_pp"] is not None,
                               row["late_delivery_rate_change_pp"] or float("-inf")), reverse=True)
    return rows[:limit]


def get_snapshot(df: pd.DataFrame, window_days: int = 30, dimension: str = "customer_state") -> dict:
    previous, current, start, end = period_windows(df, window_days)
    old, new = aggregate_orders(previous), aggregate_orders(current)
    changes = {}
    for metric in ["item_gmv", "orders", "average_order_value", "late_delivery_rate", "cancellation_rate", "average_review_score"]:
        a, b = old.get(metric), new.get(metric)
        changes[metric] = (b - a) if a is not None and b is not None else None
    gmv_pct = ((new["item_gmv"] - old["item_gmv"]) / old["item_gmv"] * 100) if old["item_gmv"] else None
    order_pct = ((new["orders"] - old["orders"]) / old["orders"] * 100) if old["orders"] else None
    return {
        "data_source": "Olist Brazilian E-Commerce Public Dataset",
        "window_days": window_days,
        "latest_data_date": end.date().isoformat(),
        "current_period": {"start": start.date().isoformat(), "end": end.date().isoformat(), **new},
        "previous_period": {"start": (start - pd.Timedelta(days=window_days)).date().isoformat(),
                            "end": (start - pd.Timedelta(days=1)).date().isoformat(), **old},
        "changes": changes,
        "item_gmv_change_pct": round(gmv_pct, 2) if gmv_pct is not None else None,
        "orders_change_pct": round(order_pct, 2) if order_pct is not None else None,
        "segment_dimension": dimension,
        "segment_comparison": compare_segments(df, window_days, dimension),
        "interpretation_note": "Periods are relative to the latest purchase date in this historical dataset, not to today's date.",
    }
