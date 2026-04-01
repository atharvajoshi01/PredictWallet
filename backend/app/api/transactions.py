"""
Transaction ingestion API endpoints.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from ..core.schemas import IngestionResponse, Category
from ..core.database import get_db
from ..services.ingestion import ingest_csv, store_transactions
from ..services.file_parser import (
    detect_file_type,
    normalize_csv,
    parse_pdf_statement,
    parse_image_statement,
)
from ..services.synthetic import generate_transactions, PersonaConfig, generate_sample_csv
from ..ml.categorizer import get_categorizer

router = APIRouter()


def _clear_all_data():
    """Clear all existing transactions before new upload."""
    with get_db() as conn:
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM features")
        conn.execute("DELETE FROM predictions")


@router.post("/upload", response_model=IngestionResponse)
async def upload_transactions(file: UploadFile = File(...)):
    """
    Upload bank transactions in CSV, PDF, or image format.

    Supported formats:
    - CSV: Direct parsing (Chase, Bank of America, Wells Fargo, generic)
    - PDF: Table extraction from bank statement PDFs
    - PNG/JPG: OCR from screenshots or photos of bank statements

    Transactions are auto-categorized using the LightGBM model.
    """
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 50MB)")

    try:
        file_type = detect_file_type(file.filename or "unknown.csv")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    try:
        # Convert any format to CSV string
        if file_type == "csv":
            csv_content = normalize_csv(content)
        elif file_type == "pdf":
            csv_content = parse_pdf_statement(content)
        elif file_type == "image":
            csv_content = parse_image_statement(content)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {file_type}")

        # Clear old data before storing new
        _clear_all_data()

        # Categorize and ingest
        categorizer = get_categorizer()
        response = ingest_csv(
            file_content=csv_content,
            categorize_fn=categorizer.predict,
        )
        store_transactions(response.transactions)
        return response

    except ImportError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/generate-sample", response_model=IngestionResponse)
def generate_sample(
    months: int = Query(default=12, ge=1, le=36),
    spending_style: str = Query(default="moderate", pattern="^(frugal|moderate|spender)$"),
    inject_crisis: bool = Query(default=True),
    seed: int = Query(default=42),
):
    """
    Generate synthetic transaction data for demo purposes.

    Creates realistic bank transactions for a configurable persona.
    """
    persona = PersonaConfig(
        spending_style=spending_style,
        inject_crisis=inject_crisis,
    )

    raw_txns = generate_transactions(persona=persona, months=months, seed=seed)

    # Convert to CSV-like format for ingestion
    import io
    import csv

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["date", "amount", "description", "transaction_type", "category"])
    writer.writeheader()
    for txn in raw_txns:
        writer.writerow({
            "date": txn["date"].isoformat() if hasattr(txn["date"], "isoformat") else txn["date"],
            "amount": txn["amount"],
            "description": txn["description"],
            "transaction_type": txn["transaction_type"],
            "category": txn["category"],
        })

    output.seek(0)

    # Clear old data before storing new
    _clear_all_data()

    response = ingest_csv(file_content=output)
    store_transactions(response.transactions)
    return response


@router.get("/stored")
def get_stored_transactions():
    """
    Get all transactions currently stored in the database.
    Returns transaction count and data so frontend knows if data exists.
    """
    from ..core.database import get_db
    from ..core.schemas import Transaction, TransactionType, Category

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, date, amount, description, transaction_type, category, category_confidence "
            "FROM transactions ORDER BY date"
        )
        rows = cursor.fetchall()

    transactions = [
        {
            "id": row["id"],
            "date": row["date"],
            "amount": row["amount"],
            "description": row["description"],
            "transaction_type": row["transaction_type"],
            "category": row["category"],
            "category_confidence": row["category_confidence"],
        }
        for row in rows
    ]

    return {
        "count": len(transactions),
        "transactions": transactions,
    }


@router.delete("/clear")
def clear_transactions():
    """Clear all stored transactions and start fresh."""
    _clear_all_data()
    return {"success": True, "message": "All data cleared."}
