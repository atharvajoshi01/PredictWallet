"""
Tests for RAG Financial Advisor.
"""

import os
import shutil
import pytest
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

from app.services.advisor_rag import (
    FinancialAdvisor,
    _build_documents,
)
from app.core.schemas import (
    AdvisorResponse,
    Alert,
    AlertSeverity,
    AlertType,
    Forecast,
    ForecastPoint,
    RiskLevel,
    RiskScore,
    Transaction,
    TransactionType,
    Category,
)


def _make_txns(n=30):
    txns = []
    start = date.today() - timedelta(days=n)
    for i in range(n):
        d = start + timedelta(days=i)
        if i % 14 == 0:
            txns.append(Transaction(
                id=i + 1, date=d, amount=2100, description="SALARY DEPOSIT",
                transaction_type=TransactionType.INCOME,
                category=Category.INCOME_SALARY, category_confidence=0.95,
            ))
        else:
            txns.append(Transaction(
                id=i + 1, date=d, amount=-round(40 + i * 1.5, 2),
                description=f"Expense #{i}",
                transaction_type=TransactionType.EXPENSE,
                category=Category.FOOD_DINING, category_confidence=0.9,
            ))
    return txns


def _make_forecast():
    return Forecast(
        horizon_days=30,
        projected_balance=1200,
        confidence=0.85,
        daily_forecast=[
            ForecastPoint(
                date=date.today() + timedelta(days=d),
                projected_balance=1200 - d * 10,
                lower_bound=1000 - d * 10,
                upper_bound=1400 - d * 10,
            )
            for d in range(1, 31)
        ],
    )


def _make_alert():
    return Alert(
        severity=AlertSeverity.WARNING,
        alert_type=AlertType.SPENDING_SPIKE,
        message="Food spending is 40% above average",
        details="Current: $487 vs typical: $340",
        recommended_actions=["Set a weekly food budget", "Track daily spending"],
    )


def _make_risk():
    return RiskScore(score=62, level=RiskLevel.CAUTION, factors=["Moderate buffer"])


class TestBuildDocuments:

    def test_empty_transactions(self):
        docs = _build_documents([])
        assert docs == []

    def test_with_transactions(self):
        txns = _make_txns(30)
        docs = _build_documents(txns)
        assert len(docs) > 0
        assert any(d["metadata"]["type"] == "monthly_summary" for d in docs)

    def test_includes_large_transactions(self):
        txns = [Transaction(
            id=1, date=date.today(), amount=-500, description="Big Purchase",
            transaction_type=TransactionType.EXPENSE,
            category=Category.SHOPPING, category_confidence=0.9,
        )]
        docs = _build_documents(txns)
        txn_docs = [d for d in docs if d["metadata"]["type"] == "transaction"]
        assert len(txn_docs) >= 1
        assert "$500" in txn_docs[0]["text"]

    def test_includes_forecasts(self):
        docs = _build_documents([], forecasts=[_make_forecast()])
        assert any(d["metadata"]["type"] == "forecast" for d in docs)

    def test_includes_alerts(self):
        docs = _build_documents([], alerts=[_make_alert()])
        assert any(d["metadata"]["type"] == "alert" for d in docs)

    def test_includes_risk_score(self):
        docs = _build_documents([], risk_score=_make_risk())
        assert any(d["metadata"]["type"] == "risk_score" for d in docs)


