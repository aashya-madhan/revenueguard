# Design Document — Frontend UI Modernization

## Overview

This document describes the technical architecture and implementation plan for the full premium frontend overhaul of the RevenueGuard Flask/Jinja2 application. All changes are scoped exclusively to the presentation layer: `style.css`, `app.js`, and the 16 HTML template files. The Flask backend, routes, authentication logic, SQL, Chart.js API calls, Jinja2 template variables, form `action` URLs, Power BI integration, and the existing `app.js` business logic remain completely untouched.

The redesign has four pillars delivered in parallel:
1. **Premium color system and visual depth** — expanded CSS custom properties, gradient accents, glow effects.
2. **Lucide SVG icon system** — replaces all emoji icons with vector Lucide icons loaded via CDN.
3. **Collapsible sidebar** — 230 px ↔ 64 px icon-rail toggle, persisted to `localStorage`.
4. **Entrance animations** — `@keyframes fadeSlideUp`, KPI stagger, chart slide-in, smooth form panel transitions.

---

## Architecture

### Constraints

- **Single stylesheet**: All CSS changes go into `app/static/css/style.css`. No new `.css` files.
- **Single JS file**: All JS changes go into `app/static/js/app.js` plus minimal inline `<script>` blocks on data-entry pages (already present in current templates for `toggleForm()`, `calcNet()`, etc.). The data-entry page inline scripts are updated in-place.
- **No new JS dependencies**: Lucide is the only new external script. Chart.js 4 is retained as-is.
- **Backend untouched**: Zero changes to `app/auth.py`, `app/config.py`, `app/data.py`, `app/db.py`, `app/models.py`, `app/routes.py`, `app/__init__.py`, any SQL file, or `run.py`.

### File Modification Map

| File | What changes |
|---|---|
| `app/static/css/style.css` | New custom properties, gradient accent bar, glow, typography scale, sidebar collapse rules, animation keyframes, glassmorphism auth styles, form transition rules, reduced-motion block |
| `app/static/js/app.js` | Sidebar collapse init + toggle logic, `localStorage` persistence; `toggleForm` remains on templates |
| `app/templates/partials/sidebar.html` | Lucide CDN script tag, emoji → `<i data-lucide>` icons, collapse toggle button, `aria-label` on anchors |
| `app/templates/partials/topbar.html` | Emoji → Lucide icons on button links |
| `app/templates/partials/flashes.html` | No structural change; CSS covers styling |
| `app/templates/index.html` | Lucide CDN script, emoji → Lucide icons in sidebar copy and topbar, `is-open` class pattern |
| `app/templates/login.html` | Lucide CDN, `bar-chart-2` logo, gradient background class, glassmorphism auth-card |
| `app/templates/signup.html` | Same as login.html; `checkStrength()` and form markup unchanged |
| `app/templates/data/hub.html` | Lucide CDN, emoji → Lucide in hub card icons |
| `app/templates/data/categories.html` | Lucide CDN, `is-open` toggleForm, trash-2 + inbox icon patterns |
| `app/templates/data/products.html` | Same as categories |
| `app/templates/data/customers.html` | Same as categories |
| `app/templates/data/discounts.html` | Same as categories |
| `app/templates/data/orders.html` | Same as categories, `data-open-label`/`data-close-label` |
| `app/templates/data/order_detail.html` | Same as categories, `.osf` border-right separators |
| `app/templates/data/refunds.html` | Same as categories |

---

## Components

### 1. CSS Custom Property System (`style.css`)

The existing `:root` block is **extended** — no existing property is removed or renamed. New additions:

```css
:root {
  /* ── Existing properties unchanged ── */
  --bg:           #0f1117;
  --surface:      #1a1d27;
  --surface2:     #21263a;
  --surface3:     #272c40;
  --border:       #2a2f45;
  --text:         #e2e8f0;
  --text-muted:   #8892a4;
  --primary:      #6366f1;
  --primary-glow: rgba(99,102,241,.25);
  --primary-dim:  rgba(99,102,241,.12);
  --green:        #22c55e;
  --blue:         #38bdf8;
  --orange:       #fb923c;
  --red:          #f87171;
  --purple:       #c084fc;
  --yellow:       #fbbf24;
  --teal:         #2dd4bf;
  --radius:       12px;
  --radius-sm:    8px;
  --sidebar-w:    230px;
  --transition:   .18s ease;

  /* ── NEW additions ── */
  --surface-deep:   #0c0e15;          /* deeper background for auth page */
  --surface-raised: #2a2f45;          /* table row hover, elevated card */
  --gradient-primary: linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #06b6d4 100%);
  --glow-primary:   0 0 0 3px rgba(99,102,241,.28), 0 4px 16px rgba(99,102,241,.18);
}
```

