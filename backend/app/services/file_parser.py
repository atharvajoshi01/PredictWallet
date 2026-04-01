"""
Multi-format file parser for bank statements.

Supports:
- CSV (direct parsing — Chase, Bank of America, Wells Fargo, generic)
- PDF (table extraction from bank statement PDFs)
- Images (OCR from screenshots/photos of bank statements)
"""

import csv
import io
import re
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


# --- CSV Parsing (Enhanced for Chase) ---

# Known bank CSV column mappings
BANK_COLUMN_MAPS = {
    "chase": {
        "date": ["Transaction Date", "Posting Date", "Post Date"],
        "amount": ["Amount"],
        "description": ["Description"],
        "category": ["Category"],
    },
    "bofa": {
        "date": ["Date", "Posted Date"],
        "amount": ["Amount"],
        "description": ["Payee", "Description"],
    },
    "wells_fargo": {
        "date": ["Date"],
        "amount": ["Amount"],
        "description": ["Description"],
    },
    "generic": {
        "date": ["date", "transaction_date", "trans_date", "posting_date", "txn_date"],
        "amount": ["amount", "transaction_amount", "debit", "value", "sum"],
        "description": ["description", "desc", "memo", "merchant", "name", "narration"],
        "category": ["category", "cat", "type"],
    },
}


def detect_bank_from_csv(headers: list[str]) -> str:
    """Detect which bank the CSV is from based on column headers."""
    header_lower = [h.lower().strip() for h in headers]

    if any("transaction date" in h for h in header_lower) and any("memo" in h for h in header_lower):
        return "chase"
    if any("payee" in h for h in header_lower):
        return "bofa"

    return "generic"


def normalize_csv(content: str | bytes) -> str:
    """
    Normalize bank CSV to standard format: date, amount, description.

    Handles Chase, Bank of America, Wells Fargo, and generic CSVs.
    Returns CSV string with standardized columns.
    """
    if isinstance(content, bytes):
        content = content.decode("utf-8", errors="replace")

    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or has no headers")

    bank = detect_bank_from_csv(reader.fieldnames)
    col_map = BANK_COLUMN_MAPS.get(bank, BANK_COLUMN_MAPS["generic"])

    # Find actual column names
    def find_col(candidates: list[str], fieldnames: list[str]) -> Optional[str]:
        for candidate in candidates:
            for field in fieldnames:
                if candidate.lower() == field.lower().strip():
                    return field
        return None

    date_col = find_col(col_map["date"], reader.fieldnames)
    amount_col = find_col(col_map["amount"], reader.fieldnames)
    desc_col = find_col(col_map["description"], reader.fieldnames)
    cat_col = find_col(col_map.get("category", []), reader.fieldnames) if "category" in col_map else None

    if not date_col:
        raise ValueError(f"No date column found in CSV. Headers: {reader.fieldnames}")
    if not amount_col:
        raise ValueError(f"No amount column found in CSV. Headers: {reader.fieldnames}")
    if not desc_col:
        raise ValueError(f"No description column found in CSV. Headers: {reader.fieldnames}")

    # Normalize to standard format
    output = io.StringIO()
    fieldnames = ["date", "amount", "description"]
    if cat_col:
        fieldnames.append("category")

    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for row in reader:
        try:
            date_val = _normalize_date(row[date_col])
            amount_val = _normalize_amount(row[amount_col])
            desc_val = row[desc_col].strip()

            if not desc_val:
                continue

            out_row = {
                "date": date_val,
                "amount": amount_val,
                "description": desc_val,
            }
            if cat_col and row.get(cat_col):
                out_row["category"] = row[cat_col].strip()

            writer.writerow(out_row)
        except (ValueError, KeyError) as e:
            logger.debug(f"Skipping row: {e}")
            continue

    return output.getvalue()


# --- PDF Parsing ---

