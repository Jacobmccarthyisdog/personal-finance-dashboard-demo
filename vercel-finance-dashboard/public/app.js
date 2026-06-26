const COLORS = {
  inflows: "#8a8177",
  spend: "#d85a30",
  investments: "#d8a255",
  transfers: "#596678",
  retained: "#5dcaa5",
  priorCash: "#b68b69",
  available: "#d4cbb8",
  netWorth: "#2b2925",
  moss: "#76815f",
  brick: "#a32d2d",
};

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

if ("scrollRestoration" in window.history) {
  window.history.scrollRestoration = "manual";
}

const windowModes = [
  { id: "recent1", label: "Recent month", count: 1 },
  { id: "recent3", label: "3 months", count: 3 },
  { id: "recent6", label: "6 months", count: 6 },
  { id: "recent12", label: "12 months", count: 12 },
  { id: "full", label: "Full time" },
  { id: "custom", label: "Specific months" },
];

const tabs = [
  { id: "net-worth", label: "Net Worth" },
  { id: "overview", label: "Cashflow Audit" },
  { id: "monthly", label: "Trended Cashflow" },
  { id: "review", label: "Review" },
];

const state = {
  payload: null,
  windowMode: "recent1",
  customMonths: [],
  activeTab: "net-worth",
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const money = (value, digits = 0) => `$${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits })}`;
const percent = (value) => `${(Number(value || 0) * 100).toFixed(1)}%`;
const dateStamp = (value) => {
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.getTime())) return "Generated time unavailable";
  return `Updated ${date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}`;
};

function monthName(value) {
  if (!value) return "Unknown";
  if (value === "All") return "All months";
  const [year, month] = value.split("-").map(Number);
  return new Date(year, month - 1, 1).toLocaleDateString(undefined, { month: "short", year: "numeric" });
}

function monthRangeLabel(months) {
  if (!months.length) return "No period";
  if (months.length === 1) return monthName(months[0]);
  return `${monthName(months[0])} to ${monthName(months.at(-1))}`;
}

function windowMonths(payload) {
  if (state.windowMode === "full") return [...payload.months];
  if (state.windowMode === "custom") {
    return state.customMonths.length ? [...state.customMonths].sort() : [payload.months.at(-1)].filter(Boolean);
  }
  const mode = windowModes.find((item) => item.id === state.windowMode);
  return payload.months.slice(-(mode?.count || 3));
}

function windowLabel(payload, months = windowMonths(payload)) {
  if (!months.length) return "No months";
  if (state.windowMode === "full") return `${monthName(months[0])} to ${monthName(months.at(-1))}`;
  if (state.windowMode === "recent1") return monthName(months.at(-1));
  if (state.windowMode === "custom") {
    return months.length === 1 ? monthName(months[0]) : `${months.length} selected months`;
  }
  return `${monthName(months[0])} to ${monthName(months.at(-1))}`;
}

function readoutWindowPhrase(payload, months = windowMonths(payload)) {
  if (!months.length) return "for no selected period";
  if (state.windowMode === "recent12") return "in the past year";
  if (state.windowMode === "recent6") return "in the past 6 months";
  if (state.windowMode === "recent3") return "in the past 3 months";
  if (state.windowMode === "recent1") return `in ${monthName(months.at(-1))}`;
  if (state.windowMode === "full") return "across the full audit period";
  if (months.length === 1) return `in ${monthName(months[0])}`;
  return `across ${months.length} selected months`;
}

function applyTabDefaultWindow(tabId) {
  if (tabId === "overview") {
    state.windowMode = "recent1";
  }
  if (tabId === "monthly") {
    state.windowMode = "recent12";
  }
}

function sumByPair(rows, valueKey = "value") {
  const map = new Map();
  rows.forEach((row) => {
    const key = `${row.source}||${row.target}`;
    const existing = map.get(key) || { source: row.source, target: row.target, [valueKey]: 0 };
    existing[valueKey] += Number(row[valueKey] || 0);
    map.set(key, existing);
  });
  return [...map.values()].map((row) => ({ ...row, [valueKey]: Number(row[valueKey].toFixed(2)) }));
}

