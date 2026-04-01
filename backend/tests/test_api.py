"""
Tests for FastAPI endpoints.
"""

import io
import pytest


class TestHealthEndpoint:

    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "PredictWallet"

    def test_model_status(self, client):
        response = client.get("/api/health/models")
        assert response.status_code == 200
        data = response.json()
        assert "categorizer" in data
        assert "forecaster" in data


class TestTransactionEndpoints:

    def test_generate_sample(self, client):
        response = client.post(
            "/api/transactions/generate-sample?months=3&seed=42"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["stats"]["total_transactions"] > 50

    def test_generate_sample_spender(self, client):
        response = client.post(
            "/api/transactions/generate-sample?months=3&spending_style=spender&seed=42"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_upload_csv(self, client, sample_csv):
        files = {"file": ("transactions.csv", sample_csv.encode(), "text/csv")}
        response = client.post("/api/transactions/upload", files=files)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["stats"]["total_transactions"] == 14

    def test_upload_non_csv_rejected(self, client):
        files = {"file": ("data.txt", b"not a csv", "text/plain")}
        response = client.post("/api/transactions/upload", files=files)
        assert response.status_code == 400

    def test_upload_empty_csv(self, client):
        files = {"file": ("empty.csv", b"", "text/csv")}
        response = client.post("/api/transactions/upload", files=files)
        assert response.status_code == 422
