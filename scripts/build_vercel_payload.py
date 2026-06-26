from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.models.analytics import (
    cash_income_df,
    cash_investment_outflow_df,
    cash_outflow_df,
    cash_spend_df,
    cash_transfer_outflow_df,
    category_month_summary,
    lifetime_summary,
    monthly_summary,
    prepare_transactions,
)
from src.services.analytics import get_transactions


DB_PATH = Path("data/finance.db")
CASH_REPORTING_START = "2024-01"
CASH_REPORTING_END = "2026-05"
CASH_SOURCES = {"schwab_checking", "amex", "prime_visa", "robinhood_gold_card"}
INVESTMENT_SOURCES = {"schwab_brokerage", "schwab_ira_brokerage", "robinhood_investing", "rbc_fund", "fidelity_401k"}
BALANCE_TYPES = {"ending_value"}
MANUAL_NET_WORTH_OVERRIDES = {"Robinhood Investing": 3500.0}
ACCOUNT_LABELS = {
    "schwab_checking": "Schwab Checking Cash",
    "schwab_brokerage": "Schwab Brokerage",
    "schwab_ira_brokerage": "Schwab IRA",
    "robinhood_investing": "Robinhood Investing",
    "rbc_fund": "RBC Fund",
    "fidelity_401k": "Fidelity 401k",
}


def _records(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col] = out[col].astype(str)
    return json.loads(out.to_json(orient="records"))


def _money(value: float) -> float:
    return round(float(value or 0.0), 2)


def _label(value: str) -> str:
    return str(value).replace("_", " ").title()


def _add_flow(flows: list[dict], source: str, target: str, value: float) -> None:
    if value and value > 0:
        flows.append({"source": source, "target": target, "value": _money(value)})


