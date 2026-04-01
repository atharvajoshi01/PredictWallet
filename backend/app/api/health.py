"""
Health and status endpoints.
"""

from fastapi import APIRouter
from ..core.config import settings
from ..ml.categorizer import get_categorizer

router = APIRouter()


@router.get("/models")
def model_status():
    """Check status of all ML models."""
    categorizer = get_categorizer()
    return {
        "categorizer": {
            "status": "active" if categorizer.is_trained else "not_loaded",
            "type": "LightGBM",
        },
        "forecaster": {"status": "not_implemented", "type": "NeuralProphet"},
        "anomaly_detector": {"status": "not_implemented", "type": "Isolation Forest"},
        "risk_scorer": {"status": "not_implemented", "type": "Ensemble"},
        "ai_advisor": {"status": "not_implemented", "type": "RAG + Llama 3.1"},
    }
