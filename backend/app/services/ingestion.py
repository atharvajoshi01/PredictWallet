"""
Data ingestion service.

Handles CSV parsing, validation, deduplication, and storage.
"""

import csv
import hashlib
import io
import re
from datetime import date, datetime
from typing import Optional

from ..core.schemas import (
    Category,
    IngestionResponse,
    IngestionStats,
    Transaction,
    TransactionType,
)
from ..core.database import get_db


# Common date formats to try when parsing
DATE_FORMATS = [
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%m-%d-%Y",
    "%Y/%m/%d",
    "%d/%m/%Y",
]


def parse_date(date_str: str) -> date:
    """Parse a date string trying multiple formats."""
    date_str = date_str.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Cannot parse date: '{date_str}'")


def clean_amount(amount_str: str) -> float:
    """Clean and parse an amount string, handling currency symbols and commas."""
    if isinstance(amount_str, (int, float)):
        return float(amount_str)
    cleaned = re.sub(r"[^\d.\-+]", "", str(amount_str).replace(",", ""))
    if not cleaned or cleaned in ("-", "+", "."):
        raise ValueError(f"Cannot parse amount: '{amount_str}'")
    return float(cleaned)


def detect_transaction_type(amount: float, description: str) -> TransactionType:
    """Infer transaction type from amount and description."""
    income_keywords = [
        "deposit", "payroll", "salary", "direct dep", "ach credit",
        "refund", "cashback", "interest", "dividend", "unemployment",
        "freelance pay", "venmo from", "zelle from",
    ]
    transfer_keywords = [
        "transfer", "xfer", "moved to", "moved from",
    ]

    desc_lower = description.lower()

    if amount > 0:
        return TransactionType.INCOME
    for kw in transfer_keywords:
        if kw in desc_lower:
            return TransactionType.TRANSFER
    for kw in income_keywords:
        if kw in desc_lower:
            return TransactionType.INCOME

    return TransactionType.EXPENSE


def _hash_transaction(txn: dict) -> str:
    """Create a hash for deduplication."""
    key = f"{txn['date']}|{txn['amount']:.2f}|{txn['description'].strip().lower()}"
    return hashlib.md5(key.encode()).hexdigest()