The `--gradient-primary` variable is used for:
- `.kpi-card::before` and `.chart-card::before` top-edge accent bar.
- `.btn-primary.btn-full` background on auth pages.
- `.auth-body` background gradient.

`--glow-primary` is applied to:
- `.btn-primary:focus, .btn-primary:hover` box-shadow.
- `.form-group input:focus, .form-group select:focus, .form-group textarea:focus` box-shadow (replacing the current `--primary-glow` ring).

### 2. Lucide Icon Integration

**Loading strategy**: Every page that previously used the sidebar (all data-entry pages and `index.html`) loads:

```html
<script src="https://unpkg.com/lucide@latest/dist/umd/lucide.min.js"></script>
```

This tag is placed in `<head>` (or just before `</body>`). `partials/sidebar.html` is the canonical location because it is included by every data-entry page. `index.html` has its own sidebar copy, so it also gets the tag directly.

**Instantiation**: `lucide.createIcons()` is called once, at the end of `partials/sidebar.html` after the `</aside>` tag, inside a `<script>` block.

**Markup pattern** for nav icons:

```html
<!-- Before -->
<span class="nav-icon">🏠</span>

<!-- After -->
<i data-lucide="home" class="nav-icon" stroke-width="1.75" aria-hidden="true"></i>
```

**Icon-to-route mapping**:

| Route / Item | Lucide icon name |
|---|---|
| Dashboard (/) | `home` |
| Overview | `bar-chart-2` |
| Leakage | `droplets` |
| Products | `package` |
| Customers | `users` |
| Discounts | `tag` |
| Hub | `zap` |
| Categories | `layers` |
| Orders | `shopping-cart` |
| Refunds | `receipt` |
| Logo | `bar-chart-2` |
| Add Data (topbar) | `plus` |
| Refresh (topbar) | `refresh-cw` |
| Dashboard link (data topbar) | `layout-dashboard` |
| Data Hub link (data topbar) | `database` |

**Accessibility**: Every anchor element that contains a Lucide icon gets `aria-label="<page name>"`. The `<i>` elements themselves get `aria-hidden="true"`. This keeps screen-reader announcements clean.

**Graceful degradation**: Lucide injects SVG *in-place* into `<i>` tags. If the CDN script fails, `<i>` tags render as empty inline elements, not blocking layout. Nav item text labels remain as text nodes in the anchor and stay visible.

### 3. Collapsible Sidebar

The collapse mechanism uses a single CSS custom property override triggered by a body class.

**CSS mechanism**:

```css
/* Expanded (default) */
:root { --sidebar-w: 230px; }

/* Collapsed rail */
body.sidebar-collapsed {
  --sidebar-w: 64px;
}

body.sidebar-collapsed .sidebar .nav-item span.nav-label,
body.sidebar-collapsed .sidebar .nav-section-label,
body.sidebar-collapsed .sidebar .user-info,
body.sidebar-collapsed .sidebar .logout-link {
  display: none;
}

body.sidebar-collapsed .sidebar .nav-item {
  justify-content: center;
  padding: 9px 0;
}

/* Hover-expand on desktop */
body.sidebar-collapsed .sidebar:hover {
  --sidebar-w: 230px; /* via direct width override, since CSS custom prop doesn't cascade to hover easily */
  width: 230px;
}
body.sidebar-collapsed .sidebar:hover .nav-item span.nav-label,
body.sidebar-collapsed .sidebar:hover .nav-section-label {
  display: flex; /* restore label visibility on hover */
}

/* Active nav item in collapsed state: outline highlight */
body.sidebar-collapsed .nav-item.active {
  border-left: none;
  outline: 2px solid var(--primary);
  outline-offset: -2px;
}
```

