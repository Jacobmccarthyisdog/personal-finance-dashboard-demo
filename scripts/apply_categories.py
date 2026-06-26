from __future__ import annotations

import argparse
from pathlib import Path
import sqlite3
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.models.categorizer import categorize, load_category_rules


DEFAULT_CSV = Path("data/processed/transactions.csv")


def refresh_category_rules(conn: sqlite3.Connection, rules: dict) -> None:
    conn.execute("DELETE FROM category_rules")
    rows = []
    priority = 100
    for category, subgroups in (rules.get("categories") or {}).items():
        for subcategory, keywords in (subgroups or {}).items():
            for keyword in keywords or []:
                rows.append((str(keyword), str(category), str(subcategory), None, priority))
                priority += 1
    conn.executemany(
        """
        INSERT INTO category_rules(keyword, category, subcategory, source, priority)
        VALUES (?, ?, ?, ?, ?)
        """,
        rows,
    )


def apply_categories(db_path: Path, categories_path: Path, csv_path: Path = DEFAULT_CSV) -> int:
    if not db_path.exists() and csv_path.exists():
        return apply_categories_csv(csv_path, categories_path)

    rules = load_category_rules(categories_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        refresh_category_rules(conn, rules)
        rows = conn.execute(
            """
            SELECT
                t.transaction_id,
                t.description,
                t.transaction_type,
                t.direction,
                f.source,
                a.account_type AS account_kind
            FROM transactions t
            JOIN files f ON f.file_id = t.file_id
            LEFT JOIN accounts a ON a.account_id = t.account_id
            """
        ).fetchall()
        changed = 0
        for row in rows:
            category, subcategory = categorize(
                row["description"],
                rules,
                source=row["source"],
                transaction_type=row["transaction_type"],
                direction=row["direction"],
                account_kind=row["account_kind"],
            )
            conn.execute(
                "UPDATE transactions SET category = ?, subcategory = ? WHERE transaction_id = ?",
                (category, subcategory, row["transaction_id"]),
            )
            changed += 1
        conn.commit()
        return changed
    finally:
        conn.close()


def apply_categories_csv(csv_path: Path, categories_path: Path) -> int:
    rules = load_category_rules(categories_path)
    df = pd.read_csv(csv_path)
    if df.empty:
        return 0

    categories: list[str] = []
    subcategories: list[str] = []
    for _, row in df.iterrows():
        category, subcategory = categorize(
            str(row.get("description") or ""),
            rules,
            source=str(row.get("source") or row.get("source_account") or ""),
            transaction_type=str(row.get("transaction_type") or ""),
            direction=str(row.get("direction") or ""),
            account_kind=str(row.get("account_kind") or ""),
        )
        categories.append(category)
        subcategories.append(subcategory)

    df["category"] = categories
    df["subcategory"] = subcategories
    df.to_csv(csv_path, index=False)
    return len(df)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply config/category rules to existing transactions.")
    parser.add_argument("--db", default="data/finance.db")
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--categories", default="config/categories.yml")
    args = parser.parse_args()
    updated = apply_categories(Path(args.db), Path(args.categories), Path(args.csv))
    print(f"updated_transactions={updated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
