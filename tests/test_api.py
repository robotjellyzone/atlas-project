from fastapi.testclient import TestClient

from atlas.api.main import app
from atlas.data.load import load_order_facts
from atlas.data.olist import prepare_olist
from tests.helpers import create_small_olist_source


def test_api_health_and_metrics():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/metrics").status_code == 200


def test_kpi_endpoint_uses_olist_schema(tmp_path, monkeypatch):
    raw = create_small_olist_source(tmp_path / "raw")
    processed = tmp_path / "processed"
    prepare_olist(raw, processed)
    frame = load_order_facts(processed / "orders_enriched.csv")
    monkeypatch.setattr("atlas.api.main.load_order_facts", lambda: frame)
    client = TestClient(app)
    response = client.get("/api/kpis?window_days=7&dimension=customer_state")
    assert response.status_code == 200
    body = response.json()
    assert body["data_source"].startswith("Olist")
    assert body["current_period"]["orders"] > 0
    assert "conversion_rate" not in body["current_period"]