function sumByLabel(rows, labelKey, valueKey = "amount") {
  const map = new Map();
  rows.forEach((row) => {
    const label = row[labelKey] || "Unknown";
    const existing = map.get(label) || { [labelKey]: label, [valueKey]: 0 };
    existing[valueKey] += Number(row[valueKey] || 0);
    map.set(label, existing);
  });
  return [...map.values()]
    .map((row) => ({ ...row, [valueKey]: Number(row[valueKey].toFixed(2)) }))
    .sort((a, b) => b[valueKey] - a[valueKey]);
}

function aggregateView(payload, months) {
  if (state.windowMode === "full") return payload.views.All;
  const views = months.map((month) => payload.views[month]).filter(Boolean);
  const summary = views.reduce((out, view) => {
    Object.entries(view.summary).forEach(([key, value]) => {
      if (key === "savingsRate") return;
      out[key] = (out[key] || 0) + Number(value || 0);
    });
    return out;
  }, {});
  summary.retained = Number(((summary.inflows || 0) - (summary.outflows || 0)).toFixed(2));
  summary.savingsRate = summary.inflows ? summary.retained / summary.inflows : 0;

  return {
    summary,
    allocationLinks: sumByPair(views.flatMap((view) => view.allocationLinks)),
    spendLinks: sumByPair(views.flatMap((view) => view.spendLinks)),
    spendBreakdown: sumByLabel(views.flatMap((view) => view.spendBreakdown), "bucket"),
  };
}

function priorComparableMonths(payload, months) {
  if (!months.length) return [];
  const startIndex = payload.months.indexOf(months[0]);
  if (startIndex <= 0) return [];
  return payload.months.slice(Math.max(0, startIndex - months.length), startIndex);
}

function selectedNetWorthMonth(payload, months) {
  if (state.windowMode === "full") return payload.netWorth.latestMonth;
  const maxMonth = months.length ? months.at(-1) : payload.netWorth.latestMonth;
  const available = payload.netWorth.series.map((row) => row.month).filter((month) => !maxMonth || month <= maxMonth);
  return available.at(-1) || payload.netWorth.latestMonth;
}

function netWorthReportingMonth(payload) {
  return payload.netWorth.latestMonth;
}

function netWorthTotal(payload, month) {
  return (payload.netWorth.balancesByMonth[month] || []).reduce((sum, row) => sum + Number(row.amount || 0), 0);
}

function labelColor(label, index = 0) {
  const key = String(label || "").toLowerCase();
  if (key.includes("payroll") || key.includes("income") || key.includes("inflow")) return COLORS.inflows;
  if (key.includes("spend") || key.includes("restaurant") || key.includes("rent")) return COLORS.spend;
  if (key.includes("investment") || key.includes("saving")) return COLORS.investments;
  if (key.includes("transfer") || key.includes("venmo")) return COLORS.transfers;
  if (key.includes("retained")) return COLORS.retained;
  if (key.includes("prior")) return COLORS.priorCash;
  if (key.includes("cash")) return COLORS.available;
  if (key.includes("net worth") || key.includes("balance")) return COLORS.netWorth;
  return chartColors[index % chartColors.length];
}

function metricCard(label, value, sub, options = {}) {
  const article = document.createElement("article");
  article.className = "metric";
  const tone = options.tone ? ` ${options.tone}` : "";
  article.innerHTML = `
    <div class="metric-label">${label}</div>
    <div class="metric-value${tone}">${value}</div>
    <div class="metric-sub">${sub}</div>
  `;
  return article;
}

