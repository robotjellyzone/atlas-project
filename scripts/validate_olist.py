from __future__ import annotations

import json

from atlas.data.load import (
    load_data_quality,
    load_order_facts,
    load_order_items,
    load_review_documents,
)

if __name__ == "__main__":
    orders = load_order_facts()
    items = load_order_items()
    reviews = load_review_documents()
    quality = load_data_quality()
    checks = {
        "one_row_per_order": bool(orders["order_id"].is_unique),
        "order_item_keys_unique": not items.duplicated(["order_id", "order_item_id"]).any(),
        "purchase_dates_present": bool(orders["purchase_date"].notna().all()),
        "order_source_is_olist": quality.get("source") == "Olist Brazilian E-Commerce Public Dataset",
        "review_documents_loaded": len(reviews) > 0,
    }
    result = {"checks": checks, "passed": all(checks.values()), "orders": len(orders),
              "order_items": len(items), "review_documents": len(reviews)}
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)