> Note: The `.main { margin-left: var(--sidebar-w) }` rule already exists and will react automatically when `--sidebar-w` changes on `body.sidebar-collapsed`. No JS is needed for the layout shift.

**HTML additions** to `partials/sidebar.html` — toggle button at the bottom of `.sidebar-nav`:

```html
<button class="nav-item sidebar-toggle-btn"
        id="sidebar-toggle"
        aria-label="Collapse sidebar"
        onclick="toggleSidebar()">
  <i data-lucide="chevrons-left" class="nav-icon" stroke-width="1.75" aria-hidden="true" id="sidebar-toggle-icon"></i>
  <span class="nav-label">Collapse</span>
</button>
```

**JS in `app.js`** — sidebar init block added at the top of the file, after existing globals:

```javascript
// ── Sidebar collapse ──────────────────────────────────────────────────────────
function toggleSidebar() {
  const collapsed = document.body.classList.toggle('sidebar-collapsed');
  localStorage.setItem('rg_sidebar_collapsed', String(collapsed));
  const btn = document.getElementById('sidebar-toggle');
  const icon = document.getElementById('sidebar-toggle-icon');
  if (btn) btn.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
  if (icon) {
    icon.setAttribute('data-lucide', collapsed ? 'chevrons-right' : 'chevrons-left');
    lucide.createIcons(); // re-render toggled icon
  }
}

// Restore sidebar state on page load
(function initSidebar() {
  if (localStorage.getItem('rg_sidebar_collapsed') === 'true') {
    document.body.classList.add('sidebar-collapsed');
    const btn = document.getElementById('sidebar-toggle');
    if (btn) btn.setAttribute('aria-label', 'Expand sidebar');
    const icon = document.getElementById('sidebar-toggle-icon');
    if (icon) icon.setAttribute('data-lucide', 'chevrons-right');
  }
})();
```

This init block runs immediately on DOM-ready (the script is at bottom of body in `app.js`). For data-entry pages that don't load `app.js`, the sidebar toggle JS is embedded inline in `partials/sidebar.html`.

### 4. Entrance Animations

All animation definitions live in `style.css`. No new JS is required for the stagger or chart animations.

**Keyframe definition**:

```css
@keyframes fadeSlideUp {
  from { opacity: 0; transform: translateY(16px); }
  to   { opacity: 1; transform: translateY(0); }
}
```

**KPI card stagger** (Overview section — 6 cards):

```css
.kpi-grid .kpi-card {
  animation: fadeSlideUp 320ms ease-out both;
  will-change: transform, opacity;
}
.kpi-grid .kpi-card:nth-child(1) { animation-delay:   0ms; }
.kpi-grid .kpi-card:nth-child(2) { animation-delay:  50ms; }
.kpi-grid .kpi-card:nth-child(3) { animation-delay: 100ms; }
.kpi-grid .kpi-card:nth-child(4) { animation-delay: 150ms; }
.kpi-grid .kpi-card:nth-child(5) { animation-delay: 200ms; }
.kpi-grid .kpi-card:nth-child(6) { animation-delay: 250ms; }
```

**Chart card entrance**:

```css
.section.active .chart-card {
  animation: fadeSlideUp 320ms ease-out 160ms both;
  will-change: transform, opacity;
}
```

**Inline form panel transition** (replaces instant `.hidden` toggle):

```css
/* Resting state — collapsed, invisible */
.inline-form-card {
  max-height: 0;
  overflow: hidden;
  opacity: 0;
  transition: max-height 280ms ease, opacity 220ms ease;
  pointer-events: none;
}

/* Open state */
.inline-form-card.is-open {
  max-height: 600px;
  opacity: 1;
  pointer-events: auto;
  border-left: 3px solid var(--primary); /* Req 6.1 accent border */
}
```

The `.hidden` class previously used is **replaced** by the absence of `.is-open`. The `toggleForm()` function on each data-entry template is updated:

```javascript
function toggleForm(id, btn) {
  const panel = document.getElementById(id);
  const isOpen = panel.classList.toggle('is-open');
  if (btn) {
    btn.textContent = isOpen
      ? (btn.dataset.closeLabel || 'Close')
      : (btn.dataset.openLabel || btn.textContent);
  }
}
```

