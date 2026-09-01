/* ============================================================
   RevenueGuard  |  Dashboard JavaScript
   Chart.js 4  +  Fetch API
   ============================================================ */

'use strict';

// ── Chart.js global defaults ──────────────────────────────
Chart.defaults.color           = '#8892a4';
Chart.defaults.borderColor     = '#2a2f45';
Chart.defaults.font.family     = "'Segoe UI', system-ui, sans-serif";
Chart.defaults.font.size       = 12;
Chart.defaults.plugins.legend.labels.boxWidth = 12;

const PALETTE = {
  primary : '#6366f1',
  green   : '#22c55e',
  blue    : '#38bdf8',
  orange  : '#fb923c',
  red     : '#f87171',
  purple  : '#c084fc',
  yellow  : '#fbbf24',
  teal    : '#2dd4bf',
};
const PALETTE_ARR = Object.values(PALETTE);

function alphaColor(hex, a) {
  const r = parseInt(hex.slice(1,3),16);
  const g = parseInt(hex.slice(3,5),16);
  const b = parseInt(hex.slice(5,7),16);
  return `rgba(${r},${g},${b},${a})`;
}

// ── State ─────────────────────────────────────────────────
const charts = {};   // keyed by canvas id

// ── Helpers ───────────────────────────────────────────────
const $ = id => document.getElementById(id);
const fmt  = n  => n == null ? '—' : Number(n).toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2});
const fmtK = n  => n == null ? '—' : (n >= 1000 ? '$' + (n/1000).toFixed(1) + 'k' : '$' + Number(n).toFixed(2));

async function apiFetch(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function showLoading(show) {
  $('loading-overlay').classList.toggle('hidden', !show);
}

function destroyChart(id) {
  if (charts[id]) { charts[id].destroy(); delete charts[id]; }
}

function makeChart(id, config) {
  destroyChart(id);
  charts[id] = new Chart($(id), config);
}

// ── Navigation ────────────────────────────────────────────
const SECTIONS = {
  overview  : { title: 'Sales Overview',        sub: 'All channels · Jan 2025 – Dec 2025' },
  leakage   : { title: 'Revenue Leakage',       sub: 'Cancellations, returns, refunds & over-discounting' },
  products  : { title: 'Product Performance',   sub: 'Revenue, units sold & profit margins' },
  customers : { title: 'Customer Insights',     sub: 'Lifetime value & segment analysis' },
  discounts : { title: 'Discount Effectiveness',sub: 'Code usage, discount rate & revenue impact' },
};

document.querySelectorAll('.nav-item').forEach(link => {
  link.addEventListener('click', e => {
    e.preventDefault();
    const sec = link.dataset.section;
    document.querySelectorAll('.nav-item').forEach(l => l.classList.remove('active'));
    link.classList.add('active');
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
    $('section-' + sec).classList.add('active');
    $('page-title').textContent    = SECTIONS[sec].title;
    $('page-subtitle').textContent = SECTIONS[sec].sub;
    loadSection(sec);
  });
});

$('refresh-btn').addEventListener('click', () => {
  const active = document.querySelector('.nav-item.active');
  if (active) loadSection(active.dataset.section);
});

// ── Section loader ────────────────────────────────────────
async function loadSection(name) {
  showLoading(true);
  try {
    switch (name) {
      case 'overview' : await loadOverview();   break;
      case 'leakage'  : await loadLeakage();    break;
      case 'products' : await loadProducts();   break;
      case 'customers': await loadCustomers();  break;
      case 'discounts': await loadDiscounts();  break;
    }
    $('db-status').classList.remove('error');
  } catch (err) {
    console.error(err);
    $('db-status').classList.add('error');
    $('db-status').title = 'DB error – check console';
  } finally {
    showLoading(false);
  }
}

// ════════════════════════════════════════════════════════
//  OVERVIEW
// ════════════════════════════════════════════════════════
async function loadOverview() {
  const [kpis, monthly, cats, pays, cancelTrend] = await Promise.all([
    apiFetch('/api/kpis'),
    apiFetch('/api/monthly-revenue'),
    apiFetch('/api/categories'),
    apiFetch('/api/payments'),
    apiFetch('/api/cancellation-trend'),
  ]);

  // KPI cards
  $('kv-gross').textContent         = '$' + fmt(kpis.gross_revenue);
  $('kv-net').textContent           = '$' + fmt(kpis.net_revenue);
  $('kv-orders').textContent        = kpis.total_orders;
  $('kv-completed-sub').textContent = kpis.completed + ' completed';
  $('kv-aov').textContent           = '$' + fmt(kpis.avg_order_value);
  $('kv-cancel').textContent        = kpis.cancellation_rate + '%';
  $('kv-cancel-sub').textContent    = kpis.cancelled + ' orders cancelled';
  $('kv-return').textContent        = kpis.return_rate + '%';
  $('kv-return-sub').textContent    = kpis.returned + ' orders returned';

  // Revenue trend line chart
  const labels = monthly.map(r => r.month_label);
  makeChart('chart-revenue-trend', {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'Gross Revenue',
          data: monthly.map(r => r.gross_revenue),
          borderColor: PALETTE.primary,
          backgroundColor: alphaColor(PALETTE.primary, .15),
          fill: true,
          tension: .4,
          pointRadius: 4,
          pointHoverRadius: 7,
        },
        {
          label: 'Net Revenue',
          data: monthly.map(r => r.net_revenue),
          borderColor: PALETTE.green,
          backgroundColor: alphaColor(PALETTE.green, .1),
          fill: true,
          tension: .4,
          pointRadius: 4,
          pointHoverRadius: 7,
        },
      ],
    },
    options: {
      responsive: true,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { display: false } },
      scales: {
        y: { ticks: { callback: v => '$' + (v/1000).toFixed(1) + 'k' } },
        x: { grid: { display: false } },
      },
    },
  });

  // Category donut
  makeChart('chart-categories', {
    type: 'doughnut',
    data: {
      labels: cats.map(r => r.category),
      datasets: [{
        data: cats.map(r => r.revenue),
        backgroundColor: PALETTE_ARR,
        borderColor: '#1a1d27',
        borderWidth: 2,
        hoverOffset: 8,
      }],
    },
    options: {
      responsive: true,
      cutout: '62%',
      plugins: {
        legend: { position: 'right', labels: { padding: 14 } },
        tooltip: { callbacks: { label: ctx => ' $' + fmt(ctx.raw) } },
      },
    },
  });

  // Payments bar
  makeChart('chart-payments', {
    type: 'bar',
    data: {
      labels: pays.map(r => r.payment_method),
      datasets: [{
        data: pays.map(r => r.revenue),
        backgroundColor: [PALETTE.primary, PALETTE.blue, PALETTE.orange],
        borderRadius: 6,
        borderSkipped: false,
      }],
    },
    options: {
      indexAxis: 'y',
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { callback: v => '$' + (v/1000).toFixed(1)+'k' } },
        y: { grid: { display: false } },
      },
    },
  });

  // Cancellation trend line
  makeChart('chart-cancel-trend', {
    type: 'line',
    data: {
      labels: cancelTrend.map(r => r.month_label),
      datasets: [{
        label: 'Cancellation Rate %',
        data: cancelTrend.map(r => r.cancellation_rate_pct),
        borderColor: PALETTE.red,
        backgroundColor: alphaColor(PALETTE.red, .12),
        fill: true,
        tension: .4,
        pointRadius: 4,
        pointHoverRadius: 7,
      }],
    },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        y: { ticks: { callback: v => v + '%' }, suggestedMax: 30 },
        x: { grid: { display: false } },
      },
    },
  });
}

