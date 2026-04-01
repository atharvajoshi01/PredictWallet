"""
API router aggregator.
"""

from fastapi import APIRouter
from .transactions import router as transactions_router
from .predictions import router as predictions_router
from .advisor import router as advisor_router
from .health import router as health_router

api_router = APIRouter()
api_router.include_router(transactions_router, prefix="/transactions", tags=["Transactions"])
api_router.include_router(predictions_router, prefix="/predictions", tags=["Predictions"])
api_router.include_router(advisor_router, prefix="/advisor", tags=["AI Advisor"])
api_router.include_router(health_router, prefix="/health", tags=["Health"])