Each "Add …" button gains `data-open-label="+ Add …"` and `data-close-label="Close"` attributes. The `onclick` attribute is updated to pass `this`:

```html
<button class="btn-primary"
        data-open-label="+ Add Product"
        data-close-label="Close"
        onclick="toggleForm('add-form', this)">+ Add Product</button>
```

**Reduced motion**:

```css
@media (prefers-reduced-motion: reduce) {
  *,
  .kpi-card,
  .chart-card,
  .hub-card,
  .inline-form-card {
    animation: none !important;
    transition: none !important;
  }
}
```

### 5. Authentication Page Redesign

**Visual treatment**:

```css
.auth-body {
  background: var(--gradient-primary);
  /* Fallback solid for older browsers */
  background-color: var(--surface-deep);
}

.auth-card {
  background: rgba(26, 29, 39, 0.72);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.btn-primary.btn-full {
  background: var(--gradient-primary);
}
.btn-primary.btn-full:hover {
  transform: scale(1.01);
  opacity: 0.92;
}
```

**Logo update** in both `login.html` and `signup.html`:

```html
<!-- Before -->
<span class="logo-icon">📊</span>

<!-- After -->
<i data-lucide="bar-chart-2" class="logo-icon" style="color: var(--primary); width: 22px; height: 22px;" aria-hidden="true"></i>
```

All Jinja2 variables (`{{ email|default('') }}`, `{{ full_name|default('') }}`, `{{ company_name|default('') }}`), flash message blocks, `method="POST"`, `action="/login"`, `action="/signup"`, the password strength bar, and `checkStrength()` are left completely unchanged.

### 6. Data Entry Page Refinements

**Table row hover**:

```css
tbody tr:hover { background: var(--surface-raised); }
```

**Delete button with Lucide icon** — pattern used in all data-entry tables:

```html
<!-- Before -->
<button class="btn-danger-sm">Delete</button>

<!-- After -->
<button class="btn-danger-sm">
  <i data-lucide="trash-2" aria-hidden="true" style="width:13px;height:13px;vertical-align:middle;"></i>
  Delete
</button>
```

**Empty-row Lucide inbox icon** — pattern used in all data-entry tables:

```html
<!-- Before -->
<tr><td colspan="7" class="empty-row">No products yet. Add one above.</td></tr>

<!-- After -->
<tr>
  <td colspan="7" class="empty-row">
    <i data-lucide="inbox" aria-hidden="true" style="width:28px;height:28px;display:block;margin:0 auto 8px;"></i>
    No products yet. Add one above.
  </td>
</tr>
```

**Order summary strip** — border separators:

```css
.order-summary-strip .osf {
  border-right: 1px solid var(--border);
  padding-right: 16px;
  margin-right: 4px;
}
.order-summary-strip .osf:last-child {
  border-right: none;
}
```

### 7. Topbar and Navigation Polish

**KPI card gradient accent bar**:

```css
.kpi-card::before,
.chart-card::before {
  background: var(--gradient-primary);
}
/* Colored variants retain their specific color but as gradient start */
.kpi-card.accent-green::before  { background: linear-gradient(90deg, var(--green), var(--teal)); }
.kpi-card.accent-blue::before   { background: linear-gradient(90deg, var(--blue), var(--primary)); }
.kpi-card.accent-orange::before { background: linear-gradient(90deg, var(--orange), var(--yellow)); }
.kpi-card.accent-red::before    { background: linear-gradient(90deg, var(--red), var(--purple)); }
.kpi-card.accent-purple::before { background: linear-gradient(90deg, var(--purple), var(--primary)); }
```

**Active nav item indicator**:

```css
.nav-item.active {
  background: var(--primary-dim);
  color: var(--primary);
  border-left: 2px solid var(--primary);
}
```

**Typography scale**:

```css
.page-heading    { font-size: 20px; font-weight: 700; }
.kpi-value       { font-size: 28px; font-weight: 700; line-height: 1.1; }
.nav-section-label { letter-spacing: 1.2px; }
.topbar-left h1  { font-size: 18px; font-weight: 700; }
.topbar-left p   { font-size: 12px; color: var(--text-muted); }
```

