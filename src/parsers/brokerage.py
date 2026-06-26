from __future__ import annotations

import re
from pathlib import Path

from src.models.transactions import Transaction
from src.utils.text import clean_text, parse_money


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _find_line_amount(text: str, label: str) -> float | None:
    target = label.lower()
    for raw_line in text.splitlines():
        line = _normalized(raw_line)
        if target in line.lower():
            amounts = re.findall(r"\(?\$?[0-9,]+\.\d{2}\)?", line)
            if amounts:
                return parse_money(amounts[0])
    return None


def _account_kind(text: str) -> str:
    upper = text.upper()
    if "IRA" in upper or "ROTH" in upper:
        return "retirement"
    return "brokerage"


def parse_schwab_brokerage(text: str, source_file: str) -> list[Transaction]:
    path = Path(source_file)
    kind = _account_kind(text)
    source_account = "schwab_ira_brokerage" if kind == "retirement" else "schwab_brokerage"

    summary_items = [
        ("beginning_value", "Beginning Account", "balance", False),
        ("deposits", "Deposits", "inflow", True),
        ("withdrawals", "Withdrawals", "outflow", True),
        ("dividends_interest", "Dividends and Interest", "inflow", False),
        ("market_change", "Market", "inflow", False),
        ("expenses", "Expenses", "outflow", False),
        ("ending_value", "Ending Account", "balance", False),
    ]

    transactions: list[Transaction] = []
    for tx_type, label, direction, is_cash_flow in summary_items:
        amount = _find_line_amount(text, label)
        if amount is None:
            continue
        transactions.append(Transaction(
            date=None,
            source_file=path.name,
            source_account=source_account,
            account_kind=kind,
            statement_type="schwab_brokerage_pdf",
            transaction_type=tx_type,
            description=clean_text(tx_type.replace("_", " ").title()),
            amount=abs(amount),
            direction=direction,
            is_cash_flow=is_cash_flow,
            file_path=str(path),
        ))

    return transactions
