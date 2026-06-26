from __future__ import annotations

from html import escape
from datetime import datetime
import json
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
from src.visuals.sankey import build_cash_allocation_links, build_total_spend_links


DB_PATH = Path("data/finance.db")
OUTPUT_PATH = Path("site/index.html")
EXTRA_OUTPUT_PATHS = [Path("site/jwm-finances.html")]
CASH_REPORTING_START = "2024-01"
CASH_REPORTING_END = "2026-05"
CASH_SOURCES = {"schwab_checking", "amex", "prime_visa", "robinhood_gold_card"}
INVESTMENT_SOURCES = {"schwab_brokerage", "schwab_ira_brokerage", "robinhood_investing", "rbc_fund", "fidelity_401k"}
BALANCE_TYPES = {"ending_value"}
MANUAL_NET_WORTH_OVERRIDES = {"Robinhood Investing": 3500.0}

CHART_COLORS = ["#c96442", "#69755f", "#dca66f", "#8a8177", "#a45132", "#2a2824", "#b68b69", "#54606d"]
PALETTE = {
    "inflows": "#8a8177",
    "outflows": "#a45132",
    "spend": "#c96442",
    "investments": "#dca66f",
    "transfers": "#54606d",
    "retained": "#69755f",
    "netWorth": "#171412",
    "priorCash": "#b68b69",
    "available": "#d6c5b2",
    "neutral": "#d8d0c4",
}
NODE_COLORS = {
    "Inflows": PALETTE["inflows"],
    "Available Cash": PALETTE["available"],
    "Prior Cash Used": PALETTE["priorCash"],
    "Total Spend": PALETTE["spend"],
    "Investments / Savings": PALETTE["investments"],
    "Transfers": PALETTE["transfers"],
    "Retained Earnings": PALETTE["retained"],
}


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
    balances = (
        data.groupby(["month", "account", "source"], as_index=False)["amount"]
        .sum()
        .sort_values(["month", "account"])
    )
    pivot = balances.pivot_table(index="month", columns="account", values="amount", aggfunc="sum").sort_index()
    full_index = sorted(set(pivot.index.tolist()) | set(months))
    pivot = pivot.reindex(full_index).ffill().fillna(0.0)
    pivot = pivot[pivot.index >= "2022-01"]
    totals = pivot.sum(axis=1).reset_index()
    totals.columns = ["month", "netWorth"]

    balances_by_month: dict[str, list[dict]] = {}
    for month_value, row in pivot.iterrows():
        month_balances = [
            {"account": str(account), "amount": _money(amount)}
            for account, amount in row.sort_values(ascending=False).items()
            if amount and amount > 0
        ]
        balances_by_month[str(month_value)] = month_balances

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
        month_balances = [
            {"account": str(account), "amount": _money(amount)}
            for account, amount in row.sort_values(ascending=False).items()
            if amount and amount > 0
        ]
        balances_by_month[str(month_value)] = month_balances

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

    allocation = build_cash_allocation_links(df)
    spend_links = build_total_spend_links(df)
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
    monthly = monthly[monthly["month"].ne("Unknown")].copy()
    monthly = monthly.sort_values("month")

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


def _html(value: object) -> str:
    return escape(str(value), quote=False)


def _attr(value: object) -> str:
    return escape(str(value), quote=True)


def _fmt_currency(value: float, decimals: int = 0) -> str:
    return f"${float(value or 0):,.{decimals}f}"


def _fmt_percent(value: float) -> str:
    return f"{float(value or 0) * 100:.1f}%"


def _month_name(value: str | None) -> str:
    if not value:
        return "Unknown"
    if value == "All":
        return "All months"
    year, month = value.split("-")
    return datetime(int(year), int(month), 1).strftime("%b %Y")


def _color_for_label(label: object, fallback_index: int = 0) -> str:
    key = str(label or "").lower()
    if "inflow" in key or "payroll" in key:
        return PALETTE["inflows"]
    if "outflow" in key:
        return PALETTE["outflows"]
    if "spend" in key or "restaurant" in key or "rent" in key:
        return PALETTE["spend"]
    if "investment" in key or "saving" in key:
        return PALETTE["investments"]
    if "transfer" in key or "p2p" in key or "venmo" in key:
        return PALETTE["transfers"]
    if "retained" in key:
        return PALETTE["retained"]
    if "net worth" in key or "balance" in key:
        return PALETTE["netWorth"]
    if "cash" in key:
        return PALETTE["available"]
    if "grocery" in key or "insurance" in key:
        return PALETTE["retained"]
    return CHART_COLORS[fallback_index % len(CHART_COLORS)]