def ingest_csv(
    file_content: str | bytes | io.StringIO,
    categorize_fn=None,
) -> IngestionResponse:
    """
    Parse, validate, deduplicate, and categorize transactions from CSV.

    Args:
        file_content: CSV content as string, bytes, or StringIO.
        categorize_fn: Optional function(descriptions: list[str]) -> list[tuple[Category, float]].
                       If None, all transactions get Category.OTHER.

    Returns:
        IngestionResponse with stats and categorized transactions.
    """
    # --- Parse CSV ---
    if isinstance(file_content, bytes):
        file_content = file_content.decode("utf-8")
    if isinstance(file_content, str):
        file_content = io.StringIO(file_content)

    reader = csv.DictReader(file_content)
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or has no headers")

    # --- Map columns ---
    field_map = _map_columns(reader.fieldnames)

    raw_transactions = []
    for row in reader:
        try:
            date_val = parse_date(row[field_map["date"]])
            amount_val = clean_amount(row[field_map["amount"]])
            desc_val = row[field_map["description"]].strip()

            txn_type = detect_transaction_type(amount_val, desc_val)

            # Check if CSV has a category column
            category_val = Category.OTHER
            if field_map.get("category") and row.get(field_map["category"]):
                try:
                    category_val = Category(row[field_map["category"]])
                except ValueError:
                    category_val = Category.OTHER

            raw_transactions.append({
                "date": date_val,
                "amount": amount_val,
                "description": desc_val,
                "transaction_type": txn_type.value,
                "category": category_val.value,
            })
        except (ValueError, KeyError):
            continue  # Skip unparseable rows

    # --- Deduplicate ---
    seen_hashes = set()
    unique_transactions = []
    duplicates_removed = 0

    for txn in raw_transactions:
        h = _hash_transaction(txn)
        if h not in seen_hashes:
            seen_hashes.add(h)
            unique_transactions.append(txn)
        else:
            duplicates_removed += 1

    # --- Categorize (ML) ---
    if categorize_fn and unique_transactions:
        descriptions = [t["description"] for t in unique_transactions]
        predictions = categorize_fn(descriptions)
        for txn, (cat, conf) in zip(unique_transactions, predictions):
            if txn["category"] == Category.OTHER.value:  # Only override if not already set
                txn["category"] = cat.value if isinstance(cat, Category) else cat
                txn["category_confidence"] = conf
            else:
                txn["category_confidence"] = 1.0  # From CSV, treat as certain
    else:
        for txn in unique_transactions:
            txn["category_confidence"] = 1.0 if txn["category"] != Category.OTHER.value else 0.0

    # --- Build response ---
    transactions = []
    for i, txn in enumerate(unique_transactions, start=1):
        transactions.append(Transaction(
            id=i,
            date=txn["date"],
            amount=txn["amount"],
            description=txn["description"],
            transaction_type=TransactionType(txn["transaction_type"]),
            category=Category(txn["category"]),
            category_confidence=txn.get("category_confidence", 0.0),
        ))

    # --- Compute stats ---
    dates = [t.date for t in transactions]
    income_count = sum(1 for t in transactions if t.transaction_type == TransactionType.INCOME)
    expense_count = sum(1 for t in transactions if t.transaction_type == TransactionType.EXPENSE)

    category_counts = {}
    for t in transactions:
        category_counts[t.category.value] = category_counts.get(t.category.value, 0) + 1

    low_conf_count = sum(
        1 for t in transactions
        if t.category_confidence < 0.6 and t.category == Category.OTHER
    )

    stats = IngestionStats(
        total_transactions=len(transactions),
        date_range_start=min(dates) if dates else date.today(),
        date_range_end=max(dates) if dates else date.today(),
        income_count=income_count,
        expense_count=expense_count,
        categories=category_counts,
        low_confidence_count=low_conf_count,
        duplicates_removed=duplicates_removed,
    )

    return IngestionResponse(success=True, stats=stats, transactions=transactions)


def _map_columns(fieldnames: list[str]) -> dict[str, str]:
    """Map CSV column names to standard fields."""
    field_map = {}
    lower_fields = {f.lower().strip(): f for f in fieldnames}

    # Date column
    for candidate in ["date", "transaction_date", "trans_date", "posting_date", "txn_date"]:
        if candidate in lower_fields:
            field_map["date"] = lower_fields[candidate]
            break
    if "date" not in field_map:
        raise ValueError(f"No date column found. Available: {fieldnames}")

    # Amount column
    for candidate in ["amount", "transaction_amount", "debit", "value", "sum"]:
        if candidate in lower_fields:
            field_map["amount"] = lower_fields[candidate]
            break
    if "amount" not in field_map:
        raise ValueError(f"No amount column found. Available: {fieldnames}")

    # Description column
    for candidate in ["description", "desc", "memo", "merchant", "name", "transaction_description", "narration"]:
        if candidate in lower_fields:
            field_map["description"] = lower_fields[candidate]
            break
    if "description" not in field_map:
        raise ValueError(f"No description column found. Available: {fieldnames}")

    # Optional: category column
    for candidate in ["category", "cat", "type", "transaction_type"]:
        if candidate in lower_fields:
            field_map["category"] = lower_fields[candidate]
            break

    return field_map


def store_transactions(transactions: list[Transaction]):
    """Persist transactions to the database."""
    with get_db() as conn:
        cursor = conn.cursor()
        for t in transactions:
            cursor.execute(
                """INSERT INTO transactions (date, amount, description, transaction_type, category, category_confidence)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (t.date.isoformat(), t.amount, t.description,
                 t.transaction_type.value, t.category.value, t.category_confidence),
            )
