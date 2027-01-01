/* ============================================================
   RevenueGuard  |  Dashboard JS  v2
   Chart.js 4  ·  Fetch API  ·  Auth-aware
   ============================================================ */
'use strict';

// ── Chart.js global defaults ──────────────────────────────────────────────────
if (typeof Chart !== 'undefined') {
  Chart.defaults.color = '#33433D';
  Chart.defaults.borderColor = '#DEE6E0';
  Chart.defaults.font.family = "'Segoe UI', system-ui, sans-serif";
  Chart.defaults.font.size = 12;
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
  Chart.defaults.animation = false;
}

const PALETTE = {
  primary: '#173C36',
  green: '#367A66',
  blue: '#546A79',
  orange: '#B66A4B',
  red: '#994F3A',
  purple: '#66596D',
  yellow: '#85693B',
  teal: '#527F76',
};
const PALETTE_ARR = Object.values(PALETTE);

function alphaColor(hex, a) {
  const r = parseInt(hex.slice(1,3),16);
  const g = parseInt(hex.slice(3,5),16);
  const b = parseInt(hex.slice(5,7),16);
  return `rgba(${r},${g},${b},${a})`;
}

// ── State ─────────────────────────────────────────────────────────────────────
const charts = {};

// ── Helpers ───────────────────────────────────────────────────────────────────
const $  = id  => document.getElementById(id);
const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, character =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character]);
const fmt = n  => n == null ? '—'
  : Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/**
 * Fetch a JSON endpoint.
 * – Redirects to /login on 401 (session expired).
 * – Throws on any other non-OK response.
 */
async function apiFetch(url) {
  const res = await fetch(url, { credentials: 'same-origin', signal: reportRequest?.signal });
  if (res.status === 401 || res.redirected) {
    window.location.href = '/login';
    throw new Error('unauthenticated');
  }
  if (!res.ok) throw new Error(`HTTP ${res.status} on ${url}`);
  return res.json();
}

function showLoading(show) {
  const el = $('loading-overlay');
  if (el) el.classList.toggle('hidden', !show);
}

function destroyChart(id) {
  if (charts[id]) { charts[id].destroy(); delete charts[id]; }
}

function makeChart(id, config) {
  const el = $(id);
  if (!el) return;
  destroyChart(id);
  const fallback = $('#' + id + '-values') || document.createElement('details');
  fallback.id = id + '-values';
  const summary = document.createElement('summary');
  summary.textContent = 'Chart values';
  const values = document.createElement('ul');
  for (const dataset of config.data.datasets) {
    dataset.data.forEach((value, index) => {
      const item = document.createElement('li');
      const label = config.data.labels?.[index] || value?.label || dataset.label || '';
      const amount = Array.isArray(value) ? value.map(fmt).join(' to ') :
        value && typeof value === 'object' ? 'Units ' + value.x + ', margin ' + fmt(value.y) + '%' : fmt(value);
      item.textContent = [label, dataset.label !== label ? dataset.label : '', amount].filter(Boolean).join(' · ');
      values.append(item);
    });
  }
  fallback.replaceChildren(summary, values);
  el.after(fallback);
  el.hidden = !values.children.length || typeof Chart === 'undefined';
  fallback.hidden = false;
  if (!values.children.length) {
    summary.textContent = 'No data available';
    const item = document.createElement('li');
    item.textContent = 'There are no values for this report.';
    values.append(item);
  }
  if (!el.hidden) {
    config.options ??= {};
    config.options.animation = false;
    charts[id] = new Chart(el, config);
  }
}

function showEmptyState(show) {
  const es = $('empty-state');
  if (!es) return;
  es.classList.toggle('hidden', !show);
  // also hide/show all analytics sections when empty
  document.querySelectorAll('.section').forEach(s => {
    s.style.display = show ? 'none' : '';
  });
}

