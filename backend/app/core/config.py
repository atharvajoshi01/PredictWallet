"""
PredictWallet configuration management.
"""

import os
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "PredictWallet"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = Field(
        default="sqlite:///./predictwallet.db",
        description="SQLite for local, postgresql:// for Neon cloud",
    )

    # ML Models
    MODEL_DIR: str = Field(
        default=os.path.join(os.path.dirname(__file__), "../../ml/artifacts"),
        description="Directory for saved model artifacts",
    )
    CATEGORIZER_CONFIDENCE_THRESHOLD: float = 0.6

    # Forecasting
    FORECAST_HORIZONS: list[int] = [30, 60, 90]

    # Anomaly Detection
    ANOMALY_CONTAMINATION: float = 0.05

    # Alert Engine
    SHORTFALL_LOOKBACK_DAYS: int = 90
    SPENDING_SPIKE_MULTIPLIER: float = 1.5
    INCOME_GAP_MULTIPLIER: float = 1.3
    BILL_COLLISION_THRESHOLD: float = 0.8
    SAVINGS_EROSION_MONTHS: int = 3
    MAX_ALERTS_PER_EVALUATION: int = 3

    # LLM (AI Advisor)
    LLM_BASE_URL: str = "http://localhost:11434/v1"
    LLM_MODEL_NAME: str = "llama3.1:8b"
    LLM_API_KEY: str = "unused"

    # Upload
    MAX_UPLOAD_SIZE_MB: int = 50

    model_config = {"env_file": "../../.env", "extra": "ignore"}


settings = Settings()
