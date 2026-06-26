from __future__ import annotations

from pathlib import Path
import re

from src.models.transactions import Transaction
from src.utils.text import clean_text, normalize_date, parse_money


TRANSACTION_RE = re.compile(
    r"^(\d{2}/\d{2})\s+(.+?)\s+(-?[0-9,]+\.\d{2}|-?\$[0-9,]+\.\d{2}|[0-9,]+\.\d{2}\s+credit)$",
    re.IGNORECASE,
)


def parse_prime_visa(text: str, source_file: str) -> list[Transaction]:
    path = Path(source_file)
    transactions: list[Transaction] = []
    in_activity = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line == "Date of":
            in_activity = True
            continue
        if not in_activity:
            continue

        match = TRANSACTION_RE.match(line)
        if not match:
            continue

        date, desc, amount_text = match.groups()
        amount = parse_money(amount_text)
        if amount is None:
            continue

        is_payment = amount < 0 or "payment thank you" in desc.lower()
        transactions.append(Transaction(
            date=normalize_date(date, text),
            source_file=path.name,
            source_account="prime_visa",
            account_kind="credit_card",
            statement_type="prime_visa_pdf",
            transaction_type="card_payment" if is_payment else "card_purchase",
            description=clean_text(desc),
            amount=abs(amount),
            direction="transfer" if is_payment else "outflow",
            is_cash_flow=False,
            is_duplicate_risk=is_payment,
            linked_account="schwab_checking" if is_payment else None,
            file_path=str(path),
        ))

    return transactions
