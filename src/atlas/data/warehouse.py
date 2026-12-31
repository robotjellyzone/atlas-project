from __future__ import annotations

import duckdb

from atlas.config import DB_PATH, ORDER_ITEMS_FILE, ORDERS_FILE, REVIEW_DOCUMENTS_FILE


def build_warehouse(db_path=DB_PATH) -> str:
    """Materialize prepared Olist facts in DuckDB and create reusable analytical views."""
    for path in [ORDERS_FILE, ORDER_ITEMS_FILE, REVIEW_DOCUMENTS_FILE]:
        if not path.exists():
            raise FileNotFoundError(f"Prepared Olist file not found: {path}. Run `make prepare` first.")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(db_path))
    try:
        orders_path = str(ORDERS_FILE).replace("'", "''")
        items_path = str(ORDER_ITEMS_FILE).replace("'", "''")
        reviews_path = str(REVIEW_DOCUMENTS_FILE).replace("'", "''")
        conn.execute(f"CREATE OR REPLACE TABLE olist_orders AS SELECT * FROM read_csv_auto('{orders_path}', header=true)")
        conn.execute(f"CREATE OR REPLACE TABLE olist_order_items AS SELECT * FROM read_csv_auto('{items_path}', header=true)")
        conn.execute(f"CREATE OR REPLACE TABLE olist_review_documents AS SELECT * FROM read_csv_auto('{reviews_path}', header=true)")
        conn.execute("""CREATE OR REPLACE VIEW daily_olist_operations AS
            SELECT CAST(purchase_date AS DATE) AS purchase_date,
                   COUNT(DISTINCT order_id) AS orders,
                   SUM(item_gmv) AS item_gmv,
                   AVG(CASE WHEN is_cancelled_or_unavailable THEN 1.0 ELSE 0.0 END) AS cancellation_rate,
                   AVG(CASE WHEN is_late IS NOT NULL THEN CAST(is_late AS DOUBLE) END) AS late_delivery_rate,
                   AVG(avg_review_score) AS average_review_score
            FROM olist_orders GROUP BY 1""")
        n_orders = conn.execute("SELECT COUNT(*) FROM olist_orders").fetchone()[0]
        n_reviews = conn.execute("SELECT COUNT(*) FROM olist_review_documents").fetchone()[0]
        return f"Built {db_path}: {n_orders:,} unique order rows and {n_reviews:,} review documents."
    finally:
        conn.close()
