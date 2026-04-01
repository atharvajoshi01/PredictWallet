"""
Tests for cash flow forecaster.
"""

import pytest
from datetime import date, timedelta
from app.ml.forecaster import forecast_cash_flow, _build_daily_series, _linear_fallback
from app.core.schemas import Transaction, TransactionType, Category


def _make_txns(n_days=90, daily_income=140, daily_expense=-100):
    """Generate n_days of simple transactions."""
    txns = []
    start = date.today() - timedelta(days=n_days)
    for i in range(n_days):
        d = start + timedelta(days=i)
        txns.append(Transaction(
            id=i * 2 + 1, date=d, amount=daily_income if i % 14 == 0 else daily_expense,
            description="SALARY" if i % 14 == 0 else "Expense",
            transaction_type=TransactionType.INCOME if i % 14 == 0 else TransactionType.EXPENSE,
            category=Category.INCOME_SALARY if i % 14 == 0 else Category.FOOD_DINING,
            category_confidence=0.95,
        ))
    return txns


class TestBuildDailySeries:

    def test_empty(self):
        df = _build_daily_series([])
        assert len(df) == 0

    def test_basic_series(self):
        txns = _make_txns(10)
        df = _build_daily_series(txns)
        assert len(df) == 10
        assert "ds" in df.columns
        assert "y" in df.columns

    def test_cumulative_balance(self):
        txns = [
            Transaction(id=1, date=date(2025, 1, 1), amount=1000, description="Income",
                        transaction_type=TransactionType.INCOME, category=Category.INCOME_SALARY,
                        category_confidence=1.0),
            Transaction(id=2, date=date(2025, 1, 2), amount=-300, description="Expense",
                        transaction_type=TransactionType.EXPENSE, category=Category.FOOD_DINING,
                        category_confidence=1.0),
        ]
        df = _build_daily_series(txns)
        assert df.iloc[0]["y"] == 1000
        assert df.iloc[1]["y"] == 700


class TestLinearFallback:

    def test_produces_points(self):
        import pandas as pd
        daily = pd.DataFrame({
            "ds": pd.date_range("2025-01-01", periods=10),
            "y": [100 + i * 10 for i in range(10)],
        })
        points = _linear_fallback(daily, horizon=30)
        assert len(points) == 30
        # Should be increasing (positive trend)
        assert points[-1].projected_balance > points[0].projected_balance

    def test_has_bounds(self):
        import pandas as pd
        daily = pd.DataFrame({
            "ds": pd.date_range("2025-01-01", periods=10),
            "y": [500 - i * 20 for i in range(10)],
        })
        points = _linear_fallback(daily, horizon=10)
        for p in points:
            assert p.lower_bound <= p.projected_balance <= p.upper_bound


class TestForecastCashFlow:

    def test_empty_transactions(self):
        result = forecast_cash_flow([], horizons=[30])
        assert len(result) == 1
        assert result[0].projected_balance == 0.0
        assert result[0].confidence == 0.0

    def test_short_data_uses_fallback(self):
        txns = _make_txns(n_days=10)
        result = forecast_cash_flow(txns, horizons=[30])
        assert len(result) == 1
        assert result[0].horizon_days == 30
        assert len(result[0].daily_forecast) == 30

    def test_multiple_horizons(self):
        txns = _make_txns(n_days=15)
        result = forecast_cash_flow(txns, horizons=[30, 60, 90])
        assert len(result) == 3
        assert result[0].horizon_days == 30
        assert result[1].horizon_days == 60
        assert result[2].horizon_days == 90

    def test_confidence_decreases_with_horizon(self):
        txns = _make_txns(n_days=15)
        result = forecast_cash_flow(txns, horizons=[30, 60, 90])
        # Longer horizons should have lower or equal confidence
        assert result[0].confidence >= result[2].confidence

    def test_forecast_points_have_dates(self):
        txns = _make_txns(n_days=15)
        result = forecast_cash_flow(txns, horizons=[30])
        for point in result[0].daily_forecast:
            assert point.date is not None
            assert isinstance(point.projected_balance, float)
