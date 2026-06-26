from __future__ import annotations

from pathlib import Path
import yaml


def load_category_rules(path: str | Path = "config/categories.yml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def categorize(
    description: str,
    rules: dict,
    *,
    source: str | None = None,
    transaction_type: str | None = None,
    direction: str | None = None,
    account_kind: str | None = None,
) -> tuple[str, str]:
    text = description.upper()
    categories = rules.get("categories", {})

    if transaction_type in {"beginning_value", "ending_value", "vested_balance"}:
        return "investments", "balance"
    if account_kind in {"brokerage", "retirement", "investment"}:
        if transaction_type in {"deposits", "employee_contributions", "employer_contributions"}:
            return "investments", "brokerage_deposit"
        if transaction_type in {"dividends_interest", "taxable_income", "estimated_income"}:
            return "income", "interest"
        if transaction_type in {"withdrawals", "exchange_out"}:
            return "investments", "brokerage_sale"
        if transaction_type in {"market_change"}:
            return "investments", "market_change"
        if transaction_type in {"fees", "expenses"}:
            return "investments", "fees"

    for category, subgroups in categories.items():
        for subcategory, keywords in subgroups.items():
            for keyword in keywords or []:
                if str(keyword).upper() in text:
                    return category, subcategory

    return "uncategorized", "uncategorized"