// ════════════════════════════════════════════════════════
//  LEAKAGE
// ════════════════════════════════════════════════════════
async function loadLeakage() {
  const data = await apiFetch('/api/leakage');

  // KPI cards dynamically
  const kpiGrid = $('leakage-kpi-grid');
  const colorMap = {
    Cancellations   : { accent: 'accent-red',    icon: '🚫' },
    Returns         : { accent: 'accent-orange',  icon: '↩️' },
    Refunds         : { accent: 'accent-purple',  icon: '💸' },
    'Excess Discounts': { accent: 'accent-blue',  icon: '🏷️' },
  };
  kpiGrid.innerHTML = data.map(r => {
    const m = colorMap[r.leakage_type] || { accent: '', icon: '⚠️' };
    return `
      <div class="kpi-card ${m.accent}">
        <div class="kpi-label">${m.icon}  ${r.leakage_type}</div>
        <div class="kpi-value">$${fmt(r.leakage_amount)}</div>
        <div class="kpi-sub">${r.order_count} orders · ${r.pct_of_gross}% of gross</div>
      </div>`;
  }).join('');

  // Donut
  const donutColors = [PALETTE.red, PALETTE.orange, PALETTE.purple, PALETTE.blue];
  makeChart('chart-leakage-donut', {
    type: 'doughnut',
    data: {
      labels: data.map(r => r.leakage_type),
      datasets: [{
        data: data.map(r => r.leakage_amount),
        backgroundColor: donutColors,
        borderColor: '#1a1d27',
        borderWidth: 2,
        hoverOffset: 10,
      }],
    },
    options: {
      cutout: '60%',
      plugins: {
        legend: { position: 'bottom', labels: { padding: 16 } },
        tooltip: { callbacks: { label: ctx => ' $' + fmt(ctx.raw) + ' (' + data[ctx.dataIndex].pct_of_gross + '%)' } },
      },
    },
  });

  // Bar
  makeChart('chart-leakage-bar', {
    type: 'bar',
    data: {
      labels: data.map(r => r.leakage_type),
      datasets: [{
        label: 'Amount Lost ($)',
        data: data.map(r => r.leakage_amount),
        backgroundColor: donutColors,
        borderRadius: 8,
        borderSkipped: false,
      }],
    },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        y: { ticks: { callback: v => '$' + v.toFixed(0) } },
        x: { grid: { display: false } },
      },
    },
  });

  // Table
  const tbody = document.querySelector('#tbl-leakage tbody');
  tbody.innerHTML = data.map(r => `
    <tr>
      <td><strong>${r.leakage_type}</strong></td>
      <td>${r.order_count}</td>
      <td>$${fmt(r.leakage_amount)}</td>
      <td>
        <span class="badge ${r.pct_of_gross > 5 ? 'badge-high' : r.pct_of_gross > 2 ? 'badge-med' : 'badge-low'}">
          ${r.pct_of_gross}%
        </span>
      </td>
    </tr>`).join('');
}

