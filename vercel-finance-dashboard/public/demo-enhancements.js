(() => {
  const money = (value) => `$${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
  const monthName = (value) => {
    if (!value) return 'Unknown';
    const [year, month] = value.split('-').map(Number);
    return new Date(year, month - 1, 1).toLocaleDateString(undefined, { month: 'short', year: 'numeric' });
  };
  const round2 = (value) => Math.round(Number(value || 0) * 100) / 100;

  const income = [9650, 9875, 10125, 9825, 10450, 11850, 10075, 10150, 10250, 10125, 10200, 11100];
  const spend = [4920, 5385, 4710, 9100, 5240, 9900, 4880, 5045, 8800, 5190, 8700, 6425];
  const investments = [900, 1050, 1250, 950, 1450, 2100, 1100, 1200, 1400, 1250, 1500, 1900];
  const transfers = [80, 115, 95, 160, 90, 135, 75, 90, 130, 80, 105, 125];
  const noise = [1.08, 0.92, 1.14, 0.83, 1.22, 0.96, 0.9, 1.04, 0.88, 1.16, 0.94, 1.1];

  let cachedPayload = null;

  function recomputeDemoPayload(payload) {
    if (!payload || !Array.isArray(payload.months)) return payload;
    const latestView = payload.views?.[payload.months.at(-1)] || payload.views?.All || {};
    const defaultCategories = [
      { bucket: 'Rent', amount: 2915 },
      { bucket: 'Groceries', amount: 616 },
      { bucket: 'Restaurants Bars', amount: 462 },
      { bucket: 'Travel', amount: 454 },
      { bucket: 'Shopping', amount: 329 },
      { bucket: 'Fitness Wellness', amount: 242 },
      { bucket: 'Transportation', amount: 286 },
      { bucket: 'Subscriptions', amount: 121 }
    ];
    const categories = (latestView.spendBreakdown?.length ? latestView.spendBreakdown : defaultCategories)
      .map((row) => ({ bucket: row.bucket, amount: Number(row.amount || 0) }));
    const categoryBase = categories.reduce((sum, row) => sum + row.amount, 0) || 1;
    const views = {};
    const monthly = [];
    const categoryMonth = [];

    payload.months.forEach((month, index) => {
      const inflows = income[index] ?? income.at(-1);
      const totalSpend = spend[index] ?? spend.at(-1);
      const investmentAmount = investments[index] ?? investments.at(-1);
      const transferAmount = transfers[index] ?? transfers.at(-1);
      const outflows = round2(totalSpend + investmentAmount + transferAmount);
      const retained = round2(inflows - outflows);
      const savingsRate = round2(retained / inflows);
      const monthNoise = noise[index] ?? 1;
      const spendBreakdown = categories.map((row, catIndex) => ({
        bucket: row.bucket,
        amount: round2(totalSpend * (row.amount / categoryBase) * (catIndex % 2 ? 2 - monthNoise : monthNoise))
      }));
      const scale = totalSpend / (spendBreakdown.reduce((sum, row) => sum + row.amount, 0) || 1);
      spendBreakdown.forEach((row) => { row.amount = round2(row.amount * scale); });
      spendBreakdown[0].amount = round2(spendBreakdown[0].amount + totalSpend - spendBreakdown.reduce((sum, row) => sum + row.amount, 0));
      spendBreakdown.forEach((row) => categoryMonth.push({ month, bucket: row.bucket, amount: row.amount }));
      views[month] = {
        summary: {
          transactions: 38 + index * 3,
          inflows,
          outflows,
          retained,
          savingsRate,
          totalSpend,
          investments: investmentAmount,
          transfers: transferAmount,
          cashInRows: 2,
          cashOutRows: 36 + index * 3
        },
        allocationLinks: [
          { source: 'Payroll', target: 'Available Cash', value: inflows },
          { source: 'Available Cash', target: 'Total Spend', value: totalSpend },
          { source: 'Available Cash', target: 'Investments', value: investmentAmount },
          { source: 'Available Cash', target: 'Transfers', value: transferAmount },
          retained >= 0
            ? { source: 'Available Cash', target: 'Retained Cash', value: retained }
            : { source: 'Prior Cash Buffer', target: 'Available Cash', value: Math.abs(retained) }
        ],
        spendLinks: spendBreakdown.map((row) => ({ source: 'Total Spend', target: row.bucket, value: row.amount })),
        spendBreakdown
      };
      monthly.push({ month, inflows, outflows, retained, totalSpend, savingsRate });
    });

    const totals = { transactions: 0, inflows: 0, outflows: 0, retained: 0, totalSpend: 0, investments: 0, transfers: 0, cashInRows: 0, cashOutRows: 0 };
    Object.values(views).forEach((view) => Object.keys(totals).forEach((key) => { totals[key] += Number(view.summary[key] || 0); }));
    Object.keys(totals).forEach((key) => { totals[key] = round2(totals[key]); });
    totals.retained = round2(totals.inflows - totals.outflows);
    totals.savingsRate = round2(totals.retained / totals.inflows);
    const bucketTotals = new Map();
    categoryMonth.forEach((row) => bucketTotals.set(row.bucket, round2((bucketTotals.get(row.bucket) || 0) + row.amount)));
    const totalBreakdown = [...bucketTotals.entries()]
      .map(([bucket, amount]) => ({ bucket, amount: round2(amount) }))
      .sort((a, b) => b.amount - a.amount);
    views.All = {
      summary: totals,
      allocationLinks: [
        { source: 'Payroll', target: 'Available Cash', value: totals.inflows },
        { source: 'Available Cash', target: 'Total Spend', value: totals.totalSpend },
        { source: 'Available Cash', target: 'Investments', value: totals.investments },
        { source: 'Available Cash', target: 'Transfers', value: totals.transfers },
        totals.retained >= 0
          ? { source: 'Available Cash', target: 'Retained Cash', value: totals.retained }
          : { source: 'Prior Cash Buffer', target: 'Available Cash', value: Math.abs(totals.retained) }
      ],
      spendLinks: totalBreakdown.map((row) => ({ source: 'Total Spend', target: row.bucket, value: row.amount })),
      spendBreakdown: totalBreakdown
    };

    payload.views = views;
    payload.monthly = monthly;
    payload.categoryMonth = categoryMonth;
    payload.notes = [];
    cachedPayload = payload;
    return payload;
  }

  const nativeFetch = window.fetch.bind(window);
  window.fetch = async (...args) => {
    const response = await nativeFetch(...args);
    const url = String(args[0]?.url || args[0] || '');
    if (url.includes('finance-payload.json')) {
      const originalJson = response.json.bind(response);
      response.json = async () => recomputeDemoPayload(await originalJson());
    }
    return response;
  };

  function injectStyles() {
    if (document.getElementById('demoEnhancementStyles')) return;
    const style = document.createElement('style');
    style.id = 'demoEnhancementStyles';
    style.textContent = `
      .net-worth-trend-panel { min-height: 760px; }
      .net-worth-chart-wrap { min-height: 570px; }
      .net-worth-chart-wrap svg { min-width: 1040px; }
      .chart-legend { display: flex; flex-wrap: wrap; gap: 14px; margin-top: 16px; align-items: center; }
      .chart-legend-item { display: inline-flex; align-items: center; gap: 8px; color: var(--ink-soft); font-size: 0.9rem; font-weight: 800; }
      .chart-legend-swatch { width: 14px; height: 14px; border-radius: 4px; display: inline-block; box-shadow: inset 0 0 0 1px rgba(43,41,37,0.12); }
      .networth-axis { stroke: rgba(43,41,37,0.13); }
      .networth-bar-segment { transition: opacity 140ms ease; }
      .networth-bar-segment:hover { opacity: 0.84; }
      .networth-total-line { fill: none; stroke: #2b2925; stroke-width: 3.5; stroke-linecap: round; stroke-linejoin: round; }
      .networth-total-dot { fill: #2b2925; stroke: #fffdf8; stroke-width: 2; }
      .networth-label { fill: var(--ink-soft); font-size: 12px; font-weight: 800; }
      .networth-top-label { fill: var(--ink-soft); font-size: 13px; font-weight: 900; }
      .review-grid-single { grid-template-columns: 1fr !important; }
    `;
    document.head.append(style);
  }

  function renderNetWorthStackedChart(payload) {
    const svg = document.querySelector('#netWorthTrend');
    if (!svg || !payload?.netWorth?.balancesByMonth || svg.querySelector('[data-networth-stacked]')) return;
    svg.setAttribute('viewBox', '0 0 1240 620');
    svg.setAttribute('aria-label', 'Net worth stacked monthly bar chart');
    const months = payload.netWorth.series.map((row) => row.month);
    const latestMonth = payload.netWorth.latestMonth;
    const latestRows = payload.netWorth.balancesByMonth[latestMonth] || [];
    const accounts = latestRows.map((row) => row.account);
    const colorMap = {
      'Taxable Brokerage': '#2f3328',
      '401k': '#596678',
      'High Yield Savings': '#5dcaa5',
      'Roth IRA': '#d8a255',
      'Checking Cash': '#d85a30',
      'HSA': '#8a8177'
    };
    const fallback = ['#2f3328', '#596678', '#5dcaa5', '#d8a255', '#d85a30', '#8a8177', '#b68b69'];
    const accountColor = (account, index) => colorMap[account] || fallback[index % fallback.length];
    const rows = months.map((month) => {
      const balances = payload.netWorth.balancesByMonth[month] || [];
      const balanceMap = Object.fromEntries(balances.map((row) => [row.account, Number(row.amount || 0)]));
      const total = balances.reduce((sum, row) => sum + Number(row.amount || 0), 0);
      return { month, total, values: accounts.map((account) => ({ account, value: balanceMap[account] || 0 })) };
    });
    const width = 1240;
    const height = 620;
    const pad = { top: 42, right: 34, bottom: 76, left: 82 };
    const chartWidth = width - pad.left - pad.right;
    const chartHeight = height - pad.top - pad.bottom;
    const maxTotal = Math.max(...rows.map((row) => row.total), 1);
    const maxY = Math.ceil((maxTotal * 1.12) / 50000) * 50000;
    const y = (value) => pad.top + chartHeight - (value / maxY) * chartHeight;
    const groupWidth = chartWidth / rows.length;
    const barWidth = Math.min(62, groupWidth * 0.62);
    const x = (index) => pad.left + groupWidth * index + (groupWidth - barWidth) / 2;
    const xCenter = (index) => x(index) + barWidth / 2;
    let markup = '<g data-networth-stacked="true">';
    for (let i = 0; i <= 5; i++) {
      const tickValue = (maxY / 5) * i;
      const tickY = y(tickValue);
      markup += `<line class="networth-axis" x1="${pad.left}" y1="${tickY}" x2="${width - pad.right}" y2="${tickY}"></line><text class="networth-label" x="${pad.left - 12}" y="${tickY + 4}" text-anchor="end">${money(tickValue)}</text>`;
    }
    rows.forEach((row, index) => {
      let running = 0;
      row.values.forEach((segment, segmentIndex) => {
        const y0 = y(running);
        const y1 = y(running + segment.value);
        const rectHeight = Math.max(0, y0 - y1);
        markup += `<rect class="networth-bar-segment" x="${x(index)}" y="${y1}" width="${barWidth}" height="${rectHeight}" rx="4" fill="${accountColor(segment.account, segmentIndex)}" data-tooltip="${monthName(row.month)} ${segment.account}: ${money(segment.value)}"></rect>`;
        running += segment.value;
      });
      if (index % 2 === 0 || index === rows.length - 1) {
        markup += `<text class="networth-label" x="${xCenter(index)}" y="${height - 22}" text-anchor="middle">${row.month.slice(2)}</text>`;
      }
    });
    const linePoints = rows.map((row, index) => `${xCenter(index)},${y(row.total)}`).join(' ');
    markup += `<polyline class="networth-total-line" points="${linePoints}"></polyline>`;
    rows.forEach((row, index) => {
      markup += `<circle class="networth-total-dot" cx="${xCenter(index)}" cy="${y(row.total)}" r="5" data-tooltip="${monthName(row.month)} total net worth: ${money(row.total)}"></circle>`;
    });
    const last = rows.at(-1);
    markup += `<line x1="${xCenter(rows.length - 1)}" y1="${y(last.total)}" x2="${xCenter(rows.length - 1)}" y2="${height - pad.bottom}" stroke="rgba(43,41,37,0.18)" stroke-dasharray="6 8"></line><text class="networth-top-label" x="${width - pad.right}" y="${y(last.total) - 14}" text-anchor="end">${money(last.total)} through ${monthName(last.month)}</text></g>`;
    svg.innerHTML = markup;
    let legend = document.querySelector('#netWorthLegend');
    if (!legend) {
      legend = document.createElement('div');
      legend.id = 'netWorthLegend';
      legend.className = 'chart-legend';
      svg.closest('.trend-wrap')?.after(legend);
    }
    legend.innerHTML = [
      ...accounts.map((account, index) => ({ label: account, color: accountColor(account, index) })),
      { label: 'Total net worth', color: '#2b2925' }
    ].map((item) => `<div class="chart-legend-item"><span class="chart-legend-swatch" style="background:${item.color}"></span><span>${item.label}</span></div>`).join('');
  }

  function addMonthlyLegend() {
    const svg = document.querySelector('#monthlyTrend');
    if (!svg || document.querySelector('#monthlyTrendLegend')) return;
    const legend = document.createElement('div');
    legend.id = 'monthlyTrendLegend';
    legend.className = 'chart-legend';
    legend.innerHTML = [
      { label: 'Inflows', color: '#8a8177' },
      { label: 'Outflows', color: '#a32d2d' },
      { label: 'Spend', color: '#d85a30' },
      { label: 'Retained', color: '#5dcaa5' }
    ].map((item) => `<div class="chart-legend-item"><span class="chart-legend-swatch" style="background:${item.color}"></span><span>${item.label}</span></div>`).join('');
    svg.closest('.trend-wrap')?.after(legend);
  }

  function hideDemoNotes() {
    const notes = document.querySelector('#noteList');
    const panel = notes?.closest('.panel');
    if (panel) panel.style.display = 'none';
    const grid = notes?.closest('.dashboard-grid');
    if (grid) grid.classList.add('review-grid-single');
  }

  let queued = false;
  function enhance() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      injectStyles();
      if (cachedPayload) renderNetWorthStackedChart(cachedPayload);
      addMonthlyLegend();
      hideDemoNotes();
    });
  }

  window.addEventListener('DOMContentLoaded', () => {
    enhance();
    new MutationObserver(enhance).observe(document.body, { childList: true, subtree: true });
  });
})();
