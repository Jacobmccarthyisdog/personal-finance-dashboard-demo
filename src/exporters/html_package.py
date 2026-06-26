from __future__ import annotations

from datetime import datetime
from html import escape

import pandas as pd
import plotly.io as pio

from src.models.analytics import category_month_summary, lifetime_summary, monthly_summary, prepare_transactions
from src.visuals.charts import make_category_month_chart, make_monthly_trend_chart
from src.visuals.sankey import build_brokerage_links, build_lifestyle_links, build_retained_earnings_links, make_sankey_figure


PACKAGE_CSS = """
:root {
  color-scheme: light;
  --ink: #19202a;
  --muted: #647084;
  --line: #dbe2ea;
  --panel: #ffffff;
  --wash: #f4f7fa;
  --accent: #0f766e;
  --accent-soft: #d8f3ee;
  --income: #0e7490;
  --outflow: #be5b1d;
  --retained: #15803d;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  color: var(--ink);
  background: var(--wash);
}

.page {
  width: min(1180px, calc(100% - 32px));
  margin: 0 auto;
  padding: 36px 0 52px;
}

.masthead {
  display: grid;
  gap: 12px;
  padding: 28px 0 22px;
  border-bottom: 1px solid var(--line);
}

.eyebrow {
  margin: 0;
  color: var(--accent);
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

h1,
h2 {
  margin: 0;
  letter-spacing: 0;
}

h1 {
  max-width: 900px;
  font-size: clamp(2.15rem, 5vw, 4.6rem);
  line-height: 0.98;
}

h2 {
  font-size: 1.2rem;
}

.lede {
  max-width: 820px;
  margin: 0;
  color: var(--muted);
  font-size: 1.05rem;
  line-height: 1.55;
}

.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  color: var(--muted);
  font-size: 0.9rem;
}

.pill {
  padding: 7px 10px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #fff;
}

.section {
  margin-top: 26px;
}

.metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.metric {
  min-height: 112px;
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
}

.metric .label {
  color: var(--muted);
  font-size: 0.82rem;
  font-weight: 700;
  text-transform: uppercase;
}

.metric .value {
  margin-top: 12px;
  font-size: clamp(1.35rem, 3vw, 2.1rem);
  font-weight: 800;
}

.metric.income {
  border-top: 4px solid var(--income);
}

.metric.outflow {
  border-top: 4px solid var(--outflow);
}

.metric.retained {
  border-top: 4px solid var(--retained);
}

.metric.rate {
  border-top: 4px solid var(--accent);
}

.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.panel {
  min-width: 0;
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
}

.wide {
  grid-column: 1 / -1;
}

.plot {
  width: 100%;
  min-height: 420px;
}

.table-wrap {
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
}

table.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}

.data-table th,
.data-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  white-space: nowrap;
}

.data-table th {
  color: var(--muted);
  background: #f8fafc;
  font-size: 0.78rem;
  text-transform: uppercase;
}

.note {
  color: var(--muted);
  font-size: 0.88rem;
  line-height: 1.5;
}

@media (max-width: 860px) {
  .metrics,
  .grid {
    grid-template-columns: 1fr;
  }

  .page {
    width: min(100% - 22px, 1180px);
    padding-top: 18px;
  }
}
"""


def build_shareable_html_package(
    df: pd.DataFrame,
    *,
    selected_month: str = "All",
    include_transactions: bool = False,
    generated_at: datetime | None = None,
) -> str:
    data = prepare_transactions(df)
    if data.empty:
        raise ValueError("Cannot package an empty transaction dataset.")

    generated_at = generated_at or datetime.now()
    valid_months = [month for month in monthly_summary(data)["month"].tolist() if month != "Unknown"]
    package_month = selected_month if selected_month != "All" else "All periods"
    scoped = data if selected_month == "All" else data[data["month"] == selected_month]
    summary = lifetime_summary(scoped)
    monthly = monthly_summary(data)
    category_month = category_month_summary(data)

    charts = [
        _plot_html(
            make_sankey_figure(build_retained_earnings_links(data), "Lifetime income streams minus output buckets plus retained earnings"),
            include_plotlyjs=True,
        ),
        _plot_html(
            make_sankey_figure(build_retained_earnings_links(data, selected_month), f"Cash flow Sankey: {package_month}"),
            include_plotlyjs=False,
        ),
        _plot_html(make_monthly_trend_chart(monthly), include_plotlyjs=False),
        _plot_html(make_category_month_chart(category_month), include_plotlyjs=False) if not category_month.empty else _empty_state("No categorized income or outflows found."),
        _plot_html(make_sankey_figure(build_lifestyle_links(data), "All spend by category"), include_plotlyjs=False),
        _plot_html(make_sankey_figure(build_brokerage_links(data), "Investment and retirement account movement"), include_plotlyjs=False),
    ]

    tables = {
        "Monthly Summary": _table_html(_format_money_table(monthly[monthly["month"] != "Unknown"].copy(), ["income", "outflows", "retained"])),
        "Category By Month": _table_html(_format_money_table(category_month.copy(), ["amount"])) if not category_month.empty else _empty_state("No category table available."),
    }
    transaction_section = ""
    if include_transactions:
        review_cols = [
            col
            for col in ["date", "source_account", "description", "direction", "category", "subcategory", "transaction_type", "amount"]
            if col in data.columns
        ]
        transactions = data[review_cols].copy().sort_values("date", ascending=False)
        transaction_section = f"""
        <section class="section">
          <div class="panel wide">
            <h2>Transaction Detail</h2>
            <p class="note">Included because transaction detail was enabled when this package was generated.</p>
            {_table_html(_format_money_table(transactions, ["amount"]))}
          </div>
        </section>
        """

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sankey Personal Finance Package</title>
  <style>{PACKAGE_CSS}</style>
