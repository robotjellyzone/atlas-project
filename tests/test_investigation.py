from atlas.data.load import load_order_facts, load_review_documents
from atlas.data.olist import prepare_olist
from atlas.orchestration.investigator import AtlasInvestigator
from tests.helpers import create_small_olist_source


def test_olist_investigation_pipeline_returns_evidence(tmp_path, monkeypatch):
    raw = create_small_olist_source(tmp_path / "raw", days=42)
    processed = tmp_path / "processed"
    prepare_olist(raw, processed)
    orders = load_order_facts(processed / "orders_enriched.csv")
    reviews = load_review_documents(processed / "review_documents.csv")
    quality = {"source": "Olist Brazilian E-Commerce Public Dataset", "purchase_date_min": "2018-01-01", "purchase_date_max": "2018-02-11"}
    monkeypatch.setattr("atlas.orchestration.investigator.load_order_facts", lambda: orders)
    monkeypatch.setattr("atlas.orchestration.investigator.load_review_documents", lambda: reviews)
    monkeypatch.setattr("atlas.orchestration.investigator.load_data_quality", lambda: quality)
    monkeypatch.setattr("atlas.agents.specialists.MIN_SAMPLE_SIZE", 1)
    result = AtlasInvestigator().investigate("Why are deliveries late in Sao Paulo?", 7)
    assert result["data_source"].startswith("Olist")
    assert result["data_analysis"]["current"]["orders"] > 0
    assert "late_delivery_test" in result["statistics"]
    assert "matches" in result["knowledge"]
    assert "report_markdown" in result
    assert len(result["trace"]) >= 3
