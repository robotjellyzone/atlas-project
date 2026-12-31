from __future__ import annotations

from pathlib import Path

import pandas as pd


def create_small_olist_source(folder: Path, days: int = 42) -> Path:
    """Create tiny temporary CSV fixtures for tests only; never used by the app/demo."""
    folder.mkdir(parents=True, exist_ok=True)
    orders, customers, items, payments, reviews = [], [], [], [], []
    products = [
        {"product_id": "p1", "product_category_name": "beleza_saude"},
        {"product_id": "p2", "product_category_name": "cama_mesa_banho"},
    ]
    sellers = [
        {"seller_id": "s1", "seller_city": "sao paulo", "seller_state": "SP"},
        {"seller_id": "s2", "seller_city": "rio", "seller_state": "RJ"},
    ]
    customers = []
    start = pd.Timestamp("2018-01-01")
    for day in range(days):
        for slot in range(3):
            idx = day * 3 + slot
            order_id = f"o{idx:04d}"
            customer_id = f"c{idx:04d}"
            unique_id = f"u{idx // 2:04d}"  # pairs of orders represent repeat customers
            state = "SP" if slot != 2 else "RJ"
            product_id = "p1" if slot == 0 else "p2"
            seller_id = "s1" if slot != 2 else "s2"
            purchase = start + pd.Timedelta(days=day, hours=slot)
            cancelled = idx % 19 == 0
            orders.append({
                "order_id": order_id, "customer_id": customer_id,
                "order_status": "canceled" if cancelled else "delivered",
                "order_purchase_timestamp": purchase,
                "order_approved_at": purchase + pd.Timedelta(hours=1),
                "order_delivered_carrier_date": None if cancelled else purchase + pd.Timedelta(days=2),
                "order_delivered_customer_date": None if cancelled else purchase + pd.Timedelta(days=9 if idx % 4 == 0 else 6),
                "order_estimated_delivery_date": None if cancelled else purchase + pd.Timedelta(days=7),
            })
            customers.append({
                "customer_id": customer_id, "customer_unique_id": unique_id,
                "customer_zip_code_prefix": "01000", "customer_city": "sao paulo",
                "customer_state": state,
            })
            items.append({
                "order_id": order_id, "order_item_id": 1, "product_id": product_id,
                "seller_id": seller_id, "shipping_limit_date": purchase + pd.Timedelta(days=2),
                "price": 100.0 + slot * 10, "freight_value": 12.0,
            })
            if idx == 1:
                # One order with two item rows; this catches accidental order-item/payment fan-out.
                items.append({
                    "order_id": order_id, "order_item_id": 2, "product_id": "p1",
                    "seller_id": "s1", "shipping_limit_date": purchase + pd.Timedelta(days=2),
                    "price": 25.0, "freight_value": 4.0,
                })
            payments.append({
                "order_id": order_id, "payment_sequential": 1, "payment_type": "credit_card",
                "payment_installments": 2, "payment_value": 112.0 + slot * 10,
            })
            if idx == 1:
                payments.append({
                    "order_id": order_id, "payment_sequential": 2, "payment_type": "voucher",
                    "payment_installments": 1, "payment_value": 3.0,
                })
            if idx % 2 == 0:
                reviews.append({
                    "review_id": f"r{idx:04d}", "order_id": order_id,
                    "review_score": 2 if idx % 4 == 0 else 5,
                    "review_comment_title": "Entrega", 
                    "review_comment_message": "Entrega atrasada e produto chegou depois do prazo" if idx % 4 == 0 else "Produto ótimo, chegou rápido",
                    "review_creation_date": purchase + pd.Timedelta(days=11),
                    "review_answer_timestamp": purchase + pd.Timedelta(days=12),
                })
    tables = {
        "olist_orders_dataset.csv": pd.DataFrame(orders),
        "olist_customers_dataset.csv": pd.DataFrame(customers),
        "olist_order_items_dataset.csv": pd.DataFrame(items),
        "olist_order_payments_dataset.csv": pd.DataFrame(payments),
        "olist_order_reviews_dataset.csv": pd.DataFrame(reviews),
        "olist_products_dataset.csv": pd.DataFrame(products),
        "olist_sellers_dataset.csv": pd.DataFrame(sellers),
        "product_category_name_translation.csv": pd.DataFrame([
            {"product_category_name": "beleza_saude", "product_category_name_english": "health_beauty"},
            {"product_category_name": "cama_mesa_banho", "product_category_name_english": "bed_bath_table"},
        ]),
    }
    for filename, frame in tables.items():
        frame.to_csv(folder / filename, index=False)
    return folder
