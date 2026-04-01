"""
Feature engineering pipeline.

Computes rolling, temporal, and financial features from transaction data.
"""

import pandas as pd
import numpy as np
from datetime import date
from ..core.schemas import Transaction, TransactionType


def compute_features(transactions: list[Transaction]) -> pd.DataFrame:
    """
    Compute features from a list of transactions.

    Returns a DataFrame with one row per transaction and computed features.
    """
    if not transactions:
        return pd.DataFrame()

    # Build base DataFrame
    data = []
    for t in transactions:
        data.append({
            "id": t.id,
            "date": pd.Timestamp(t.date),
            "amount": t.amount,
            "description": t.description,
            "transaction_type": t.transaction_type.value,
            "category": t.category.value,
            "category_confidence": t.category_confidence,
        })

    df = pd.DataFrame(data).sort_values("date").reset_index(drop=True)

    # --- Temporal features ---
    df["day_of_week"] = df["date"].dt.dayofweek
    df["day_of_month"] = df["date"].dt.day
    df["week_of_year"] = df["date"].dt.isocalendar().week.astype(int)
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["is_month_end"] = (df["day_of_month"] >= 28).astype(int)
    df["month"] = df["date"].dt.month

    # --- Amount features ---
    expenses = df["amount"].where(df["amount"] < 0, 0).abs()

    df["rolling_avg_7d"] = expenses.rolling(window=7, min_periods=1).mean().round(2)
    df["rolling_avg_30d"] = expenses.rolling(window=30, min_periods=1).mean().round(2)
    df["rolling_std_30d"] = expenses.rolling(window=30, min_periods=1).std().fillna(0).round(2)

    # --- Cumulative balance ---
    df["cumulative_balance"] = df["amount"].cumsum().round(2)

    # --- Income-related features ---
    income_mask = df["transaction_type"] == TransactionType.INCOME.value
    df["is_income"] = income_mask.astype(int)

    # Days since last income
    days_since = []
    last_income_date = None
    for _, row in df.iterrows():
        if row["is_income"]:
            last_income_date = row["date"]
            days_since.append(0)
        elif last_income_date is not None:
            days_since.append((row["date"] - last_income_date).days)
        else:
            days_since.append(-1)
    df["days_since_last_income"] = days_since

    # --- Monthly aggregates ---
    df["year_month"] = df["date"].dt.to_period("M")
    monthly_income = df[income_mask].groupby("year_month")["amount"].sum()
    monthly_expense = df[~income_mask].groupby("year_month")["amount"].sum().abs()

    # Map back to each transaction
    df["monthly_income"] = df["year_month"].map(monthly_income).fillna(0)
    df["monthly_expense"] = df["year_month"].map(monthly_expense).fillna(0)
    df["income_vs_expense_ratio"] = np.where(
        df["monthly_expense"] > 0,
        (df["monthly_income"] / df["monthly_expense"]).round(3),
        999.0,
    )

    # Category monthly total
    cat_monthly = df[~income_mask].groupby(["year_month", "category"])["amount"].sum().abs()
    df["category_monthly_total"] = df.apply(
        lambda row: cat_monthly.get((row["year_month"], row["category"]), 0),
        axis=1,
    ).round(2)

    # Drop helper columns
    df = df.drop(columns=["year_month", "is_income"])

    return df
