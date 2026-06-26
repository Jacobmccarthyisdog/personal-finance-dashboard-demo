from __future__ import annotations

import re
from pathlib import Path

from src.models.transactions import Transaction
from src.utils.text import MONEY_RE, clean_text, normalize_date, parse_money

DATE_RE = re.compile(r"^((?:0[1-9]|1[0-2])/(?:0[1-9]|[12]\d|3[01]))\s*(.*)$")
STATEMENT_DATE_RE = re.compile(r"bank-statement-(20\d{2})-(\d{2})-(\d{2})", re.IGNORECASE)
BALANCE_LABELS = {
    "Beginning Balance": "beginning_value",
    "Ending Balance": "ending_value",
}
ARTIFACT_PHRASES = (
    "ANNUAL PERCENTAGE YIELD",
    "AVERAGE LEDGER BALANCE",
    "SUMMARY AMOUNT",
)


def _is_credit(description: str) -> bool:
    text = description.upper()
    return any(token in text for token in [
        "ELECTRONIC DEPOSIT",
        "DEPOSIT",
        "CREDIT",
        "REBATE",
        "INTEREST PAID",
        "VENMO CASHOUT",
        "VISA DIRECT",
        "HARD ROCK BET",
    ])


def _statement_date(path: Path) -> str | None:
    match = STATEMENT_DATE_RE.search(path.name)
    if not match:
        return None
    return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"


def _line_amount(text: str, label: str) -> float | None:
    label_l = label.lower()
    for raw_line in text.splitlines():
        line = clean_text(raw_line)
        if not line.lower().startswith(label_l):
            continue
        amounts = MONEY_RE.findall(line)
        if amounts:
            return parse_money(amounts[-1])
    return None


def _balance_transactions(text: str, path: Path) -> list[Transaction]:
    statement_date = _statement_date(path)
    transactions: list[Transaction] = []
    for label, tx_type in BALANCE_LABELS.items():
        amount = _line_amount(text, label)
        if amount is None:
            continue
        transactions.append(Transaction(
            date=statement_date,
            source_file=path.name,
            source_account="schwab_checking",
            account_kind="checking",
            statement_type="schwab_checking_pdf",
            transaction_type=tx_type,
            description=label,
            amount=abs(amount),
            direction="balance",
            category="investments",
            subcategory="balance",
            is_cash_flow=False,
            file_path=str(path),
        ))
    return transactions


def _is_artifact_description(description: str) -> bool:
    text = description.upper()
    return any(phrase in text for phrase in ARTIFACT_PHRASES)


def parse_schwab_checking(text: str, source_file: str) -> list[Transaction]:
    """Parse Schwab Investor Checking PDF activity.

    The PDF text usually comes through as:
    date line -> one or more description lines -> amount/balance line.
    We record the first money amount on the amount line as the transaction amount.
    """
    path = Path(source_file)
    transactions: list[Transaction] = _balance_transactions(text, path)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    current_date: str | None = None
    current_desc: list[str] = []

    for line in lines:
        match = DATE_RE.match(line)
        if match:
            current_date = match.group(1)
            rest = clean_text(match.group(2))
            if "Beginning Balance" in rest or "Ending Balance" in rest or _is_artifact_description(rest):
                current_date = None
                current_desc = []
                continue
            current_desc = [rest] if rest else []
            continue

        if current_date is None:
            continue

        amounts = MONEY_RE.findall(line)
        if amounts:
            amount = parse_money(amounts[0])
            description = clean_text(" ".join(current_desc))
            if amount is None or not description or _is_artifact_description(description):
                current_date = None
                current_desc = []
                continue

            direction = "inflow" if _is_credit(description) else "outflow"
            transactions.append(Transaction(
                date=normalize_date(current_date, text),
                source_file=path.name,
                source_account="schwab_checking",
                account_kind="checking",
                statement_type="schwab_checking_pdf",
                transaction_type="checking_credit" if direction == "inflow" else "checking_debit",
                description=description,
                amount=abs(amount),
                direction=direction,
                is_cash_flow=True,
                file_path=str(path),
            ))
            current_date = None
            current_desc = []
        else:
            current_desc.append(line)

    return transactions