---

## Data Models

No data models change. This feature is purely presentational. All data flows through unchanged Flask routes and Jinja2 template variables:

- `{{ rows }}`, `{{ cats }}`, `{{ custs }}`, `{{ codes }}`, `{{ orders_list }}`, `{{ prods }}` — untouched.
- `{{ current_user.initials() }}`, `{{ current_user.full_name }}`, `{{ current_user.company_name }}` — untouched.
- `{{ order.order_id }}`, `{{ order.gross_revenue }}`, etc. — untouched.

---

## Interfaces

### CSS Custom Properties (Public API for Templates)

Templates reference CSS custom properties directly via `var(--name)` in the few inline style attributes that remain (primarily hub card icon tints). All existing custom property names are preserved unchanged as per Requirement 1.6. New properties added: `--surface-deep`, `--surface-raised`, `--gradient-primary`, `--glow-primary`.

### JavaScript APIs

**`toggleForm(id, btn)`** — updated signature; existing callers passing only `id` continue to work (btn defaults to `undefined`, label swap is skipped).

**`toggleSidebar()`** — new function in `app.js`. Called from the inline `onclick` on the sidebar toggle button. Also called from data-entry pages via an inline script in `partials/sidebar.html` (since `app.js` is not loaded on data-entry pages).

**`lucide.createIcons()`** — called once per page load via a `<script>` block in `partials/sidebar.html`. Called again inside `toggleSidebar()` only to re-render the chevron direction icon.

**Preserved `app.js` bindings** (must not break):
- `$('refresh-btn')` — `id="refresh-btn"` retained on the Refresh button in `index.html`.
- `$('db-status')` — `id="db-status"` retained on the status dot.
- `$('loading-overlay')` — `id="loading-overlay"` retained.
- `$('empty-state')` — `id="empty-state"` retained.
- All `.nav-item[data-section]` query selectors — unchanged.

---

## Error Handling

### Lucide CDN failure

If `https://unpkg.com/lucide@latest/dist/umd/lucide.min.js` fails to load:
- `<i data-lucide="...">` elements render as invisible inline elements (zero-dimension by default).
- Nav anchor text labels are plain text nodes inside the anchors, so they remain visible and clickable.
- `lucide.createIcons()` calls will throw `ReferenceError: lucide is not defined`. These calls are wrapped in a guard:

```javascript
// In partials/sidebar.html <script>
if (typeof lucide !== 'undefined') lucide.createIcons();
```

```javascript
// In toggleSidebar()
if (typeof lucide !== 'undefined') lucide.createIcons();
```

### Sidebar localStorage unavailability

In private-browsing mode some browsers throw on `localStorage` access. The sidebar init code is wrapped:

```javascript
(function initSidebar() {
  try {
    if (localStorage.getItem('rg_sidebar_collapsed') === 'true') {
      document.body.classList.add('sidebar-collapsed');
    }
  } catch (e) {
    // localStorage unavailable; default expanded state is fine
  }
})();
```

```javascript
function toggleSidebar() {
  const collapsed = document.body.classList.toggle('sidebar-collapsed');
  try { localStorage.setItem('rg_sidebar_collapsed', String(collapsed)); } catch (e) {}
  // ... rest of toggle
}
```

### `backdrop-filter` browser support

`backdrop-filter: blur()` is unsupported in older Chromium (<76) and Firefox <103. The fallback is the semi-transparent `rgba` background already applied to `.auth-card`, which provides acceptable readability without blur on unsupported browsers.

---

## Implementation Sequence

The changes are independent enough to be applied file-by-file. The recommended order:

