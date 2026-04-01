"""
Tests for anomaly detection.
"""

import pytest
from datetime import date, timedelta
from app.ml.anomaly import detect_anomalies, get_anomaly_summary
from app.core.schemas import Transaction, TransactionType, Category


def _make_normal_txns(n=100):
    """Generate normal transactions."""
    txns = []
    start = date.today() - timedelta(days=n)
    for i in range(n):
        d = start + timedelta(days=i)
        if i % 14 == 0:
            txns.append(Transaction(
                id=i + 1, date=d, amount=2100, description="SALARY",
                transaction_type=TransactionType.INCOME,
                category=Category.INCOME_SALARY, category_confidence=0.95,
            ))
        else:
            txns.append(Transaction(
                id=i + 1, date=d, amount=-round(30 + (i % 20) * 2, 2),
                description="Regular expense",
                transaction_type=TransactionType.EXPENSE,
                category=Category.FOOD_DINING, category_confidence=0.9,
            ))
    return txns


def _inject_anomaly(txns, idx=50):
    """Inject a large anomalous transaction."""
    txns[idx] = Transaction(
        id=txns[idx].id, date=txns[idx].date, amount=-5000,
        description="HUGE UNEXPECTED EXPENSE",
        transaction_type=TransactionType.EXPENSE,
        category=Category.MEDICAL_HEALTH, category_confidence=0.95,
    )
    return txns


class TestDetectAnomalies:

    def test_empty_input(self):
        result = detect_anomalies([])
        assert result == []

    def test_few_transactions_no_crash(self):
        txns = _make_normal_txns(3)
        result = detect_anomalies(txns)
        assert len(result) == 3
        assert all(not r.is_anomaly for r in result)

    def test_returns_all_transactions(self):
        txns = _make_normal_txns(50)
        result = detect_anomalies(txns)
        assert len(result) == 50

    def test_has_scores(self):
        txns = _make_normal_txns(50)
        result = detect_anomalies(txns)
        for r in result:
            assert 0.0 <= r.anomaly_score <= 1.0

    def test_detects_injected_anomaly(self):
        txns = _make_normal_txns(100)
        txns = _inject_anomaly(txns, idx=50)
        result = detect_anomalies(txns, contamination=0.05)
        flagged = [r for r in result if r.is_anomaly]
        assert len(flagged) >= 1
        # The $5000 transaction should be among the flagged
        anomalous_amounts = [abs(r.amount) for r in flagged]
        assert 5000 in anomalous_amounts

    def test_contamination_controls_count(self):
        txns = _make_normal_txns(100)
        result_low = detect_anomalies(txns, contamination=0.01)
        result_high = detect_anomalies(txns, contamination=0.2)
        flagged_low = sum(1 for r in result_low if r.is_anomaly)
        flagged_high = sum(1 for r in result_high if r.is_anomaly)
        assert flagged_high >= flagged_low

    def test_anomaly_record_fields(self):
        txns = _make_normal_txns(20)
        result = detect_anomalies(txns)
        for r in result:
            assert r.transaction_id > 0
            assert r.date is not None
            assert r.category is not None
            assert r.description is not None


class TestAnomalySummary:

    def test_no_anomalies(self):
        records = detect_anomalies(_make_normal_txns(20))
        # Force all to non-anomaly
        for r in records:
            r.is_anomaly = False
        summary = get_anomaly_summary(records)
        assert summary["total_anomalies"] == 0

    def test_with_anomalies(self):
        txns = _make_normal_txns(100)
        txns = _inject_anomaly(txns)
        records = detect_anomalies(txns, contamination=0.05)
        summary = get_anomaly_summary(records)
        assert summary["total_anomalies"] >= 1
        assert summary["total_anomalous_amount"] > 0
        assert len(summary["affected_categories"]) >= 1