function renderControls(payload) {
  $("#activeWindowLabel").textContent = windowLabel(payload);
  $("#monthMenu").hidden = state.windowMode !== "custom";
  $("#customMonthSummary").textContent = windowLabel(payload);

  $("#windowSegments").innerHTML = windowModes.map((mode) => `
    <button class="segment-button" type="button" data-window="${mode.id}" aria-pressed="${mode.id === state.windowMode}">
      ${mode.label}
    </button>
  `).join("");

  $("#customMonthGrid").innerHTML = payload.months.map((month) => `
    <label class="month-check">
      <input type="checkbox" value="${month}" ${state.customMonths.includes(month) ? "checked" : ""} />
      <span>${monthName(month)}</span>
    </label>
  `).join("");

  $$("#windowSegments button").forEach((button) => {
    button.addEventListener("click", () => {
      state.windowMode = button.dataset.window;
      if (state.windowMode === "custom" && !state.customMonths.length) {
        state.customMonths = payload.months.slice(-1);
      }
      render();
    });
  });

  $$("#customMonthGrid input").forEach((input) => {
    input.addEventListener("change", () => {
      const selected = $$("#customMonthGrid input:checked").map((item) => item.value).sort();
      state.customMonths = selected.length ? selected : [payload.months.at(-1)];
      render();
    });
  });
}

function renderTabs() {
  $("#tabbar").innerHTML = tabs.map((tab) => `
    <button class="tab-button" type="button" data-tab="${tab.id}" aria-selected="${tab.id === state.activeTab}">
      ${tab.label}
    </button>
  `).join("");
  $$("#tabbar button").forEach((button) => {
    button.addEventListener("click", () => {
      const nextTab = button.dataset.tab;
      if (nextTab !== state.activeTab) {
        applyTabDefaultWindow(nextTab);
      }
      state.activeTab = nextTab;
      render();
    });
  });
  renderActivePanel();
}

function renderActivePanel() {
  $("#reportingWindow").hidden = state.activeTab === "net-worth";
  $$(".tab-panel").forEach((panel) => {
    panel.hidden = panel.dataset.panel !== state.activeTab;
  });
}

function renderHero(payload) {
  const fullView = payload.views.All;
  const nwMonth = netWorthReportingMonth(payload);
  $("#heroNetWorth").textContent = money(netWorthTotal(payload, nwMonth));
  $("#heroNetWorthMonth").textContent = `Through ${monthName(nwMonth)}`;
  $("#snapshotRange").textContent = `${monthName(payload.period.start)} to ${monthName(payload.period.end)}`;
  $("#heroPills").innerHTML = `
    <span class="pill">${monthName(payload.period.start)} to ${monthName(payload.period.end)}</span>
    <span class="pill">${fullView.summary.transactions.toLocaleString()} transactions</span>
    <span class="pill">${dateStamp(payload.generatedAt)}</span>
    <span class="pill performance">${percent(fullView.summary.savingsRate)} full-period savings rate</span>
  `;
  renderMetricSet("#summaryMetrics", payload, fullView, nwMonth);
}

function renderMetricSet(selector, payload, view, nwMonth) {
  const container = $(selector);
  container.innerHTML = "";
  const retainedTone = view.summary.retained >= 0 ? "positive" : "negative";
  [
    ["Inflows", money(view.summary.inflows), "Income and cash credits"],
    ["Outflows", money(view.summary.outflows), "Spend, transfers, investments"],
    ["Total spend", money(view.summary.totalSpend), "Spend rows only"],
    ["Retained", money(view.summary.retained), "Inflows minus outflows", retainedTone],
    ["Savings rate", percent(view.summary.savingsRate), "Retained divided by inflows", retainedTone],
    ["Net worth", money(netWorthTotal(payload, nwMonth)), `Through ${monthName(nwMonth)}`],
  ].forEach(([label, value, sub, tone]) => container.append(metricCard(label, value, sub, { tone })));
}

function renderInsights(view, nwMonth, payload, months) {
  const retained = view.summary.retained;
  const spendShare = view.summary.outflows ? view.summary.totalSpend / view.summary.outflows : 0;
  const transferShare = view.summary.outflows ? view.summary.transfers / view.summary.outflows : 0;
  $("#readoutTitle").textContent = `Cash flow ${readoutWindowPhrase(payload, months)}`;
  $("#insightList").innerHTML = [
    `${money(view.summary.inflows)} came in and ${money(view.summary.outflows)} left the cash system.`,
    `${money(view.summary.totalSpend)} of outflows were categorized as spend, or ${percent(spendShare)} of money out.`,
    `${money(view.summary.investments)} moved into investments or savings, while transfers represented ${percent(transferShare)} of outflows.`,
    retained >= 0
      ? `${money(retained)} was retained after all cash outflows for this window.`
      : `${money(Math.abs(retained))} of prior cash was needed to cover this window.`,
    `Balance snapshot for this window rolls forward to ${monthName(nwMonth)} across ${payload.netWorth.balancesByMonth[nwMonth]?.length || 0} accounts.`,
  ].map((text) => `<div class="insight">${text}</div>`).join("");
}