</head>
<body>
  <main class="page">
    <header class="masthead">
      <p class="eyebrow">Shareable finance package</p>
      <h1>Sankey Personal Finance</h1>
      <p class="lede">A static snapshot of income, outflows, retained earnings, lifestyle spend, and investment movement generated from the processed local dashboard data.</p>
      <div class="meta">
        <span class="pill">Period: {escape(package_month)}</span>
        <span class="pill">Transactions: {len(scoped):,}</span>
        <span class="pill">Months: {len(valid_months):,}</span>
        <span class="pill">Generated: {escape(generated_at.strftime("%Y-%m-%d %I:%M %p"))}</span>
      </div>
    </header>

    <section class="section metrics">
      {_metric("Income", _money(summary["income"]), "income")}
      {_metric("Outflows", _money(summary["outflows"]), "outflow")}
      {_metric("Retained Earnings", _money(summary["retained"]), "retained")}
      {_metric("Savings Rate", f"{summary['savings_rate']:.1%}", "rate")}
    </section>

    <section class="section grid">
      <div class="panel wide">
        <h2>Lifetime Flow</h2>
        {charts[0]}
      </div>
      <div class="panel wide">
        <h2>Selected Period Flow</h2>
        {charts[1]}
      </div>
      <div class="panel wide">
        <h2>Monthly Trend</h2>
        {charts[2]}
      </div>
      <div class="panel wide">
        <h2>Categories By Month</h2>
        {charts[3]}
      </div>
      <div class="panel">
        <h2>All Spend</h2>
        {charts[4]}
      </div>
      <div class="panel">
        <h2>Investment Movement</h2>
        {charts[5]}
      </div>
    </section>

    <section class="section grid">
      <div class="panel">
        <h2>Monthly Summary</h2>
        {tables["Monthly Summary"]}
      </div>
      <div class="panel">
        <h2>Category Summary</h2>
        {tables["Category By Month"]}
      </div>
    </section>

    {transaction_section}
  </main>
</body>
</html>
"""


def package_file_name(selected_month: str = "All") -> str:
    suffix = "all-periods" if selected_month == "All" else selected_month.lower()
    suffix = suffix.replace(" ", "-").replace("/", "-")
    return f"sankey-finance-package-{suffix}.html"


def _plot_html(fig, *, include_plotlyjs: bool) -> str:
    include_js: bool | str = True if include_plotlyjs else False
    return pio.to_html(fig, include_plotlyjs=include_js, full_html=False, config={"displayModeBar": False}, div_id=None)


def _metric(label: str, value: str, class_name: str) -> str:
    return f"""
      <div class="metric {escape(class_name)}">
        <div class="label">{escape(label)}</div>
        <div class="value">{escape(value)}</div>
      </div>
    """


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(float(value)):,.2f}"


def _format_money_table(df: pd.DataFrame, money_cols: list[str]) -> pd.DataFrame:
    formatted = df.copy()
    for col in money_cols:
        if col in formatted.columns:
            formatted[col] = formatted[col].apply(_money)
    if "savings_rate" in formatted.columns:
        formatted["savings_rate"] = formatted["savings_rate"].apply(lambda value: f"{float(value):.1%}")
    if "date" in formatted.columns:
        formatted["date"] = pd.to_datetime(formatted["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return formatted


def _table_html(df: pd.DataFrame) -> str:
    if df.empty:
        return _empty_state("No rows available.")
    return f"""<div class="table-wrap">{df.to_html(index=False, classes="data-table", border=0, escape=True)}</div>"""


def _empty_state(message: str) -> str:
    return f"""<p class="note">{escape(message)}</p>"""
