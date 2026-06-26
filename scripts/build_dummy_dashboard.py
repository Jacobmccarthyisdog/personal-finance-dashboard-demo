from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.build_static_dashboard import (
    HTML_TEMPLATE,
    _money,
    _period_css_rules,
    _period_radios_html,
    _period_selector_html,
    _period_views_html,
)


OUTPUT_PATH = Path("site/demo-finances.html")
START_MONTH = "2025-01"
END_MONTH = "2026-05"


def _month_range(start: str, end: str) -> list[str]:
    year, month = map(int, start.split("-"))
    end_year, end_month = map(int, end.split("-"))
    months: list[str] = []
    while (year, month) <= (end_year, end_month):
        months.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year += 1
            month = 1
    return months


def _spend_breakdown(index: int) -> list[dict]:
    seasonal_travel = [350, 420, 520, 450, 650, 900, 760, 620, 820, 520, 680, 1200][index % 12]
    rows = [
        ("Rent", 2850),
        ("Restaurants Bars", 760 + (index % 4) * 35),
        ("Groceries", 610 + (index % 3) * 28),
        ("Shopping", 420 + (index % 5) * 42),
        ("Travel", seasonal_travel),
        ("Subscriptions", 180),
        ("Insurance", 165),
        ("Fitness Wellness", 155 + (index % 2) * 20),
        ("Parking Transport", 225 + (index % 4) * 18),
        ("Utilities", 245 + (index % 3) * 14),
        ("Misc", 310 + (index % 6) * 22),
    ]
    return [{"bucket": label, "amount": _money(amount)} for label, amount in rows]


def _monthly_view(month: str, index: int) -> dict:
    payroll = 10850 + ((index % 5) - 2) * 95
    bonus = 450 if month.endswith("-03") or month.endswith("-12") else 0
    interest = 95 + (index % 4) * 8
    reimbursements = 260 + (index % 3) * 45
    other = 110 + (index % 2) * 35
    inflows = _money(payroll + bonus + interest + reimbursements + other)

    spend_breakdown = _spend_breakdown(index)
    total_spend = _money(sum(row["amount"] for row in spend_breakdown))
    investments = _money(2200 + (index % 4) * 150)
    transfers = _money(375 + (index % 3) * 60)
    outflows = _money(total_spend + investments + transfers)
    retained = _money(inflows - outflows)
    savings_rate = round(retained / inflows if inflows else 0.0, 4)

    allocation_links = [
        {"source": "Payroll", "target": "Available Cash", "value": _money(payroll + bonus)},
        {"source": "Interest", "target": "Available Cash", "value": _money(interest)},
        {"source": "Reimbursements", "target": "Available Cash", "value": _money(reimbursements)},
        {"source": "Other Income", "target": "Available Cash", "value": _money(other)},
        {"source": "Available Cash", "target": "Total Spend", "value": total_spend},
        {"source": "Available Cash", "target": "Investments / Savings", "value": investments},
        {"source": "Available Cash", "target": "Transfers", "value": transfers},
        {"source": "Available Cash", "target": "Retained Earnings", "value": retained},
    ]
    spend_links = [
        {"source": "Total Spend", "target": row["bucket"], "value": row["amount"]}
        for row in spend_breakdown
    ]

    return {
        "summary": {
            "transactions": 118 + (index % 7),
            "inflows": inflows,
            "outflows": outflows,
            "retained": retained,
            "savingsRate": savings_rate,
            "totalSpend": total_spend,
            "investments": investments,
            "transfers": transfers,
            "cashInRows": 4,
            "cashOutRows": len(spend_breakdown) + 2,
        },
        "allocationLinks": allocation_links,
        "spendLinks": spend_links,
        "spendBreakdown": spend_breakdown,
    }


def _sum_links(views: list[dict], key: str) -> list[dict]:
    totals: dict[tuple[str, str], float] = defaultdict(float)
    for view in views:
        for row in view[key]:
            totals[(row["source"], row["target"])] += row["value"]
    return [
        {"source": source, "target": target, "value": _money(value)}
        for (source, target), value in totals.items()
    ]


def _sum_spend_breakdown(views: list[dict]) -> list[dict]:
    totals: dict[str, float] = defaultdict(float)
    for view in views:
        for row in view["spendBreakdown"]:
            totals[row["bucket"]] += row["amount"]
    return [
        {"bucket": bucket, "amount": _money(amount)}
        for bucket, amount in sorted(totals.items(), key=lambda item: item[1], reverse=True)
    ]


