"""
Tests for financial risk scorer.
"""

import pytest
from datetime import date, timedelta
from app.ml.risk_scorer import (
    compute_risk_score,
    _score_balance_safety,
    _score_spending_stability,
    _score_income_reliability,
    _score_anomaly_risk,
)
from app.core.schemas import (
    AnomalyRecord, Forecast, ForecastPoint,
    RiskLevel, Transaction, TransactionType, Category,
)


def _make_forecast(balance=1000, horizon=30):
    return Forecast(
        horizon_days=horizon,
        projected_balance=balance,
        confidence=0.85,
        daily_forecast=[
            ForecastPoint(
                date=date.today() + timedelta(days=d),
                projected_balance=balance,
                lower_bound=balance * 0.8,
                upper_bound=balance * 1.2,
            )
            for d in range(1, horizon + 1)
        ],
    )


def _make_txns(n=60, income_amount=2100, expense_range=(30, 80)):
    txns = []
    start = date.today() - timedelta(days=n)
    for i in range(n):
        d = start + timedelta(days=i)
        if i % 14 == 0:
            txns.append(Transaction(
                id=i + 1, date=d, amount=income_amount, description="SALARY",
                transaction_type=TransactionType.INCOME,
                category=Category.INCOME_SALARY, category_confidence=0.95,
            ))
        else:
            amt = -(expense_range[0] + (i % (expense_range[1] - expense_range[0])))
            txns.append(Transaction(
                id=i + 1, date=d, amount=amt, description="Expense",
                transaction_type=TransactionType.EXPENSE,
                category=Category.FOOD_DINING, category_confidence=0.9,
            ))
    return txns


class TestBalanceSafety:

    def test_healthy_balance(self):
        forecasts = [_make_forecast(balance=5000)]
        score, factors = _score_balance_safety(forecasts)
        assert score >= 80

    def test_negative_balance(self):
        forecasts = [_make_forecast(balance=-500)]
        score, factors = _score_balance_safety(forecasts)
        assert score < 30
        assert any("shortfall" in f.lower() for f in factors)

    def test_low_buffer(self):
        forecasts = [_make_forecast(balance=200)]
        score, factors = _score_balance_safety(forecasts)
        assert 30 <= score <= 70

    def test_empty_forecasts(self):
        score, factors = _score_balance_safety([])
        assert score == 50


class TestSpendingStability:

    def test_stable_spending(self):
        txns = _make_txns(60, expense_range=(45, 55))  # Low variance
        score, _ = _score_spending_stability(txns)
        assert score >= 60

    def test_volatile_spending(self):
        txns = _make_txns(60, expense_range=(10, 500))  # High variance
        score, factors = _score_spending_stability(txns)
        # Volatile spending should score lower than stable
        stable_txns = _make_txns(60, expense_range=(45, 55))
        stable_score, _ = _score_spending_stability(stable_txns)
        assert score <= stable_score

    def test_few_transactions(self):
        txns = _make_txns(5)
        score, _ = _score_spending_stability(txns)
        assert score == 60  # Default for insufficient data


class TestIncomeReliability:

    def test_regular_income(self):
        txns = _make_txns(90)  # Regular biweekly income
        score, _ = _score_income_reliability(txns)
        assert score >= 50

    def test_single_income(self):
        txns = [Transaction(
            id=1, date=date.today(), amount=5000, description="ONE TIME",
            transaction_type=TransactionType.INCOME,
            category=Category.INCOME_SALARY, category_confidence=1.0,
        )]
        score, factors = _score_income_reliability(txns)
        assert score == 40  # Very limited history


class TestAnomalyRisk:

    def test_no_anomalies(self):
        score, _ = _score_anomaly_risk([])
        assert score == 90

    def test_with_anomalies(self):
        anomalies = [
            AnomalyRecord(transaction_id=1, date=date.today(), amount=-500,
                          category="Medical/Health", description="ER Visit",
                          anomaly_score=0.95, is_anomaly=True),
            AnomalyRecord(transaction_id=2, date=date.today(), amount=-50,
                          category="Food/Dining", description="Lunch",
                          anomaly_score=0.1, is_anomaly=False),
        ]
        score, factors = _score_anomaly_risk(anomalies)
        assert score < 90


class TestComputeRiskScore:

    def test_healthy_scenario(self):
        forecasts = [_make_forecast(balance=3000)]
        anomalies = []
        txns = _make_txns(60)
        result = compute_risk_score(forecasts, anomalies, txns)
        assert result.score >= 50
        assert result.level in (RiskLevel.HEALTHY, RiskLevel.CAUTION)
        assert len(result.factors) >= 1

    def test_crisis_scenario(self):
        forecasts = [_make_forecast(balance=-2000)]
        anomalies = [
            AnomalyRecord(transaction_id=i, date=date.today(), amount=-999,
                          category="Medical/Health", description="Bill",
                          anomaly_score=0.95, is_anomaly=True)
            for i in range(10)
        ] + [
            AnomalyRecord(transaction_id=i + 10, date=date.today(), amount=-50,
                          category="Food", description="Food",
                          anomaly_score=0.1, is_anomaly=False)
            for i in range(90)
        ]
        txns = _make_txns(60, expense_range=(100, 500))
        result = compute_risk_score(forecasts, anomalies, txns)
        assert result.score < 50
        assert result.level in (RiskLevel.CAUTION, RiskLevel.CRISIS)

    def test_score_bounds(self):
        forecasts = [_make_forecast(balance=500)]
        result = compute_risk_score(forecasts, [], _make_txns(30))
        assert 0 <= result.score <= 100

    def test_factors_populated(self):
        forecasts = [_make_forecast(balance=-100)]
        result = compute_risk_score(forecasts, [], _make_txns(60))
        assert len(result.factors) >= 1
        assert all(isinstance(f, str) for f in result.factors)
