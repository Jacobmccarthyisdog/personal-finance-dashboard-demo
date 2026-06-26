from __future__ import annotations

from pathlib import Path
import csv

import pandas as pd

from src.models.transactions import Transaction
from src.utils.text import clean_text, normalize_date, parse_money


def parse_robinhood_investing_csv(path: str | Path) -> list[Transaction]:
    path = Path(path)
    try:
        rows = _read_activity_rows(path)
        df = pd.DataFrame(rows)
    except Exception:
        return []

    required = {"Activity Date", "Description", "Trans Code", "Amount"}
    if not required.issubset(set(df.columns)):
        return []

    transactions: list[Transaction] = []
    for _, row in df.iterrows():
        amount = parse_money(row.get("Amount"))
        if amount is None:
            continue

        description = clean_text(row.get("Description"))
        trans_code = clean_text(row.get("Trans Code"))
        instrument = clean_text(row.get("Instrument"))
        quantity = clean_text(row.get("Quantity"))
        price = clean_text(row.get("Price"))
        full_description = clean_text(" ".join(part for part in [instrument, description, trans_code, quantity, price] if part))

        if trans_code.upper() in {"ACH", "XENT_CC", "INT", "SLIP"} and amount > 0:
            direction = "inflow"
        elif amount < 0:
            direction = "outflow"
        else:
            direction = "inflow"

        if trans_code.upper() in {"BUY", "SELL", "FUTSWP"}:
            is_cash_flow = False
        else:
            is_cash_flow = trans_code.upper() == "ACH"

        normalized_date = normalize_date(str(row.get("Activity Date")))

        transactions.append(Transaction(
            date=normalized_date,
            source_file=path.name,
            source_account="robinhood_investing",
            account_kind="brokerage",
            statement_type="robinhood_investing_csv",
            transaction_type=f"robinhood_{trans_code.lower() or 'activity'}",
            description=full_description or description,
            amount=abs(amount),
            direction=direction,
            is_cash_flow=is_cash_flow,
            is_duplicate_risk=trans_code.upper() in {"FUTSWP"},
            file_path=str(path),
        ))

    return transactions


def _read_activity_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return [
            row
            for row in reader
            if row
            and set(row).issuperset({"Activity Date", "Description", "Trans Code", "Amount"})
            and clean_text(row.get("Activity Date"))
            and row.get(None) is None
        ]