def parse_pdf_statement(pdf_bytes: bytes) -> str:
    """
    Extract transactions from a bank statement PDF.
    Supports Chase credit card statements and generic bank PDFs.

    Returns CSV string with columns: date, amount, description.
    """
    try:
        import pdfplumber
    except ImportError:
        raise ImportError("pdfplumber is required: pip install pdfplumber")

    transactions = []

    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        full_text = ""
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                full_text += text + "\n"

        # Try Chase credit card format first
        chase_txns = _parse_chase_credit_card(full_text)
        if chase_txns:
            transactions.extend(chase_txns)

        # If Chase parsing didn't work, try generic approaches
        if not transactions:
            for page in pdf.pages:
                # Try table extraction
                tables = page.extract_tables()
                for table in tables:
                    if not table:
                        continue
                    for row in table[1:]:
                        if not row or len(row) < 3:
                            continue
                        txn = _parse_pdf_row(row)
                        if txn:
                            transactions.append(txn)

                # Try text-based extraction
                text = page.extract_text()
                if text:
                    txns = _parse_text_transactions(text)
                    transactions.extend(txns)

    if not transactions:
        raise ValueError(
            "Could not extract transactions from PDF. "
            "Try downloading your transactions as CSV from your bank's website instead."
        )

    # Convert to CSV
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["date", "amount", "description"])
    writer.writeheader()
    for txn in transactions:
        writer.writerow(txn)

    return output.getvalue()


def _parse_pdf_row(row: list) -> Optional[dict]:
    """Try to parse a PDF table row as a transaction."""
    # Clean cells
    cells = [str(c).strip() if c else "" for c in row]

    # Look for a date in the first few cells
    date_val = None
    for cell in cells[:3]:
        try:
            date_val = _normalize_date(cell)
            break
        except ValueError:
            continue

    if not date_val:
        return None

    # Look for an amount (number with optional $ sign)
    amount_val = None
    for cell in reversed(cells):  # Amounts usually at the end
        try:
            amount_val = _normalize_amount(cell)
            if amount_val != 0:
                break
        except ValueError:
            continue

    if amount_val is None or amount_val == 0:
        return None

    # Description is the longest non-date, non-amount cell
    desc_candidates = []
    for cell in cells:
        if cell and len(cell) > 3:
            try:
                _normalize_date(cell)
                continue
            except ValueError:
                pass
            try:
                _normalize_amount(cell)
                if abs(float(re.sub(r"[^\d.\-]", "", cell))) > 0:
                    continue
            except (ValueError, TypeError):
                pass
            desc_candidates.append(cell)

    description = max(desc_candidates, key=len) if desc_candidates else "Unknown"

    return {
        "date": date_val,
        "amount": str(amount_val),
        "description": description,
    }


def _parse_chase_credit_card(text: str) -> list[dict]:
    """
    Parse Chase credit card statement format.

    Chase format (text extracted from PDF):
    MM/DD MERCHANT NAME CITY STATE [-]AMOUNT

    Sections: "PAYMENTS AND OTHER CREDITS" (negative = payments)
              "PURCHASE" (positive = charges)
    """
    transactions = []
    current_year = None
    is_payment_section = False

    # Detect statement year from text (e.g., "February 2026")
    year_match = re.search(r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})', text)
    if year_match:
        current_year = year_match.group(1)
    else:
        current_year = str(datetime.now().year)

    # Chase transaction line pattern: MM/DD DESCRIPTION AMOUNT
    # Amount is at the end of the line, possibly negative (for payments)
    chase_pattern = re.compile(
        r'^(\d{2}/\d{2})\s+'           # Date: MM/DD
        r'(.+?)\s+'                      # Description (merchant + location)
        r'(-?\d{1,3}(?:,\d{3})*\.\d{2})'  # Amount
        r'\s*$',
        re.MULTILINE
    )

    for line in text.split('\n'):
        line = line.strip()

        # Track which section we're in
        if 'PAYMENTS AND OTHER CREDITS' in line.upper():
            is_payment_section = True
            continue
        elif 'PURCHASE' in line.upper() and len(line) < 30:
            is_payment_section = False
            continue

        # Skip non-transaction lines
        match = chase_pattern.match(line)
        if not match:
            continue

        date_short = match.group(1)  # MM/DD
        description = match.group(2).strip()
        amount_str = match.group(3)

        # Skip exchange rate lines, info lines
        if 'EXCHG RATE' in description.upper() or 'X 0.' in description:
            continue
        if len(description) < 3:
            continue

        try:
            amount = float(amount_str.replace(',', ''))
        except ValueError:
            continue

        # Build full date
        month, day = date_short.split('/')
        full_date = f"{current_year}-{month}-{day}"

        # Chase: negative amounts in statement = payments/credits
        # Positive amounts = purchases/charges (money you spent)
        # Normalize to our convention: expenses negative, income positive
        if amount > 0 and not is_payment_section:
            amount = -amount  # Purchases are expenses
        elif is_payment_section and amount < 0:
            amount = abs(amount)  # Payments are positive (money back)

        transactions.append({
            "date": full_date,
            "amount": str(amount),
            "description": description,
        })

    return transactions