function sankeyLayout(links) {
  const sourceSet = new Set(links.map((row) => row.source));
  const targetSet = new Set(links.map((row) => row.target));
  const hasCashHub = links.some((row) => row.source === "Available Cash" || row.target === "Available Cash");
  const left = hasCashHub
    ? [...new Set(links.filter((row) => row.target === "Available Cash").map((row) => row.source))]
    : [...sourceSet].filter((node) => !targetSet.has(node));
  const right = hasCashHub
    ? [...new Set(links.filter((row) => row.source === "Available Cash").map((row) => row.target))]
    : [...targetSet].filter((node) => !sourceSet.has(node));
  const middle = hasCashHub
    ? ["Available Cash"]
    : [...sourceSet].filter((node) => targetSet.has(node));
  const nodes = [...new Set([...left, ...middle, ...right])];
  const incoming = Object.fromEntries(nodes.map((node) => [node, 0]));
  const outgoing = Object.fromEntries(nodes.map((node) => [node, 0]));
  links.forEach((link) => {
    outgoing[link.source] = (outgoing[link.source] || 0) + Number(link.value || 0);
    incoming[link.target] = (incoming[link.target] || 0) + Number(link.value || 0);
  });
  const values = Object.fromEntries(nodes.map((node) => [node, Math.max(incoming[node] || 0, outgoing[node] || 0)]));

  const width = 1200;
  const height = 520;
  const nodeWidth = 22;
  const maxLink = Math.max(...links.map((row) => Number(row.value || 0)), 1);
  const scale = (value) => Math.max(14, Math.sqrt(Number(value || 0) / maxLink) * 78);
  const columnY = (items) => {
    const total = items.reduce((sum, node) => sum + scale(values[node]), 0) + Math.max(0, items.length - 1) * 24;
    let y = Math.max(30, (height - total) / 2);
    return Object.fromEntries(items.map((node) => {
      const item = [node, { y, h: scale(values[node]) }];
      y += item[1].h + 24;
      return item;
    }));
  };

  return {
    width,
    height,
    nodeWidth,
    nodes,
    values,
    positions: {
      ...Object.fromEntries(Object.entries(columnY(left)).map(([node, pos]) => [node, { ...pos, x: 62 }])),
      ...Object.fromEntries(Object.entries(columnY(middle)).map(([node, pos]) => [node, { ...pos, x: 588 }])),
      ...Object.fromEntries(Object.entries(columnY(right)).map(([node, pos]) => [node, { ...pos, x: 1036 }])),
    },
    scale,
  };
}

