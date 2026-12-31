from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from atlas.config import DATA_QUALITY_FILE, ORDER_ITEMS_FILE, ORDERS_FILE, REVIEW_DOCUMENTS_FILE

ORDER_DATETIME_COLUMNS = [
    "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
    "order_delivered_customer_date", "order_estimated_delivery_date", "purchase_date",
]


def _load_processed(path: str | Path, date_columns: list[str] | None = None) -> pd.DataFrame:
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(
            f"Prepared Olist file not found: {source}. Download the original Olist CSVs and run `make prepare`."
        )
    frame = pd.read_csv(source, low_memory=False)
    for column in date_columns or []:
        if column in frame:
            frame[column] = pd.to_datetime(frame[column], errors="coerce")
    return frame


def load_order_facts(path: str | Path | None = None) -> pd.DataFrame:
    frame = _load_processed(path or ORDERS_FILE, ORDER_DATETIME_COLUMNS)
    required = {"order_id", "purchase_date", "order_status", "item_gmv", "is_delivered",
                "is_cancelled_or_unavailable", "delivery_days", "delivery_delay_days", "is_late"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Prepared Olist order facts missing columns: {sorted(missing)}")
    if frame["order_id"].duplicated().any():
        raise ValueError("orders_enriched.csv must contain exactly one row per order_id")
    for col in ["is_delivered", "is_cancelled_or_unavailable", "is_repeat_customer", "delivery_observed"]:
        if col in frame:
            frame[col] = frame[col].astype("string").str.lower().map({"true": True, "false": False, "1": True, "0": False}).fillna(False)
    frame["is_late"] = pd.to_numeric(frame["is_late"], errors="coerce")
    for col in ["item_gmv", "payment_value", "freight_value", "delivery_days", "delivery_delay_days", "avg_review_score"]:
        if col in frame:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
    return frame


def load_order_items(path: str | Path | None = None) -> pd.DataFrame:
    return _load_processed(path or ORDER_ITEMS_FILE, ["shipping_limit_date"])


def load_review_documents(path: str | Path | None = None) -> pd.DataFrame:
    frame = _load_processed(path or REVIEW_DOCUMENTS_FILE, ["review_creation_date", "purchase_date"])
    if "review_text" in frame:
        frame["review_text"] = frame["review_text"].fillna("").astype(str)
    return frame


def load_data_quality(path: str | Path | None = None) -> dict:
    source = Path(path or DATA_QUALITY_FILE)
    if not source.exists():
        return {"available": False, "message": "Run `make prepare` to create data quality metadata."}
    return json.loads(source.read_text(encoding="utf-8"))
