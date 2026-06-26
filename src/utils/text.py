from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re

MONEY_PATTERN = r"\(?-?\$?\s*[0-9,]+\.\d{2}\)?(?:\s*credit)?"
MONEY_RE = re.compile(MONEY_PATTERN, re.IGNORECASE)

MONTH_LOOKUP = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def clean_text(value: str | None) -> str:
    if value is None:
        return ""
    value = str(value).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", value).strip()


def parse_money(value: str | float | int | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)

    raw = str(value).strip()
    if not raw:
        return None

    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative = True
    if raw.startswith("-"):
        negative = True
    if " credit" in raw.lower():
        negative = True

    numeric = re.sub(r"[^0-9.]", "", raw)
    if not numeric:
        return None

    amount = float(numeric)
    return -amount if negative else amount


def compact_text(value: str) -> str:
    return re.sub(r"\s+", "", value).lower()


def extract_year_from_text(text: str, fallback: int | None = None) -> int:
    fallback = fallback or datetime.now().year

    # Examples: Statement Period May 1-29, 2026 / MAY 1, 2026 - MAY 31, 2026
    match = re.search(r"(?:Statement Period|Opening/Closing Date|Closing Date|ACCOUNT STATEMENT).*?(20\d{2})", text, re.IGNORECASE | re.DOTALL)
    if match:
        return int(match.group(1))

    match = re.search(r"\b(20\d{2})\b", text)
    if match:
        return int(match.group(1))

    return fallback


def normalize_date(value: str | None, statement_text: str | None = None, fallback_year: int | None = None) -> str | None:
    if value is None:
        return None
    raw = str(value).strip().replace("*", "")
    if not raw:
        return None

    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            pass

    match = re.match(r"^(\d{2})/(\d{2})$", raw)
    if match:
        year = fallback_year or extract_year_from_text(statement_text or "")
        return f"{year}-{match.group(1)}-{match.group(2)}"

    # Pandas sometimes reads dates as timestamps converted to strings.
    try:
        return datetime.fromisoformat(raw[:10]).date().isoformat()
    except ValueError:
        return raw


def account_hint_from_path(path: str | Path) -> str:
    value = str(path).lower()
    if "prime visa" in value or "prime_visa" in value:
        return "prime_visa"
    if "amex" in value or "american" in value:
        return "amex"
    if "robinhood investing" in value or "robinhood/investing" in value:
        return "robinhood_investing"
    if "robinhood gold" in value or "gold_card" in value:
        return "robinhood_credit_card"
    if "checkings" in value or "checking" in value:
        return "schwab_checking"
    if "brokerage" in value and "ira" in value:
        return "schwab_ira_brokerage"
    if "brokerage" in value:
        return "schwab_brokerage"
    if "401k" in value or "fidelity" in value:
        return "fidelity_401k"
    if "rbc" in value:
        return "rbc_fund"
    return "unknown"
