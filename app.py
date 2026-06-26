from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.models.categorizer import load_category_rules
from src.models.analytics import category_month_summary, lifetime_summary, monthly_summary, prepare_transactions
from src.parsers.router import parse_folder
from src.utils.sources import import_zip_file, list_database_files, load_sources, save_upload_to_database
from src.visuals.charts import make_category_month_chart, make_monthly_trend_chart
from src.visuals.sankey import (
    build_cash_allocation_links,
    build_income_links,
    build_lifestyle_links,
    build_net_worth_links,
    build_retained_earnings_links,
    make_sankey_figure,
)
from scripts.build_static_dashboard import build_payload, render_dashboard

DATABASE_DIR = Path("data/database")
PROCESSED_DIR = Path("data/processed")
PROCESSED_PATH = PROCESSED_DIR / "transactions.csv"
REPORTING_START_MONTH = "2024-01"
MANUAL_NET_WORTH_OVERRIDES = {"Robinhood Investing": 3500.0}
NET_WORTH_SOURCES = {"schwab_checking", "schwab_brokerage", "schwab_ira_brokerage", "robinhood_investing", "rbc_fund", "fidelity_401k"}
BALANCE_TYPES = {"ending_value"}

st.set_page_config(page_title="Sankey Personal Finance", layout="wide")
st.title("Sankey Personal Finance App")
st.caption("Income streams minus output buckets equals retained earnings. Checking is the cash source of truth; card statements explain spend.")

sources_config = load_sources()
sources = sources_config.get("sources", {})
source_labels = {key: value.get("label", key) for key, value in sources.items()}
label_to_key = {label: key for key, label in source_labels.items()}


def filter_by_month_scope(data: pd.DataFrame, months: list[str], scope: str) -> pd.DataFrame:
    if not months:
        return data.iloc[0:0].copy()
    if scope == "Past 6 months":
        selected_months = set(months[-6:])
    elif scope == "Past 12 months":
        selected_months = set(months[-12:])
    else:
        selected_months = {month for month in months if month >= REPORTING_START_MONTH}
    return data[data["month"].isin(selected_months)].copy()


def account_label(row: pd.Series) -> str:
    labels = {
        "schwab_checking": "Schwab Checking Cash",
        "schwab_brokerage": "Schwab Brokerage",
        "schwab_ira_brokerage": "Schwab IRA",
        "robinhood_investing": "Robinhood Investing",
        "rbc_fund": "RBC Fund",
        "fidelity_401k": "Fidelity 401k",
    }
    source = str(row.get("source") or row.get("source_account") or "")
    return labels.get(source, source.replace("_", " ").title())


def net_worth_data(data: pd.DataFrame, months: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, str | None]:
    balances = data[
        data["transaction_type"].isin(BALANCE_TYPES)
        & data["source"].isin(NET_WORTH_SOURCES)
        & ~data["qc_status"].eq("quarantine")
    ].copy()
    if balances.empty and not MANUAL_NET_WORTH_OVERRIDES:
        return pd.DataFrame(columns=["month", "net_worth"]), pd.DataFrame(columns=["account", "amount", "source"]), None

    latest_month = balances.loc[balances["month"].ne("Unknown"), "month"].max() if not balances.empty else None
    if not latest_month and months:
        latest_month = months[-1]
    if latest_month:
        balances.loc[balances["month"].eq("Unknown"), "month"] = latest_month

    if balances.empty:
        pivot = pd.DataFrame(index=months)
    else:
        balances["account"] = balances.apply(account_label, axis=1)
        pivot = (
            balances.pivot_table(index="month", columns="account", values="amount", aggfunc="sum")
            .sort_index()
        )
        pivot = pivot.reindex(sorted(set(months) | set(pivot.index))).ffill().fillna(0.0)

    if latest_month is None:
        latest_month = str(pivot.index.max()) if not pivot.empty else None
    if latest_month and latest_month not in pivot.index:
        pivot.loc[latest_month] = 0.0
        pivot = pivot.sort_index().ffill().fillna(0.0)

    for account, amount in MANUAL_NET_WORTH_OVERRIDES.items():
        if account not in pivot.columns:
            pivot[account] = 0.0
        if latest_month:
            pivot.loc[latest_month, account] = amount

    if pivot.empty:
        return pd.DataFrame(columns=["month", "net_worth"]), pd.DataFrame(columns=["account", "amount", "source"]), latest_month

    trend = pivot.sum(axis=1).reset_index()
    trend.columns = ["month", "net_worth"]
    latest_balances = (
        pivot.loc[latest_month]
        .reset_index()
        .rename(columns={"index": "account", latest_month: "amount"})
        .sort_values("amount", ascending=False)
    )
    latest_balances = latest_balances[latest_balances["amount"] > 0].copy()
    latest_balances["source"] = latest_balances["account"].apply(
        lambda account: "manual override" if account in MANUAL_NET_WORTH_OVERRIDES else "statement ending balance"
    )
    return trend, latest_balances, latest_month

