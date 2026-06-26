# Vercel Finance Dashboard

Static Vercel-ready frontend for the personal finance Sankey dashboard.

## Refresh Real Data

From the repository root:

```bash
python3 scripts/build_vercel_payload.py
```

This writes:

```text
vercel-finance-dashboard/public/finance-payload.json
```

## Build

From this folder:

```bash
npm run build
```

Vercel can use:

```text
Root Directory: vercel-finance-dashboard
Build Command: npm run build
Output Directory: dist
```

The deployed JSON payload is public to anyone who can access the Vercel site.
