from __future__ import annotations

import argparse
from pathlib import Path
import sqlite3


REQUIRED_TRANSACTION_FIELDS = [
    "description",
    "amount",
    "direction",
    "category",
    "subcategory",
    "transaction_type",
]


def rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    return conn.execute(sql, params).fetchall()


def scalar(conn: sqlite3.Connection, sql: str, params: tuple = ()):
    return conn.execute(sql, params).fetchone()[0]


def print_section(title: str) -> None:
    print(f"\n== {title} ==")


def print_rows(items: list[sqlite3.Row], columns: list[str]) -> None:
    if not items:
        print("none")
        return
    widths = {
        col: max(len(col), *(len(str(row[col] if row[col] is not None else "")) for row in items))
        for col in columns
    }
    print("  ".join(col.ljust(widths[col]) for col in columns))
    print("  ".join("-" * widths[col] for col in columns))
    for row in items:
        print("  ".join(str(row[col] if row[col] is not None else "").ljust(widths[col]) for col in columns))


def run_qc(db_path: Path, top: int) -> int:
    if not db_path.exists():
        print(f"Database not found: {db_path}")
        return 1

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        print_section("Integrity")
        integrity = scalar(conn, "PRAGMA integrity_check")
        fk_rows = rows(conn, "PRAGMA foreign_key_check")
        print(f"sqlite_integrity: {integrity}")
        print(f"foreign_key_issues: {len(fk_rows)}")

        print_section("Core Counts")
        print(f"files: {scalar(conn, 'SELECT COUNT(*) FROM files')}")
        print(f"accounts: {scalar(conn, 'SELECT COUNT(*) FROM accounts')}")
        print(f"transactions: {scalar(conn, 'SELECT COUNT(*) FROM transactions')}")

        print_section("File Status")
        print_rows(rows(conn, "SELECT parse_status, COUNT(*) AS files FROM files GROUP BY parse_status ORDER BY parse_status"), ["parse_status", "files"])

        print_section("Source Coverage")
        print_rows(rows(conn, """
            SELECT
                f.source,
                COUNT(DISTINCT f.file_id) AS files,
                COUNT(t.transaction_id) AS transactions,
                SUM(CASE WHEN tx_counts.tx_count = 0 THEN 1 ELSE 0 END) AS zero_tx_files
            FROM files f
            LEFT JOIN transactions t ON t.file_id = f.file_id
            LEFT JOIN (
                SELECT file_id, COUNT(*) AS tx_count
                FROM transactions
                GROUP BY file_id
            ) tx_counts ON tx_counts.file_id = f.file_id
            GROUP BY f.source
            ORDER BY f.source
        """), ["source", "files", "transactions", "zero_tx_files"])

        print_section("Required Field Gaps")
        gap_rows = []
        for field in REQUIRED_TRANSACTION_FIELDS:
            if field == "amount":
                count = scalar(conn, "SELECT COUNT(*) FROM transactions WHERE amount IS NULL")
            else:
                count = scalar(conn, f"SELECT COUNT(*) FROM transactions WHERE {field} IS NULL OR trim({field}) = ''")
            gap_rows.append({"field": field, "missing": count})
        print_rows(gap_rows, ["field", "missing"])

        print_section("Date And Month Gaps")
        date_month = rows(conn, """
            SELECT
                SUM(CASE WHEN month IS NULL OR trim(month) = '' THEN 1 ELSE 0 END) AS missing_month,
                SUM(CASE WHEN date IS NULL OR trim(date) = '' THEN 1 ELSE 0 END) AS missing_date,
                SUM(CASE WHEN date IS NOT NULL AND trim(date) != '' AND date NOT GLOB '????-??-??' THEN 1 ELSE 0 END) AS non_iso_date
            FROM transactions
        """)
        print_rows(date_month, ["missing_month", "missing_date", "non_iso_date"])

        print_section("Parser Artifact Checks")
        artifact_checks = [
            ("checking_apy_rows", """
                SELECT COUNT(*)
                FROM transactions t JOIN files f ON f.file_id = t.file_id
                WHERE f.source = 'schwab_checking'
                  AND upper(t.description) LIKE '%ANNUAL PERCENTAGE YIELD%'
            """),
            ("checking_balance_rows", """
                SELECT COUNT(*)
                FROM transactions t JOIN files f ON f.file_id = t.file_id
                WHERE f.source = 'schwab_checking'
                  AND t.transaction_type != 'ending_value'
                  AND (
                    upper(t.description) LIKE '%BEGINNING BALANCE%'
                    OR upper(t.description) LIKE '%ENDING BALANCE%'
                    OR upper(t.description) LIKE '%AVERAGE LEDGER BALANCE%'
                  )
            """),
            ("zero_amount_rows", "SELECT COUNT(*) FROM transactions WHERE amount = 0"),
            ("negative_amount_rows", "SELECT COUNT(*) FROM transactions WHERE amount < 0"),
        ]
        print_rows([{"check_name": name, "count": scalar(conn, sql)} for name, sql in artifact_checks], ["check_name", "count"])

        print_section("Duplicate Signals")
        print_rows(rows(conn, """
            SELECT file_hash, COUNT(*) AS files
            FROM files
            GROUP BY file_hash
            HAVING COUNT(*) > 1
            ORDER BY files DESC
        """), ["file_hash", "files"])
        print_rows(rows(conn, """
            SELECT f.source, COUNT(*) AS duplicate_risk_transactions
            FROM transactions t JOIN files f ON f.file_id = t.file_id
            WHERE t.is_duplicate_risk = 1
            GROUP BY f.source
            ORDER BY duplicate_risk_transactions DESC
        """), ["source", "duplicate_risk_transactions"])

        print_section("Uncategorized Coverage")
        print_rows(rows(conn, """
            SELECT qc_status, COUNT(*) AS transactions
            FROM transactions
            GROUP BY qc_status
            ORDER BY transactions DESC
        """), ["qc_status", "transactions"])

        print_section("Dashboard Inclusion")
        print_rows(rows(conn, """
            SELECT dashboard_include, COUNT(*) AS transactions
            FROM transactions
            GROUP BY dashboard_include
            ORDER BY dashboard_include DESC
        """), ["dashboard_include", "transactions"])

        print_section("Uncategorized Coverage")
        print_rows(rows(conn, """
            SELECT
                f.source,
                COUNT(*) AS transactions,
                SUM(CASE WHEN t.category = 'uncategorized' THEN 1 ELSE 0 END) AS uncategorized,
                ROUND(100.0 * SUM(CASE WHEN t.category = 'uncategorized' THEN 1 ELSE 0 END) / COUNT(*), 1) AS uncategorized_pct
            FROM transactions t
            JOIN files f ON f.file_id = t.file_id
            GROUP BY f.source
            ORDER BY uncategorized DESC
        """), ["source", "transactions", "uncategorized", "uncategorized_pct"])

        print_section(f"Top {top} Uncategorized Merchants")
        print_rows(rows(conn, """
            SELECT
                f.source,
                t.merchant,
                COUNT(*) AS transactions,
                ROUND(SUM(t.amount), 2) AS amount
            FROM transactions t
            JOIN files f ON f.file_id = t.file_id
            WHERE t.category = 'uncategorized'
            GROUP BY f.source, t.merchant
            ORDER BY transactions DESC, amount DESC
            LIMIT ?
        """, (top,)), ["source", "merchant", "transactions", "amount"])

    finally:
        conn.close()

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local SQLite QC checks for the finance database.")
    parser.add_argument("--db", default="data/finance.db", help="SQLite database path.")
    parser.add_argument("--top", type=int, default=25, help="Number of top uncategorized merchants to show.")
    args = parser.parse_args()
    return run_qc(Path(args.db), args.top)


if __name__ == "__main__":
    raise SystemExit(main())
