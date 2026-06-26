from __future__ import annotations

import pandas as pd
import plotly.express as px


def make_category_month_chart(category_month: pd.DataFrame):
    chart = px.bar(
        category_month,
        x="month",
        y="amount",
        color="bucket",
        title="Categorized outflows by month",
        labels={"amount": "Amount", "month": "Month", "bucket": "Bucket"},
    )
    chart.update_layout(height=520)
    return chart


def make_monthly_trend_chart(monthly: pd.DataFrame):
    trend = monthly[monthly["month"] != "Unknown"].copy()
    long_trend = trend.melt(
        id_vars="month",
        value_vars=["income", "outflows", "retained"],
        var_name="metric",
        value_name="amount",
    )
    return px.line(
        long_trend,
        x="month",
        y="amount",
        color="metric",
        markers=True,
        title="Monthly income, outflows, and retained earnings",
        labels={"amount": "Amount", "month": "Month", "metric": "Metric"},
    )