def _selected_net_worth_month(payload: dict, month: str = "All") -> str | None:
    if month == "All":
        return payload["netWorth"]["latestMonth"]
    available = [row["month"] for row in payload["netWorth"]["series"] if row["month"] <= month]
    return available[-1] if available else payload["netWorth"]["latestMonth"]


def _net_worth_total(payload: dict, month: str | None) -> float:
    return sum(row["amount"] for row in payload["netWorth"]["balancesByMonth"].get(month, []))


def _month_options_html(payload: dict) -> str:
    options = ["All", *payload["months"]]
    return "\n".join(
        f'<option value="{_attr(month)}"{ " selected" if month == "All" else ""}>{_html(_month_name(month))}</option>'
        for month in options
    )


def _metric_cards_html(payload: dict, month: str = "All") -> str:
    view = payload["views"][month]
    nw_month = _selected_net_worth_month(payload, month)
    net_worth = _net_worth_total(payload, nw_month)
    metrics = [
        ("Inflows", view["summary"]["inflows"], "Payroll, Venmo, reimbursements", PALETTE["inflows"], False),
        ("Outflows", view["summary"]["outflows"], "Spend + transfers + investments", PALETTE["outflows"], False),
        ("Total spend", view["summary"]["totalSpend"], "Spend rows only", PALETTE["spend"], False),
        ("Retained", view["summary"]["retained"], "Inflows minus outflows", PALETTE["retained"], False),
        ("Savings rate", view["summary"]["savingsRate"], "Retained / inflows", PALETTE["investments"], True),
        ("Net worth", net_worth, f"Through {_month_name(nw_month)}", PALETTE["netWorth"], False),
    ]
    cards = []
    for label, value, sub, color, is_percent in metrics:
        shown_value = _fmt_percent(value) if is_percent else _fmt_currency(value)
        cards.append(
            f"""<article class="metric" style="--accent:{_attr(color)}">
          <div class="label">{_html(label)}</div>
          <div class="value">{_html(shown_value)}</div>
          <div class="sub">{_html(sub)}</div>
        </article>"""
        )
    return "\n".join(cards)


def _bars_html(rows: list[dict], total: float) -> str:
    if not rows:
        return "<p class='footnote'>No rows for this selection.</p>"
    max_value = max(row["amount"] for row in rows) or 1
    html_rows = []
    for index, row in enumerate(rows):
        amount = float(row["amount"] or 0)
        pct = (amount / max_value) * 100 if max_value else 0
        share = (amount / total) * 100 if total else 0
        label = row.get("bucket") or row.get("label") or row.get("account") or "Unknown"
        tooltip = f"{label}: {_fmt_currency(amount)} · {share:.1f}%"
        html_rows.append(
            f"""<div class="bar-row" data-tooltip="{_attr(tooltip)}">
          <div class="bar-label">{_html(label)}</div>
          <div class="bar-track"><div class="bar-fill" style="width:{pct:.4f}%;--bar:{_attr(_color_for_label(label, index))}"></div></div>
          <div class="bar-value">{_html(_fmt_currency(amount))} · {share:.0f}%</div>
        </div>"""
        )
    return "\n".join(html_rows)


def _cash_table_html(view: dict) -> str:
    rows = [*view["allocationLinks"], *view["spendLinks"]]
    body = "\n".join(
        f"""<tr>
          <td>{_html(row.get("source", ""))}</td>
          <td>{_html(row.get("target", ""))}</td>
          <td>{_html(_fmt_currency(row.get("value", 0)))}</td>
        </tr>"""
        for row in rows
    )
    return f"""<table><thead><tr><th>Source</th><th>Target</th><th>Amount</th></tr></thead><tbody>{body}</tbody></table>"""


def _balance_cards_html(payload: dict, month: str | None) -> str:
    balances = payload["netWorth"]["balancesByMonth"].get(month, [])
    net_worth = _net_worth_total(payload, month)
    if not balances:
        return "<p class='footnote'>No balance rows for this selection.</p>"
    cards = []
    for row in balances:
        share = (float(row["amount"] or 0) / max(1, net_worth)) * 100
        cards.append(
            f"""<div class="balance-card">
          <div><strong>{_html(row["account"])}</strong><br><span>{share:.0f}% of shown net worth</span></div>
          <strong>{_html(_fmt_currency(row["amount"]))}</strong>
        </div>"""
        )
    return "\n".join(cards)