1. **`style.css`** — expand custom properties, gradient bars, glow, typography, sidebar collapse CSS, animation keyframes, form transition, auth glassmorphism, reduced-motion block. This is the foundation that all other changes depend on visually.
2. **`partials/sidebar.html`** — Lucide CDN tag, icon markup, toggle button, inline `toggleSidebar` script for data-entry pages.
3. **`partials/topbar.html`** — Lucide icon replacements.
4. **`app.js`** — `toggleSidebar()`, `initSidebar()` IIFE, `toggleForm` update.
5. **`index.html`** — Lucide CDN, sidebar icon replacements, topbar icon replacements.
6. **`login.html`** and **`signup.html`** — Lucide CDN, logo icon, gradient body class.
7. **`data/hub.html`** — Lucide CDN, hub card icon replacements.
8. **Data-entry pages** (categories, products, customers, discounts, orders, refunds, order_detail) — Lucide CDN, `is-open` toggleForm update, trash-2 on delete buttons, inbox on empty rows, `data-open-label`/`data-close-label` on add buttons.

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Existing CSS Custom Properties Preserved

*For any* CSS custom property name from the set `{--bg, --surface, --surface2, --surface3, --border, --text, --text-muted, --primary, --primary-glow, --primary-dim, --green, --blue, --orange, --red, --purple, --yellow, --teal, --radius, --radius-sm, --sidebar-w, --transition}`, that property MUST still be defined in the updated `style.css` `:root` block with its original name intact.

**Validates: Requirements 1.6**

---

### Property 2: Lucide Icon-to-Route Mapping Completeness

*For any* (route, expected-icon) pair from the specification mapping — `(/, home)`, `(/#overview, bar-chart-2)`, `(/#leakage, droplets)`, `(/#products, package)`, `(/#customers, users)`, `(/#discounts, tag)`, `(/data/, zap)`, `(/data/categories, layers)`, `(/data/orders, shopping-cart)`, `(/data/refunds, receipt)` — the `partials/sidebar.html` MUST contain a nav anchor for that route with a child `<i data-lucide="<expected-icon>">` element.

**Validates: Requirements 2.4**

---

### Property 3: Lucide Icon Accessibility in Navigation

*For any* `<i data-lucide="...">` element that appears inside a navigation anchor element across all template files, that `<i>` element MUST have `aria-hidden="true"`, and its containing anchor element MUST have a descriptive `aria-label` attribute.

**Validates: Requirements 2.9, 9.2**

---

### Property 4: Inline Form Panel Transition Invariant

*For any* `.inline-form-card` element on any data-entry page, adding the `is-open` class MUST result in `max-height` transitioning from `0` to `600px` as defined by the CSS rules, and removing `is-open` MUST return `max-height` to `0` — the open/close cycle is a reversible round-trip with no persisted intermediate state.

**Validates: Requirements 4.4, 4.5, 4.7**

---

### Property 5: Jinja2 Template Variables and Form Attributes Preserved

*For any* Jinja2 expression (`{{ ... }}`), Jinja2 block tag (`{% ... %}`), form `action` URL, form `method` attribute, or input `name` attribute that exists in any of the original template files, the corresponding modified template file MUST still contain that expression, tag, or attribute with the identical value.

**Validates: Requirements 5.6, 6.7**

---

### Property 6: Delete Buttons Include Lucide trash-2 Icon

*For any* HTML element with class `btn-danger-sm` across all modified template files, that element MUST contain a child `<i data-lucide="trash-2">` element rendered before the label text.

**Validates: Requirements 6.4**

---

### Property 7: Empty-Row Cells Include Lucide inbox Icon

*For any* table cell with class `empty-row` across all modified template files, that cell MUST contain a child `<i data-lucide="inbox">` element with `style` including `width:28px;height:28px`.

**Validates: Requirements 6.5**

---

### Property 8: Form Label/Input ID Associations Preserved

*For any* `<label for="X">` element in any original template file, the corresponding modified template file MUST still contain both `<label for="X">` and `<input id="X">` (or equivalent form control with `id="X"`), preserving the programmatic association required for accessibility.

**Validates: Requirements 9.1**

---

### Property 9: Native Form Validation Attributes Preserved

*For any* form input element that carries a `required` attribute in any original template file, the corresponding input in the modified template file MUST still carry the `required` attribute.

**Validates: Requirements 9.8**

---

### Property 10: No New CSS Custom Property Overrides in Inline Styles

*For any* newly introduced inline `style="..."` attribute across all modified template files, that attribute MUST NOT assign a value to any CSS custom property (e.g., `style="--primary: red"` is forbidden) in a way that deviates from the theme.

**Validates: Requirements 9.7**
