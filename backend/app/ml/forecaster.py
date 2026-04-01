"""
Cash flow forecaster using NeuralProphet.

Predicts daily account balance 30/60/90 days forward with confidence intervals.
Falls back to linear projection if insufficient data (<30 days).
"""

import warnings
import logging
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from ..core.schemas import Forecast, ForecastPoint, Transaction, TransactionType
from ..core.config import settings

# Suppress NeuralProphet verbose logging
logging.getLogger("neuralprophet").setLevel(logging.ERROR)
logging.getLogger("pytorch_lightning").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*deprecated.*")


def _build_daily_series(transactions: list[Transaction]) -> pd.DataFrame:
    """
    Aggregate transactions into a daily balance time series.

    Returns DataFrame with columns: ds (date), y (cumulative balance).
    """
    if not transactions:
        return pd.DataFrame(columns=["ds", "y"])

    records = [{"date": t.date, "amount": t.amount} for t in transactions]
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])

    # Aggregate net daily amount
    daily = df.groupby("date")["amount"].sum().reset_index()
    daily.columns = ["ds", "net"]

    # Fill missing dates with 0
    full_range = pd.date_range(daily["ds"].min(), daily["ds"].max(), freq="D")
    daily = daily.set_index("ds").reindex(full_range, fill_value=0.0).reset_index()
    daily.columns = ["ds", "net"]

    # Cumulative balance
    daily["y"] = daily["net"].cumsum()

    return daily[["ds", "y"]]


def _linear_fallback(daily: pd.DataFrame, horizon: int) -> list[ForecastPoint]:
    """Simple linear projection when not enough data for NeuralProphet."""
    if len(daily) < 2:
        last_balance = daily["y"].iloc[-1] if len(daily) > 0 else 0.0
        last_date = daily["ds"].iloc[-1] if len(daily) > 0 else pd.Timestamp.today()
        return [
            ForecastPoint(
                date=(last_date + timedelta(days=d)).date() if hasattr(last_date, 'date') else last_date + timedelta(days=d),
                projected_balance=round(last_balance, 2),
                lower_bound=round(last_balance * 0.8, 2),
                upper_bound=round(last_balance * 1.2, 2),
            )
            for d in range(1, horizon + 1)
        ]

    # Fit linear trend on last 30 days (or all available)
    recent = daily.tail(min(30, len(daily))).copy()
    recent["t"] = range(len(recent))
    slope = np.polyfit(recent["t"], recent["y"], 1)[0]
    last_balance = daily["y"].iloc[-1]
    last_date = daily["ds"].iloc[-1]

    points = []
    for d in range(1, horizon + 1):
        projected = last_balance + slope * d
        # Widen uncertainty over time
        uncertainty = abs(slope) * d * 0.3 + abs(last_balance) * 0.05
        points.append(ForecastPoint(
            date=(last_date + timedelta(days=d)).date() if hasattr(last_date, 'date') else last_date + timedelta(days=d),
            projected_balance=round(projected, 2),
            lower_bound=round(projected - uncertainty, 2),
            upper_bound=round(projected + uncertainty, 2),
        ))

    return points


def forecast_cash_flow(
    transactions: list[Transaction],
    horizons: Optional[list[int]] = None,
    use_neural: bool = False,
) -> list[Forecast]:
    """
    Forecast cash flow for specified horizons.

    Args:
        transactions: List of Transaction objects.
        horizons: List of forecast horizons in days. Defaults to [30, 60, 90].
        use_neural: If True, attempt NeuralProphet. If False, use linear fallback.
                    NeuralProphet can segfault on some macOS/PyTorch versions.

    Returns:
        List of Forecast objects, one per horizon.
    """
    if horizons is None:
        horizons = settings.FORECAST_HORIZONS

    daily = _build_daily_series(transactions)

    if len(daily) == 0:
        return [
            Forecast(
                horizon_days=h,
                projected_balance=0.0,
                confidence=0.0,
                daily_forecast=[],
            )
            for h in horizons
        ]

    max_horizon = max(horizons)

    # Use linear fallback if insufficient data or if neural mode is off
    min_required = max(max_horizon * 2, 60)
    if len(daily) < min_required or not use_neural:
        all_points = _linear_fallback(daily, max_horizon)
        confidence_base = max(0.3, min(0.7, len(daily) / 30))

        return [
            Forecast(
                horizon_days=h,
                projected_balance=all_points[h - 1].projected_balance,
                confidence=round(confidence_base * (1 - h / (max_horizon * 2)), 2),
                daily_forecast=all_points[:h],
            )
            for h in horizons
        ]

    # NeuralProphet forecasting
    try:
        from neuralprophet import NeuralProphet, set_log_level
        set_log_level("ERROR")

        safe_horizon = min(max_horizon, len(daily) // 3)
        safe_lags = min(14, len(daily) // 4)

        model = NeuralProphet(
            growth="linear",
            n_forecasts=safe_horizon,
            n_lags=max(1, safe_lags),
            yearly_seasonality=len(daily) >= 365,
            weekly_seasonality=len(daily) >= 14,
            daily_seasonality=False,
            epochs=30,
            batch_size=min(32, len(daily) // 2),
            learning_rate=0.1,
            trainer_config={"accelerator": "cpu"},
        )

        model.fit(daily, freq="D")
        future = model.make_future_dataframe(daily, periods=max_horizon)
        forecast_df = model.predict(future)

        # Extract forecast columns
        yhat_cols = [c for c in forecast_df.columns if c.startswith("yhat")]
        if not yhat_cols:
            raise ValueError("No forecast columns in output")

        # Get the final forecast values (last row contains all future predictions)
        last_known_idx = len(daily) - 1

        forecasts = []
        for h in horizons:
            points = []
            for d in range(1, h + 1):
                row_idx = last_known_idx + d
                if row_idx < len(forecast_df):
                    row = forecast_df.iloc[row_idx]
                    yhat = float(row[yhat_cols[0]]) if not pd.isna(row[yhat_cols[0]]) else daily["y"].iloc[-1]
                else:
                    yhat = daily["y"].iloc[-1]

                uncertainty = abs(yhat) * 0.1 * (d / max_horizon + 0.1)
                forecast_date = daily["ds"].iloc[-1] + timedelta(days=d)

                points.append(ForecastPoint(
                    date=forecast_date.date() if hasattr(forecast_date, 'date') else forecast_date,
                    projected_balance=round(yhat, 2),
                    lower_bound=round(yhat - uncertainty, 2),
                    upper_bound=round(yhat + uncertainty, 2),
                ))

            final_balance = points[-1].projected_balance if points else 0.0
            confidence = round(max(0.5, 0.95 - (h / max_horizon) * 0.15), 2)

            forecasts.append(Forecast(
                horizon_days=h,
                projected_balance=final_balance,
                confidence=confidence,
                daily_forecast=points,
            ))

        return forecasts

    except Exception:
        # Fallback to linear if NeuralProphet fails
        all_points = _linear_fallback(daily, max_horizon)
        return [
            Forecast(
                horizon_days=h,
                projected_balance=all_points[h - 1].projected_balance,
                confidence=round(0.6 * (1 - h / (max_horizon * 2)), 2),
                daily_forecast=all_points[:h],
            )
            for h in horizons
        ]
