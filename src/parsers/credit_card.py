from __future__ import annotations

import re
from pathlib import Path
from src.models.transactions import Transaction

TRANSACTION_RE = re.compile(
    r"^(\d{2}/\d{2})\s+\d{2}/\d{2}\s+[A-Z0-9]+\s+(.+?)\s+([0-9,]+\.\d{2})(-?)$"
)


def parse_robinhood_credit_card(text: str, source_file: str) -> list[Transaction]:
    transactions: list[Transaction] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        match = TRANSACTION_RE.match(line)
        if not match:
            continue

        date, description, amount_text, credit_marker = match.groups()
        amount = float(amount_text.replace(",", ""))
        is_payment = credit_marker == "-" or "PAYMENT - THANK YOU" in description.upper()

        transactions.append(Transaction(
            date=date,
            source_file=Path(source_file).name,
            source_account="robinhood_credit_card",
            transaction_type="card_payment" if is_payment else "card_purchase",
            description=description.strip(),
            amount=amount,
            direction="transfer" if is_payment else "outflow",
            is_cash_flow=False,
            is_duplicate_risk=is_payment,
            linked_account="schwab_checking" if is_payment else None,
        ))

    return transactions
