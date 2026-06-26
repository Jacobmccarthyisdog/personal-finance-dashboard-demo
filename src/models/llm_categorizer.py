from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class LlmCategorySuggestion:
    category: str
    subcategory: str
    confidence: float
    reason: str


SYSTEM_PROMPT = """
You categorize personal finance transactions.
Return only a compact JSON object with:
category, subcategory, confidence, reason.
Use broad, stable buckets. Do not invent sensitive details.
""".strip()


ALLOWED_CATEGORIES = [
    "income",
    "housing",
    "transfers",
    "lifestyle",
    "investments",
    "uncategorized",
]


def llm_enabled() -> bool:
    return os.getenv("OPENAI_API_KEY") is not None and os.getenv("ENABLE_LLM_CATEGORIZATION", "false").lower() == "true"


def suggest_category(description: str, amount: float | None = None) -> LlmCategorySuggestion | None:
    """Optional LLM fallback.

    This is intentionally a stub so the app runs without sending financial data
    to an external API. Wire this to OpenAI or another provider only after
    enabling it explicitly through environment variables.
    """
    if not llm_enabled():
        return None

    # TODO: Add provider call here.
    # Recommended payload should include only merchant/description and amount,
    # not account numbers, names, addresses, or full statement pages.
    return None
