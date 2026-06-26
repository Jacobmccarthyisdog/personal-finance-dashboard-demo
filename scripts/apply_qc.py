from __future__ import annotations

import argparse
from pathlib import Path
import re
import sqlite3

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.db.schema import init_db

CASH_REPORTING_START = "2024-01"
CASH_REPORTING_END = "2026-05"
CASH_SOURCES = {"schwab_checking", "amex", "prime_visa", "robinhood_gold_card"}
INVESTMENT_SOURCES = {"schwab_brokerage", "schwab_ira_brokerage", "robinhood_investing", "rbc_fund", "fidelity_401k"}


def valid_month(value: str | None) -> bool:
    if value is None or not re.fullmatch(r"\d{4}-\d{2}", str(value)):
        return False
    month = int(str(value)[5:7])
    return 1 <= month <= 12


def valid_iso_date(value: str | None) -> bool:
    if not value:
        return False
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value)):
        return False
    return valid_month(str(value)[:7])


def classify(source: str, date: str | None, month: str | None, transaction_type: str | None = None) -> tuple[str, str | None, int, str]:
    if not valid_month(month):
        return "quarantine", "Invalid or missing month.", 0, "invalid"

    confidence = "exact" if valid_iso_date(date) else "statement_month"

    if transaction_type in {"ending_value", "beginning_value", "vested_balance"}:
        return "balance_view", "Statement balance row; used in net worth and excluded from cash-flow dashboard.", 0, confidence

    if source in CASH_SOURCES:
        if CASH_REPORTING_START <= str(month) <= CASH_REPORTING_END:
            return "ok", None, 1, confidence
        return "out_of_scope", f"Outside cash reporting window {CASH_REPORTING_START} through {CASH_REPORTING_END}.", 0, confidence

    if source in INVESTMENT_SOURCES:
        return "investment_view", "Investment/net-worth row; excluded from main cash-flow dashboard.", 0, confidence

    return "review", "Unknown source role.", 0, confidence


def apply_qc(db_path: Path) -> dict:
    init_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT t.transaction_id, t.date, t.month, t.transaction_type, f.source
            FROM transactions t
            JOIN files f ON f.file_id = t.file_id
            """
        ).fetchall()
        for row in rows:
            qc_status, qc_notes, include, confidence = classify(row["source"], row["date"], row["month"], row["transaction_type"])
            conn.execute(
                """
                UPDATE transactions
                SET original_date = COALESCE(original_date, date),
                    original_month = COALESCE(original_month, month),
                    qc_status = ?,
                    qc_notes = ?,
                    dashboard_include = ?,
                    date_confidence = ?
                WHERE transaction_id = ?
                """,
                (qc_status, qc_notes, include, confidence, row["transaction_id"]),
            )
        conn.commit()
        status_counts = {
            row["qc_status"]: row["n"]
            for row in conn.execute("SELECT qc_status, COUNT(*) AS n FROM transactions GROUP BY qc_status")
        }
        return {"updated_transactions": len(rows), "qc_statuses": status_counts}
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply dashboard/QC inclusion rules to transactions.")
    parser.add_argument("--db", default="data/finance.db")
    args = parser.parse_args()
    print(apply_qc(Path(args.db)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
