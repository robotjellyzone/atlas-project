"""Load and curate the original Olist CSV tables without inventing clickstream data.

The transformation preserves table grain: item, payment and review tables are
aggregated to order grain before they are joined to the one-row-per-order table.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

RAW_FILES = {
    "orders": "olist_orders_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "translations": "product_category_name_translation.csv",
}
OPTIONAL_FILES = {"geolocation": "olist_geolocation_dataset.csv"}
DATETIME_COLUMNS = [
    "order_purchase_timestamp", "order_approved_at",
    "order_delivered_carrier_date", "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


def _read_csv(path: Path, usecols: list[str] | None = None) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing Olist source file: {path}")
    return pd.read_csv(path, usecols=usecols, low_memory=False)


def _clean_review_text(frame: pd.DataFrame) -> pd.Series:
    title = frame.get("review_comment_title", pd.Series("", index=frame.index)).fillna("").astype(str)
    body = frame.get("review_comment_message", pd.Series("", index=frame.index)).fillna("").astype(str)
    return (title.str.strip() + ". " + body.str.strip()).str.strip(" .")


def prepare_olist(input_dir: str | Path, output_dir: str | Path) -> dict[str, Any]:
    """Create one-row-per-order facts, item facts and review retrieval documents."""
    raw_dir, out_dir = Path(input_dir), Path(output_dir)
    missing = [filename for filename in RAW_FILES.values() if not (raw_dir / filename).exists()]
    if missing:
        raise FileNotFoundError(
            "Olist files missing from the input directory: " + ", ".join(missing)
        )

    orders = _read_csv(raw_dir / RAW_FILES["orders"])
    customers = _read_csv(raw_dir / RAW_FILES["customers"])
    items = _read_csv(raw_dir / RAW_FILES["items"])
    payments = _read_csv(raw_dir / RAW_FILES["payments"])
    reviews = _read_csv(raw_dir / RAW_FILES["reviews"])
    products = _read_csv(raw_dir / RAW_FILES["products"])
    sellers = _read_csv(raw_dir / RAW_FILES["sellers"])
    translations = _read_csv(raw_dir / RAW_FILES["translations"])

    # Primary-key checks on the tables expected to have one row per entity.
    key_checks = {
        "orders.order_id": orders["order_id"].is_unique,
        "customers.customer_id": customers["customer_id"].is_unique,
        "products.product_id": products["product_id"].is_unique,
        "sellers.seller_id": sellers["seller_id"].is_unique,
        "order_items.order_id+order_item_id": not items.duplicated(["order_id", "order_item_id"]).any(),
    }
    failed_keys = [name for name, passed in key_checks.items() if not bool(passed)]
    if failed_keys:
        raise ValueError(f"Olist key-integrity checks failed: {failed_keys}")

    for col in DATETIME_COLUMNS:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")
    orders = orders.dropna(subset=["order_purchase_timestamp"]).copy()
    orders["purchase_date"] = orders["order_purchase_timestamp"].dt.normalize()

    customers_small = customers[[
        "customer_id", "customer_unique_id", "customer_city", "customer_state"
    ]].copy()
    order_customers = orders.merge(
        customers_small, on="customer_id", how="left", validate="one_to_one", indicator="customer_join"
    )
    unmatched_customers = int((order_customers["customer_join"] == "left_only").sum())
    order_customers = order_customers.drop(columns="customer_join")

    # Enrich line items. Aggregate before joining to orders so payments/reviews do
    # not multiply item GMV when one order has multiple payment or review rows.
    items["price"] = pd.to_numeric(items["price"], errors="coerce").fillna(0.0)
    items["freight_value"] = pd.to_numeric(items["freight_value"], errors="coerce").fillna(0.0)
    items = items.merge(
        products[["product_id", "product_category_name"]],
        on="product_id", how="left", validate="many_to_one"
    )
    items = items.merge(
        translations[["product_category_name", "product_category_name_english"]],
        on="product_category_name", how="left", validate="many_to_one"
    )
    items = items.merge(
        sellers[["seller_id", "seller_city", "seller_state"]],
        on="seller_id", how="left", validate="many_to_one"
    )
    items["product_category"] = (
        items["product_category_name_english"]
        .fillna(items["product_category_name"])
        .fillna("unknown")
        .astype(str)
        .str.replace("_", " ", regex=False)
    )

    item_agg = items.groupby("order_id", as_index=False).agg(
        item_gmv=("price", "sum"),
        freight_value=("freight_value", "sum"),
        item_count=("order_item_id", "count"),
        distinct_products=("product_id", "nunique"),
        distinct_sellers=("seller_id", "nunique"),
    )
    category_value = (
        items.groupby(["order_id", "product_category"], as_index=False)["price"]
        .sum().sort_values(["order_id", "price"], ascending=[True, False])
        .drop_duplicates("order_id")
        .rename(columns={"product_category": "primary_product_category"})
    )
    seller_value = (
        items.groupby(["order_id", "seller_id"], as_index=False)["price"]
        .sum().sort_values(["order_id", "price"], ascending=[True, False])
        .drop_duplicates("order_id")
        .rename(columns={"seller_id": "primary_seller_id"})
    )
    item_agg = item_agg.merge(
        category_value[["order_id", "primary_product_category"]], on="order_id", how="left", validate="one_to_one"
    ).merge(
        seller_value[["order_id", "primary_seller_id"]], on="order_id", how="left", validate="one_to_one"
    )

    payments["payment_value"] = pd.to_numeric(payments["payment_value"], errors="coerce").fillna(0.0)
    payment_agg = payments.groupby("order_id", as_index=False).agg(
        payment_value=("payment_value", "sum"),
        payment_record_count=("payment_sequential", "count"),
        max_installments=("payment_installments", "max"),
    )
    payment_types = (
        payments.groupby(["order_id", "payment_type"], as_index=False)["payment_value"]
        .sum().sort_values(["order_id", "payment_value"], ascending=[True, False])
        .drop_duplicates("order_id")
        .rename(columns={"payment_type": "primary_payment_type"})
    )
    payment_agg = payment_agg.merge(
        payment_types[["order_id", "primary_payment_type"]], on="order_id", how="left", validate="one_to_one"
    )

    reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce")
    reviews["review_text"] = _clean_review_text(reviews)
    review_agg = reviews.groupby("order_id", as_index=False).agg(
        avg_review_score=("review_score", "mean"), review_count=("review_id", "nunique")
    )

    facts = order_customers.merge(item_agg, on="order_id", how="left", validate="one_to_one")
    facts = facts.merge(payment_agg, on="order_id", how="left", validate="one_to_one")
    facts = facts.merge(review_agg, on="order_id", how="left", validate="one_to_one")
    for col in ["item_gmv", "freight_value", "payment_value"]:
        facts[col] = facts[col].fillna(0.0)
    for col in ["item_count", "distinct_products", "distinct_sellers", "payment_record_count", "review_count"]:
        facts[col] = facts[col].fillna(0).astype(int)

    customer_order_counts = (
        facts.groupby("customer_unique_id", dropna=False)["order_id"].nunique()
        .rename("customer_lifetime_orders").reset_index()
    )
    facts = facts.merge(customer_order_counts, on="customer_unique_id", how="left", validate="many_to_one")
    facts["is_repeat_customer"] = facts["customer_lifetime_orders"].fillna(0).gt(1)
    facts["is_delivered"] = facts["order_status"].eq("delivered")
    facts["is_cancelled_or_unavailable"] = facts["order_status"].isin(["canceled", "unavailable"])
    facts["is_cancelled"] = facts["order_status"].eq("canceled")
    facts["is_unavailable"] = facts["order_status"].eq("unavailable")
    delivery_days = (
        facts["order_delivered_customer_date"] - facts["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400
    delay_days = (
        facts["order_delivered_customer_date"] - facts["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400
    facts["delivery_days"] = delivery_days
    facts["delivery_delay_days"] = delay_days
    facts["delivery_observed"] = facts["is_delivered"] & delay_days.notna()
    facts["is_late"] = delay_days.gt(0).where(facts["delivery_observed"], pd.NA).astype("Float64")
    facts["purchase_month"] = facts["order_purchase_timestamp"].dt.to_period("M").astype(str)

    # Real customer review corpus for retrieval; no synthetic incident documents.
    review_docs = reviews.merge(
        facts[["order_id", "purchase_date", "customer_state", "primary_product_category", "delivery_delay_days"]],
        on="order_id", how="left", validate="many_to_one"
    )
    review_docs = review_docs[review_docs["review_text"].str.len().gt(0)].copy()
    review_docs = review_docs[[
        "review_id", "order_id", "review_text", "review_score", "review_creation_date",
        "purchase_date", "customer_state", "primary_product_category", "delivery_delay_days"
    ]]

    # Store date/time columns as ISO strings so CSV reloads are consistent.
    out_dir.mkdir(parents=True, exist_ok=True)
    facts_path = out_dir / "orders_enriched.csv"
    items_path = out_dir / "order_items_enriched.csv"
    reviews_path = out_dir / "review_documents.csv"
    facts.to_csv(facts_path, index=False)
    items.to_csv(items_path, index=False)
    review_docs.to_csv(reviews_path, index=False)

    quality = {
        "source": "Olist Brazilian E-Commerce Public Dataset",
        "source_url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
        "raw_order_rows": len(orders),
        "curated_order_rows": len(facts),
        "item_rows": len(items),
        "payment_rows": len(payments),
        "review_rows": len(reviews),
        "review_documents_with_text": len(review_docs),
        "unmatched_customer_orders": unmatched_customers,
        "order_primary_key_unique": bool(facts["order_id"].is_unique),
        "purchase_date_min": str(facts["purchase_date"].min().date()),
        "purchase_date_max": str(facts["purchase_date"].max().date()),
        "key_checks": {k: bool(v) for k, v in key_checks.items()},
        "notes": [
            "This dataset contains orders, not sessions or page views.",
            "Payment records represent recorded payment amounts/methods, not failed authorization attempts.",
            "The primary product category and seller are the highest-item-value category/seller per order.",
            "Delivery-delay metrics use delivered orders with both actual and estimated delivery timestamps.",
        ],
    }
    (out_dir / "data_quality.json").write_text(json.dumps(quality, indent=2), encoding="utf-8")
    return quality
