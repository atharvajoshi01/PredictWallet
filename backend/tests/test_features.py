"""
Tests for feature engineering pipeline.
"""

import pytest
from datetime import date
from app.services.features import compute_features
from app.core.schemas import Transaction, TransactionType, Category


def _make_txn(id, d, amount, desc, txn_type=TransactionType.EXPENSE, cat=Category.OTHER):
    return Transaction(
        id=id, date=d, amount=amount, description=desc,
        transaction_type=txn_type, category=cat, category_confidence=0.9,
    )


class TestComputeFeatures:

    def test_empty_input(self):
        df = compute_features([])
        assert len(df) == 0

    def test_basic_features(self):
        txns = [
            _make_txn(1, date(2025, 6, 1), 2100, "SALARY", TransactionType.INCOME, Category.INCOME_SALARY),
            _make_txn(2, date(2025, 6, 2), -1400, "RENT", TransactionType.EXPENSE, Category.RENT_MORTGAGE),
            _make_txn(3, date(2025, 6, 3), -45, "Chipotle", TransactionType.EXPENSE, Category.FOOD_DINING),
        ]
        df = compute_features(txns)
        assert len(df) == 3
        assert "day_of_week" in df.columns
        assert "rolling_avg_7d" in df.columns
        assert "cumulative_balance" in df.columns

    def test_temporal_features(self):
        txn = _make_txn(1, date(2025, 6, 7), -50, "Test")  # Saturday
        df = compute_features([txn])
        assert df.iloc[0]["is_weekend"] == 1
        assert df.iloc[0]["day_of_week"] == 5

    def test_cumulative_balance(self):
        txns = [
            _make_txn(1, date(2025, 6, 1), 1000, "Income", TransactionType.INCOME),
            _make_txn(2, date(2025, 6, 2), -300, "Expense"),
            _make_txn(3, date(2025, 6, 3), -200, "Expense"),
        ]
        df = compute_features(txns)
        assert df.iloc[0]["cumulative_balance"] == 1000
        assert df.iloc[1]["cumulative_balance"] == 700
        assert df.iloc[2]["cumulative_balance"] == 500

    def test_days_since_income(self):
        txns = [
            _make_txn(1, date(2025, 6, 1), 2100, "SALARY", TransactionType.INCOME),
            _make_txn(2, date(2025, 6, 3), -50, "Food"),
            _make_txn(3, date(2025, 6, 5), -30, "Gas"),
        ]
        df = compute_features(txns)
        assert df.iloc[0]["days_since_last_income"] == 0
        assert df.iloc[1]["days_since_last_income"] == 2
        assert df.iloc[2]["days_since_last_income"] == 4

    def test_income_expense_ratio(self):
        txns = [
            _make_txn(1, date(2025, 6, 1), 4000, "SALARY", TransactionType.INCOME),
            _make_txn(2, date(2025, 6, 2), -2000, "RENT"),
        ]
        df = compute_features(txns)
        # Income 4000, expense 2000 -> ratio = 2.0
        assert df.iloc[0]["income_vs_expense_ratio"] == 2.0