// ════════════════════════════════════════════════════════
//  PRODUCTS
// ════════════════════════════════════════════════════════
let allProducts = [];

async function loadProducts() {
  allProducts = await apiFetch('/api/products');
  renderProductCharts(allProducts);
  renderProductTable(allProducts);
}

function renderProductCharts(data) {
  const top10 = data.slice(0, 10);

  makeChart('chart-top-products', {
    type: 'bar',
    data: {
      labels: top10.map(r => r.product_name.length > 22 ? r.product_name.slice(0,22)+'…' : r.product_name),
      datasets: [
        {
          label: 'Revenue ($)',
          data: top10.map(r => r.revenue),
          backgroundColor: alphaColor(PALETTE.primary, .8),
          borderRadius: 6,
          borderSkipped: false,
        },
        {
          label: 'Gross Profit ($)',
          data: top10.map(r => r.gross_profit),
          backgroundColor: alphaColor(PALETTE.green, .8),
          borderRadius: 6,
          borderSkipped: false,
        },
      ],
    },
    options: {
      plugins: { legend: { position: 'top' } },
      scales: {
        y: { ticks: { callback: v => '$' + (v/1000).toFixed(1)+'k' } },
        x: { grid: { display: false } },
      },
    },
  });

  makeChart('chart-margin-scatter', {
    type: 'scatter',
    data: {
      datasets: [{
        label: 'Product',
        data: data.map(r => ({ x: r.units_sold, y: r.profit_margin_pct, label: r.product_name })),
        backgroundColor: PALETTE_ARR.map(c => alphaColor(c, .75)),
        pointRadius: 7,
        pointHoverRadius: 10,
      }],
    },
    options: {
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => `${ctx.raw.label}: ${ctx.raw.x} units, ${ctx.raw.y}% margin`,
          },
        },
      },
      scales: {
        x: { title: { display: true, text: 'Units Sold' } },
        y: { title: { display: true, text: 'Margin %' }, ticks: { callback: v => v + '%' } },
      },
    },
  });
}

function renderProductTable(data) {
  const tbody = document.querySelector('#tbl-products tbody');
  tbody.innerHTML = data.map(r => {
    const margin = parseFloat(r.profit_margin_pct) || 0;
    const cls = margin >= 50 ? 'badge-low' : margin >= 30 ? 'badge-med' : 'badge-high';
    return `
      <tr>
        <td><strong>${r.product_name}</strong></td>
        <td>${r.category}</td>
        <td>${r.units_sold}</td>
        <td>$${fmt(r.revenue)}</td>
        <td>$${fmt(r.gross_profit)}</td>
        <td><span class="badge ${cls}">${margin.toFixed(1)}%</span></td>
      </tr>`;
  }).join('');
}

// Product search
$('product-search').addEventListener('input', function () {
  const q = this.value.toLowerCase();
  const filtered = allProducts.filter(r => r.product_name.toLowerCase().includes(q) || r.category.toLowerCase().includes(q));
  renderProductTable(filtered);
});

