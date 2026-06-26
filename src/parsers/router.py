from __future__ import annotations

from pathlib import Path

from src.models.categorizer import categorize, load_category_rules
from src.parsers.amex import parse_amex_pdf, parse_amex_xlsx
from src.parsers.brokerage import parse_schwab_brokerage
from src.parsers.checking import parse_schwab_checking
from src.parsers.credit_card import parse_robinhood_credit_card
from src.parsers.prime_visa import parse_prime_visa
from src.parsers.retirement import parse_fidelity_401k, parse_rbc_fund
from src.parsers.robinhood_investing import parse_robinhood_investing_csv
from src.utils.pdf import detect_statement_type, extract_pdf_text
from src.utils.text import account_hint_from_path

SUPPORTED_EXTENSIONS = {".pdf", ".xlsx", ".csv"}


def _skip_file(path: Path) -> bool:
    return path.name.startswith("._") or path.name == ".DS_Store" or path.suffix.lower() not in SUPPORTED_EXTENSIONS


def parse_statement(path: str | Path, rules: dict | None = None) -> list[dict]:
    file_path = Path(path)
    rules = rules or load_category_rules()
    suffix = file_path.suffix.lower()
    hint = account_hint_from_path(file_path)

    transactions = []
    statement_type = hint

    if suffix == ".csv":
        if hint == "robinhood_investing":
            transactions = parse_robinhood_investing_csv(file_path)
            statement_type = "robinhood_investing_csv"
    elif suffix == ".xlsx":
        if hint == "amex":
            transactions = parse_amex_xlsx(file_path)
            statement_type = "amex_xlsx"
    elif suffix == ".pdf":
        text = extract_pdf_text(file_path)
        detected = detect_statement_type(text)
        statement_type = detected if detected != "unknown" else hint

        if statement_type == "schwab_checking":
            transactions = parse_schwab_checking(text, str(file_path))
        elif statement_type == "robinhood_credit_card":
            transactions = parse_robinhood_credit_card(text, str(file_path))
        elif statement_type in {"schwab_brokerage", "schwab_ira_brokerage"}:
            transactions = parse_schwab_brokerage(text, str(file_path))
        elif statement_type == "prime_visa":
            transactions = parse_prime_visa(text, str(file_path))
        elif statement_type == "amex":
            transactions = parse_amex_pdf(text, str(file_path))
        elif statement_type == "fidelity_401k":
            transactions = parse_fidelity_401k(text, str(file_path))
        elif statement_type == "rbc_fund":
            transactions = parse_rbc_fund(text, str(file_path))

    output = []
    for tx in transactions:
        category, subcategory = categorize(
            tx.description,
            rules,
            source=tx.source_account,
            transaction_type=tx.transaction_type,
            direction=tx.direction,
            account_kind=tx.account_kind,
        )
        tx.category = category
        tx.subcategory = subcategory
        row = tx.to_dict()
        row["statement_type"] = tx.statement_type or statement_type
        row["file_path"] = str(file_path)
        output.append(row)

    return output


def parse_folder(raw_dir: str | Path = "data/database") -> list[dict]:
    rules = load_category_rules()
    all_transactions: list[dict] = []
    root = Path(raw_dir)

    for path in sorted(root.rglob("*")):
        if path.is_file() and not _skip_file(path):
            all_transactions.extend(parse_statement(path, rules=rules))

    return all_transactions
