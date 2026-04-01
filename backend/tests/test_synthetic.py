"""
Tests for synthetic transaction data generator.
"""

import os
import pytest
from datetime import date
from app.services.synthetic import (
    generate_transactions,
    generate_sample_csv,
    PersonaConfig,
)


class TestGenerateTransactions:

    def test_generates_transactions(self):
        txns = generate_transactions(seed=42, months=3)
        assert len(txns) > 50
        assert all("date" in t for t in txns)
        assert all("amount" in t for t in txns)
        assert all("description" in t for t in txns)

    def test_sorted_by_date(self):
        txns = generate_transactions(seed=42, months=6)
        dates = [t["date"] for t in txns]
        assert dates == sorted(dates)

    def test_has_income(self):
        txns = generate_transactions(seed=42, months=6)
        income = [t for t in txns if t["transaction_type"] == "income"]
        assert len(income) > 5

    def test_has_expenses(self):
        txns = generate_transactions(seed=42, months=6)
        expenses = [t for t in txns if t["transaction_type"] == "expense"]
        assert len(expenses) > 30

    def test_has_categories(self):
        txns = generate_transactions(seed=42, months=6)
        categories = set(t["category"] for t in txns)
        assert len(categories) >= 5

    def test_custom_persona(self):
        persona = PersonaConfig(
            monthly_income=6000,
            rent=2000,
            spending_style="spender",
            inject_crisis=False,
        )
        txns = generate_transactions(persona=persona, seed=42, months=3)
        assert len(txns) > 0
        rent_txns = [t for t in txns if "RENT" in t["description"]]
        assert all(t["amount"] == -2000 for t in rent_txns)

    def test_crisis_injection(self):
        persona = PersonaConfig(inject_crisis=True, crisis_type="medical")
        txns = generate_transactions(persona=persona, seed=42, months=12)
        medical = [t for t in txns if "HOSPITAL" in t["description"] or "MEDICAL FOLLOW" in t["description"]]
        assert len(medical) >= 1

    def test_frugal_vs_spender(self):
        frugal = generate_transactions(
            persona=PersonaConfig(spending_style="frugal", inject_crisis=False),
            seed=42, months=3,
        )
        spender = generate_transactions(
            persona=PersonaConfig(spending_style="spender", inject_crisis=False),
            seed=42, months=3,
        )
        assert len(spender) > len(frugal)

    def test_reproducible_with_seed(self):
        txns1 = generate_transactions(seed=123, months=3)
        txns2 = generate_transactions(seed=123, months=3)
        assert len(txns1) == len(txns2)
        assert txns1[0]["description"] == txns2[0]["description"]

    def test_generate_csv(self, tmp_dir):
        path = os.path.join(tmp_dir, "sample.csv")
        count = generate_sample_csv(path, months=3, seed=42)
        assert count > 0
        assert os.path.exists(path)
        with open(path) as f:
            lines = f.readlines()
        assert len(lines) == count + 1  # +1 for header
