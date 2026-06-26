from __future__ import annotations

from pathlib import Path
import sqlite3


def init_db(db_path: str | Path = "data/finance.db") -> None:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS files (
                file_id INTEGER PRIMARY KEY,
                source TEXT,
                original_name TEXT,
                stored_path TEXT,
                file_hash TEXT,
                parse_status TEXT DEFAULT 'parsed',
                imported_at TEXT
            );

            CREATE TABLE IF NOT EXISTS accounts (
                account_id INTEGER PRIMARY KEY,
                source TEXT,
                account_type TEXT,
                display_name TEXT
            );

            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY,
                file_id INTEGER,
                account_id INTEGER,
                date TEXT,
                month TEXT,
                original_date TEXT,
                original_month TEXT,
                statement_month TEXT,
                date_confidence TEXT,
                description TEXT,
                merchant TEXT,
                amount REAL,
                direction TEXT,
                category TEXT DEFAULT 'uncategorized',
                subcategory TEXT DEFAULT 'uncategorized',
                transaction_type TEXT,
                is_cash_flow INTEGER DEFAULT 1,
                is_duplicate_risk INTEGER DEFAULT 0,
                qc_status TEXT DEFAULT 'ok',
                qc_notes TEXT,
                dashboard_include INTEGER DEFAULT 1,
                linked_account TEXT,
                FOREIGN KEY(file_id) REFERENCES files(file_id),
                FOREIGN KEY(account_id) REFERENCES accounts(account_id)
            );

            CREATE TABLE IF NOT EXISTS category_rules (
                rule_id INTEGER PRIMARY KEY,
                keyword TEXT NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT NOT NULL,
                source TEXT,
                priority INTEGER DEFAULT 100
            );
            """
        )
        conn.commit()
    finally:
        conn.close()
