"""
Database setup and session management.
"""

import os
import sqlite3
from contextlib import contextmanager
from .config import settings


def get_db_path() -> str:
    """Return absolute path to the SQLite database. Always reads from current settings."""
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    if os.path.isabs(db_path):
        return db_path
    return os.path.join(os.path.dirname(__file__), "..", "..", db_path)


def init_db():
    """Initialize database tables."""
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT NOT NULL,
            transaction_type TEXT NOT NULL DEFAULT 'expense',
            category TEXT NOT NULL DEFAULT 'Other',
            category_confidence REAL NOT NULL DEFAULT 0.0,
            is_recurring INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS features (
            transaction_id INTEGER PRIMARY KEY,
            rolling_avg_7d REAL,
            rolling_avg_30d REAL,
            rolling_std_30d REAL,
            day_of_week INTEGER,
            day_of_month INTEGER,
            week_of_year INTEGER,
            is_weekend INTEGER,
            is_month_end INTEGER,
            category_monthly_total REAL,
            income_vs_expense_ratio REAL,
            days_since_last_income INTEGER,
            cumulative_balance REAL,
            FOREIGN KEY (transaction_id) REFERENCES transactions(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_date TEXT NOT NULL,
            horizon_days INTEGER NOT NULL,
            projected_balance REAL NOT NULL,
            confidence REAL NOT NULL,
            risk_score INTEGER,
            risk_level TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()


@contextmanager
def get_db():
    """Context manager for database connections."""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