def _all_view(month_views: list[dict]) -> dict:
    inflows = _money(sum(view["summary"]["inflows"] for view in month_views))
    outflows = _money(sum(view["summary"]["outflows"] for view in month_views))
    retained = _money(sum(view["summary"]["retained"] for view in month_views))
    total_spend = _money(sum(view["summary"]["totalSpend"] for view in month_views))
    investments = _money(sum(view["summary"]["investments"] for view in month_views))
    transfers = _money(sum(view["summary"]["transfers"] for view in month_views))
    return {
        "summary": {
            "transactions": sum(view["summary"]["transactions"] for view in month_views),
            "inflows": inflows,
            "outflows": outflows,
            "retained": retained,
            "savingsRate": round(retained / inflows if inflows else 0.0, 4),
            "totalSpend": total_spend,
            "investments": investments,
            "transfers": transfers,
            "cashInRows": sum(view["summary"]["cashInRows"] for view in month_views),
            "cashOutRows": sum(view["summary"]["cashOutRows"] for view in month_views),
        },
        "allocationLinks": _sum_links(month_views, "allocationLinks"),
        "spendLinks": _sum_links(month_views, "spendLinks"),
        "spendBreakdown": _sum_spend_breakdown(month_views),
    }


def _net_worth(months: list[str]) -> dict:
    balances_by_month = {}
    series = []
    start_total = 211_000
    end_total = 265_000
    for index, month in enumerate(months):
        progress = index / max(1, len(months) - 1)
        wobble = [0, 1800, -1200, 2500, -900, 3200][index % 6]
        total = _money(start_total + (end_total - start_total) * progress + wobble)
        if month == months[-1]:
            total = 265_000
        balances = [
            {"account": "Brokerage", "amount": _money(total * 0.42)},
            {"account": "401k", "amount": _money(total * 0.34)},
            {"account": "Roth IRA", "amount": _money(total * 0.13)},
            {"account": "Cash Reserve", "amount": _money(total * 0.07)},
            {"account": "HSA", "amount": _money(total * 0.04)},
        ]
        rounding_gap = _money(total - sum(row["amount"] for row in balances))
        balances[0]["amount"] = _money(balances[0]["amount"] + rounding_gap)
        balances_by_month[month] = balances
        series.append({"month": month, "netWorth": total})
    return {"series": series, "balancesByMonth": balances_by_month, "latestMonth": months[-1]}


def build_dummy_payload() -> dict:
    months = _month_range(START_MONTH, END_MONTH)
    monthly_views = [_monthly_view(month, index) for index, month in enumerate(months)]
    views = {"All": _all_view(monthly_views)}
    views.update({month: view for month, view in zip(months, monthly_views)})
    net_worth = _net_worth(months)
    return {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "period": {"start": START_MONTH, "end": END_MONTH},
        "months": months,
        "views": views,
        "monthly": [
            {
                "month": month,
                "inflows": view["summary"]["inflows"],
                "outflows": view["summary"]["outflows"],
                "retained": view["summary"]["retained"],
                "totalSpend": view["summary"]["totalSpend"],
                "savingsRate": view["summary"]["savingsRate"],
            }
            for month, view in zip(months, monthly_views)
        ],
        "categoryMonth": [],
        "netWorth": net_worth,
        "files": 48,
        "latestNetWorth": net_worth["series"][-1]["netWorth"],
        "notes": [
            "Demo data only. All names, balances, transactions, and category totals are fictional.",
            "Monthly inflows are modeled around $11,500 with normal variation.",
            "Net worth is modeled from statement-style ending balances and ends near $265,000.",
        ],
    }


def render_dummy_dashboard(payload: dict) -> str:
    replacements = {
        "__PERIOD_RADIOS__": _period_radios_html(payload),
        "__PERIOD_RULES__": _period_css_rules(payload),
        "__PERIOD_SELECTOR__": _period_selector_html(payload),
        "__PERIOD_VIEWS__": _period_views_html(payload),
    }
    html = HTML_TEMPLATE.replace("JWM Personal finance", "Personal Finance Demo")
    for placeholder, value in replacements.items():
        html = html.replace(placeholder, value)
    return html


def main() -> None:
    html = render_dummy_dashboard(build_dummy_payload())
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