class TestFinancialAdvisor:

    @pytest.fixture
    def advisor(self, tmp_path):
        """Create advisor with temp ChromaDB directory."""
        import app.services.advisor_rag as rag_module
        original_dir = rag_module.CHROMA_DIR
        rag_module.CHROMA_DIR = str(tmp_path / "chroma_test")
        adv = FinancialAdvisor()
        yield adv
        rag_module.CHROMA_DIR = original_dir

    def test_index_empty_data(self, advisor):
        count = advisor.index([])
        assert count == 0

    def test_index_with_transactions(self, advisor):
        txns = _make_txns(30)
        count = advisor.index(txns)
        assert count > 0
        assert advisor.indexed_count == count

    def test_index_with_full_data(self, advisor):
        txns = _make_txns(30)
        count = advisor.index(
            txns,
            forecasts=[_make_forecast()],
            alerts=[_make_alert()],
            risk_score=_make_risk(),
        )
        assert count > 5

    def test_query_no_data_returns_helpful_message(self, advisor):
        response = advisor.query("What is my risk?")
        assert isinstance(response, AdvisorResponse)
        assert "upload" in response.answer.lower() or "don't have" in response.answer.lower()
        assert response.confidence == 0.0

    def test_query_returns_sources_after_index(self, advisor):
        txns = _make_txns(30)
        advisor.index(txns, risk_score=_make_risk())

        # Mock the LLM call to avoid requiring Ollama
        with patch.object(advisor, '_call_llm', return_value="Based on your data, your food spending is high."):
            response = advisor.query(
                "What's my biggest expense?",
                risk_score=_make_risk(),
            )

        assert isinstance(response, AdvisorResponse)
        assert len(response.answer) > 0
        assert len(response.sources) > 0
        assert 0 <= response.confidence <= 1

    def test_query_sources_have_relevance(self, advisor):
        advisor.index(_make_txns(30))
        with patch.object(advisor, '_call_llm', return_value="Your spending is moderate."):
            response = advisor.query("Tell me about my spending")
        for source in response.sources:
            assert 0 <= source.relevance_score <= 1
            assert len(source.text) > 0

    def test_disclaimer_appended(self, advisor):
        advisor.index(_make_txns(30))
        with patch.object(advisor, '_call_llm', return_value="Reduce dining spending."):
            response = advisor.query("How to save money?")
        assert "not professional financial advice" in response.answer.lower()

    def test_get_status_no_data(self, advisor):
        status = advisor.get_status()
        assert status["status"] == "no_data"
        assert status["indexed_documents"] == 0

    def test_get_status_with_data(self, advisor):
        advisor.index(_make_txns(30))
        status = advisor.get_status()
        assert status["status"] == "ready"
        assert status["indexed_documents"] > 0
        assert status["llm_model"] == "llama3.1:8b"

    def test_llm_fallback_returns_instructions(self, advisor):
        """When both Ollama and Groq are unavailable, return helpful instructions."""
        advisor.index(_make_txns(30))

        # Mock both LLM calls to fail
        with patch.object(advisor, '_call_ollama', side_effect=ConnectionError("Ollama not running")):
            # No GROQ_API_KEY set
            with patch.dict(os.environ, {}, clear=False):
                if "GROQ_API_KEY" in os.environ:
                    del os.environ["GROQ_API_KEY"]
                response = advisor.query("What's my risk?")

        assert "ollama serve" in response.answer.lower() or "unable" in response.answer.lower()


class TestAdvisorAPI:

    def _seed_data(self, client):
        response = client.post("/api/transactions/generate-sample?months=1&seed=42")
        assert response.status_code == 200

    def test_chat_no_data(self, client):
        response = client.post(
            "/api/advisor/chat",
            json={"question": "What's my risk?"},
        )
        assert response.status_code == 404

    def test_advisor_status(self, client):
        response = client.get("/api/advisor/status")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "llm_model" in data

    def test_index_no_data(self, client):
        response = client.post("/api/advisor/index")
        assert response.status_code == 200
        data = response.json()
        assert data["indexed"] == 0

    def test_index_with_data(self, client):
        self._seed_data(client)
        # Mock heavy ML calls to avoid PyTorch segfault in test
        with patch("app.api.advisor.forecast_cash_flow", return_value=[_make_forecast()]), \
             patch("app.api.advisor.detect_anomalies", return_value=[]), \
             patch("app.api.advisor.compute_risk_score", return_value=_make_risk()), \
             patch("app.api.advisor.evaluate_alerts") as mock_alerts:
            mock_alerts.return_value = MagicMock(alerts=[_make_alert()])
            response = client.post("/api/advisor/index")
        assert response.status_code == 200
        data = response.json()
        assert data["indexed"] > 0

    def test_chat_with_data(self, client):
        self._seed_data(client)
        # Mock heavy ML calls + LLM to avoid segfault and Ollama dependency
        with patch("app.api.advisor.forecast_cash_flow", return_value=[_make_forecast()]), \
             patch("app.api.advisor.detect_anomalies", return_value=[]), \
             patch("app.api.advisor.compute_risk_score", return_value=_make_risk()), \
             patch("app.api.advisor.evaluate_alerts") as mock_alerts, \
             patch(
                 "app.services.advisor_rag.FinancialAdvisor._call_llm",
                 return_value="Based on your data, you should monitor your spending closely.",
             ):
            mock_alerts.return_value = MagicMock(alerts=[_make_alert()])
            response = client.post(
                "/api/advisor/chat",
                json={"question": "What's my biggest risk?"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert len(data["answer"]) > 0
        assert "sources" in data
        assert "confidence" in data
