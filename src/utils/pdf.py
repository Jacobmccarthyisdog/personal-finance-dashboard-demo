from __future__ import annotations

from pathlib import Path
from pypdf import PdfReader

from src.utils.text import account_hint_from_path


def extract_pdf_text(path: str | Path) -> str:
    pdf_path = Path(path)
    reader = PdfReader(str(pdf_path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)


def detect_statement_type(text: str, path: str | Path | None = None) -> str:
    upper = text.upper()

    if "SCHWAB BANK INVESTOR CHECKING" in upper:
        return "schwab_checking"
    if "ROBINHOOD CREDIT CARD" in upper or "CREDITCARDS@ROBINHOOD" in upper:
        return "robinhood_credit_card"
    if "PRIME VISA" in upper or "CHASE.COM/AMAZON" in upper:
        return "prime_visa"
    if "AMERICAN EXPRESS" in upper or "SCHWAB INVESTOR CARD" in upper:
        return "amex"
    if "FIDELITY NETBENEFITS" in upper or "401(K) SAVINGS PLAN" in upper:
        return "fidelity_401k"
    if "RBC WEALTH MANAGEMENT" in upper or "ACCOUNT VALUE SUMMARY" in upper:
        return "rbc_fund"
    if "SCHWAB ONE" in upper or "POSITIONS - SUMMARY" in upper or "ACCOUNT SUMMARY" in upper:
        hint = account_hint_from_path(path or "")
        return hint if hint in {"schwab_brokerage", "schwab_ira_brokerage"} else "schwab_brokerage"

    if path is not None:
        return account_hint_from_path(path)
    return "unknown"
