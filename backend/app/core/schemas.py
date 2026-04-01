"""
Pydantic schemas for PredictWallet API.
"""

from datetime import date, datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# --- Enums ---

class TransactionType(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"
    TRANSFER = "transfer"


class Category(str, Enum):
    RENT_MORTGAGE = "Rent/Mortgage"
    FOOD_DINING = "Food/Dining"
    GROCERIES = "Groceries"
    TRANSPORT = "Transport"
    MEDICAL_HEALTH = "Medical/Health"
    UTILITIES = "Utilities"
    ENTERTAINMENT = "Entertainment"
    SHOPPING = "Shopping"
    INSURANCE = "Insurance"
    EDUCATION = "Education"
    INCOME_SALARY = "Income/Salary"
    FREELANCE = "Freelance"
    SUBSCRIPTIONS = "Subscriptions"
    TRANSFER = "Transfer"
    OTHER = "Other"


class RiskLevel(str, Enum):
    HEALTHY = "healthy"
    CAUTION = "caution"
    CRISIS = "crisis"


class AlertSeverity(str, Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class AlertType(str, Enum):
    SHORTFALL = "shortfall"
    SPENDING_SPIKE = "spending_spike"
    INCOME_GAP = "income_gap"
    BILL_COLLISION = "bill_collision"
    SAVINGS_EROSION = "savings_erosion"


# --- Transaction Schemas ---

class TransactionBase(BaseModel):
    date: date
    amount: float
    description: str
    transaction_type: TransactionType = TransactionType.EXPENSE


class TransactionCreate(TransactionBase):
    pass


class Transaction(TransactionBase):
    id: int
    category: Category = Category.OTHER
    category_confidence: float = 0.0
    is_recurring: bool = False

    model_config = {"from_attributes": True}


# --- Ingestion Response ---

class IngestionStats(BaseModel):
    total_transactions: int
    date_range_start: date
    date_range_end: date
    income_count: int
    expense_count: int
    categories: dict[str, int]
    low_confidence_count: int
    duplicates_removed: int


class IngestionResponse(BaseModel):
    success: bool
    stats: IngestionStats
    transactions: list[Transaction]


# --- Prediction Schemas ---

class ForecastPoint(BaseModel):
    date: date
    projected_balance: float
    lower_bound: float
    upper_bound: float


class Forecast(BaseModel):
    horizon_days: int
    projected_balance: float
    confidence: float
    daily_forecast: list[ForecastPoint]


class AnomalyRecord(BaseModel):
    transaction_id: int
    date: date
    amount: float
    category: str
    description: str
    anomaly_score: float
    is_anomaly: bool


class RiskScore(BaseModel):
    score: int = Field(ge=0, le=100)
    level: RiskLevel
    factors: list[str]


class PredictionResponse(BaseModel):
    forecasts: list[Forecast]
    risk_score: RiskScore
    anomalies: list[AnomalyRecord]


# --- Alert Schemas ---

class Alert(BaseModel):
    severity: AlertSeverity
    alert_type: AlertType
    message: str
    details: str
    recommended_actions: list[str]


class AlertResponse(BaseModel):
    alerts: list[Alert]
    evaluation_timestamp: datetime


# --- Advisor Schemas ---

class AdvisorQuery(BaseModel):
    question: str


class AdvisorSource(BaseModel):
    text: str
    relevance_score: float


class AdvisorResponse(BaseModel):
    answer: str
    sources: list[AdvisorSource]
    confidence: float
