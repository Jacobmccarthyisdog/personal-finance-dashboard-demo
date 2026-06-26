from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.models.analytics import (
    cash_income_df,
    cash_investment_outflow_df,
    cash_outflow_df,
    cash_spend_df,
    cash_transfer_outflow_df,
    retained_earnings,
)


def _add_flow(flows: list[dict], source: str, target: str, value: float):
    if value and value > 0:
        flows.append({"source": source, "target": target, "value": round(float(value), 2)})


def _label(value: str) -> str:
    return str(value).replace("_", " ").title()


def build_retained_earnings_links(df: pd.DataFrame, month: str | None = None) -> pd.DataFrame:
    data = df.copy()
    if month and month != "All":
        data = data[data["month"] == month]

    flows: list[dict] = []
    income = cash_income_df(data)
    outflows = cash_outflow_df(data)

    for subcategory, group in income.groupby("subcategory"):
        _add_flow(flows, _label(subcategory), "Total Income", group["amount"].sum())

    total_income = income["amount"].sum()
    total_outflows = outflows["amount"].sum()
    retained = retained_earnings(total_income, total_outflows)

    _add_flow(flows, "Total Income", "Available Cash", total_income)

    for subcategory, group in outflows.groupby("subcategory"):
        _add_flow(flows, "Available Cash", _label(subcategory), group["amount"].sum())

    if retained >= 0:
        _add_flow(flows, "Available Cash", "Retained Earnings", retained)
    else:
        _add_flow(flows, "Shortfall", "Available Cash", abs(retained))

    return pd.DataFrame(flows)


def build_cash_flow_links(df: pd.DataFrame) -> pd.DataFrame:
    return build_retained_earnings_links(df)


def build_cash_allocation_links(df: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    income = cash_income_df(df)
    spend = cash_spend_df(df)
    investments = cash_investment_outflow_df(df)
    transfers = cash_transfer_outflow_df(df)

    total_income = income["amount"].sum()
    total_spend = spend["amount"].sum()
    total_investments = investments["amount"].sum()
    total_transfers = transfers["amount"].sum()
    total_outflows = total_spend + total_investments + total_transfers
    retained = retained_earnings(total_income, total_outflows)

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


def build_total_spend_links(df: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    spend = cash_spend_df(df)
    for subcategory, group in spend.groupby("subcategory"):
        _add_flow(flows, "Total Spend", _label(subcategory), group["amount"].sum())
    return pd.DataFrame(flows)


def build_income_links(df: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    income = cash_income_df(df)
    for subcategory, group in income.groupby("subcategory"):
        _add_flow(flows, _label(subcategory), "Total Income", group["amount"].sum())
    return pd.DataFrame(flows)


def build_lifestyle_links(df: pd.DataFrame) -> pd.DataFrame:
    return build_total_spend_links(df)


def build_net_worth_links(balances: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    if balances.empty:
        return pd.DataFrame(flows)
    for _, row in balances.iterrows():
        _add_flow(flows, "Net Worth", str(row["account"]), row["amount"])
    return pd.DataFrame(flows)


def build_brokerage_links(df: pd.DataFrame) -> pd.DataFrame:
    flows: list[dict] = []
    brokerage = df[df["account_kind"].isin(["brokerage", "retirement", "investment"])]

    lookup = brokerage.groupby("transaction_type")["amount"].sum().to_dict()
    beginning = lookup.get("beginning_value", 0)
    deposits = lookup.get("deposits", 0) + lookup.get("employee_contributions", 0) + lookup.get("employer_contributions", 0)
    dividends = lookup.get("dividends_interest", 0) + lookup.get("taxable_income", 0)
    market_change = lookup.get("market_change", 0)
    withdrawals = lookup.get("withdrawals", 0)
    fees = lookup.get("fees", 0) + lookup.get("expenses", 0)
    ending = lookup.get("ending_value", 0)

    _add_flow(flows, "Beginning Investment Value", "Investment Accounts", beginning)
    _add_flow(flows, "Contributions", "Investment Accounts", deposits)
    _add_flow(flows, "Dividends & Interest", "Investment Accounts", dividends)
    _add_flow(flows, "Market Appreciation", "Investment Accounts", market_change)
    _add_flow(flows, "Investment Accounts", "Withdrawals", withdrawals)
    _add_flow(flows, "Investment Accounts", "Fees / Expenses", fees)
    _add_flow(flows, "Investment Accounts", "Ending Investment Value", ending)

    return pd.DataFrame(flows)


def make_sankey_figure(links: pd.DataFrame, title: str):
    if links.empty:
        fig = go.Figure()
        fig.update_layout(title=title)
        return fig

    labels = pd.unique(links[["source", "target"]].values.ravel("K")).tolist()
    label_to_index = {label: idx for idx, label in enumerate(labels)}

    fig = go.Figure(data=[go.Sankey(
        node={"label": labels, "pad": 18, "thickness": 18},
        link={
            "source": links["source"].map(label_to_index),
            "target": links["target"].map(label_to_index),
            "value": links["value"],
        },
    )])
    fig.update_layout(title=title, font_size=12)
    return fig
