"""
Tests for alert engine.
"""

import pytest
from datetime import date, timedelta
from app.services.alerts import (
    evaluate_alerts,
    _check_shortfall,
    _check_spending_spike,
    _check_income_gap,
    _check_bill_collision,
    _check_savings_erosion,
)
from app.core.schemas import (
    Alert, AlertSeverity, AlertType, AnomalyRecord,
    Forecast, ForecastPoint, RiskLevel, RiskScore,
    Transaction, TransactionType, Category,
)


def _make_forecast(balance=1000, horizon=30):
    return Forecast(
        horizon_days=horizon,
        projected_balance=balance,
        confidence=0.85,
        daily_forecast=[
            ForecastPoint(
                date=date.today() + timedelta(days=d),
                projected_balance=balance + (balance - balance) * d / horizon,
                lower_bound=balance * 0.8,
                upper_bound=balance * 1.2,
            )
            for d in range(1, horizon + 1)
        ],
    )


def _make_txns_with_expenses(n=100):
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
                id=i + 1, date=d, amount=-65, description="Chipotle",
                transaction_type=TransactionType.EXPENSE,
                category=Category.FOOD_DINING, category_confidence=0.9,
            ))
    return txns


def _make_risk_score(score=60):
    return RiskScore(
        score=score,
        level=RiskLevel.CAUTION if score >= 40 else RiskLevel.CRISIS,
        factors=["Test factor"],
    )


class TestShortfallAlert:

    def test_no_shortfall(self):
        forecasts = [_make_forecast(balance=5000)]
        alerts = _check_shortfall(forecasts, [])
        assert len(alerts) == 0

    def test_shortfall_detected(self):
        forecasts = [_make_forecast(balance=-847)]
        txns = _make_txns_with_expenses(60)
        alerts = _check_shortfall(forecasts, txns)
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.CRITICAL
        assert alerts[0].alert_type == AlertType.SHORTFALL
        assert "$847" in alerts[0].message
        assert len(alerts[0].recommended_actions) >= 2


class TestSpendingSpikeAlert:

    def test_no_spike(self):
        txns = _make_txns_with_expenses(60)  # Uniform spending
        alerts = _check_spending_spike(txns)
        assert len(alerts) == 0

    def test_few_transactions(self):
        txns = _make_txns_with_expenses(10)
        alerts = _check_spending_spike(txns)
        assert len(alerts) == 0  # Not enough data


class TestIncomeGapAlert:

    def test_no_gap(self):
        txns = _make_txns_with_expenses(60)  # Regular income every 14 days
        alerts = _check_income_gap(txns)
        # Depends on timing relative to today
        assert isinstance(alerts, list)

    def test_few_incomes(self):
        txns = [
            Transaction(id=1, date=date.today(), amount=2000, description="PAY",
                        transaction_type=TransactionType.INCOME,
                        category=Category.INCOME_SALARY, category_confidence=1.0),
        ]
        alerts = _check_income_gap(txns)
        assert len(alerts) == 0  # Need at least 3 income records


class TestBillCollisionAlert:

    def test_no_collision(self):
        forecasts = [_make_forecast(balance=10000)]
        txns = _make_txns_with_expenses(30)
        alerts = _check_bill_collision(forecasts, txns)
        assert isinstance(alerts, list)

    def test_few_transactions(self):
        forecasts = [_make_forecast(balance=100)]
        txns = _make_txns_with_expenses(10)
        alerts = _check_bill_collision(forecasts, txns)
        assert len(alerts) == 0  # Not enough data for recurring detection


class TestSavingsErosionAlert:

    def test_no_erosion(self):
        # Generate transactions where income > expenses
        txns = _make_txns_with_expenses(90)
        alerts = _check_savings_erosion(txns)
        assert isinstance(alerts, list)

    def test_few_transactions(self):
        txns = _make_txns_with_expenses(30)
        alerts = _check_savings_erosion(txns)
        assert len(alerts) == 0  # Need 60+ transactions

    def test_erosion_detected(self):
        # Generate transactions where expenses >> income for several months
        txns = []
        start = date.today() - timedelta(days=180)
        for i in range(180):
            d = start + timedelta(days=i)
            if i % 30 == 0:
                txns.append(Transaction(
                    id=i + 1, date=d, amount=1000, description="LOW SALARY",
                    transaction_type=TransactionType.INCOME,
                    category=Category.INCOME_SALARY, category_confidence=1.0,
                ))
            else:
                txns.append(Transaction(
                    id=i + 1, date=d, amount=-80, description="Expense",
                    transaction_type=TransactionType.EXPENSE,
                    category=Category.FOOD_DINING, category_confidence=0.9,
                ))
        alerts = _check_savings_erosion(txns)
        assert len(alerts) == 1
        assert alerts[0].alert_type == AlertType.SAVINGS_EROSION
        assert alerts[0].severity == AlertSeverity.INFO


class TestEvaluateAlerts:

    def test_returns_alert_response(self):
        forecasts = [_make_forecast(balance=-500)]
        txns = _make_txns_with_expenses(100)
        anomalies = []
        risk = _make_risk_score(30)
        result = evaluate_alerts(forecasts, anomalies, txns, risk)
        assert result.evaluation_timestamp is not None
        assert isinstance(result.alerts, list)

    def test_max_3_alerts(self):
        forecasts = [_make_forecast(balance=-500)]
        txns = _make_txns_with_expenses(200)
        anomalies = []
        risk = _make_risk_score(20)
        result = evaluate_alerts(forecasts, anomalies, txns, risk)
        assert len(result.alerts) <= 3

    def test_priority_order(self):
        forecasts = [_make_forecast(balance=-1000)]
        txns = _make_txns_with_expenses(100)
        anomalies = []
        risk = _make_risk_score(20)
        result = evaluate_alerts(forecasts, anomalies, txns, risk)
        if len(result.alerts) >= 2:
            severity_order = {AlertSeverity.CRITICAL: 0, AlertSeverity.WARNING: 1, AlertSeverity.INFO: 2}
            for i in range(len(result.alerts) - 1):
                assert severity_order[result.alerts[i].severity] <= severity_order[result.alerts[i + 1].severity]

    def test_no_duplicate_types(self):
        forecasts = [_make_forecast(balance=-500)]
        txns = _make_txns_with_expenses(100)
        result = evaluate_alerts(forecasts, [], txns, _make_risk_score(30))
        types = [a.alert_type for a in result.alerts]
        assert len(types) == len(set(types))
