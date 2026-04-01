"""
Tests for prediction API endpoints.
"""

import pytest


class TestPredictionEndpoints:

    def _seed_data(self, client):
        """Generate sample data (1 month — uses linear fallback, avoids NeuralProphet segfault in tests)."""
        response = client.post("/api/transactions/generate-sample?months=1&seed=42")
        assert response.status_code == 200

    def test_predictions_no_data(self, client):
        response = client.get("/api/predictions")
        assert response.status_code == 404

    def test_predictions_with_data(self, client):
        self._seed_data(client)
        response = client.get("/api/predictions?horizon=30")
        assert response.status_code == 200
        data = response.json()
        assert "forecasts" in data
        assert "risk_score" in data
        assert "anomalies" in data
        assert data["risk_score"]["score"] >= 0
        assert data["risk_score"]["score"] <= 100
        assert data["risk_score"]["level"] in ("healthy", "caution", "crisis")

    def test_predictions_multiple_horizons(self, client):
        self._seed_data(client)
        response = client.get("/api/predictions?horizon=30,60,90")
        assert response.status_code == 200
        data = response.json()
        assert len(data["forecasts"]) == 3

    def test_alerts_no_data(self, client):
        response = client.get("/api/predictions/alerts")
        assert response.status_code == 404

    def test_alerts_with_data(self, client):
        self._seed_data(client)
        response = client.get("/api/predictions/alerts")
        assert response.status_code == 200
        data = response.json()
        assert "alerts" in data
        assert "evaluation_timestamp" in data
        assert len(data["alerts"]) <= 3
        for alert in data["alerts"]:
            assert "severity" in alert
            assert "message" in alert
            assert "recommended_actions" in alert

    def test_summary_no_data(self, client):
        response = client.get("/api/predictions/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["has_data"] is False

    def test_summary_with_data(self, client):
        self._seed_data(client)
        response = client.get("/api/predictions/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["has_data"] is True
        assert data["transaction_count"] > 0
        assert 0 <= data["risk_score"] <= 100
        assert data["risk_level"] in ("healthy", "caution", "crisis")