// ── Navigation ────────────────────────────────────────────────────────────────
const SECTIONS = {
  overview: ['Overview', 'Orders use order date. Recorded refunds use refund date.'],
  leakage: ['Reconciliation', 'Review order totals, line items and recorded refunds.'],
  products: ['Product performance', 'All time · Completed line-item gross and estimated margin at current cost.'],
  customers: ['Customer performance', 'All time · Completed merchandise after discounts by customer.'],
  discounts: ['Discount performance', 'All time · Completed discounts and merchandise after discounts.'],
  definitions: ['Metric definitions', 'How RevenueGuard calculates and dates each measure.'],
};
const performanceSections = ['products', 'customers', 'discounts'];
const period = $('report-period');
let activeSection = 'overview';
let hasData = true;
let reportRequest;

function periodUrl(path) {
  return path + '?' + new URLSearchParams(new FormData(period));
}

function selectSection() {
  const hash = location.hash.slice(1);
  activeSection = Object.hasOwn(SECTIONS, hash) ? hash : 'overview';
  const performance = performanceSections.includes(activeSection);
  $('performance-nav').hidden = !performance;
  $('page-title').textContent = SECTIONS[activeSection][0];
  $('page-subtitle').textContent = SECTIONS[activeSection][1];
  document.querySelectorAll('a[data-section]').forEach(link => {
    const selected = link.dataset.section === activeSection ||
      (performance && link.closest('.workspace-nav') && link.dataset.section === 'products');
    if (selected) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  showEmptyState(!hasData && activeSection === 'overview');
  document.querySelectorAll('.section').forEach(section => {
    section.classList.toggle('active', section.id === 'section-' + activeSection);
  });
  loadSection(activeSection);
}

async function loadSection(name) {
  reportRequest?.abort();
  reportRequest = new AbortController();
  const signal = reportRequest.signal;
  const status = $('report-status');
  status.textContent = '';
  period.hidden = !['overview', 'leakage'].includes(name) || (!hasData && name === 'overview');
  if (name === 'definitions' || (!hasData && name === 'overview')) {
    showLoading(false);
    return;
  }
  const start = $('period-start');
  const end = $('period-end');
  if (start.value && end.value && start.value > end.value) {
    showLoading(false);
    status.textContent = 'The end date must be on or after the start date.';
    end.focus();
    return;
  }
  showLoading(true);
  try {
    const loaders = { overview: loadOverview, leakage: loadReconciliation,
      products: loadProducts, customers: loadCustomers, discounts: loadDiscounts };
    await loaders[name]();
    if (!signal.aborted) {
      $('applied-period').textContent = start.value || end.value
        ? (start.value || 'Earliest') + ' to ' + (end.value || 'Latest') : 'All dates';
    }
  } catch (error) {
    if (!signal.aborted && error.message !== 'unauthenticated') {
      status.textContent = 'Could not load this report. Try applying the period again or reload the page.';
    }
  } finally {
    if (!signal.aborted) showLoading(false);
  }
}

if (period) {
  period.addEventListener('submit', event => {
    event.preventDefault();
    loadSection(activeSection);
  });
  $('clear-period').addEventListener('click', () => {
    period.reset();
    loadSection(activeSection);
  });
  window.addEventListener('hashchange', selectSection);
}

async function boot() {
  if (!period) return;
  try {
    const health = await apiFetch('/api/health');
    hasData = Boolean(health.orders || health.refunds);
    selectSection();
  } catch (error) {
    $('report-status').textContent = 'Could not load the workspace. Reload the page to try again.';
    showLoading(false);
  }
}

// ════════════════════════════════════════════════════════════════════════════
//  OVERVIEW
// ════════════════════════════════════════════════════════════════════════════
async function loadOverview() {
  const [kpis, monthly, cats, pays, cancelTrend] = await Promise.all([
    apiFetch(periodUrl('/api/kpis')),
    apiFetch(periodUrl('/api/monthly-revenue')),
    apiFetch('/api/categories'),
    apiFetch('/api/payments'),
    apiFetch('/api/cancellation-trend'),
  ]);

  $('kv-booked').textContent = fmt(kpis.booked_order_value);
  $('kv-gross').textContent = fmt(kpis.completed_gross_merchandise);
  $('kv-discounts').textContent = fmt(kpis.completed_discounts);
  $('kv-net').textContent = fmt(kpis.completed_net_merchandise_before_refunds);
  $('kv-refunds').textContent = fmt(kpis.recorded_refunds);
  const percent = value => value == null ? 'Unavailable' : value + '%';
  const metrics = [
    ['Completed shipping', fmt(kpis.completed_shipping_component)],
    ['Completed tax', fmt(kpis.completed_tax_component)],
    ['Average completed merchandise', fmt(kpis.avg_order_value)],
    ['Cancellation exposure', fmt(kpis.cancellation_exposure)],
    ['Return exposure', fmt(kpis.return_exposure)],
    ['Cancellation rate', percent(kpis.cancellation_rate)],
    ['Return rate', percent(kpis.return_rate)],
    ['Orders above 30% discount', kpis.discount_exceptions],
  ];
  $('metric-components').replaceChildren();
  for (const [name, value] of metrics) {
    const term = document.createElement('dt');
    const definition = document.createElement('dd');
    term.textContent = name;
    definition.textContent = value;
    $('metric-components').append(term, definition);
  }
  const statuses = $('status-breakdown');
  statuses.replaceChildren();
  for (const status of kpis.status_breakdown) {
    const row = statuses.insertRow();
    row.insertCell().textContent = status.status || 'Unknown';
    row.insertCell().textContent = status.orders;
    row.insertCell().textContent = fmt(status.booked);
  }
  if (!kpis.status_breakdown.length) {
    const cell = statuses.insertRow().insertCell();
    cell.colSpan = 3;
    cell.textContent = 'No orders in this period.';
  }
  const bridge = kpis.merchandise_bridge;
  const coverage = bridge.complete_records + ' of ' + bridge.eligible_orders + ' completed orders have both amounts.';
  $('bridge-values').textContent = bridge.complete_records
    ? (bridge.incomplete_records ? 'Partial coverage. ' : '') + coverage + ' ' +
      fmt(bridge.gross) + ' gross less ' + fmt(bridge.discounts) + ' discounts equals ' +
      fmt(bridge.net) + ' before refunds.'
    : 'Waterfall unavailable. ' + coverage;
  if (!kpis.total_orders && !Number(kpis.recorded_refunds)) {
    $('report-status').textContent = 'No orders or refunds in the selected period.';
  }
  if (bridge.complete_records) {
    const gross = Number(bridge.gross);
    const net = Number(bridge.net);
    makeChart('chart-components', {
      type: 'bar',
      data: {
        labels: ['Gross merchandise', 'Recorded discounts', 'Merchandise before refunds'],
        datasets: [{
          data: [[0, gross], [net, gross], [0, net]],
          backgroundColor: [PALETTE.primary, PALETTE.orange, PALETTE.green],
        }],
      },
      options: {
        animation: false,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: context => fmt([
            bridge.gross, bridge.discounts, bridge.net,
          ][context.dataIndex]) } },
        },
      },
    });
  } else {
    destroyChart('chart-components');
  }
  if (!bridge.complete_records) {
    $('chart-components').hidden = true;
    $('chart-components-values')?.remove();
  }
  // Revenue trend
  const labels = monthly.map(r => r.month_label);
  makeChart('chart-revenue-trend', {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'Completed gross merchandise',
          data: monthly.map(r => r.completed_gross_merchandise),
          borderColor: PALETTE.primary,
          backgroundColor: alphaColor(PALETTE.primary, .12),
          fill: false, tension: 0, pointRadius: 3, pointHoverRadius: 6,
        },
        {
          label: 'Completed net merchandise before refunds',
          borderDash: [5, 3],
          data: monthly.map(r => r.completed_net_merchandise_before_refunds),
          borderColor: PALETTE.green,
          backgroundColor: alphaColor(PALETTE.green, .08),
          fill: false, tension: 0, pointRadius: 3, pointHoverRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { footer: items => {
          const change = monthly[items[0].dataIndex].mom_change_pct;
          return change == null ? 'Prior month comparison unavailable' : 'Merchandise vs prior month: ' + change + '%';
        } } },
      },
      scales: {
        y: { ticks: { callback: v => Number(v).toLocaleString('en-US') } },
        x: { grid: { display: false } },
      },
    },
  });

  makeChart('chart-categories', {
    type: 'bar',
    data: {
      labels: cats.map(row => row.category),
      datasets: [{ data: cats.map(row => row.revenue), backgroundColor: PALETTE.green }],
    },
    options: {
      indexAxis: 'y',
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true }, y: { grid: { display: false } } },
    },
  });

  // Payments bar
  if (pays.length) {
    makeChart('chart-payments', {
      type: 'bar',
      data: {
        labels: pays.map(r => r.payment_method || 'Unspecified'),
        datasets: [{ data: pays.map(r => r.revenue),
          backgroundColor: [PALETTE.primary, PALETTE.blue, PALETTE.orange, PALETTE.teal],
          borderRadius: 6, borderSkipped: false }],
      },
      options: {
        indexAxis: 'y',
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { callback: v => (v >= 1000 ? (v/1000).toFixed(1)+'k' : v) } },
          y: { grid: { display: false } },
        },
      },
    });
  }

  // Cancellation trend
  if (cancelTrend.length) {
    makeChart('chart-cancel-trend', {
      type: 'line',
      data: {
        labels: cancelTrend.map(r => r.month_label),
        datasets: [{
          label: 'Cancellation Rate %',
          data: cancelTrend.map(r => r.cancellation_rate_pct),
          borderColor: PALETTE.red,
          backgroundColor: alphaColor(PALETTE.red, .1),
          fill: false, tension: 0, pointRadius: 3, pointHoverRadius: 6,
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
}

// ════════════════════════════════════════════════════════════════════════════
//  LEAKAGE
// ════════════════════════════════════════════════════════════════════════════
async function loadReconciliation() {
  const data = await apiFetch(periodUrl('/api/reconciliation'));
  const body = document.querySelector('#tbl-reconciliation tbody');
  body.replaceChildren();
  const counts = new Map();
  for (const row of data.orders) {
    const tr = body.insertRow();
    const reference = tr.insertCell();
    const order = document.createElement('strong');
    order.textContent = '#' + row.order_id;
    const metadata = document.createElement('small');
    metadata.textContent = row.order_day + ' · ' + (row.status || 'Unknown');
    reference.append(order, metadata);
    const findings = document.createElement('ul');
    findings.className = 'review-findings';
    for (const finding of row.review_candidates) {
      counts.set(finding, (counts.get(finding) || 0) + 1);
      const item = document.createElement('li');
      const historical = finding.startsWith('Possible historical');
      item.className = historical ? 'historical-finding' : 'review-finding';
      item.textContent = finding;
      findings.append(item);
    }
    tr.insertCell().append(findings);
    for (const value of [row.stored_order_total, row.reconstructed_order_total, row.order_total_variance]) {
      const cell = tr.insertCell();
      cell.className = 'numeric';
      cell.textContent = fmt(value);
    }
    const link = document.createElement('a');
    link.href = '/data/orders/' + Number(row.order_id);
    link.textContent = 'Review order';
    link.setAttribute('aria-label', 'Review order #' + row.order_id);
    tr.insertCell().append(link);
  }
  const summary = $('review-summary');
  summary.replaceChildren();
  for (const [finding, count] of [...counts].sort((a, b) => b[1] - a[1])) {
    const item = document.createElement('li');
    item.textContent = count + ' · ' + finding;
    summary.append(item);
  }
  if (!data.orders.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = 6;
    cell.textContent = 'No order review candidates in the selected period.';
  }
  $('unlinked-refunds').textContent = data.refunds_without_order.length
    ? 'Refunds with no accessible order: ' + data.refunds_without_order
      .map(row => '#' + row.refund_id + ' (' + row.refund_day + ', ' + fmt(row.amount) + ')').join(', ')
    : 'No unlinked refunds in the selected period.';
  $('unlinked-lines').textContent = data.items_without_order.length
    ? 'Line items with no accessible order (all time): ' + data.items_without_order
      .map(row => '#' + row.item_id).join(', ')
    : '';
}

// ════════════════════════════════════════════════════════════════════════════
//  PRODUCTS
// ════════════════════════════════════════════════════════════════════════════
let allProducts = [];

async function loadProducts() {
  allProducts = await apiFetch('/api/products');
  renderProductCharts(allProducts);
  renderProductTable(allProducts);
}

function renderProductCharts(data) {
  if (!data.length) return;
  const top10 = data.slice(0, 10);

  makeChart('chart-top-products', {
    type: 'bar',
    data: {
      labels: top10.map(r => r.product_name.length > 22
        ? r.product_name.slice(0, 22) + '…' : r.product_name),
      datasets: [
        { label: 'Line-item gross merchandise',      data: top10.map(r => r.revenue),
          backgroundColor: alphaColor(PALETTE.primary, .8),
          borderRadius: 6, borderSkipped: false },
        { label: 'Estimated profit at current cost', data: top10.map(r => r.gross_profit),
          backgroundColor: alphaColor(PALETTE.green, .8),
          borderRadius: 6, borderSkipped: false },
      ],
    },
    options: {
      plugins: { legend: { position: 'top' } },
      scales: {
        y: { ticks: { callback: v => (v >= 1000 ? (v/1000).toFixed(1)+'k' : v) } },
        x: { grid: { display: false } },
      },
    },
  });

  makeChart('chart-margin-scatter', {
    type: 'scatter',
    data: {
      datasets: [{
        label: 'Product',
        data: data.filter(r => r.profit_margin_pct != null).map(r => ({ x: r.units_sold, y: r.profit_margin_pct, label: r.product_name })),
        backgroundColor: PALETTE_ARR.map(c => alphaColor(c, .75)),
        pointRadius: 7, pointHoverRadius: 10,
      }],
    },
    options: {
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: {
          label: ctx => `${ctx.raw.label}: ${ctx.raw.x} units, ${ctx.raw.y}% margin`
        }},
      },
      scales: {
        x: { title: { display: true, text: 'Units Sold' } },
        y: { title: { display: true, text: 'Margin %' },
             ticks: { callback: v => v + '%' } },
      },
    },
  });
}

function renderProductTable(data) {
  const tbody = document.querySelector('#tbl-products tbody');
  if (!tbody) return;
  if (!data.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="empty-row">No product data yet.</td></tr>';
    return;
  }
  tbody.innerHTML = data.map(r => {
    const margin = r.profit_margin_pct;
    const cls = margin == null ? '' : margin >= 50 ? 'badge-low' : margin >= 30 ? 'badge-med' : 'badge-high';
    return `
      <tr>
        <td><strong>${escapeHtml(r.product_name)}</strong></td>
        <td>${escapeHtml(r.category)}</td>
        <td>${r.units_sold}</td>
        <td>${fmt(r.revenue)}</td>
        <td>${r.gross_profit == null ? 'Unavailable' : fmt(r.gross_profit)}</td>
        <td><span class="badge ${cls}">${margin == null ? 'Unavailable' : Number(margin).toFixed(1) + '%'}</span></td>
      </tr>`;
  }).join('');
}

const productSearch = $('product-search');
if (productSearch) {
  productSearch.addEventListener('input', function () {
    const q = this.value.toLowerCase();
    const filtered = allProducts.filter(r =>
      r.product_name.toLowerCase().includes(q) ||
      r.category.toLowerCase().includes(q)
    );
    renderProductTable(filtered);
  });
}

// ════════════════════════════════════════════════════════════════════════════
//  CUSTOMERS
// ════════════════════════════════════════════════════════════════════════════
async function loadCustomers() {
  const [customers, segments] = await Promise.all([
    apiFetch('/api/customers'),
    apiFetch('/api/customers/segments'),
  ]);

  const segColors = { VIP: PALETTE.purple, Returning: PALETTE.blue, New: PALETTE.green };
  const segColArr = segments.map(s => segColors[s.segment] || PALETTE.yellow);

  if (segments.length) {
    makeChart('chart-segments', {
      type: 'doughnut',
      data: {
        labels: segments.map(r => r.segment),
        datasets: [{ data: segments.map(r => r.revenue),
          backgroundColor: segColArr, borderColor: '#1a1d27',
          borderWidth: 2, hoverOffset: 8 }],
      },
      options: {
        cutout: '60%',
        plugins: {
          legend: { position: 'bottom' },
          tooltip: { callbacks: { label: ctx => fmt(ctx.raw) } },
        },
      },
    });

    makeChart('chart-segment-compare', {
      type: 'bar',
      data: {
        labels: segments.map(r => r.segment),
        datasets: [
          { label: 'Total Orders',       data: segments.map(r => r.orders),
            backgroundColor: segColArr.map(c => alphaColor(c, .7)),
            borderRadius: 6, yAxisID: 'y' },
          { label: 'Avg. completed merchandise', data: segments.map(r => r.avg_order_value),
            backgroundColor: segColArr.map(c => alphaColor(c, .3)),
            borderRadius: 6, yAxisID: 'y1' },
        ],
      },
      options: {
        plugins: { legend: { position: 'top' } },
        scales: {
          y:  { position: 'left',  title: { display: true, text: 'Orders' } },
          y1: { position: 'right', title: { display: true, text: 'Average merchandise' },
                grid: { drawOnChartArea: false } },
          x:  { grid: { display: false } },
        },
      },
    });
  }

  const tbody = document.querySelector('#tbl-customers tbody');
  if (tbody) {
    const segClass = { VIP: 'badge-vip', Returning: 'badge-returning', New: 'badge-new' };
    tbody.innerHTML = customers.length
      ? customers.map(r => `
          <tr>
            <td><strong>${escapeHtml(r.full_name)}</strong></td>
            <td><span class="badge ${escapeHtml(segClass[r.segment] || '')}">${escapeHtml(r.segment || '—')}</span></td>
            <td>${escapeHtml(r.country || '—')}</td>
            <td>${r.total_orders}</td>
            <td>${fmt(r.lifetime_value)}</td>
            <td>${fmt(r.avg_order_value)}</td>
            <td>${r.last_order || '—'}</td>
          </tr>`).join('')
      : '<tr><td colspan="7" class="empty-row">No customer data yet.</td></tr>';
  }
}

// ════════════════════════════════════════════════════════════════════════════
//  DISCOUNTS
// ════════════════════════════════════════════════════════════════════════════
async function loadDiscounts() {
  const data = await apiFetch('/api/discounts');

  if (data.length) {
    makeChart('chart-discount-compare', {
      type: 'bar',
      data: {
        labels: data.map(r => r.code),
        datasets: [
          { label: 'Completed merchandise after discounts', data: data.map(r => r.revenue_generated),
            backgroundColor: alphaColor(PALETTE.green, .75), borderRadius: 6 },
          { label: 'Completed discounts', data: data.map(r => r.total_discount_given),
            backgroundColor: alphaColor(PALETTE.red, .75), borderRadius: 6 },
        ],
      },
      options: {
        plugins: { legend: { position: 'top' } },
        scales: {
          y: { ticks: { callback: v => v.toFixed(0) } },
          x: { grid: { display: false } },
        },
      },
    });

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
          borderRadius: 6, borderSkipped: false,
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
  }

  const tbody = document.querySelector('#tbl-discounts tbody');
  if (tbody) {
    tbody.innerHTML = data.length
      ? data.map(r => {
          const rate = r.discount_rate_pct;
          const cls = rate == null ? '' : rate > 25 ? 'badge-high' : rate > 15 ? 'badge-med' : 'badge-low';
          return `
            <tr>
              <td><strong>${escapeHtml(r.code)}</strong></td>
              <td>${escapeHtml(r.discount_type)}</td>
              <td>${r.discount_type === 'percentage' ? r.discount_value + '%' : fmt(r.discount_value)}</td>
              <td>${r.times_applied}</td>
              <td>${fmt(r.total_discount_given)}</td>
              <td>${fmt(r.revenue_generated)}</td>
              <td><span class="badge ${cls}">${rate == null ? 'Unavailable' : Number(rate).toFixed(1) + '%'}</span></td>
            </tr>`;
        }).join('')
      : '<tr><td colspan="7" class="empty-row">No discount codes used yet.</td></tr>';
  }
}

// ── Boot ──────────────────────────────────────────────────────────────────────
document.querySelectorAll('[data-form-toggle]').forEach(button => {
  button.addEventListener('click', () => {
    const panel = $(button.dataset.formToggle);
    const trigger = document.querySelector('[aria-controls="' + panel.id + '"]');
    panel.hidden = !panel.hidden;
    trigger.setAttribute('aria-expanded', String(!panel.hidden));
    if (panel.hidden) trigger.focus();
    else panel.querySelector('input:not([type=hidden]), select, textarea')?.focus();
  });
});

boot();
