from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Transaction:
    date: Optional[str]
    source_file: str
    source_account: str
    transaction_type: str
    description: str
    amount: float
    direction: str
    category: str = "uncategorized"
    subcategory: str = "uncategorized"
    is_cash_flow: bool = True
    is_duplicate_risk: bool = False
    linked_account: Optional[str] = None
    account_kind: str = "unknown"
    statement_type: str = "unknown"
    file_path: Optional[str] = None
    source_category: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)
