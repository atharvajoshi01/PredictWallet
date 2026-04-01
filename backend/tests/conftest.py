"""
Shared test fixtures for PredictWallet.
"""

import os
import sys
import tempfile
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def client(tmp_path):
    """Create a FastAPI test client with isolated database."""
    db_path = str(tmp_path / "test.db")
    db_url = f"sqlite:///{db_path}"

    # Patch settings.DATABASE_URL at the object level
    from app.core.config import settings
    original_url = settings.DATABASE_URL
    settings.DATABASE_URL = db_url

    from app.main import create_app
    from app.core.database import init_db

    test_app = create_app()
    init_db()
    with TestClient(test_app) as c:
        yield c

    # Restore
    settings.DATABASE_URL = original_url


@pytest.fixture
def sample_csv():
    """Create a sample CSV file content."""
    return """date,amount,description
2025-06-01,2100.00,DIRECT DEPOSIT - EMPLOYER
2025-06-02,-1400.00,RENT PAYMENT - APT
2025-06-03,-45.50,Chipotle
2025-06-04,-12.99,Netflix
2025-06-05,-65.00,Shell Gas Station
2025-06-06,-89.99,Walmart Grocery
2025-06-07,-25.00,Uber
2025-06-10,-200.00,CVS Pharmacy
2025-06-15,2100.00,ACH PAYROLL
2025-06-15,-85.00,ConEdison Electric
2025-06-18,-35.00,Starbucks
2025-06-20,-300.00,Student Loan Payment
2025-06-22,-150.00,Amazon.com
2025-06-25,-42.00,Spotify Premium
"""


@pytest.fixture
def sample_csv_with_dupes():
    """CSV with duplicate transactions."""
    return """date,amount,description
2025-06-01,2100.00,DIRECT DEPOSIT - EMPLOYER
2025-06-01,2100.00,DIRECT DEPOSIT - EMPLOYER
2025-06-03,-45.50,Chipotle
2025-06-03,-45.50,Chipotle
2025-06-05,-65.00,Shell Gas Station
"""


@pytest.fixture
def tmp_dir():
    """Temporary directory for test files."""
    d = tempfile.mkdtemp(prefix="predictwallet_test_")
    yield d
    import shutil
    shutil.rmtree(d, ignore_errors=True)
