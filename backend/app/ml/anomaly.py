"""
Anomaly detector using Isolation Forest (PyOD).

Detects unusual spending patterns, missing income, and category-level deviations.
"""

import numpy as np
import pandas as pd
from typing import Optional
from pyod.models.iforest import IForest

from ..core.schemas import (
    AnomalyRecord,
    Category,
    Transaction,
    TransactionType,
)
from ..core.config import settings
from ..services.features import compute_features


def detect_anomalies(
    transactions: list[Transaction],
    contamination: Optional[float] = None,
) -> list[AnomalyRecord]:
    """
    Detect anomalous transactions using Isolation Forest.

    Args:
        transactions: List of Transaction objects.
        contamination: Fraction of expected outliers (0.0-0.5). Defaults to config value.

    Returns:
        List of AnomalyRecord objects for ALL transactions, with scores and flags.
    """
    if not transactions:
        return []

    contamination = contamination or settings.ANOMALY_CONTAMINATION

    # Compute features
    df = compute_features(transactions)
    if len(df) < 5:
        # Too few transactions for meaningful anomaly detection
        return [
            AnomalyRecord(
                transaction_id=t.id,
                date=t.date,
                amount=t.amount,
                category=t.category.value,
                description=t.description,
                anomaly_score=0.0,
                is_anomaly=False,
            )
            for t in transactions
        ]

    # Select features for anomaly detection
    feature_cols = [
        "rolling_avg_7d",
        "rolling_avg_30d",
        "rolling_std_30d",
        "day_of_week",
        "is_weekend",
        "is_month_end",
        "days_since_last_income",
    ]

    # Add absolute amount as a feature
    df["abs_amount"] = df["amount"].abs()
    feature_cols.append("abs_amount")

    # Add deviation from category average
    df["category_deviation"] = 0.0
    for cat in df["category"].unique():
        mask = df["category"] == cat
        cat_mean = df.loc[mask, "abs_amount"].mean()
        cat_std = df.loc[mask, "abs_amount"].std()
        if cat_std > 0:
            df.loc[mask, "category_deviation"] = (
                (df.loc[mask, "abs_amount"] - cat_mean) / cat_std
            ).abs()
    feature_cols.append("category_deviation")

    # Prepare feature matrix
    available_cols = [c for c in feature_cols if c in df.columns]
    X = df[available_cols].fillna(0).values

    # Fit Isolation Forest
    model = IForest(
        contamination=contamination,
        n_estimators=100,
        max_samples="auto",
        random_state=42,
    )
    model.fit(X)

    # Get anomaly scores (higher = more anomalous) and labels
    scores = model.decision_function(X)  # Raw scores
    labels = model.predict(X)  # 0 = normal, 1 = anomaly

    # Normalize scores to 0-1 range
    score_min, score_max = scores.min(), scores.max()
    if score_max > score_min:
        normalized_scores = (scores - score_min) / (score_max - score_min)
    else:
        normalized_scores = np.zeros_like(scores)

    # Build results
    records = []
    for i, row in df.iterrows():
        idx = df.index.get_loc(i)
        records.append(AnomalyRecord(
            transaction_id=int(row["id"]),
            date=row["date"].date() if hasattr(row["date"], "date") else row["date"],
            amount=float(row["amount"]),
            category=str(row["category"]),
            description=str(row["description"]),
            anomaly_score=round(float(normalized_scores[idx]), 4),
            is_anomaly=bool(labels[idx] == 1),
        ))

    return records


def get_anomaly_summary(anomalies: list[AnomalyRecord]) -> dict:
    """
    Summarize anomaly detection results.

    Returns a dict with counts, top anomalies, and affected categories.
    """
    flagged = [a for a in anomalies if a.is_anomaly]

    if not flagged:
        return {
            "total_anomalies": 0,
            "top_anomalies": [],
            "affected_categories": [],
            "total_anomalous_amount": 0.0,
        }

    # Sort by score descending
    flagged.sort(key=lambda a: a.anomaly_score, reverse=True)

    affected_cats = list(set(a.category for a in flagged))
    total_amount = sum(abs(a.amount) for a in flagged)

    return {
        "total_anomalies": len(flagged),
        "top_anomalies": flagged[:5],  # Top 5 most anomalous
        "affected_categories": affected_cats,
        "total_anomalous_amount": round(total_amount, 2),
    }
