from __future__ import annotations

import re

import pandas as pd

CASH_EXCLUDED_ACCOUNT_KINDS = {"brokerage", "retirement", "investment"}
NON_SPEND_CATEGORIES = {"income", "investments"}
TRANSFER_SUBCATEGORIES = {"credit_card_payment"}
TRANSFER_CATEGORIES = {"transfers"}
INVESTMENT_CATEGORIES = {"investments"}
BALANCE_TRANSACTION_TYPES = {"beginning_value", "ending_value", "vested_balance"}
PARSER_ARTIFACT_PATTERNS = (
    "ANNUAL PERCENTAGE YIELD",
    "BEGINNING BALANCE",
    "ENDING BALANCE",
    "AVERAGE LEDGER BALANCE",
)


def _bool_series(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.fillna(False)
    normalized = series.fillna(False).astype(str).str.strip().str.lower()
    return normalized.isin({"1", "true", "t", "yes", "y"})


def _month_from_text(value: object) -> str | None:
    text = str(value or "")
    match = re.search(r"(20\d{2})[-_](\d{2})(?:[-_]\d{2})?", text)
    if not match:
        return None
    month = int(match.group(2))
    if 1 <= month <= 12:
        return f"{match.group(1)}-{match.group(2)}"
    return None


def prepare_transactions(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    data = df.copy()
    data["amount"] = pd.to_numeric(data["amount"], errors="coerce").fillna(0.0)
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["month"] = data["date"].dt.to_period("M").astype(str)
    missing_month = data["month"].isna() | data["month"].isin(["NaT", "nan", "None", ""])
    month_source = pd.Series("", index=data.index, dtype=object)
    for col in ["file_path", "source_file"]:
        if col in data.columns:
            month_source = month_source.mask(month_source.eq(""), data[col].fillna("").astype(str))
    fallback_months = month_source.apply(_month_from_text)
    data.loc[missing_month & fallback_months.notna(), "month"] = fallback_months[missing_month & fallback_months.notna()]
    data.loc[data["month"].isna() | data["month"].isin(["NaT", "nan", "None", ""]), "month"] = "Unknown"

    for col in ["direction", "category", "subcategory", "account_kind", "source_account", "transaction_type"]:
        if col not in data.columns:
            data[col] = "unknown"
        data[col] = data[col].fillna("unknown").astype(str)

    if "source" not in data.columns:
        data["source"] = data["source_account"]
    data["source"] = data["source"].fillna(data["source_account"]).astype(str)

    if "account_display_name" not in data.columns:
        data["account_display_name"] = data["source_account"].str.replace("_", " ").str.title()
    data["account_display_name"] = data["account_display_name"].fillna(data["source_account"]).astype(str)

    if "merchant" not in data.columns:
        data["merchant"] = data.get("description", "unknown")
    data["merchant"] = data["merchant"].fillna("unknown").astype(str)

    if "qc_status" not in data.columns:
        data["qc_status"] = "ok"
    data["qc_status"] = data["qc_status"].fillna("ok").astype(str)

    if "dashboard_include" not in data.columns:
        data["dashboard_include"] = True
    data["dashboard_include"] = _bool_series(data["dashboard_include"])

    for col in ["original_date", "original_month", "statement_month", "date_confidence"]:
        if col not in data.columns:
            data[col] = None

    if "is_cash_flow" not in data.columns:
        data["is_cash_flow"] = True
    data["is_cash_flow"] = _bool_series(data["is_cash_flow"])

    return data


def cash_income_df(df: pd.DataFrame) -> pd.DataFrame:
    data = prepare_transactions(df)
    if data.empty:
        return data
    return data[(data["direction"] == "inflow") & (data["category"] == "income") & (data["is_cash_flow"]) & ~_parser_artifact_mask(data)]


def cash_outflow_df(df: pd.DataFrame) -> pd.DataFrame:
    data = prepare_transactions(df)
    if data.empty:
        return data

    is_actual_cash_outflow = (data["direction"] == "outflow") & (data["is_cash_flow"])
    is_card_spend = data["transaction_type"].isin(["card_purchase"])
    not_balance_activity = ~data["direction"].isin(["balance"])
    not_excluded_account = ~data["account_kind"].isin(CASH_EXCLUDED_ACCOUNT_KINDS)
    not_income = data["category"] != "income"
    not_parser_artifact = ~_parser_artifact_mask(data)

    return data[(is_actual_cash_outflow | is_card_spend) & not_balance_activity & not_excluded_account & not_income & not_parser_artifact]


def _parser_artifact_mask(df: pd.DataFrame) -> pd.Series:
    if "description" not in df.columns:
        return pd.Series(False, index=df.index)
    text = df["description"].fillna("").astype(str).str.upper()
    mask = pd.Series(False, index=df.index)
    for pattern in PARSER_ARTIFACT_PATTERNS:
        mask = mask | text.str.contains(pattern, regex=False)
    return mask


def cash_spend_df(df: pd.DataFrame) -> pd.DataFrame:
    data = cash_outflow_df(df)
    if data.empty:
        return data
    not_transfer = ~data["category"].isin(TRANSFER_CATEGORIES)
    not_investment = ~data["category"].isin(INVESTMENT_CATEGORIES)
    not_transfer_subcategory = ~data["subcategory"].isin(TRANSFER_SUBCATEGORIES)
    return data[not_transfer & not_investment & not_transfer_subcategory]


def cash_transfer_outflow_df(df: pd.DataFrame) -> pd.DataFrame:
    data = cash_outflow_df(df)
    if data.empty:
        return data
    return data[data["category"].isin(TRANSFER_CATEGORIES) | data["subcategory"].isin(TRANSFER_SUBCATEGORIES)]


def cash_investment_outflow_df(df: pd.DataFrame) -> pd.DataFrame:
    data = cash_outflow_df(df)
    if data.empty:
        return data
    return data[data["category"].isin(INVESTMENT_CATEGORIES)]


def retained_earnings(income: float, outflows: float) -> float:
    return round(float(income) - float(outflows), 2)


def lifetime_summary(df: pd.DataFrame) -> dict:
    income = cash_income_df(df)["amount"].sum()
    outflows = cash_outflow_df(df)["amount"].sum()
    retained = retained_earnings(income, outflows)
    savings_rate = retained / income if income else 0
    return {
        "income": round(float(income), 2),
        "outflows": round(float(outflows), 2),
        "retained": retained,
        "savings_rate": savings_rate,
    }


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    data = prepare_transactions(df)
    if data.empty:
        return pd.DataFrame(columns=["month", "income", "outflows", "retained", "savings_rate"])

    income = cash_income_df(data).groupby("month", as_index=False)["amount"].sum().rename(columns={"amount": "income"})
    outflows = cash_outflow_df(data).groupby("month", as_index=False)["amount"].sum().rename(columns={"amount": "outflows"})
    months = pd.DataFrame({"month": sorted(set(income.get("month", [])) | set(outflows.get("month", [])))})

    summary = months.merge(income, on="month", how="left").merge(outflows, on="month", how="left")
    summary[["income", "outflows"]] = summary[["income", "outflows"]].fillna(0.0)
    summary["retained"] = summary["income"] - summary["outflows"]
    summary["savings_rate"] = summary.apply(lambda row: row["retained"] / row["income"] if row["income"] else 0, axis=1)
    return summary.sort_values("month")


def category_month_summary(df: pd.DataFrame) -> pd.DataFrame:
    income = cash_income_df(df).copy()
    outflows = cash_outflow_df(df).copy()

    if income.empty and outflows.empty:
        return pd.DataFrame(columns=["month", "flow_type", "category", "subcategory", "amount"])

    income["flow_type"] = "Income"
    outflows["flow_type"] = "Outflow"
    data = pd.concat([income, outflows], ignore_index=True)
    data["bucket"] = data["category"].str.replace("_", " ").str.title() + " / " + data["subcategory"].str.replace("_", " ").str.title()

    return (
        data.groupby(["month", "flow_type", "category", "subcategory", "bucket"], as_index=False)["amount"]
        .sum()
        .sort_values(["month", "flow_type", "amount"], ascending=[True, True, False])
    )