def _parse_text_transactions(text: str) -> list[dict]:
    """Parse transactions from raw text (fallback for PDFs without tables)."""
    transactions = []

    # Common pattern: DATE DESCRIPTION AMOUNT
    pattern = re.compile(
        r'(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})\s+'  # Date
        r'(.+?)\s+'                                   # Description
        r'[\$]?([\-]?\d{1,3}(?:,\d{3})*(?:\.\d{2})?)',  # Amount
        re.MULTILINE
    )

    for match in pattern.finditer(text):
        try:
            date_val = _normalize_date(match.group(1))
            description = match.group(2).strip()
            amount = _normalize_amount(match.group(3))

            if description and amount != 0:
                transactions.append({
                    "date": date_val,
                    "amount": str(amount),
                    "description": description,
                })
        except ValueError:
            continue

    return transactions


# --- Image/Screenshot OCR ---

def parse_image_statement(image_bytes: bytes) -> str:
    """
    Extract transactions from a bank statement screenshot/photo using OCR.

    Returns CSV string with columns: date, amount, description.
    """
    try:
        import pytesseract
        from PIL import Image
        import cv2
        import numpy as np
    except ImportError:
        raise ImportError(
            "OCR requires: pip install pytesseract Pillow opencv-python-headless\n"
            "Also install Tesseract: brew install tesseract"
        )

    # Load image
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise ValueError("Could not read image file")

    # Preprocess for better OCR
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Adaptive thresholding for varying lighting
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
    )
    # Denoise
    denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)

    # OCR
    pil_img = Image.fromarray(denoised)
    text = pytesseract.image_to_string(pil_img, config="--psm 6")

    if not text.strip():
        raise ValueError(
            "Could not extract text from image. "
            "Try a clearer screenshot or download CSV from your bank's website."
        )

    # Parse transactions from OCR text
    transactions = _parse_text_transactions(text)

    if not transactions:
        raise ValueError(
            "Found text but could not identify transactions. "
            "The image may be too blurry or in an unsupported format. "
            "Try downloading CSV from your bank's website instead."
        )

    # Convert to CSV
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["date", "amount", "description"])
    writer.writeheader()
    for txn in transactions:
        writer.writerow(txn)

    return output.getvalue()


# --- Shared Helpers ---

DATE_FORMATS = [
    "%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d", "%d-%b-%Y", "%d-%b-%y",
    "%m-%d-%Y", "%Y/%m/%d", "%d/%m/%Y", "%m.%d.%Y", "%m.%d.%y",
]


def _normalize_date(date_str: str) -> str:
    """Parse various date formats to YYYY-MM-DD."""
    date_str = date_str.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError(f"Cannot parse date: '{date_str}'")


def _normalize_amount(amount_str: str) -> float:
    """Clean and parse an amount string."""
    if isinstance(amount_str, (int, float)):
        return float(amount_str)
    cleaned = re.sub(r"[^\d.\-+]", "", str(amount_str).replace(",", ""))
    if not cleaned or cleaned in ("-", "+", "."):
        raise ValueError(f"Cannot parse amount: '{amount_str}'")
    return float(cleaned)


def detect_file_type(filename: str) -> str:
    """Detect file type from filename."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "csv":
        return "csv"
    elif ext == "pdf":
        return "pdf"
    elif ext in ("png", "jpg", "jpeg", "webp", "bmp", "tiff"):
        return "image"
    else:
        raise ValueError(f"Unsupported file format: .{ext}. Supported: CSV, PDF, PNG, JPG")
