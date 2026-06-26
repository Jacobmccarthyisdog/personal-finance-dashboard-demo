from __future__ import annotations

from pathlib import Path
import re

from src.models.transactions import Transaction
from src.utils.text import clean_text, parse_money


def _line_amount(text: str, label: str) -> float | None:
    label_l = label.lower()
    for raw_line in text.splitlines():
        line = clean_text(raw_line)
        if label_l in line.lower():
            amounts = re.findall(r"-?\$?[0-9,]+\.\d{2}", line)
            if amounts:
                return parse_money(amounts[-1])
    return None


def parse_fidelity_401k(text: str, source_file: str) -> list[Transaction]:
    path = Path(source_file)
    mapping = [
        ("beginning_value", "Beginning Balance", "balance", False),
        ("employee_contributions", "Employee Contributions", "inflow", True),
        ("employer_contributions", "Employer Contributions", "inflow", True),
        ("exchange_in", "Exchange In", "inflow", False),
        ("exchange_out", "Exchange Out", "outflow", False),
        ("fees", "Fees", "outflow", False),
        ("market_change", "Change in Market Value", "inflow", False),
        ("ending_value", "Ending Balance", "balance", False),
        ("vested_balance", "Vested Balance", "balance", False),
        ("dividends_interest", "Dividends & Interest", "inflow", False),
    ]
    transactions: list[Transaction] = []
    for tx_type, label, direction, is_cash_flow in mapping:
        amount = _line_amount(text, label)
        if amount is None:
            continue
        transactions.append(Transaction(
            date=None,
            source_file=path.name,
            source_account="fidelity_401k",
            account_kind="retirement",
            statement_type="fidelity_401k_pdf",
            transaction_type=tx_type,
            description=label,
            amount=abs(amount),
            direction=direction,
            is_cash_flow=is_cash_flow,
            file_path=str(path),
        ))
    return transactions


def parse_rbc_fund(text: str, source_file: str) -> list[Transaction]:
    path = Path(source_file)
    mapping = [
        ("beginning_value", "Beginning account value", "balance", False),
        ("withdrawals", "Withdrawals", "outflow", True),
        ("taxable_income", "Taxable income", "inflow", False),
        ("market_change", "Change in asset value", "inflow", False),
        ("ending_value", "Ending account value", "balance", False),
        ("estimated_income", "Estimated annualized income", "inflow", False),
    ]
    transactions: list[Transaction] = []
    for tx_type, label, direction, is_cash_flow in mapping:
        amount = _line_amount(text, label)
        if amount is None:
            continue
        transactions.append(Transaction(
            date=None,
            source_file=path.name,
            source_account="rbc_fund",
            account_kind="investment",
            statement_type="rbc_fund_pdf",
            transaction_type=tx_type,
            description=label,
            amount=abs(amount),
            direction=direction,
            is_cash_flow=is_cash_flow,
            file_path=str(path),
        ))
    return transactions