with st.sidebar:
    st.header("Database")
    st.write("Upload statements into the local app database, then parse the database.")

    with st.expander("Bulk import folder zip", expanded=True):
        zip_file = st.file_uploader("Upload database zip", type=["zip"], accept_multiple_files=False)
        if st.button("Import zip"):
            if zip_file is None:
                st.warning("Choose a zip file first.")
            else:
                imported_count = import_zip_file(zip_file, DATABASE_DIR)
                st.success(f"Imported {imported_count} new database file(s).")

    with st.expander("Monthly file upload", expanded=True):
        selected_label = st.selectbox("Source", list(label_to_key.keys()))
        selected_source_key = label_to_key[selected_label]
        selected_source = sources[selected_source_key]
        uploaded_files = st.file_uploader("Upload files", type=["pdf", "xlsx", "csv"], accept_multiple_files=True)

        if st.button("Save uploaded files"):
            if not uploaded_files:
                st.warning("Choose at least one file first.")
            else:
                saved_paths = []
                accepted_extensions = set(selected_source.get("accepted_extensions", []))
                for uploaded_file in uploaded_files:
                    suffix = Path(uploaded_file.name).suffix.lower()
                    if accepted_extensions and suffix not in accepted_extensions:
                        st.warning(f"Skipped {uploaded_file.name}: {suffix} is not allowed for {selected_label}.")
                        continue
                    saved_paths.append(save_upload_to_database(uploaded_file, selected_source_key, selected_source))
                if saved_paths:
                    st.success(f"Saved {len(saved_paths)} file(s) to {selected_source['storage_path']}.")

    parse_clicked = st.button("Parse database")

if parse_clicked:
    transactions = parse_folder(DATABASE_DIR)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(transactions)
    df.to_csv(PROCESSED_PATH, index=False)
    st.success(f"Parsed {len(df)} transactions from the database.")

if PROCESSED_PATH.exists():
    raw_df = pd.read_csv(PROCESSED_PATH)
else:
    raw_df = pd.DataFrame()

database_files = pd.DataFrame(list_database_files(DATABASE_DIR))

if not database_files.empty:
    with st.expander("Database files", expanded=False):
        st.dataframe(database_files, width="stretch")

if raw_df.empty:
    st.info("No processed data yet. Upload files, then click Parse database.")
    st.stop()

df = prepare_transactions(raw_df)
lifetime = lifetime_summary(df)
monthly = monthly_summary(df)
category_month = category_month_summary(df)
valid_months = [m for m in monthly["month"].tolist() if m != "Unknown"]
month_options = ["All"] + valid_months

tabs = st.tabs([
    "Net Worth",
    "Overview",
    "Monthly",
    "Static Dashboard",
    "Transaction Review",
])

with tabs[0]:
    net_worth_trend, latest_balances, latest_balance_month = net_worth_data(df, valid_months)
    latest_net_worth = latest_balances["amount"].sum() if not latest_balances.empty else 0.0
    parsed_total = latest_balances[latest_balances["source"].eq("statement ending balance")]["amount"].sum() if not latest_balances.empty else 0.0

    nw_cols = st.columns(3)
    nw_cols[0].metric("Net worth", f"${latest_net_worth:,.2f}")
    nw_cols[1].metric("Statement balances", f"${parsed_total:,.2f}")
    nw_cols[2].metric("Balance month", latest_balance_month or "Unknown")

    st.plotly_chart(make_sankey_figure(build_net_worth_links(latest_balances), "Net worth by account"), width="stretch")

    if not net_worth_trend.empty:
        import plotly.express as px

        net_worth_trend = net_worth_trend[net_worth_trend["month"] >= "2024-11"]
        trend_fig = px.line(
            net_worth_trend,
            x="month",
            y="net_worth",
            markers=True,
            title="Net worth trend",
            labels={"net_worth": "Net worth", "month": "Month"},
        )
        st.plotly_chart(trend_fig, width="stretch")