def _sankey_svg_html(links: list[dict]) -> str:
    if not links:
        return "<p class='footnote'>No rows for this selection.</p>"
    left = [row["source"] for row in links if row["target"] == "Available Cash"]
    right = [row["target"] for row in links if row["source"] == "Available Cash"]
    nodes = [*left, "Available Cash", *right]
    node_values = {node: 0.0 for node in nodes}
    for link in links:
        node_values[link["source"]] = max(node_values.get(link["source"], 0.0), float(link["value"] or 0))
        node_values[link["target"]] = max(node_values.get(link["target"], 0.0), float(link["value"] or 0))
    node_values["Available Cash"] = max(
        sum(float(row["value"] or 0) for row in links if row["target"] == "Available Cash"),
        sum(float(row["value"] or 0) for row in links if row["source"] == "Available Cash"),
    )
    width, height, node_w = 980, 210, 16
    max_value = max(float(row["value"] or 0) for row in links) or 1

    def scale(value: float) -> float:
        return max(7, (value / max_value) ** 0.5 * 32)

    def column_y(items: list[str]) -> dict[str, dict[str, float]]:
        total = sum(scale(node_values[node]) for node in items) + max(0, len(items) - 1) * 12
        y = max(16, (height - total) / 2)
        out: dict[str, dict[str, float]] = {}
        for node in items:
            h = scale(node_values[node])
            out[node] = {"y": y, "h": h}
            y += h + 12
        return out

    positions = {
        **{node: {**pos, "x": 52} for node, pos in column_y(left).items()},
        "Available Cash": {
            "x": 466,
            "y": height / 2 - scale(node_values["Available Cash"]) / 2,
            "h": scale(node_values["Available Cash"]),
        },
        **{node: {**pos, "x": 850} for node, pos in column_y(right).items()},
    }
    link_offsets: dict[str, float] = {}
    link_svg = []
    for index, link in enumerate(links):
        source = positions[link["source"]]
        target = positions[link["target"]]
        sw = scale(float(link["value"] or 0))
        source_key = f"s-{link['source']}"
        target_key = f"t-{link['target']}"
        link_offsets.setdefault(source_key, 0)
        link_offsets.setdefault(target_key, 0)
        sy = source["y"] + min(source["h"] - sw / 2, link_offsets[source_key] + sw / 2)
        ty = target["y"] + min(target["h"] - sw / 2, link_offsets[target_key] + sw / 2)
        link_offsets[source_key] += sw
        link_offsets[target_key] += sw
        x1 = source["x"] + node_w
        x2 = target["x"]
        color = NODE_COLORS.get(link["target"]) or NODE_COLORS.get(link["source"]) or CHART_COLORS[index % len(CHART_COLORS)]
        label = f"{link['source']} -> {link['target']}: {_fmt_currency(link['value'])}"
        link_svg.append(
            f'<path class="sankey-link" d="M {x1:.4f} {sy:.4f} C {(x1 + x2) / 2:.4f} {sy:.4f}, {(x1 + x2) / 2:.4f} {ty:.4f}, {x2:.4f} {ty:.4f}" stroke="{_attr(color)}" stroke-opacity="0.42" stroke-width="{sw:.4f}" fill="none" data-tooltip="{_attr(label)}"><title>{_html(label)}</title></path>'
        )
    node_svg = []
    for index, node in enumerate(nodes):
        pos = positions[node]
        anchor = "end" if pos["x"] > width / 2 else "start"
        text_x = pos["x"] - 10 if pos["x"] > width / 2 else pos["x"] + node_w + 10
        node_label = f"{node}: {_fmt_currency(node_values[node])}"
        node_svg.append(
            f"""<g class="sankey-node">
          <rect x="{pos["x"]:.4f}" y="{pos["y"]:.4f}" width="{node_w}" height="{pos["h"]:.4f}" fill="{_attr(NODE_COLORS.get(node) or CHART_COLORS[index % len(CHART_COLORS)])}" data-tooltip="{_attr(node_label)}"></rect>
          <text class="sankey-label" x="{text_x:.4f}" y="{pos["y"] + pos["h"] / 2 + 4:.4f}" text-anchor="{anchor}" data-tooltip="{_attr(node_label)}">{_html(node)}</text>
        </g>"""
        )
    return f"""<svg viewBox="0 0 {width} {height}" role="img" aria-label="Cash allocation Sankey">{''.join(link_svg)}{''.join(node_svg)}</svg>"""


