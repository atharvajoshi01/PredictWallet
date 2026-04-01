"""
Tests for data ingestion service.
"""

import pytest
from datetime import date
from app.services.ingestion import (
    parse_date,
    clean_amount,
    detect_transaction_type,
    ingest_csv,
)
from app.core.schemas import TransactionType, Category


class TestParseDate:

    def test_iso_format(self):
        assert parse_date("2025-06-15") == date(2025, 6, 15)

    def test_us_format(self):
        assert parse_date("06/15/2025") == date(2025, 6, 15)

    def test_short_year(self):
        assert parse_date("06/15/25") == date(2025, 6, 15)

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            parse_date("not-a-date")

    def test_strips_whitespace(self):
        assert parse_date("  2025-06-15  ") == date(2025, 6, 15)


class TestCleanAmount:

    def test_plain_number(self):
        assert clean_amount("45.50") == 45.50

    def test_negative(self):
        assert clean_amount("-100.00") == -100.00

    def test_dollar_sign(self):
        assert clean_amount("$1,234.56") == 1234.56

    def test_negative_dollar(self):
        assert clean_amount("-$89.99") == -89.99

    def test_float_passthrough(self):
        assert clean_amount(42.0) == 42.0

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            clean_amount("abc")


class TestDetectTransactionType:

    def test_positive_amount_is_income(self):
        assert detect_transaction_type(2100, "SOME DEPOSIT") == TransactionType.INCOME

    def test_payroll_keyword(self):
        assert detect_transaction_type(-100, "ACH PAYROLL DEPOSIT") == TransactionType.INCOME

    def test_transfer_keyword(self):
        assert detect_transaction_type(-500, "TRANSFER TO SAVINGS") == TransactionType.TRANSFER

    def test_negative_is_expense(self):
        assert detect_transaction_type(-45, "Chipotle") == TransactionType.EXPENSE


class TestIngestCSV:

    def test_basic_ingestion(self, sample_csv):
        result = ingest_csv(sample_csv)
        assert result.success is True
        assert result.stats.total_transactions == 14
        assert result.stats.income_count >= 2
        assert result.stats.expense_count >= 10

    def test_deduplication(self, sample_csv_with_dupes):
        result = ingest_csv(sample_csv_with_dupes)
        assert result.stats.total_transactions == 3
        assert result.stats.duplicates_removed == 2

    def test_date_range(self, sample_csv):
        result = ingest_csv(sample_csv)
        assert result.stats.date_range_start == date(2025, 6, 1)
        assert result.stats.date_range_end == date(2025, 6, 25)

    def test_with_categorizer(self, sample_csv):
        def mock_categorizer(descriptions):
            return [(Category.FOOD_DINING.value, 0.95)] * len(descriptions)

        result = ingest_csv(sample_csv, categorize_fn=mock_categorizer)
        assert result.success is True

    def test_empty_csv_raises(self):
        with pytest.raises(ValueError):
            ingest_csv("")

    def test_bytes_input(self, sample_csv):
        result = ingest_csv(sample_csv.encode("utf-8"))
        assert result.success is True
        assert result.stats.total_transactions == 14