with tabs[1]:
    overview_scope = st.segmented_control(
        "Overview scope",
        ["Reporting window", "Past 12 months", "Past 6 months"],
        default="Reporting window",
    )
    overview_df = filter_by_month_scope(df, valid_months, overview_scope)
    overview_summary = lifetime_summary(overview_df)

    overview_cols = st.columns(4)
    overview_cols[0].metric("Income", f"${overview_summary['income']:,.2f}")
    overview_cols[1].metric("Outflows", f"${overview_summary['outflows']:,.2f}")
    overview_cols[2].metric("Retained", f"${overview_summary['retained']:,.2f}")
    overview_cols[3].metric("Savings rate", f"{overview_summary['savings_rate']:.1%}")

    overview_monthly = monthly_summary(overview_df)
    if not overview_monthly.empty:
        st.plotly_chart(make_monthly_trend_chart(overview_monthly), width="stretch")

    total_cash_links = build_cash_allocation_links(overview_df)
    st.plotly_chart(make_sankey_figure(total_cash_links, "TOTAL CASH: income to spend, transfers, investments, and retained cash"), width="stretch")

    income_panel, spend_panel = st.columns([1, 2])
    income_links = build_income_links(overview_df)
    spend_links = build_lifestyle_links(overview_df)

    with income_panel:
        st.plotly_chart(make_sankey_figure(income_links, "All income"), width="stretch")

    with spend_panel:
        st.plotly_chart(make_sankey_figure(spend_links, "All spend"), width="stretch")

    with st.expander("Overview data", expanded=False):
        st.subheader("Total cash links")
        st.dataframe(total_cash_links, width="stretch", hide_index=True)
        st.subheader("Income links")
        st.dataframe(income_links, width="stretch", hide_index=True)
        st.subheader("Spend links")
        st.dataframe(spend_links, width="stretch", hide_index=True)

with tabs[2]:
    if not valid_months:
        st.info("No monthly data found yet.")
        st.stop()

    month_for_sankey = st.selectbox("Month", valid_months, index=len(valid_months) - 1)
    month_summary = monthly[monthly["month"] == month_for_sankey].iloc[0].to_dict()
    month_cols = st.columns(4)
    month_cols[0].metric("Income", f"${month_summary['income']:,.2f}")
    month_cols[1].metric("Outflows", f"${month_summary['outflows']:,.2f}")
    month_cols[2].metric("Retained", f"${month_summary['retained']:,.2f}")
    month_cols[3].metric("Savings rate", f"{month_summary['savings_rate']:.1%}")

    links = build_retained_earnings_links(df, month_for_sankey)
    st.plotly_chart(make_sankey_figure(links, f"Monthly income streams minus output buckets plus retained earnings: {month_for_sankey}"), width="stretch")

    if category_month.empty:
        st.info("No categorized income or outflows found yet.")
    else:
        filtered = category_month[
            category_month["month"].eq(month_for_sankey)
            & category_month["flow_type"].eq("Outflow")
        ]
        st.plotly_chart(make_category_month_chart(filtered), width="stretch")
        st.dataframe(filtered, width="stretch")

    st.plotly_chart(make_monthly_trend_chart(monthly), width="stretch")
    st.dataframe(monthly[monthly["month"] != "Unknown"], width="stretch")

with tabs[3]:
    st.subheader("Static Dashboard")
    st.write("Create the same standalone HTML/CSS dashboard generated by scripts/build_static_dashboard.py.")
    html_package = render_dashboard(build_payload())
    st.download_button(
        "Download static dashboard HTML",
        html_package.encode("utf-8"),
        file_name="jwm-finances.html",
        mime="text/html",
    )

with tabs[4]:
    st.subheader("Transaction review")
    rules = load_category_rules()
    category_options = sorted(set((rules.get("categories") or {}).keys()) | {"uncategorized"})
    subcategory_options = sorted({
        subcategory
        for subgroups in (rules.get("categories") or {}).values()
        for subcategory in (subgroups or {}).keys()
    } | {"uncategorized"})
    review_cols = [
        col
        for col in ["date", "source", "description", "amount", "direction", "category", "subcategory", "transaction_type"]
        if col in df.columns
    ]
    review = df[review_cols].copy()
    edited = st.data_editor(
        review,
        width="stretch",
        hide_index=False,
        column_config={
            "category": st.column_config.SelectboxColumn("category", options=category_options),
            "subcategory": st.column_config.SelectboxColumn("subcategory", options=subcategory_options),
        },
        disabled=[col for col in review.columns if col not in {"category", "subcategory"}],
    )
    if st.button("Save category edits"):
        updated = raw_df.copy()
        for col in ["category", "subcategory"]:
            if col not in updated.columns:
                updated[col] = "uncategorized"
            updated.loc[edited.index, col] = edited[col]
        updated.to_csv(PROCESSED_PATH, index=False)
        st.success("Saved category edits to data/processed/transactions.csv.")
        st.rerun()

    csv = raw_df.to_csv(index=False).encode("utf-8")
    st.download_button("Download transactions CSV", csv, file_name="transactions.csv", mime="text/csv")