function renderSankey(selector, links) {
  const svg = $(selector);
  svg.innerHTML = "";
  if (!links.length) return;

  const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
  defs.innerHTML = `
    <filter id="flowShadow" x="-20%" y="-80%" width="140%" height="260%">
      <feDropShadow dx="0" dy="18" stdDeviation="12" flood-color="#2b2925" flood-opacity="0.22" />
    </filter>
  `;
  svg.append(defs);

  const layout = sankeyLayout(links);
  const offsets = {};
  const linkGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
  linkGroup.setAttribute("filter", "url(#flowShadow)");
  links.forEach((link, index) => {
    const source = layout.positions[link.source];
    const target = layout.positions[link.target];
    const strokeWidth = layout.scale(link.value);
    const sourceKey = `source:${link.source}`;
    const targetKey = `target:${link.target}`;
    offsets[sourceKey] = offsets[sourceKey] || 0;
    offsets[targetKey] = offsets[targetKey] || 0;
    const sy = source.y + Math.min(source.h - strokeWidth / 2, offsets[sourceKey] + strokeWidth / 2);
    const ty = target.y + Math.min(target.h - strokeWidth / 2, offsets[targetKey] + strokeWidth / 2);
    offsets[sourceKey] += strokeWidth;
    offsets[targetKey] += strokeWidth;
    const x1 = source.x + layout.nodeWidth;
    const x2 = target.x;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.classList.add("sankey-link");
    path.setAttribute("d", `M ${x1} ${sy} C ${(x1 + x2) / 2} ${sy}, ${(x1 + x2) / 2} ${ty}, ${x2} ${ty}`);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", labelColor(link.target, index));
    path.setAttribute("stroke-width", strokeWidth);
    path.setAttribute("stroke-linecap", "round");
    path.setAttribute("opacity", "0.58");
    path.dataset.tooltip = `${link.source} to ${link.target}: ${money(link.value)}`;
    linkGroup.append(path);
  });
  svg.append(linkGroup);

  layout.nodes.forEach((node, index) => {
    const pos = layout.positions[node];
    const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
    group.classList.add("sankey-node");
    group.dataset.tooltip = `${node}: ${money(layout.values[node])}`;
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", pos.x);
    rect.setAttribute("y", pos.y);
    rect.setAttribute("width", layout.nodeWidth);
    rect.setAttribute("height", pos.h);
    rect.setAttribute("rx", 6);
    rect.setAttribute("fill", labelColor(node, index));
    group.append(rect);

    const onRight = pos.x > layout.width / 2;
    const textX = onRight ? pos.x - 14 : pos.x + layout.nodeWidth + 14;
    const anchor = onRight ? "end" : "start";
    const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
    label.setAttribute("x", textX);
    label.setAttribute("y", pos.y + pos.h / 2 - 3);
    label.setAttribute("text-anchor", anchor);
    label.textContent = node;
    group.append(label);

    const value = document.createElementNS("http://www.w3.org/2000/svg", "text");
    value.classList.add("node-value");
    value.setAttribute("x", textX);
    value.setAttribute("y", pos.y + pos.h / 2 + 17);
    value.setAttribute("text-anchor", anchor);
    value.textContent = money(layout.values[node]);
    group.append(value);
    svg.append(group);
  });
}

function renderLeaderboard(selector, rows, total, valueKey = "amount") {
  const container = $(selector);
  container.innerHTML = "";
  const topRows = rows.slice(0, 8);
  const max = Math.max(...topRows.map((row) => Number(row[valueKey] || 0)), 1);
  topRows.forEach((row, index) => {
    const label = row.bucket || row.account || row.label || "Unknown";
    const value = Number(row[valueKey] || 0);
    const item = document.createElement("div");
    item.className = "leader-row";
    item.dataset.tooltip = `${label}: ${money(value)} (${percent(total ? value / total : 0)})`;
    item.innerHTML = `
      <div class="rank">${index + 1}</div>
      <div>
        <div class="leader-label">${label}</div>
        <div class="leader-track"><div class="leader-fill" style="width:${Math.max(3, (value / max) * 100)}%; --bar:${labelColor(label, index)}"></div></div>
      </div>
      <div class="leader-value">${money(value)}</div>
    `;
    container.append(item);
  });
}

function categoryTotals(payload, months) {
  const totals = new Map();
  months
    .map((month) => payload.views[month])
    .filter(Boolean)
    .flatMap((view) => view.spendBreakdown || [])
    .forEach((row) => {
      const bucket = row.bucket || "Unknown";
      totals.set(bucket, (totals.get(bucket) || 0) + Number(row.amount || 0));
    });
  return totals;
}

function spendDrivers(payload, months) {
  const priorMonths = priorComparableMonths(payload, months);
  const current = categoryTotals(payload, months);
  const prior = categoryTotals(payload, priorMonths);
  const buckets = [...new Set([...current.keys(), ...prior.keys()])];
  return {
    priorMonths,
    rows: buckets
      .map((bucket) => {
        const currentAmount = current.get(bucket) || 0;
        const priorAmount = prior.get(bucket) || 0;
        return {
          bucket,
          currentAmount,
          priorAmount,
          delta: currentAmount - priorAmount,
        };
      })
      .filter((row) => row.currentAmount || row.priorAmount)
      .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))
      .slice(0, 8),
  };
}

