"""
AI Financial Advisor API endpoints.
"""

from fastapi import APIRouter, HTTPException

from ..core.schemas import (
    AdvisorQuery,
    AdvisorResponse,
    Transaction,
    TransactionType,
    Category,
)
from ..core.database import get_db
from ..services.advisor_rag import get_advisor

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

    return [
        Transaction(
            id=row["id"],
            date=row["date"],
            amount=row["amount"],
            description=row["description"],
            transaction_type=TransactionType(row["transaction_type"]),
            category=Category(row["category"]),
            category_confidence=row["category_confidence"],
        )
        for row in rows
    ]


@router.post("/chat", response_model=AdvisorResponse)
def chat_with_advisor(query: AdvisorQuery):
    """
    Chat with the AI Financial Advisor.

    The advisor uses RAG to ground its responses in your actual
    financial data, predictions, and alerts.
    """
    transactions = _load_transactions()

    if not transactions:
        raise HTTPException(
            status_code=404,
            detail="No financial data found. Upload transactions first.",
        )

    advisor = get_advisor()

    # Index transactions if not already done
    status = advisor.get_status()
    if status["status"] == "no_data" or status["indexed_documents"] == 0:
        advisor.index(transactions=transactions)

    # Query
    return advisor.query(question=query.question)


@router.post("/index")
def index_data():
    """
    Re-index financial data into the advisor's knowledge base.
    Call this after uploading new data.
    """
    transactions = _load_transactions()

    if not transactions:
        return {"indexed": 0, "message": "No transactions to index."}

    advisor = get_advisor()
    count = advisor.index(transactions=transactions)
    return {"indexed": count, "message": f"Indexed {count} documents."}


@router.get("/status")
def advisor_status():
    """Check the AI Advisor's current status."""
    advisor = get_advisor()
    return advisor.get_status()
