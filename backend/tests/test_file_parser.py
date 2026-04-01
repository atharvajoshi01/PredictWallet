"""
Tests for multi-format file parser.
"""

import pytest
from app.services.file_parser import (
    detect_file_type,
    detect_bank_from_csv,
    normalize_csv,
    _normalize_date,
    _normalize_amount,
    _parse_text_transactions,
)


class TestDetectFileType:

    def test_csv(self):
        assert detect_file_type("transactions.csv") == "csv"

    def test_pdf(self):
        assert detect_file_type("statement.pdf") == "pdf"

    def test_png(self):
        assert detect_file_type("screenshot.png") == "image"

    def test_jpg(self):
        assert detect_file_type("photo.jpg") == "image"

    def test_jpeg(self):
        assert detect_file_type("photo.jpeg") == "image"

    def test_unsupported(self):
        with pytest.raises(ValueError, match="Unsupported"):
            detect_file_type("data.xlsx")


class TestDetectBank:

    def test_chase(self):
        headers = ["Transaction Date", "Post Date", "Description", "Category", "Type", "Amount", "Memo"]
        assert detect_bank_from_csv(headers) == "chase"

    def test_bofa(self):
        headers = ["Date", "Payee", "Amount"]
        assert detect_bank_from_csv(headers) == "bofa"

    def test_generic(self):
        headers = ["date", "amount", "description"]
        assert detect_bank_from_csv(headers) == "generic"


class TestNormalizeCSV:

    def test_chase_format(self):
        csv_content = (
            "Transaction Date,Post Date,Description,Category,Type,Amount,Memo\n"
            "12/15/2025,12/16/2025,CHIPOTLE ONLINE,Food & Drink,Sale,-12.50,\n"
            "12/14/2025,12/15/2025,DIRECT DEPOSIT,Income,Credit,2100.00,\n"
        )
        result = normalize_csv(csv_content)
        assert "date" in result
        assert "amount" in result
        assert "description" in result
        assert "2025-12-15" in result
        assert "CHIPOTLE" in result

    def test_generic_format(self):
        csv_content = (
            "date,amount,description\n"
            "2025-06-01,2100.00,SALARY DEPOSIT\n"
            "2025-06-02,-45.50,Chipotle\n"
        )
        result = normalize_csv(csv_content)
        assert "2025-06-01" in result
        assert "SALARY DEPOSIT" in result

    def test_empty_csv(self):
        with pytest.raises(ValueError, match="empty"):
            normalize_csv("")

    def test_bytes_input(self):
        csv_bytes = b"date,amount,description\n2025-01-01,100,Test\n"
        result = normalize_csv(csv_bytes)
        assert "2025-01-01" in result


class TestNormalizeDate:

    def test_us_format(self):
        assert _normalize_date("12/15/2025") == "2025-12-15"

    def test_iso_format(self):
        assert _normalize_date("2025-12-15") == "2025-12-15"

    def test_short_year(self):
        assert _normalize_date("12/15/25") == "2025-12-15"

    def test_invalid(self):
        with pytest.raises(ValueError):
            _normalize_date("not-a-date")


class TestNormalizeAmount:

    def test_plain(self):
        assert _normalize_amount("45.50") == 45.50

    def test_negative(self):
        assert _normalize_amount("-12.50") == -12.50

    def test_dollar_sign(self):
        assert _normalize_amount("$1,234.56") == 1234.56

    def test_negative_dollar(self):
        assert _normalize_amount("-$89.99") == -89.99

    def test_float(self):
        assert _normalize_amount(42.0) == 42.0

    def test_invalid(self):
        with pytest.raises(ValueError):
            _normalize_amount("abc")


class TestParseTextTransactions:

    def test_basic_pattern(self):
        text = (
            "12/15/2025 CHIPOTLE ONLINE $12.50\n"
            "12/14/2025 STARBUCKS COFFEE $5.75\n"
        )
        txns = _parse_text_transactions(text)
        assert len(txns) >= 1

    def test_no_transactions(self):
        text = "This is just some random text with no transactions."
        txns = _parse_text_transactions(text)
        assert len(txns) == 0
