"""
Tests for LightGBM transaction categorizer.
"""

import pytest
from app.ml.categorizer import TransactionCategorizer, get_categorizer


class TestTransactionCategorizer:

    @pytest.fixture
    def categorizer(self):
        cat = TransactionCategorizer()
        cat.train_from_keywords()
        return cat

    def test_train_from_keywords(self):
        cat = TransactionCategorizer()
        assert not cat.is_trained
        cat.train_from_keywords()
        assert cat.is_trained

    def test_predict_food(self, categorizer):
        results = categorizer.predict(["Chipotle", "McDonald's", "Starbucks"])
        categories = [r[0] for r in results]
        assert all("Food" in c or "Dining" in c for c in categories)

    def test_predict_rent(self, categorizer):
        results = categorizer.predict(["RENT PAYMENT", "mortgage payment"])
        categories = [r[0] for r in results]
        assert any("Rent" in c or "Mortgage" in c for c in categories)

    def test_predict_income(self, categorizer):
        results = categorizer.predict(["DIRECT DEPOSIT", "ACH PAYROLL", "SALARY DEPOSIT"])
        categories = [r[0] for r in results]
        assert all("Income" in c or "Salary" in c for c in categories)

    def test_predict_returns_confidence(self, categorizer):
        results = categorizer.predict(["Walmart Grocery"])
        assert len(results) == 1
        category, confidence = results[0]
        assert isinstance(confidence, float)
        assert 0.0 <= confidence <= 1.0

    def test_predict_multiple(self, categorizer):
        descriptions = ["Netflix", "Shell Gas", "CVS Pharmacy", "Amazon.com", "RENT PAYMENT"]
        results = categorizer.predict(descriptions)
        assert len(results) == 5

    def test_save_and_load(self, categorizer, tmp_dir):
        import os
        categorizer.model_path = os.path.join(tmp_dir, "test_model")
        categorizer.save()

        new_cat = TransactionCategorizer(model_path=categorizer.model_path)
        assert new_cat.load() is True
        assert new_cat.is_trained

        # Predictions should match
        orig = categorizer.predict(["Chipotle"])
        loaded = new_cat.predict(["Chipotle"])
        assert orig[0][0] == loaded[0][0]

    def test_get_categorizer_singleton(self):
        cat1 = get_categorizer()
        cat2 = get_categorizer()
        assert cat1 is cat2
        assert cat1.is_trained