def _build_cash_allocation_links(df: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    income = cash_income_df(df)
    spend = cash_spend_df(df)
    investments = cash_investment_outflow_df(df)
    transfers = cash_transfer_outflow_df(df)

    total_income = income["amount"].sum()
    total_spend = spend["amount"].sum()
    total_investments = investments["amount"].sum()
    total_transfers = transfers["amount"].sum()
    retained = total_income - total_spend - total_investments - total_transfers

    for subcategory, group in income.groupby("subcategory"):
        _add_flow(flows, _label(subcategory), "Available Cash", group["amount"].sum())

    if retained < 0:
        _add_flow(flows, "Prior Cash Used", "Available Cash", abs(retained))

    _add_flow(flows, "Available Cash", "Total Spend", total_spend)
    _add_flow(flows, "Available Cash", "Investments / Savings", total_investments)
    _add_flow(flows, "Available Cash", "Transfers", total_transfers)
    if retained >= 0:
        _add_flow(flows, "Available Cash", "Retained Earnings", retained)

    return pd.DataFrame(flows)


def _build_total_spend_links(df: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    spend = cash_spend_df(df)
    for subcategory, group in spend.groupby("subcategory"):
        _add_flow(flows, "Total Spend", _label(subcategory), group["amount"].sum())
    return pd.DataFrame(flows)


def _account_label(row: pd.Series) -> str:
    source_account = str(row.get("source_account") or row.get("account_display_name") or row.get("source") or "unknown")
    return ACCOUNT_LABELS.get(source_account, source_account.replace("_", " ").title())


def _net_worth_payload(df: pd.DataFrame, months: list[str]) -> dict:
    data = df.copy()
    month = data.get("month", pd.Series("Unknown", index=data.index)).fillna("Unknown").astype(str)
    for fallback_col in ["original_month", "statement_month"]:
        if fallback_col in data.columns:
            fallback = data[fallback_col].fillna("").astype(str)
            missing_month = month.isin(["", "Unknown", "NaT", "nan", "None"])
            month = month.mask(missing_month & fallback.ne(""), fallback.str[:7])
    data["month"] = month

    data = data[
        data["transaction_type"].isin(BALANCE_TYPES)
        & data["source"].isin(INVESTMENT_SOURCES | {"schwab_checking"})
        & ~data["qc_status"].eq("quarantine")
    ].copy()
    if data.empty:
        return {"series": [], "balancesByMonth": {}, "latestMonth": None}

    known_months = data.loc[data["month"].notna() & data["month"].ne("Unknown"), "month"]
    latest_known_month = str(known_months.max()) if not known_months.empty else (months[-1] if months else None)
    if latest_known_month:
        data.loc[data["month"].isna() | data["month"].eq("Unknown"), "month"] = latest_known_month

    data["account"] = data.apply(_account_label, axis=1)
    balances = data.groupby(["month", "account", "source"], as_index=False)["amount"].sum().sort_values(["month", "account"])
    pivot = balances.pivot_table(index="month", columns="account", values="amount", aggfunc="sum").sort_index()
    full_index = sorted(set(pivot.index.tolist()) | set(months))
    pivot = pivot.reindex(full_index).ffill().fillna(0.0)
    pivot = pivot[pivot.index >= "2022-01"]

    latest_month = str(pivot.index.max()) if not pivot.empty else None
    if latest_month:
        for account, amount in MANUAL_NET_WORTH_OVERRIDES.items():
            if account not in pivot.columns:
                pivot[account] = 0.0
            pivot.loc[latest_month, account] = amount

    totals = pivot.sum(axis=1).reset_index()
    totals.columns = ["month", "netWorth"]
    balances_by_month = {}
    for month_value, row in pivot.iterrows():
        balances_by_month[str(month_value)] = [
            {"account": str(account), "amount": _money(amount)}
            for account, amount in row.sort_values(ascending=False).items()
            if amount and amount > 0
        ]

    return {
        "series": [{"month": str(row["month"]), "netWorth": _money(row["netWorth"])} for _, row in totals.iterrows()],
        "balancesByMonth": balances_by_month,
        "latestMonth": latest_month,
    }


def _view_payload(df: pd.DataFrame) -> dict:
    summary = lifetime_summary(df)
    spend = cash_spend_df(df)
    investments = cash_investment_outflow_df(df)
    transfers = cash_transfer_outflow_df(df)
    income = cash_income_df(df)
    outflows = cash_outflow_df(df)

    allocation = _build_cash_allocation_links(df)
    spend_links = _build_total_spend_links(df)
    spend_rows = spend_links.rename(columns={"target": "bucket", "value": "amount"})
    if not spend_rows.empty:
        spend_rows = spend_rows[["bucket", "amount"]].sort_values("amount", ascending=False)

    return {
        "summary": {
            "transactions": int(len(df)),
            "inflows": _money(summary["income"]),
            "outflows": _money(summary["outflows"]),
            "retained": _money(summary["retained"]),
            "savingsRate": round(float(summary["savings_rate"] or 0.0), 4),
            "totalSpend": _money(spend["amount"].sum()),
            "investments": _money(investments["amount"].sum()),
            "transfers": _money(transfers["amount"].sum()),
            "cashInRows": int(len(income)),
            "cashOutRows": int(len(outflows)),
        },
        "allocationLinks": _records(allocation),
        "spendLinks": _records(spend_links),
        "spendBreakdown": _records(spend_rows),
    }


def build_payload() -> dict:
    df_all = prepare_transactions(get_transactions(db_path=DB_PATH))
    cash_df = df_all[
        df_all["dashboard_include"].astype(bool)
        & df_all["source"].isin(CASH_SOURCES)
        & ~df_all["direction"].eq("balance")
    ].copy()
    cash_df = cash_df[(cash_df["month"] >= CASH_REPORTING_START) & (cash_df["month"] <= CASH_REPORTING_END)]
    months = sorted(cash_df["month"].dropna().unique().tolist())

    views = {"All": _view_payload(cash_df)}
    for month in months:
        views[month] = _view_payload(cash_df[cash_df["month"].eq(month)])

    monthly = monthly_summary(cash_df)
    spend_by_month = (
        cash_spend_df(cash_df)
        .groupby("month", as_index=False)["amount"]
        .sum()
        .rename(columns={"amount": "totalSpend"})
    )
    monthly = monthly.merge(spend_by_month, on="month", how="left").fillna({"totalSpend": 0.0})
    monthly = monthly[monthly["month"].ne("Unknown")].copy().sort_values("month")

    category_month = category_month_summary(cash_df)
    category_month = category_month[category_month["flow_type"].eq("Outflow")].copy()
    category_month = category_month.sort_values(["month", "amount"], ascending=[True, False])

    net_worth = _net_worth_payload(df_all, months)
    latest_nw = 0.0
    if net_worth["latestMonth"]:
        latest_nw = sum(row["amount"] for row in net_worth["balancesByMonth"].get(net_worth["latestMonth"], []))

    return {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "period": {"start": CASH_REPORTING_START, "end": CASH_REPORTING_END},
        "months": months,
        "views": views,
        "monthly": [
            {
                "month": str(row["month"]),
                "inflows": _money(row["income"]),
                "outflows": _money(row["outflows"]),
                "retained": _money(row["retained"]),
                "totalSpend": _money(row["totalSpend"]),
                "savingsRate": round(float(row["savings_rate"] or 0.0), 4),
            }
            for _, row in monthly.iterrows()
        ],
        "categoryMonth": _records(category_month[["month", "bucket", "amount"]]),
        "netWorth": net_worth,
        "files": 135,
        "latestNetWorth": _money(latest_nw),
        "notes": [
            "Cash flow uses Schwab Checking plus Amex, Prime Visa, and Robinhood Gold Card activity from Jan 2024 through May 2026.",
            "Credit card payments are transfers; card purchases explain the underlying spend.",
            "Net worth uses the latest statement ending balance per account, including Schwab Checking Cash. Unknown-month balance rows are included in the latest snapshot only.",
            "Robinhood Investing activity has no true ending-balance row in the imported files, so net worth includes a temporary $3,500 manual override.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Vercel finance dashboard payload.")
    parser.add_argument(
        "--output",
        default="vercel-finance-dashboard/public/finance-payload.json",
        help="Where to write the generated JSON payload.",
    )
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(build_payload(), indent=2), encoding="utf-8")
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()
