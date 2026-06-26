(() => {
  const money = (value) => `$${Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
  const pct = (value) => `${(Number(value || 0) * 100).toFixed(1)}%`;
  const monthName = (value) => {
    if (!value) return 'Unknown';
    const [year, month] = value.split('-').map(Number);
    return new Date(year, month - 1, 1).toLocaleDateString(undefined, { month: 'short', year: 'numeric' });
  };
  const round2 = (value) => Math.round(Number(value || 0) * 100) / 100;

  const accountColors = {
    'Taxable Brokerage': '#2b2925',
    '401k': '#5e6654',
    'High Yield Savings': '#9d927f',
    'Roth IRA': '#c79a54',
    'Checking Cash': '#b75a3a',
    'HSA': '#d4cbb8',
    'Total net worth': '#1f1d1a'
  };
  const fallbackColors = ['#2b2925', '#5e6654', '#9d927f', '#c79a54', '#b75a3a', '#d4cbb8'];
  const accountColor = (account, index) => accountColors[account] || fallbackColors[index % fallbackColors.length];

  const cashInputs = {
    income: [9650, 9875, 10125, 9825, 10450, 11850, 10075, 10150, 10250, 10125, 10200, 11100],
    spend: [4920, 5385, 4710, 9100, 5240, 9900, 4880, 5045, 8800, 5190, 8700, 6425],
    investments: [900, 1050, 1250, 950, 1450, 2100, 1100, 1200, 1400, 1250, 1500, 1900],
    transfers: [80, 115, 95, 160, 90, 135, 75, 90, 130, 80, 105, 125],
    noise: [1.08, 0.92, 1.14, 0.83, 1.22, 0.96, 0.9, 1.04, 0.88, 1.16, 0.94, 1.1]
  };

  const accountSeries = {
    'Taxable Brokerage': [48000, 51000, 54000, 53500, 58000, 61000, 60000, 65500, 68400, 66700, 71000, 72732],
    '401k': [48000, 49000, 50500, 51000, 53300, 55700, 54800, 58500, 60300, 60800, 63800, 65076],
    'High Yield Savings': [39500, 38600, 43000, 39600, 44800, 46200, 44200, 48300, 50300, 47900, 49200, 47212],
    'Roth IRA': [27000, 28500, 29800, 30400, 32600, 33800, 33500, 35600, 37000, 37400, 38600, 39045.6],
    'Checking Cash': [11500, 9800, 14200, 8800, 13500, 5900, 12300, 13600, 13200, 10000, 15000, 21692],
    'HSA': [4400, 5000, 5300, 4300, 3500, 8600, 5000, 3800, 2700, 5800, 5100, 9442.4]
  };

  let cachedPayload = null;

  function rewriteCashflow(payload) {
    const latestView = payload.views?.[payload.months.at(-1)] || payload.views?.All || {};
    const defaults = [
      { bucket: 'Rent', amount: 2915 },
      { bucket: 'Groceries', amount: 616 },
      { bucket: 'Restaurants Bars', amount: 462 },
      { bucket: 'Travel', amount: 454 },
      { bucket: 'Shopping', amount: 329 },
      { bucket: 'Fitness Wellness', amount: 242 },
      { bucket: 'Transportation', amount: 286 },
      { bucket: 'Subscriptions', amount: 121 }
    ];
    const categories = (latestView.spendBreakdown?.length ? latestView.spendBreakdown : defaults)
      .map((row) => ({ bucket: row.bucket, amount: Number(row.amount || 0) }));
    const categoryBase = categories.reduce((sum, row) => sum + row.amount, 0) || 1;
    const views = {};
    const monthly = [];
    const categoryMonth = [];

    payload.months.forEach((month, index) => {
      const inflows = cashInputs.income[index] ?? cashInputs.income.at(-1);
      const totalSpend = cashInputs.spend[index] ?? cashInputs.spend.at(-1);
      const investmentAmount = cashInputs.investments[index] ?? cashInputs.investments.at(-1);
      const transferAmount = cashInputs.transfers[index] ?? cashInputs.transfers.at(-1);
      const outflows = round2(totalSpend + investmentAmount + transferAmount);
      const retained = round2(inflows - outflows);
      const savingsRate = round2(retained / inflows);
      const noise = cashInputs.noise[index] ?? 1;
      const spendBreakdown = categories.map((row, categoryIndex) => ({
        bucket: row.bucket,
        amount: round2(totalSpend * (row.amount / categoryBase) * (categoryIndex % 2 ? 2 - noise : noise))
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
          retained < 0 ? { source: 'Prior Cash Buffer', target: 'Available Cash', value: Math.abs(retained) } : null,
          { source: 'Available Cash', target: 'Total Spend', value: totalSpend },
          { source: 'Available Cash', target: 'Investments', value: investmentAmount },
          { source: 'Available Cash', target: 'Transfers', value: transferAmount },
          retained >= 0 ? { source: 'Available Cash', target: 'Retained Cash', value: retained } : null
        ].filter(Boolean),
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
        totals.retained < 0 ? { source: 'Prior Cash Buffer', target: 'Available Cash', value: Math.abs(totals.retained) } : null,
        { source: 'Available Cash', target: 'Total Spend', value: totals.totalSpend },
        { source: 'Available Cash', target: 'Investments', value: totals.investments },
        { source: 'Available Cash', target: 'Transfers', value: totals.transfers },
        totals.retained >= 0 ? { source: 'Available Cash', target: 'Retained Cash', value: totals.retained } : null
      ].filter(Boolean),
      spendLinks: totalBreakdown.map((row) => ({ source: 'Total Spend', target: row.bucket, value: row.amount })),
      spendBreakdown: totalBreakdown
    };

    payload.views = views;
    payload.monthly = monthly;
    payload.categoryMonth = categoryMonth;
  }

  function rewriteNetWorth(payload) {
    const accounts = Object.keys(accountSeries);
    const balancesByMonth = {};
    const series = payload.months.map((month, index) => {
      const rows = accounts.map((account) => ({ account, amount: Number(accountSeries[account][index] || accountSeries[account].at(-1)) }));
      const total = round2(rows.reduce((sum, row) => sum + row.amount, 0));
      balancesByMonth[month] = rows;
      return { month, netWorth: total };
    });
    payload.netWorth = {
      series,
      balancesByMonth,
      latestMonth: payload.months.at(-1)
    };
    payload.latestNetWorth = series.at(-1).netWorth;
  }

  function preparePayload(payload) {
    if (!payload?.months?.length) return payload;
    rewriteCashflow(payload);
    rewriteNetWorth(payload);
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
      response.json = async () => preparePayload(await originalJson());
    }
    return response;
  };

  function injectStyles() {
    if (document.getElementById('demoEnhancementStyles')) return;
    const style = document.createElement('style');
    style.id = 'demoEnhancementStyles';
    style.textContent = `
      .net-worth-layout { display: block !important; }
      .net-worth-layout > .panel:not(.net-worth-trend-panel) { display: none !important; }
      .net-worth-trend-panel { min-height: 760px; }
      .net-worth-chart-wrap { min-height: 570px; }
      .net-worth-chart-wrap svg, #netWorthTrend { min-width: 1040px; }
      .chart-legend { display: flex; flex-wrap: wrap; gap: 14px; margin-top: 16px; align-items: center; }
      .chart-legend-item { display: inline-flex; align-items: center; gap: 8px; color: var(--ink-soft); font-size: 0.9rem; font-weight: 800; }
      .chart-legend-swatch { width: 14px; height: 14px; border-radius: 4px; display: inline-block; box-shadow: inset 0 0 0 1px rgba(43,41,37,0.12); }
      .networth-axis { stroke: rgba(43,41,37,0.12); }
      .networth-bar-segment { transition: opacity 140ms ease; }
      .networth-bar-segment:hover { opacity: 0.84; }
      .networth-total-line { fill: none; stroke: #1f1d1a; stroke-width: 3.5; stroke-linecap: round; stroke-linejoin: round; }
      .networth-total-dot { fill: #1f1d1a; stroke: #fffdf8; stroke-width: 2; }
      .networth-label { fill: var(--ink-soft); font-size: 12px; font-weight: 800; }
      .networth-top-label { fill: var(--ink-soft); font-size: 13px; font-weight: 900; }
      .review-grid-single { grid-template-columns: 1fr !important; }
    `;
    document.head.append(style);
  }

  function renderNetWorthStackedChart(payload) {
    const svg = document.querySelector('#netWorthTrend');
    if (!svg || !payload?.netWorth?.balancesByMonth) return;
    if (svg.querySelector('[data-networth-stacked]')) return;
    svg.setAttribute('viewBox', '0 0 1240 620');
    svg.setAttribute('aria-label', 'Net worth stacked monthly bar chart');
    svg.closest('.trend-wrap')?.classList.add('net-worth-chart-wrap');

    const months = payload.netWorth.series.map((row) => row.month);
    const accounts = Object.keys(accountSeries);
    const rows = months.map((month) => {
      const balances = payload.netWorth.balancesByMonth[month] || [];
      const balanceMap = Object.fromEntries(balances.map((row) => [row.account, Number(row.amount || 0)]));
      const total = round2(balances.reduce((sum, row) => sum + Number(row.amount || 0), 0));
      return { month, total, values: accounts.map((account) => ({ account, value: balanceMap[account] || 0 })) };
    });

    const width = 1240;
    const height = 620;
    const pad = { top: 42, right: 34, bottom: 76, left: 82 };
    const chartWidth = width - pad.left - pad.right;
    const chartHeight = height - pad.top - pad.bottom;
    const maxY = Math.ceil((Math.max(...rows.map((row) => row.total), 1) * 1.12) / 50000) * 50000;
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
    legend.innerHTML = [...accounts, 'Total net worth'].map((account, index) => `
      <div class="chart-legend-item">
        <span class="chart-legend-swatch" style="background:${accountColor(account, index)}"></span>
        <span>${account}</span>
      </div>
    `).join('');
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

  function hideDemoNotesAndBalanceMix() {
    const notes = document.querySelector('#noteList');
    const notesPanel = notes?.closest('.panel');
    if (notesPanel) notesPanel.style.display = 'none';
    const reviewGrid = notes?.closest('.dashboard-grid');
    if (reviewGrid) reviewGrid.classList.add('review-grid-single');
    document.querySelectorAll('.net-worth-layout > .panel:not(.net-worth-trend-panel)').forEach((panel) => {
      panel.style.display = 'none';
    });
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
      hideDemoNotesAndBalanceMix();
    });
  }

  window.addEventListener('DOMContentLoaded', () => {
    enhance();
    new MutationObserver(enhance).observe(document.body, { childList: true, subtree: true });
  });
})();
