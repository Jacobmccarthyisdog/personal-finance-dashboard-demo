from __future__ import annotations

from pathlib import Path
import sqlite3

import pandas as pd


DEFAULT_CSV_PATH = Path("data/processed/transactions.csv")


def get_transactions(db_path: str | Path = "data/finance.db", csv_path: str | Path = DEFAULT_CSV_PATH) -> pd.DataFrame:
    db_path = Path(db_path)
    csv_path = Path(csv_path)

    if db_path.exists():
        return _get_transactions_from_sqlite(db_path)
    if csv_path.exists():
        return pd.read_csv(csv_path)
    return pd.DataFrame()


def _get_transactions_from_sqlite(db_path: Path) -> pd.DataFrame:
    conn = sqlite3.connect(db_path)
    try:
        tables = pd.read_sql_query("SELECT name FROM sqlite_master WHERE type = 'table'", conn)["name"].tolist()
        if "transactions" not in tables:
            return pd.DataFrame()

        transaction_cols = _table_columns(conn, "transactions")
        select_cols = [f"t.{col}" for col in transaction_cols]
        joins = ""

        if "files" in tables and "file_id" in transaction_cols:
            file_cols = _table_columns(conn, "files")
            joins += " LEFT JOIN files f ON f.file_id = t.file_id"
            if "source" in file_cols:
                select_cols.append("f.source AS source")
            if "stored_path" in file_cols:
                select_cols.append("f.stored_path AS file_path")
            if "original_name" in file_cols:
                select_cols.append("f.original_name AS source_file")

        if "accounts" in tables and "account_id" in transaction_cols:
            account_cols = _table_columns(conn, "accounts")
            joins += " LEFT JOIN accounts a ON a.account_id = t.account_id"
            if "account_type" in account_cols:
                select_cols.append("a.account_type AS account_kind")
            if "display_name" in account_cols:
                select_cols.append("a.display_name AS account_display_name")

        query = f"SELECT {', '.join(select_cols)} FROM transactions t{joins}"
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()


def _table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]
