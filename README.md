# Personal Finance Dashboard Demo

A public-safe personal finance dashboard demo built from a synthetic data payload. The project showcases a polished static dashboard for net worth, cash movement, Sankey-style cash allocation, spend drivers, and trended cashflow without exposing real financial data.

## What this is

This repository contains the shareable demo version of a private personal finance dashboard. The UI mirrors the working dashboard experience, but all amounts, account balances, category totals, and trends are fabricated for portfolio and demo purposes.

## Features

- Net worth view with stacked monthly account composition
- Cashflow audit with Sankey-style cash allocation
- Spend driver comparison across reporting windows
- Monthly trended cashflow
- Synthetic demo payload only
- Static Vercel deployment

## KPI definitions

- **Saved + Invested Rate:** `(retained cash + investments) / inflows`
- **Retained Cash:** `inflows - outflows`, shown as a dollar amount
- **Spend Share:** `total spend / inflows`

The dashboard uses **Saved + Invested Rate** as the primary percentage metric because investments are treated as savings in this demo.

## Data privacy

No real bank, brokerage, credit card, statement, or transaction data should be committed to this repository. The dashboard reads only the synthetic `public/finance-payload.json` file plus client-side demo overrides.

## Project structure

```text
vercel-finance-dashboard/
  public/
    index.html
    styles.css
    app.js
    finance-payload.json
    demo-enhancements.js
    cashflow-shape.js
    allocation-polish.js
    review-lines.js
    saved-invested-rate.js
  scripts/
    build.mjs
    demo-payload.mjs
  package.json
  vercel.json
```

## Local development

```bash
cd vercel-finance-dashboard
npm run dev
```

Then open:

```text
http://localhost:4173
```

## Build

```bash
cd vercel-finance-dashboard
npm run build
```

The build copies `public/` into `dist/` for Vercel.

## Vercel settings

- Root Directory: `vercel-finance-dashboard`
- Build Command: `npm run build`
- Output Directory: `dist`
- Environment Variables: none required

## Notes

This is a synthetic demo dashboard, not a financial product and not investment advice.