def _line_chart_html(rows: list[dict], series: list[dict], selected_month: str, label: str) -> str:
    if not rows:
        return "<p class='footnote'>No trend rows.</p>"
    width, height = 960, 300
    pad = {"l": 64, "r": 28, "t": 18, "b": 34}
    values = [float(row.get(item["key"], 0) or 0) for row in rows for item in series]
    min_val = min(0, *values)
    max_val = max(values) if values else 0

    def x(idx: int) -> float:
        return pad["l"] + (idx / max(1, len(rows) - 1)) * (width - pad["l"] - pad["r"])

    def y(value: float) -> float:
        return pad["t"] + (1 - ((value - min_val) / max(1, max_val - min_val))) * (height - pad["t"] - pad["b"])

    zero_y = y(0)
    selected_idx = next((idx for idx, row in enumerate(rows) if row["month"] == selected_month), -1)
    paths = []
    dots = []
    for series_index, item in enumerate(series):
        color = item.get("color") or CHART_COLORS[series_index % len(CHART_COLORS)]
        d = " ".join(
            f"{'M' if idx == 0 else 'L'} {x(idx):.4f} {y(float(row.get(item['key'], 0) or 0)):.4f}"
            for idx, row in enumerate(rows)
        )
        paths.append(
            f'<path d="{_attr(d)}" fill="none" stroke="{_attr(color)}" stroke-width="3" stroke-linecap="round" opacity="0.92" data-tooltip="{_attr(item["label"])}"><title>{_html(item["label"])}</title></path>'
        )
        for idx, row in enumerate(rows):
            value = float(row.get(item["key"], 0) or 0)
            tip = f"{_month_name(row['month'])} · {item['label']}: {_fmt_currency(value)}"
            dots.append(
                f'<circle cx="{x(idx):.4f}" cy="{y(value):.4f}" r="{5 if idx == selected_idx else 2.8}" fill="{_attr(color)}" data-tooltip="{_attr(tip)}"><title>{_html(tip)}</title></circle>'
            )
    tick_every = max(1, -(-len(rows) // 7))
    ticks = []
    for idx, row in enumerate(rows):
        if idx % tick_every == 0 or idx == len(rows) - 1:
            ticks.append(f'<text class="axis-label" x="{x(idx):.4f}" y="{height - 14}" text-anchor="middle">{_html(row["month"][2:])}</text>')
    selected_line = ""
    if selected_idx >= 0:
        selected_line = (
            f'<line x1="{x(selected_idx):.4f}" x2="{x(selected_idx):.4f}" y1="{pad["t"]}" y2="{height - pad["b"]}" '
            'stroke="#23211f" stroke-dasharray="5 6" opacity="0.32"></line>'
        )
    legend = '<div class="legend">' + "".join(
        f'<span class="legend-item"><span class="legend-swatch" style="background:{_attr(item.get("color") or CHART_COLORS[idx % len(CHART_COLORS)])}"></span>{_html(item["label"])}</span>'
        for idx, item in enumerate(series)
    ) + "</div>"
    return f"""<svg viewBox="0 0 {width} {height}" role="img" aria-label="{_attr(label)}">
        <line x1="{pad["l"]}" x2="{width - pad["r"]}" y1="{zero_y:.4f}" y2="{zero_y:.4f}" stroke="rgba(48,42,36,.18)"></line>
        {selected_line}
        {''.join(paths)}
        {''.join(dots)}
        {''.join(ticks)}
      </svg>{legend}"""


def _initial_static_html(payload: dict) -> dict[str, str]:
    view = payload["views"]["All"]
    nw_month = _selected_net_worth_month(payload)
    net_worth = _net_worth_total(payload, nw_month)
    return {
        "__MONTH_OPTIONS__": _month_options_html(payload),
        "__INITIAL_METRICS__": _metric_cards_html(payload),
        "__INITIAL_ALLOCATION_TOTAL__": f"{_fmt_currency(view['summary']['inflows'])} inflows",
        "__INITIAL_ALLOCATION_CHART__": _sankey_svg_html(view["allocationLinks"]),
        "__INITIAL_SPEND_TOTAL__": _fmt_currency(view["summary"]["totalSpend"]),
        "__INITIAL_SPEND_BARS__": _bars_html(view["spendBreakdown"], view["summary"]["totalSpend"]),
        "__INITIAL_CASH_TABLES__": _cash_table_html(view),
        "__INITIAL_MONTHLY_CHART__": _line_chart_html(
            payload["monthly"],
            [
                {"key": "inflows", "label": "Inflows", "color": PALETTE["inflows"]},
                {"key": "outflows", "label": "Outflows", "color": PALETTE["outflows"]},
                {"key": "totalSpend", "label": "Spend", "color": PALETTE["spend"]},
                {"key": "retained", "label": "Retained", "color": PALETTE["retained"]},
            ],
            payload["period"]["end"],
            "Monthly cash movement",
        ),
        "__INITIAL_NET_WORTH_LABEL__": f"{_fmt_currency(net_worth)} through {_month_name(nw_month)}",
        "__INITIAL_NET_WORTH_CHART__": _line_chart_html(
            payload["netWorth"]["series"],
            [{"key": "netWorth", "label": "Net worth", "color": PALETTE["netWorth"]}],
            nw_month or "",
            "Net worth trend",
        ),
        "__INITIAL_BALANCE_SNAPSHOT_LABEL__": _month_name(nw_month),
        "__INITIAL_BALANCE_LIST__": _balance_cards_html(payload, nw_month),
        "__INITIAL_SOURCE_NOTE__": " ".join(payload["notes"]),
    }


def _period_slug(month: str) -> str:
    return "all" if month == "All" else f"m{month}"


def _period_radios_html(payload: dict) -> str:
    periods = ["All", *payload["months"]]
    return "\n".join(
        f'<input class="period-radio" type="radio" name="period" id="period-{_attr(_period_slug(month))}"{" checked" if month == "All" else ""}>'
        for month in periods
    )


def _period_css_rules(payload: dict) -> str:
    periods = ["All", *payload["months"]]
    rules: list[str] = []
    for month in periods:
        slug = _period_slug(month)
        rules.append(
            f"""#period-{slug}:checked ~ .topbar .period-current-{slug},
    #period-{slug}:checked ~ .period-views .period-view-{slug} {{ display: block; }}
    #period-{slug}:checked ~ .topbar .period-options label[for="period-{slug}"] {{
      color: var(--surface-strong);
      background: var(--ink);
      border-color: var(--ink);
    }}"""
        )
    return "\n    ".join(rules)


def _period_selector_html(payload: dict) -> str:
    periods = ["All", *payload["months"]]
    current_spans = "\n".join(
        f'<span class="period-current period-current-{_attr(_period_slug(month))}">{_html(_month_name(month))}</span>'
        for month in periods
    )
    labels = "\n".join(
        f'<label for="period-{_attr(_period_slug(month))}">{_html(_month_name(month))}</label>'
        for month in periods
    )
    return f"""<div class="controls period-control">
        <span class="control-label">Period</span>
        <details class="period-menu">
          <summary>{current_spans}</summary>
          <div class="period-options">{labels}</div>
        </details>
      </div>"""


def _period_view_html(payload: dict, month: str) -> str:
    view = payload["views"][month]
    slug = _period_slug(month)
    selected_month = payload["period"]["end"] if month == "All" else month
    nw_month = _selected_net_worth_month(payload, month)
    net_worth = _net_worth_total(payload, nw_month)
    net_worth_rows = [
        row for row in payload["netWorth"]["series"]
        if month == "All" or row["month"] <= month
    ]
    return f"""<div class="period-view period-view-{_attr(slug)}">
      <nav class="nav" aria-label="Dashboard sections">
        <a href="#cash-flow-{_attr(slug)}">Cash flow</a>
        <a href="#monthly-detail-{_attr(slug)}">Monthly detail</a>
        <a href="#net-worth-{_attr(slug)}">Net worth</a>
      </nav>

      <div class="metrics">{_metric_cards_html(payload, month)}</div>

      <section id="cash-flow-{_attr(slug)}">
        <div class="section-head">
          <div>
            <h3>Cash flow</h3>
            <p>Total spend uses the exact same transaction rows in both charts, so category totals reconcile.</p>
          </div>
        </div>
        <div class="grid-2">
          <div class="panel">
            <div class="chart-title"><strong>Cash allocation</strong><span>{_html(_fmt_currency(view["summary"]["inflows"]))} inflows</span></div>
            <div>{_sankey_svg_html(view["allocationLinks"])}</div>
          </div>
          <div class="panel">
            <div class="chart-title"><strong>Total spend</strong><span>{_html(_fmt_currency(view["summary"]["totalSpend"]))}</span></div>
            <div>{_bars_html(view["spendBreakdown"], view["summary"]["totalSpend"])}</div>
          </div>
        </div>
        <details>
          <summary>Cash flow data</summary>
          <div>{_cash_table_html(view)}</div>
        </details>
      </section>

      <section id="monthly-detail-{_attr(slug)}">
        <div class="section-head">
          <div>
            <h3>Monthly detail</h3>
            <p>Trend view keeps the whole period visible and highlights the selected month.</p>
          </div>
        </div>
        <div class="panel">
          <div class="chart-title"><strong>Monthly movement</strong><span>Inflows, outflows, spend, retained</span></div>
          <div>{_line_chart_html(
              payload["monthly"],
              [
                  {"key": "inflows", "label": "Inflows", "color": PALETTE["inflows"]},
                  {"key": "outflows", "label": "Outflows", "color": PALETTE["outflows"]},
                  {"key": "totalSpend", "label": "Spend", "color": PALETTE["spend"]},
                  {"key": "retained", "label": "Retained", "color": PALETTE["retained"]},
              ],
              selected_month,
              "Monthly cash movement",
          )}</div>
        </div>
      </section>

      <section id="net-worth-{_attr(slug)}">
        <div class="section-head">
          <div>
            <h3>Net worth</h3>
            <p>Balances are statement ending values only. Activity-only investment files do not create fake balances.</p>
          </div>
        </div>
        <div class="grid-2">
          <div class="panel">
            <div class="chart-title"><strong>Balance trend</strong><span>{_html(_fmt_currency(net_worth))} through {_html(_month_name(nw_month))}</span></div>
            <div>{_line_chart_html(
                net_worth_rows,
                [{"key": "netWorth", "label": "Net worth", "color": PALETTE["netWorth"]}],
                nw_month or "",
                "Net worth trend",
            )}</div>
          </div>
          <div class="panel">
            <div class="chart-title"><strong>Balance mix</strong><span>{_html(_month_name(nw_month))}</span></div>
            <div class="balance-list">{_balance_cards_html(payload, nw_month)}</div>
          </div>
        </div>
        <p class="footnote">{_html(" ".join(payload["notes"]))}</p>
      </section>
    </div>"""


def _period_views_html(payload: dict) -> str:
    return "\n".join(_period_view_html(payload, month) for month in ["All", *payload["months"]])


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>JWM Personal finance</title>
  <style>
    :root {
      --ink: #171412;
      --muted: #6f675e;
      --paper: #f3eee4;
      --surface: #fbf8f1;
      --surface-strong: #fffdf8;
      --clay: #c96442;
      --clay-dark: #7a351f;
      --ochre: #dca66f;
      --olive: #69755f;
      --stone: #8a8177;
      --line: rgba(23, 20, 18, 0.18);
      --soft-line: rgba(23, 20, 18, 0.09);
      --shadow: 0 1px 0 rgba(23, 20, 18, 0.04);
      --radius: 6px;
    }

    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      color: var(--ink);
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--paper);
      min-height: 100vh;
    }

    button, select { font: inherit; }
    .app-shell { width: min(1480px, calc(100vw - 24px)); margin: 0 auto; padding: 14px 0 40px; }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 20;
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 16px;
      align-items: center;
      padding: 14px 0 12px;
      background: var(--paper);
      border-bottom: 1px solid var(--line);
      box-shadow: 0 1px 0 rgba(23, 20, 18, 0.03);
    }
    .brand { display: flex; align-items: center; min-width: 0; }
    h1 { margin: 0; font-size: clamp(1.35rem, 2vw, 2rem); line-height: 1.05; letter-spacing: 0; font-weight: 760; }
    .controls {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 8px 10px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: var(--surface-strong);
      box-shadow: var(--shadow);
    }
    label { color: var(--muted); font-size: 0.82rem; }
    .control-label { color: var(--muted); font-size: 0.82rem; }
    select {
      min-width: 150px;
      border: 0;
      outline: 0;
      color: var(--ink);
      background: transparent;
      font-weight: 700;
    }
    .nav {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin: 8px 0 12px;
    }
    .nav a {
      text-decoration: none;
      color: var(--ink);
      padding: 9px 12px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: var(--surface-strong);
      font-weight: 700;
      font-size: 0.9rem;
    }
    .nav a:hover { border-color: rgba(23, 20, 18, 0.36); }
    .panel, .metric, details:not(.period-menu) {
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: var(--surface);
      box-shadow: var(--shadow);
    }
    .period-radio {
      position: absolute;
      inline-size: 1px;
      block-size: 1px;
      opacity: 0;
      pointer-events: none;
    }
    .period-menu {
      position: relative;
      margin-top: 0;
      overflow: visible;
      border: 0;
      background: transparent;
      box-shadow: none;
    }
    .period-menu summary {
      list-style: none;
      cursor: pointer;
      min-width: 150px;
      padding: 0;
      font-weight: 800;
      color: var(--ink);
    }
    .period-menu summary::-webkit-details-marker { display: none; }
    .period-menu summary::after {
      content: "v";
      float: right;
      margin-left: 12px;
      color: var(--muted);
      font-size: 0.8rem;
    }
    .period-current { display: none; }
    .period-options {
      position: absolute;
      top: calc(100% + 10px);
      right: 0;
      z-index: 40;
      display: grid;
      grid-template-columns: repeat(2, minmax(120px, 1fr));
      gap: 6px;
      width: min(340px, calc(100vw - 28px));
      max-height: min(420px, calc(100vh - 120px));
      overflow: auto;
      padding: 8px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: var(--surface-strong);
      box-shadow: 0 16px 42px rgba(23, 20, 18, 0.14);
    }
    .period-options label {
      display: block;
      padding: 8px 10px;
      border: 1px solid var(--soft-line);
      border-radius: var(--radius);
      color: var(--ink);
      cursor: pointer;
      font-size: 0.86rem;
      font-weight: 800;
    }
    .period-options label:hover { border-color: var(--line); }
    .period-view { display: none; }
    __PERIOD_RULES__

    .metrics {
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }
    .metric { min-height: 96px; padding: 14px; position: relative; overflow: hidden; }
    .metric::after {
      content: "";
      position: absolute;
      inset: auto 14px 13px auto;
      width: 44px;
      height: 4px;
      border-radius: 999px;
      background: var(--accent, var(--clay));
      opacity: 0.9;
    }
    .metric .label { color: var(--muted); font-size: 0.78rem; font-weight: 800; text-transform: uppercase; }
    .metric .value { margin-top: 10px; font-size: clamp(1.18rem, 1.8vw, 1.85rem); font-weight: 800; line-height: 1; }
    .metric .sub { margin-top: 8px; color: var(--muted); font-size: 0.84rem; }

    section { margin: 12px 0; }
    .section-head {
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: end;
      margin: 0 0 10px;
    }
    h3 { margin: 0; font-size: clamp(1.35rem, 2vw, 2rem); letter-spacing: 0; }
    .section-head p { margin: 4px 0 0; color: var(--muted); max-width: 760px; line-height: 1.38; }
    .panel { padding: 14px; overflow: visible; }
    .grid-2 { display: grid; grid-template-columns: minmax(0, 1.04fr) minmax(320px, 0.96fr); gap: 12px; align-items: start; }
    .chart-title { display: flex; justify-content: space-between; gap: 12px; align-items: baseline; margin-bottom: 10px; }
    .chart-title strong { font-size: 1rem; }
    .chart-title span { color: var(--muted); font-size: 0.86rem; }
    svg { width: 100%; display: block; }
    .sankey-node rect { rx: 2; }
    .sankey-label { font-size: 12px; font-weight: 800; fill: var(--ink); }
    .sankey-link { transition: stroke-opacity 150ms ease, filter 150ms ease; cursor: pointer; }
    .sankey-link:hover { stroke-opacity: 0.76; filter: drop-shadow(0 4px 7px rgba(23, 20, 18, 0.16)); }
    .sankey-node { cursor: pointer; }
    .axis-label { fill: var(--muted); font-size: 11px; }
    .bar-row { display: grid; grid-template-columns: minmax(130px, 0.78fr) minmax(0, 1fr) auto; align-items: center; gap: 10px; padding: 7px 0; border-bottom: 1px solid var(--soft-line); cursor: pointer; }
    .bar-row:last-child { border-bottom: 0; }
    .bar-label { font-weight: 800; font-size: 0.9rem; min-width: 0; }
    .bar-track { height: 12px; background: rgba(23, 20, 18, 0.08); border-radius: 999px; overflow: hidden; }
    .bar-fill { height: 100%; background: var(--bar, var(--clay)); border-radius: inherit; }
    .bar-value { color: var(--muted); font-weight: 800; font-size: 0.88rem; }
    .legend {
      display: flex;
      gap: 14px;
      flex-wrap: wrap;
      align-items: center;
      margin: 8px 0 0;
      padding-left: 2px;
    }
    .legend-item { display: inline-flex; align-items: center; gap: 7px; color: var(--muted); font-size: 0.86rem; font-weight: 800; }
    .legend-swatch { width: 18px; height: 5px; border-radius: 999px; display: inline-block; }
    .balance-list { display: grid; gap: 10px; }
    .balance-card {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
      align-items: center;
      padding: 12px;
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: var(--surface-strong);
    }
    .balance-card span { color: var(--muted); font-size: 0.82rem; }
    .balance-card strong { font-size: 1.05rem; }
    details:not(.period-menu) { margin-top: 10px; padding: 0; overflow: hidden; }
    summary { cursor: pointer; padding: 13px 14px; font-weight: 800; }
    table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
    th, td { text-align: left; padding: 10px 12px; border-top: 1px solid var(--line); }
    th { color: var(--muted); font-size: 0.76rem; text-transform: uppercase; }
    td:last-child, th:last-child { text-align: right; }
    .footnote { color: var(--muted); font-size: 0.86rem; line-height: 1.55; padding: 12px 0 0; }
    .tooltip {
      position: fixed;
      z-index: 80;
      top: 0;
      left: 0;
      max-width: min(300px, calc(100vw - 24px));
      pointer-events: none;
      opacity: 0;
      transform: translate(14px, 14px);
      padding: 9px 10px;
      border-radius: var(--radius);
      background: rgba(23, 20, 18, 0.96);
      color: #fbf8f1;
      box-shadow: 0 16px 42px rgba(23, 20, 18, 0.22);
      font-size: 0.82rem;
      font-weight: 800;
      line-height: 1.35;
      transition: opacity 100ms ease;
    }
    .tooltip.is-visible { opacity: 1; }

    @media (max-width: 1040px) {
      .grid-2 { grid-template-columns: 1fr; }
      .metrics { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    }
    @media (max-width: 700px) {
      .app-shell { width: min(100vw - 20px, 1440px); padding-top: 8px; }
      .topbar { grid-template-columns: 1fr; }
      .controls { justify-content: space-between; }
      .period-options { left: 0; right: auto; grid-template-columns: 1fr; width: min(320px, calc(100vw - 20px)); }
      .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .metric { min-height: 88px; }
      .section-head { display: block; }
      .bar-row { grid-template-columns: 1fr; gap: 6px; }
      .bar-value { justify-self: start; }
      th, td { padding: 9px 8px; }
    }
  </style>
</head>
<body>
  <div class="app-shell">
    __PERIOD_RADIOS__
    <header class="topbar">
      <div class="brand">
        <h1>JWM Personal finance</h1>
      </div>
      __PERIOD_SELECTOR__
    </header>

    <div class="period-views">__PERIOD_VIEWS__</div>
  </div>
  <div class="tooltip" id="tooltip" role="tooltip"></div>

  <script>
    const tooltip = document.getElementById("tooltip");
    document.addEventListener("pointermove", (event) => {
      const target = event.target && event.target.closest ? event.target.closest("[data-tooltip]") : null;
      if (!target) {
        tooltip.classList.remove("is-visible");
        return;
      }
      tooltip.textContent = target.dataset.tooltip;
      const offset = 14;
      const nextX = Math.min(event.clientX + offset, window.innerWidth - tooltip.offsetWidth - 10);
      const nextY = Math.min(event.clientY + offset, window.innerHeight - tooltip.offsetHeight - 10);
      tooltip.style.left = `${Math.max(10, nextX)}px`;
      tooltip.style.top = `${Math.max(10, nextY)}px`;
      tooltip.classList.add("is-visible");
    });

    document.addEventListener("pointerleave", () => {
      tooltip.classList.remove("is-visible");
    });
    document.addEventListener("click", (event) => {
      const label = event.target && event.target.closest ? event.target.closest(".period-options label") : null;
      if (!label) return;
      const menu = label.closest("details");
      if (menu) window.setTimeout(() => { menu.open = false; }, 80);
    });
  </script>
</body>
</html>
"""


def render_dashboard(payload: dict) -> str:
    replacements = {
        "__PERIOD_RADIOS__": _period_radios_html(payload),
        "__PERIOD_RULES__": _period_css_rules(payload),
        "__PERIOD_SELECTOR__": _period_selector_html(payload),
        "__PERIOD_VIEWS__": _period_views_html(payload),
    }
    html = HTML_TEMPLATE
    for placeholder, value in replacements.items():
        html = html.replace(placeholder, value)
    return html


def main() -> None:
    html = render_dashboard(build_payload())
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    for path in [OUTPUT_PATH, *EXTRA_OUTPUT_PATHS]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        print(f"Wrote {path} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