function comparisonLabel(payload, months, priorMonths) {
  const modeLabels = {
    recent1: "Recent month vs prior month",
    recent3: "Recent 3 months vs prior 3 months",
    recent6: "Recent 6 months vs prior 6 months",
    recent12: "Recent 12 months vs prior 12 months",
  };
  if (modeLabels[state.windowMode]) return modeLabels[state.windowMode];
  if (!priorMonths.length) return `${monthRangeLabel(months)} vs no prior window`;
  return `${monthRangeLabel(months)} vs ${monthRangeLabel(priorMonths)}`;
}

function renderSpendDriverChart(payload, months) {
  const svg = $("#spendDriverChart");
  svg.innerHTML = "";
  const { priorMonths, rows } = spendDrivers(payload, months);
  $("#driverComparisonLabel").textContent = comparisonLabel(payload, months, priorMonths);
  if (!rows.length) return;

  const width = 760;
  const height = 420;
  const pad = { left: 190, right: 104, top: 24, bottom: 28 };
  const rowGap = 12;
  const rowHeight = Math.min(34, (height - pad.top - pad.bottom - rowGap * (rows.length - 1)) / rows.length);
  const barX = pad.left;
  const barMaxWidth = width - pad.left - pad.right;
  const maxDelta = Math.max(...rows.map((row) => Math.abs(row.delta)), 1);
  const scale = (value) => (Math.abs(value) / maxDelta) * barMaxWidth;
  const add = (element) => svg.append(element);

  rows.forEach((row, index) => {
    const y = pad.top + index * (rowHeight + rowGap);
    const barWidth = scale(row.delta);
    const isIncrease = row.delta >= 0;
    const color = isIncrease ? COLORS.brick : COLORS.retained;

    const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
    label.classList.add("driver-label");
    label.setAttribute("x", pad.left - 16);
    label.setAttribute("y", y + rowHeight / 2 + 5);
    label.setAttribute("text-anchor", "end");
    label.textContent = row.bucket;
    add(label);

    const track = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    track.classList.add("driver-track");
    track.setAttribute("x", barX);
    track.setAttribute("y", y + rowHeight / 2 - 5);
    track.setAttribute("width", barMaxWidth);
    track.setAttribute("height", 10);
    track.setAttribute("rx", 5);
    add(track);

    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.classList.add("driver-bar");
    rect.setAttribute("x", barX);
    rect.setAttribute("y", y + rowHeight / 2 - 7);
    rect.setAttribute("width", Math.max(3, barWidth));
    rect.setAttribute("height", 14);
    rect.setAttribute("rx", 7);
    rect.setAttribute("fill", color);
    rect.dataset.tooltip = `${row.bucket}: ${money(row.currentAmount)} current, ${money(row.priorAmount)} prior, ${row.delta >= 0 ? "+" : "-"}${money(Math.abs(row.delta))}`;
    add(rect);

    const value = document.createElementNS("http://www.w3.org/2000/svg", "text");
    value.classList.add("driver-value");
    value.setAttribute("x", width - 14);
    value.setAttribute("y", y + rowHeight / 2 + 5);
    value.setAttribute("text-anchor", "end");
    value.classList.add(isIncrease ? "increase" : "decrease");
    value.textContent = `${row.delta >= 0 ? "+" : "-"}${money(Math.abs(row.delta))}`;
    add(value);
  });
}

