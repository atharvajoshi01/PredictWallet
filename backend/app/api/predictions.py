"""
Prediction and alert API endpoints.
"""

from fastapi import APIRouter, HTTPException, Query

from ..core.schemas import (
    AlertResponse,
    PredictionResponse,
    Transaction,
    TransactionType,
    Category,
)
from ..core.database import get_db
from ..ml.forecaster import forecast_cash_flow
from ..ml.anomaly import detect_anomalies
from ..ml.risk_scorer import compute_risk_score
from ..services.alerts import evaluate_alerts

router = APIRouter()


def _load_transactions() -> list[Transaction]:
    """Load all transactions from the database."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, date, amount, description, transaction_type, category, category_confidence "
            "FROM transactions ORDER BY date"
        )
        rows = cursor.fetchall()

    transactions = []
    for row in rows:
        transactions.append(Transaction(
            id=row["id"],
            date=row["date"],
            amount=row["amount"],
            description=row["description"],
            transaction_type=TransactionType(row["transaction_type"]),
            category=Category(row["category"]),
            category_confidence=row["category_confidence"],
        ))

    return transactions


@router.get("", response_model=PredictionResponse)
def get_predictions(
    horizon: str = Query(default="30,60,90", description="Comma-separated forecast horizons in days"),
):
    """
    Run all prediction models and return forecasts, risk score, and anomalies.

    This endpoint:
    1. Loads transactions from the database
    2. Forecasts cash flow for specified horizons (NeuralProphet)
    3. Detects anomalous transactions (Isolation Forest)
    4. Computes a 0-100 risk score (weighted ensemble)
    """
    transactions = _load_transactions()
    if not transactions:
        raise HTTPException(status_code=404, detail="No transactions found. Upload data first.")

    # Parse horizons
    try:
        horizons = [int(h.strip()) for h in horizon.split(",")]
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid horizon format. Use comma-separated integers.")

    # Run models
    forecasts = forecast_cash_flow(transactions, horizons=horizons)
    anomalies = detect_anomalies(transactions)
    risk_score = compute_risk_score(forecasts, anomalies, transactions)

    return PredictionResponse(
        forecasts=forecasts,
        risk_score=risk_score,
        anomalies=[a for a in anomalies if a.is_anomaly],  # Only return flagged anomalies
    )


@router.get("/alerts", response_model=AlertResponse)
def get_alerts():
    """
    Evaluate alert rules against current predictions.

    Returns up to 3 prioritized alerts with recommended actions.
    """
    transactions = _load_transactions()
    if not transactions:
        raise HTTPException(status_code=404, detail="No transactions found. Upload data first.")

    forecasts = forecast_cash_flow(transactions)
    anomalies = detect_anomalies(transactions)
    risk_score = compute_risk_score(forecasts, anomalies, transactions)

    return evaluate_alerts(forecasts, anomalies, transactions, risk_score)


@router.get("/summary")
def get_summary():
    """
    Quick prediction summary for dashboard header.

    Returns risk score, alert count, and 30-day projection.
    """
    transactions = _load_transactions()
    if not transactions:
        return {
            "has_data": False,
            "transaction_count": 0,
        }

    forecasts = forecast_cash_flow(transactions, horizons=[30])
    anomalies = detect_anomalies(transactions)
    risk_score = compute_risk_score(forecasts, anomalies, transactions)
    alert_response = evaluate_alerts(forecasts, anomalies, transactions, risk_score)

    return {
        "has_data": True,
        "transaction_count": len(transactions),
        "risk_score": risk_score.score,
        "risk_level": risk_score.level.value,
        "projection_30d": forecasts[0].projected_balance if forecasts else 0,
        "alert_count": len(alert_response.alerts),
        "top_alert": alert_response.alerts[0].message if alert_response.alerts else None,
    }
