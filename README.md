# Sankey Personal Finance App

A private personal finance dashboard that turns checking, credit card, and brokerage statements into a Sankey view of where money flows.

## Design logic

The app uses checking as the master cash-flow source. Credit card statements explain what card payments were spent on. Brokerage statements explain investment movement and portfolio changes.

This prevents double counting.

Example:

```text
Checking -> Robinhood Card Payment -> Food / Travel / Golf / Subscriptions
```

not:

```text
Checking -> Robinhood Card Payment
Checking -> Food / Travel / Golf / Subscriptions
```

## Dashboard modes

1. Cash Flow Mode
   - Income to available cash
   - Available cash to housing, card payments, direct debit spending, investments, transfers, and ending cash

2. All Spend Mode
   - Shows all spend buckets, not only credit card purchases
   - Food, restaurants/bars, travel, golf, subscriptions, parking/transport, shopping, gas, misc

3. Monthly Mode
   - Combines monthly cash-flow Sankey, category detail, and monthly trend views
   - Uses an explicit month filter that does not affect the total Overview

4. Static Dashboard
   - Exports a standalone HTML/CSS dashboard snapshot
   - Embeds responsive charts and summary tables for sharing or static hosting
   - Uses latest ending balances for net-worth views

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Static dashboard package

Generate a standalone HTML dashboard from the parsed local data:

```bash
python scripts/apply_categories.py
python scripts/build_static_dashboard.py
```

The generated files are written to `site/` and ignored by git because they contain personal finance data.

## Input

Drop PDF statements into:

```text
data/raw/
```

Supported first-pass statement types:

- Schwab Bank Investor Checking
- Robinhood Credit Card
- Schwab One Brokerage

## Privacy

This repo should stay private. Do not commit real financial statements. Files inside `data/raw/` and `data/processed/` are ignored by git.

## Current status

This is a starter scaffold. It includes:

- PDF text extraction
- Statement type detection
- Regex-based first-pass parsers
- Category rules
- Sankey data model
- Streamlit dashboard