function renderTrend(selector, rows, series, selectedMonth) {
  const svg = $(selector);
  svg.innerHTML = "";
  if (!rows.length) return;
  const width = 1120;
  const height = 360;
  const pad = { left: 68, right: 28, top: 22, bottom: 42 };
  const values = rows.flatMap((row) => series.map((item) => Number(row[item.key] || 0)));
  const min = Math.min(0, ...values);
  const max = Math.max(...values, 1);
  const x = (index) => pad.left + (index / Math.max(1, rows.length - 1)) * (width - pad.left - pad.right);
  const y = (value) => pad.top + (1 - ((value - min) / Math.max(1, max - min))) * (height - pad.top - pad.bottom);
  const add = (element) => svg.append(element);
  const axis = document.createElementNS("http://www.w3.org/2000/svg", "line");
  axis.classList.add("trend-axis");
  axis.setAttribute("x1", pad.left);
  axis.setAttribute("x2", width - pad.right);
  axis.setAttribute("y1", y(0));
  axis.setAttribute("y2", y(0));
  add(axis);

  const selectedIndex = rows.findIndex((row) => row.month === selectedMonth);
  if (selectedIndex >= 0) {
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", x(selectedIndex));
    line.setAttribute("x2", x(selectedIndex));
    line.setAttribute("y1", pad.top);
    line.setAttribute("y2", height - pad.bottom);
    line.setAttribute("stroke", "#2b2925");
    line.setAttribute("stroke-dasharray", "5 7");
    line.setAttribute("opacity", "0.28");
    add(line);
  }

  series.forEach((item) => {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.classList.add("trend-line");
    path.setAttribute("stroke", item.color);
    path.setAttribute("d", rows.map((row, index) => `${index === 0 ? "M" : "L"} ${x(index)} ${y(Number(row[item.key] || 0))}`).join(" "));
    add(path);
    rows.forEach((row, index) => {
      const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      dot.classList.add("trend-dot");
      dot.setAttribute("cx", x(index));
      dot.setAttribute("cy", y(Number(row[item.key] || 0)));
      dot.setAttribute("r", index === selectedIndex ? 5.5 : 3.2);
      dot.setAttribute("fill", item.color);
      dot.dataset.tooltip = `${monthName(row.month)} ${item.label}: ${money(row[item.key])}`;
      add(dot);
    });
  });

  const tickEvery = Math.max(1, Math.ceil(rows.length / 8));
  rows.forEach((row, index) => {
    if (index % tickEvery !== 0 && index !== rows.length - 1) return;
    const tick = document.createElementNS("http://www.w3.org/2000/svg", "text");
    tick.classList.add("axis-label");
    tick.setAttribute("x", x(index));
    tick.setAttribute("y", height - 14);
    tick.setAttribute("text-anchor", "middle");
    tick.textContent = row.month.slice(2);
    add(tick);
  });
}

function renderFlowTable(view) {
  const rows = [...view.allocationLinks, ...view.spendLinks];
  $("#flowCount").textContent = `${rows.length} links`;
  $("#flowTable").innerHTML = rows.map((row) => `
    <tr>
      <td>${row.source}</td>
      <td>${row.target}</td>
      <td>${money(row.value)}</td>
    </tr>
  `).join("");
}

function renderMonthlyTable(rows) {
  $("#monthlyCount").textContent = `Click to expand table - ${rows.length} months`;
  $("#monthlyTable").innerHTML = rows.map((row) => `
    <tr>
      <td>${monthName(row.month)}</td>
      <td>${money(row.inflows)}</td>
      <td>${money(row.outflows)}</td>
      <td>${money(row.totalSpend)}</td>
      <td>${money(row.retained)}</td>
      <td>${percent(row.savingsRate)}</td>
    </tr>
  `).join("");
}

function renderCategoryTable(payload, months) {
  const rows = payload.categoryMonth
    .filter((row) => months.includes(row.month))
    .sort((a, b) => Number(b.amount || 0) - Number(a.amount || 0))
    .slice(0, 18);
  $("#categoryCount").textContent = `${rows.length} rows`;
  $("#categoryTable").innerHTML = rows.map((row) => `
    <tr>
      <td>${monthName(row.month)}</td>
      <td>${row.bucket}</td>
      <td>${money(row.amount)}</td>
    </tr>
  `).join("");
}

