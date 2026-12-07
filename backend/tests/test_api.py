from datetime import date

from fastapi.testclient import TestClient

from app.api import intelligence
from app.main import app
from app.schemas.intelligence import ExpiryReport, IntelligenceReport


def test_report_endpoint_returns_engine_output(monkeypatch):
    day = date(2026, 1, 1)
    fake = IntelligenceReport(
        as_of=day,
        stockout=[],
        expiry=ExpiryReport(as_of=day, windows=[30], batches=[], by_facility=[], by_medicine=[]),
        redistribution=[],
        procurement=[],
        summary={},
    )
    monkeypatch.setattr(intelligence, "load_report", lambda: fake)

    response = TestClient(app).get("/api/report")

    assert response.status_code == 200
    assert response.json() == fake.model_dump(mode="json")