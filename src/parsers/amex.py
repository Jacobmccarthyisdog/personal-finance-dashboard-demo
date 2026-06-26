from __future__ import annotations

from pathlib import Path
import re

import pandas as pd

from src.models.transactions import Transaction
from src.utils.text import MONEY_PATTERN, clean_text, normalize_date, parse_money


def parse_amex_xlsx(path: str | Path) -> list[Transaction]:
    path = Path(path)
    try:
        df_raw = pd.read_excel(path, sheet_name="Transaction Details", header=None)
    except Exception:
        return []

    header_idx = None
    for idx, row in df_raw.iterrows():
        values = [str(v).strip().lower() for v in row.tolist()]
        if "date" in values and "description" in values and "amount" in values:
            header_idx = idx
            break

    if header_idx is None:
        return []

    df = pd.read_excel(path, sheet_name="Transaction Details", header=header_idx)
    if not {"Date", "Description", "Amount"}.issubset(set(df.columns)):
        return []

    transactions: list[Transaction] = []
    for _, row in df.dropna(subset=["Date", "Description", "Amount"]).iterrows():
        amount = parse_money(row["Amount"])
        if amount is None:
            continue
        desc = clean_text(row.get("Description"))
        transactions.append(Transaction(
            date=normalize_date(str(row.get("Date"))),
            source_file=path.name,
            source_account="amex",
            account_kind="credit_card",
            statement_type="amex_xlsx",
            transaction_type="card_payment" if amount < 0 or "payment" in desc.lower() else "card_purchase",
            description=desc,
            amount=abs(amount),
            direction="transfer" if amount < 0 or "payment" in desc.lower() else "outflow",
            is_cash_flow=False,
            is_duplicate_risk=amount < 0 or "payment" in desc.lower(),
            linked_account="schwab_checking" if amount < 0 or "payment" in desc.lower() else None,
            file_path=str(path),
            source_category=clean_text(row.get("Category")),
        ))
    return transactions


def parse_amex_pdf(text: str, source_file: str) -> list[Transaction]:
    path = Path(source_file)
    lines = [line.strip() for line in text.splitlines()]
    transactions: list[Transaction] = []
    in_payments = False
    in_charges = False
    current_charge: list | None = None

    for line in lines:
        if line.startswith("Detail *Indicates posting date"):
            in_payments = True
            in_charges = False
            continue
        if line.startswith("Detail") and "Plan It" in line:
            in_charges = True
            in_payments = False
            continue

        if in_payments:
            match = re.match(r"^(\d{2}/\d{2}/\d{2})\*?\s+(.+?)\s+(" + MONEY_PATTERN + r")$", line, re.I)
            if match:
                date, desc, amount_text = match.groups()
                amount = parse_money(amount_text)
                if amount is not None:
                    transactions.append(Transaction(
                        date=normalize_date(date),
                        source_file=path.name,
                        source_account="amex",
                        account_kind="credit_card",
                        statement_type="amex_pdf",
                        transaction_type="card_payment" if amount < 0 else "card_credit",
                        description=clean_text(desc),
                        amount=abs(amount),
                        direction="transfer",
                        is_cash_flow=False,
                        is_duplicate_risk=True,
                        linked_account="schwab_checking",
                        file_path=str(path),
                    ))
            if line.startswith("New Charges"):
                in_payments = False
            continue

        if in_charges:
            if line in {"Fees", "Interest Charged"} or line.startswith("Total Fees"):
                current_charge = None
                in_charges = False
                continue

            match = re.match(r"^(\d{2}/\d{2}/\d{2})\s+(.+)", line)
            if match:
                current_charge = [match.group(1), [match.group(2)]]
                continue

            if current_charge:
                if re.fullmatch(MONEY_PATTERN, line, re.I):
                    amount = parse_money(line)
                    if amount is not None:
                        transactions.append(Transaction(
                            date=normalize_date(current_charge[0]),
                            source_file=path.name,
                            source_account="amex",
                            account_kind="credit_card",
                            statement_type="amex_pdf",
                            transaction_type="card_purchase",
                            description=clean_text(" ".join(current_charge[1])),
                            amount=abs(amount),
                            direction="outflow",
                            is_cash_flow=False,
                            file_path=str(path),
                        ))
                    current_charge = None
                elif line and not line.startswith("p.") and "Continued" not in line and "JACOB MCCARTHY" not in line and line != "Amount" and not line.startswith("Card Ending"):
                    current_charge[1].append(line)

    return transactions