function renderNotes(payload) {
  const notes = payload.notes || [];
  const sourceNote = notes[0] || "Source: local transaction database.";
  $("#sourceNote").textContent = sourceNote;
  $("#generatedAtLabel").textContent = dateStamp(payload.generatedAt);
  $("#sourceDetailList").innerHTML = [
    ...notes,
    `Reporting window: ${monthName(payload.period.start)} to ${monthName(payload.period.end)}.`,
    "Method: existing analytics payload and Sankey link builders.",
    "Scope note: private personal finance dashboard, not investment advice.",
  ].map((note) => `<div class="source-row">${note}</div>`).join("");
  $("#noteList").innerHTML = notes.map((note) => `<div class="note-row">${note}</div>`).join("");
}

function render() {
  const payload = state.payload;
  const months = windowMonths(payload);
  const view = aggregateView(payload, months);
  const nwMonth = selectedNetWorthMonth(payload, months);
  const reportingNwMonth = netWorthReportingMonth(payload);
  const snapshotNwMonth = payload.netWorth.latestMonth;
  const monthlyRows = payload.monthly.filter((row) => months.includes(row.month));
  const netWorthRows = payload.netWorth.series.filter((row) => row.month >= "2024-12" && row.month <= reportingNwMonth);

  renderControls(payload);
  renderHero(payload);
  renderTabs();
  renderInsights(view, nwMonth, payload, months);
  renderMetricSet("#metrics", payload, view, nwMonth);
  renderSankey("#allocationSankey", view.allocationLinks);
  renderSpendDriverChart(payload, months);
  renderLeaderboard("#spendLeaderboard", view.spendBreakdown, view.summary.totalSpend);
  renderLeaderboard("#balanceLeaderboard", payload.netWorth.balancesByMonth[snapshotNwMonth] || [], netWorthTotal(payload, snapshotNwMonth));
  renderMonthlyTable(monthlyRows);
  renderCategoryTable(payload, months);
  renderNotes(payload);

  $("#allocationTotal").textContent = `${money(view.summary.inflows)} inflows`;
  $("#spendTotal").textContent = money(view.summary.totalSpend);
  $("#balanceMonth").textContent = `Full snapshot ${monthName(snapshotNwMonth)}`;
  $("#netWorthTotal").textContent = `${money(netWorthTotal(payload, reportingNwMonth))} through ${monthName(reportingNwMonth)}`;
  $("#monthlyWindowLabel").textContent = windowLabel(payload, months);

  renderTrend("#monthlyTrend", monthlyRows, [
    { key: "inflows", label: "Inflows", color: COLORS.inflows },
    { key: "outflows", label: "Outflows", color: COLORS.brick },
    { key: "totalSpend", label: "Spend", color: COLORS.spend },
    { key: "retained", label: "Retained", color: COLORS.retained },
  ], months.at(-1));
  renderTrend("#netWorthTrend", netWorthRows, [
    { key: "netWorth", label: "Net worth", color: COLORS.netWorth },
  ], reportingNwMonth);
}

function initTooltip() {
  const tooltip = $("#tooltip");
  document.addEventListener("pointermove", (event) => {
    const target = event.target?.closest?.("[data-tooltip]");
    if (!target) {
      tooltip.classList.remove("is-visible");
      return;
    }
    tooltip.textContent = target.dataset.tooltip;
    const x = Math.min(event.clientX + 14, window.innerWidth - tooltip.offsetWidth - 10);
    const y = Math.min(event.clientY + 14, window.innerHeight - tooltip.offsetHeight - 10);
    tooltip.style.left = `${Math.max(10, x)}px`;
    tooltip.style.top = `${Math.max(10, y)}px`;
    tooltip.classList.add("is-visible");
  });
  document.addEventListener("pointerleave", () => tooltip.classList.remove("is-visible"));
}

async function main() {
  const response = await fetch("/finance-payload.json");
  state.payload = await response.json();
  state.customMonths = state.payload.months.slice(-1);
  initTooltip();
  render();
  requestAnimationFrame(() => window.scrollTo({ top: 0, left: 0, behavior: "auto" }));
}

main().catch((error) => {
  document.body.innerHTML = `<main class="app-shell"><section class="hero"><h1>Dashboard failed to load.</h1><p class="lede">${error.message}</p></section></main>`;
});
