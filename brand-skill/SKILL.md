---
name: brand-skill
description: Apply the personal finance audit dashboard brand from the Sankey finance app. Use when building, restyling, or reviewing finance dashboards, personal finance apps, analytical reports, Sankey/cashflow views, net-worth dashboards, audit workpapers, and Vercel-style static finance experiences that should match the warm editorial audit aesthetic: cream paper surfaces, Fraunces/Spline Sans typography, coral and sage signals, compact controls, dense metrics, leaderboard bars, Sankey flows, and calm private-client language.
---

# Brand Skill

Use this skill to recreate the visual and verbal system from the personal finance audit dashboard. Preserve the feeling of a private-client workpaper: warm, editorial, precise, data-dense, and calm.

## Core Direction

- Build the actual finance tool first. Avoid marketing pages, generic SaaS hero sections, and decorative filler.
- Use a warm paper-like canvas with crisp audit panels, compact controls, and strong information hierarchy.
- Pair expressive serif numerals/headings with practical sans-serif labels and controls.
- Make the page feel like an audit review: reconciled totals, reporting windows, source notes, method notes, and clear period labels.
- Keep density high but readable. Favor compact sections, tables, leaderboards, and chart panels over oversized whitespace.

## Design Tokens

Use these CSS custom properties as the starting palette:

```css
@import url("https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500;9..144,600&family=Spline+Sans:wght@400;500;600;700&display=swap");

:root {
  color-scheme: light;
  --bg: #f5f1e8;
  --surface: #fbf8f1;
  --sidebar: #ede8da;
  --ink: #2b2925;
  --ink-soft: #6b665c;
  --ink-faint: #9a9386;
  --line: #e2dcce;
  --line-strong: #d4cbb8;
  --coral: #d85a30;
  --coral-bg: #faece7;
  --coral-ink: #993c1d;
  --sage: #5dcaa5;
  --sage-bg: #e1f5ee;
  --sage-ink: #0f6e56;
  --brick: #a32d2d;
  --brick-bg: #fcebeb;
  --brick-ink: #791f1f;
  --ochre: #d8a255;
  --moss: #76815f;
  --slate: #596678;
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 18px;
  --shadow-soft: 0 18px 48px rgba(43, 41, 37, 0.1);
  --shadow-pop: 0 30px 80px rgba(43, 41, 37, 0.18);
}
```

Use `#fffdf8` for raised controls and chart wells. Use `rgba(255, 253, 247, 0.58-0.94)` for translucent paper overlays. Use `rgba(43, 41, 37, 0.08-0.16)` for subtle tracks, axes, and separators.

## Typography

- Use `Fraunces` for page titles, section headings, large metrics, and money values.
- Use `Spline Sans` for body text, labels, controls, tables, tooltips, and chart labels.
- Keep letter spacing at `0` globally. Only use positive tracking on uppercase micro-labels.
- Use heading weights around `500`; use label/control weights `700-800`.
- Use tight editorial heading line-height: `0.92` for hero H1, `1` for section headings.
- Do not scale type with viewport width except with `clamp()` on true page headings and large metric values.

## Layout

- Center the app in a shell: `width: min(1180px, calc(100% - 32px)); margin: 0 auto; padding: 52px 0 72px;`.
- Use a first-viewport hero only when it carries immediate analytical context: title, period pills, and latest net worth or equivalent anchor metric.
- Use panels for specific tools, repeated cards, charts, tables, and disclosures. Do not nest cards inside cards.
- Use sticky tab bars for major audit sections. Keep tabs pill-shaped and compact.
- Use responsive breakpoints near `920px` and `640px`: collapse grids to one column, metrics from 6 columns to 2 to 1, month grids from 4 to 2 to 1.
- Keep horizontal scrolling for fixed-format SVG charts and wide tables rather than crushing them.

## Components

- Kicker labels: uppercase, coral ink, `0.74rem`, `700-800`, `0.08-0.1em` tracking.
- Pills: 999px radius, light paper fill, line border, bold compact text. Use sage pill for positive performance.
- Metric cards: `126px` minimum height, 12px radius, paper surface, small uppercase label, Fraunces value, muted explanatory subtext. Positive values use sage ink; negative values use brick ink.
- Segment controls and tabs: pill buttons, bold labels, ink-filled active state with `#fffdf8` text.
- Settings/details disclosures: border, paper surface, no default marker, compact summary row with active range text.
- Leaderboards: rank circle in coral background, bold label, thin progress track, Fraunces value aligned right.
- Tables: compact rows, uppercase muted headers, right-align the last numeric column, allow horizontal scroll with `min-width`.
- Tooltips: dark ink background, `#fffdf8` text, 8px radius, bold compact copy, offset from pointer.

## Data Visualization

Use the chart palette in this order:

```js
const chartColors = [
  "#d85a30",
  "#76815f",
  "#d8a255",
  "#8a8177",
  "#a32d2d",
  "#596678",
  "#5dcaa5",
  "#b68b69",
];
```

Map common finance semantics consistently:

- Inflows: warm gray `#8a8177`.
- Spend: coral `#d85a30`.
- Investments or savings: ochre `#d8a255`.
- Transfers: slate `#596678`.
- Retained cash or positive savings: sage `#5dcaa5`.
- Prior cash: tan `#b68b69`.
- Available cash: line-strong `#d4cbb8`.
- Net worth and balance anchors: ink `#2b2925`.
- Spend increases or adverse movement: brick `#a32d2d`.

For Sankey charts, use rounded thick links with multiply blending, soft shadows, visible node labels, and value sublabels. For trend charts, use rounded 3.5px lines, small dots, muted axes, and a dashed selected-period marker. For driver bars, use muted tracks and a brick/sage delta convention.

## Voice

- Write like a private audit review, not a consumer budgeting app.
- Prefer terms such as `Private client review`, `Full-period audit summary`, `Control totals`, `Reporting window`, `Window readout`, `Source basis`, `Cash allocation`, `Balance mix`, and `Workpaper notes`.
- Use exact, reconciled phrasing: `Inflows minus outflows`, `Through May 2026`, `Recent month vs prior month`, `Source: local transaction database`.
- Keep notes factual and calm. Avoid hype, gamification, shame, or financial advice claims.

## Avoid

- Avoid purple/blue SaaS gradients, dark glassmorphism, generic card-heavy landing pages, and purely decorative blobs.
- Avoid oversized empty hero sections that delay the dashboard.
- Avoid vague labels like `Insights` when a more audit-specific label fits.
- Avoid changing semantic colors between charts.
- Avoid hiding source and method notes in a polished finance artifact.
