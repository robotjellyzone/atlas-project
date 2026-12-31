from atlas.analytics.kpis import compare_segments, get_snapshot
from atlas.data.load import load_order_facts
from atlas.data.olist import prepare_olist
from tests.helpers import create_small_olist_source


def test_olist_curated_tables_and_metrics(tmp_path):
    raw = create_small_olist_source(tmp_path / "raw")
    processed = tmp_path / "processed"
    quality = prepare_olist(raw, processed)
    df = load_order_facts(processed / "orders_enriched.csv")
    result = get_snapshot(df, 7)
    assert quality["source"] == "Olist Brazilian E-Commerce Public Dataset"
    assert df["order_id"].is_unique
    # The multi-item / split-payment order must remain one row and values must not multiply.
    sample_order = df.loc[df["order_id"] == "o0001"].iloc[0]
    assert sample_order["item_gmv"] == 135.0
    assert sample_order["payment_value"] == 125.0
    assert result["current_period"]["orders"] > 0
    assert "conversion_rate" not in result["current_period"]
    assert result["current_period"]["item_gmv"] > 0
    assert result["current_period"]["late_delivery_rate"] is not None
    states = compare_segments(df, 7, "customer_state")
    assert states
    assert {row["segment"] for row in states}.issubset({"SP", "RJ"})