// ════════════════════════════════════════════════════════
//  CUSTOMERS
// ════════════════════════════════════════════════════════
async function loadCustomers() {
  const [customers, segments] = await Promise.all([
    apiFetch('/api/customers'),
    apiFetch('/api/customers/segments'),
  ]);

  const segColors = { VIP: PALETTE.purple, Returning: PALETTE.blue, New: PALETTE.green };
  const segColArr = segments.map(s => segColors[s.segment] || PALETTE.yellow);

  // Donut by revenue
  makeChart('chart-segments', {
    type: 'doughnut',
    data: {
      labels: segments.map(r => r.segment),
      datasets: [{
        data: segments.map(r => r.revenue),
        backgroundColor: segColArr,
        borderColor: '#1a1d27',
        borderWidth: 2,
        hoverOffset: 8,
      }],
    },
    options: {
      cutout: '60%',
      plugins: {
        legend: { position: 'bottom' },
        tooltip: { callbacks: { label: ctx => ' $' + fmt(ctx.raw) } },
      },
    },
  });

  // Grouped bar: orders vs avg order value
  makeChart('chart-segment-compare', {
    type: 'bar',
    data: {
      labels: segments.map(r => r.segment),
      datasets: [
        {
          label: 'Total Orders',
          data: segments.map(r => r.orders),
          backgroundColor: segColArr.map(c => alphaColor(c, .7)),
          borderRadius: 6,
          yAxisID: 'y',
        },
        {
          label: 'Avg Order Value ($)',
          data: segments.map(r => r.avg_order_value),
          backgroundColor: segColArr.map(c => alphaColor(c, .35)),
          borderRadius: 6,
          yAxisID: 'y1',
        },
      ],
    },
    options: {
      plugins: { legend: { position: 'top' } },
      scales: {
        y:  { position: 'left',  title: { display: true, text: 'Orders' } },
        y1: { position: 'right', title: { display: true, text: 'Avg Order ($)' }, grid: { drawOnChartArea: false } },
        x:  { grid: { display: false } },
      },
    },
  });

  // Table
  const tbody = document.querySelector('#tbl-customers tbody');
  const segClass = { VIP: 'badge-vip', Returning: 'badge-returning', New: 'badge-new' };
  tbody.innerHTML = customers.map(r => `
    <tr>
      <td><strong>${r.full_name}</strong></td>
      <td><span class="badge ${segClass[r.segment] || ''}">${r.segment}</span></td>
      <td>${r.country}</td>
      <td>${r.total_orders}</td>
      <td>$${fmt(r.lifetime_value)}</td>
      <td>$${fmt(r.avg_order_value)}</td>
      <td>${r.last_order || '—'}</td>
    </tr>`).join('');
}

// ════════════════════════════════════════════════════════
//  DISCOUNTS
// ════════════════════════════════════════════════════════
async function loadDiscounts() {
  const data = await apiFetch('/api/discounts');

  // Grouped bar: discount given vs revenue
  makeChart('chart-discount-compare', {
    type: 'bar',
    data: {
      labels: data.map(r => r.code),
      datasets: [
        {
          label: 'Revenue Generated ($)',
          data: data.map(r => r.revenue_generated),
          backgroundColor: alphaColor(PALETTE.green, .75),
          borderRadius: 6,
        },
        {
          label: 'Total Discount Given ($)',
          data: data.map(r => r.total_discount_given),
          backgroundColor: alphaColor(PALETTE.red, .75),
          borderRadius: 6,
        },
      ],
    },
    options: {
      plugins: { legend: { position: 'top' } },
      scales: {
        y: { ticks: { callback: v => '$' + v.toFixed(0) } },
        x: { grid: { display: false } },
      },
    },
  });

  // Horizontal bar: discount rate %
  makeChart('chart-discount-rate', {
    type: 'bar',
    data: {
      labels: data.map(r => r.code),
      datasets: [{
        label: 'Discount Rate %',
        data: data.map(r => r.discount_rate_pct),
        backgroundColor: data.map(r =>
          r.discount_rate_pct > 25 ? alphaColor(PALETTE.red, .8)
          : r.discount_rate_pct > 15 ? alphaColor(PALETTE.orange, .8)
          : alphaColor(PALETTE.green, .8)
        ),
        borderRadius: 6,
        borderSkipped: false,
      }],
    },
    options: {
      indexAxis: 'y',
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { callback: v => v + '%' }, suggestedMax: 50 },
        y: { grid: { display: false } },
      },
    },
  });

  // Table
  const tbody = document.querySelector('#tbl-discounts tbody');
  tbody.innerHTML = data.map(r => {
    const rate = parseFloat(r.discount_rate_pct) || 0;
    const cls  = rate > 25 ? 'badge-high' : rate > 15 ? 'badge-med' : 'badge-low';
    return `
      <tr>
        <td><strong>${r.code}</strong></td>
        <td>${r.discount_type}</td>
        <td>${r.discount_type === 'percentage' ? r.discount_value + '%' : '$' + fmt(r.discount_value)}</td>
        <td>${r.times_applied}</td>
        <td>$${fmt(r.total_discount_given)}</td>
        <td>$${fmt(r.revenue_generated)}</td>
        <td><span class="badge ${cls}">${rate.toFixed(1)}%</span></td>
      </tr>`;
  }).join('');
}

// ── Boot ─────────────────────────────────────────────────
(async () => {
  await loadSection('overview');
})();
