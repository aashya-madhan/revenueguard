# Implementation Plan: Frontend UI Modernization

## Overview

Deliver the full premium visual overhaul of the RevenueGuard Flask/Jinja2 frontend. All changes are scoped exclusively to the presentation layer — `style.css`, `app.js`, and 14 HTML template files. Zero changes to any Python or backend file. The eight tasks below follow the implementation sequence defined in `design.md`.

---

## Tasks

- [x] 1. Expand `style.css` — premium color system, typography, and visual depth
  - Add new CSS custom properties to the `:root` block: `--surface-deep`, `--surface-raised`, `--gradient-primary`, `--glow-primary`. All 21 existing properties MUST remain untouched.
  - Update `.kpi-card::before` and `.chart-card::before` to use `var(--gradient-primary)` instead of a flat color; add gradient variants for the accent color modifiers (`accent-green`, `accent-blue`, `accent-orange`, `accent-red`, `accent-purple`).
  - Apply `--glow-primary` as `box-shadow` on `.btn-primary:hover`, `.btn-primary:focus`, and all `.form-group` focused controls (replacing the existing `--primary-glow` ring).
  - Increase typography: `.page-heading` to 20 px, `.kpi-value` to 28 px, `.nav-section-label` letter-spacing to 1.2 px, `.topbar-left h1` to 18 px, `.topbar-left p` to 12 px.
  - Update `.kpi-card:hover` and `.hub-card:hover` to use `transform: translateY(-3px)` and an intensified `box-shadow`.
  - Add sidebar collapse CSS rules: `body.sidebar-collapsed { --sidebar-w: 64px }`, hide `.nav-label` / `.nav-section-label` / `.user-info` / `.logout-link` when collapsed, center icons, hover-expand rule (`body.sidebar-collapsed .sidebar:hover { width: 230px }`), and collapsed active-item `outline` highlight.
  - Add `@keyframes fadeSlideUp` (from `opacity:0; translateY(16px)` to `opacity:1; translateY(0)`), KPI stagger via `nth-child(1-6)` delays (0–250 ms), chart card entrance on `.section.active .chart-card` with 160 ms delay, and `will-change: transform, opacity` on `.kpi-card` and `.chart-card`.
  - Rewrite `.inline-form-card` resting state to `max-height:0; overflow:hidden; opacity:0; pointer-events:none; transition: max-height 280ms ease, opacity 220ms ease` and add `.inline-form-card.is-open` with `max-height:600px; opacity:1; pointer-events:auto; border-left:3px solid var(--primary)`.
  - Add auth glassmorphism: `.auth-body { background: var(--gradient-primary) }`, `.auth-card { background: rgba(26,29,39,.72); backdrop-filter: blur(20px); border: 1px solid rgba(255,255,255,.08) }`, `.btn-primary.btn-full { background: var(--gradient-primary) }`.
  - Update `tbody tr:hover` to use `background: var(--surface-raised)`.
  - Add `.nav-item.active { border-left: 2px solid var(--primary) }`.
  - Add `.order-summary-strip .osf { border-right: 1px solid var(--border); padding-right:16px; margin-right:4px }` and `.order-summary-strip .osf:last-child { border-right: none }`.
  - Add `@media (prefers-reduced-motion: reduce)` block that sets `animation: none !important; transition: none !important` on `*`, `.kpi-card`, `.chart-card`, `.hub-card`, `.inline-form-card`.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 3.1, 3.2, 3.3, 3.6, 3.7, 4.1, 4.2, 4.3, 4.7, 4.8, 4.9, 5.1, 5.2, 5.5, 6.1, 6.3, 7.1, 7.4, 8.1_

  - [x] 1.1 Add new CSS custom properties and gradient/glow rules
    - Extend `:root` with `--surface-deep`, `--surface-raised`, `--gradient-primary`, `--glow-primary`; update accent bars and glow box-shadows.
    - _Requirements: 1.1, 1.2, 1.3, 1.6_

  - [x] 1.2 Update typography scale, hover states, and table/nav styles
    - Apply font-size and letter-spacing increases; update `.kpi-card:hover`, `.hub-card:hover`, `tbody tr:hover`, `.nav-item.active`, `.order-summary-strip .osf` separator.
    - _Requirements: 1.4, 1.5, 6.3, 7.4, 7.1_

  - [x] 1.3 Add sidebar collapse CSS and entrance animation rules
    - Write `body.sidebar-collapsed` overrides, hover-expand, collapsed active-item outline, `@keyframes fadeSlideUp`, KPI stagger, chart entrance, `will-change` hints.
    - _Requirements: 3.1, 3.2, 3.3, 3.6, 3.7, 4.1, 4.2, 4.3, 4.8, 7.5_

  - [x] 1.4 Add inline form transition rules and auth glassmorphism styles
    - Rewrite `.inline-form-card` to `max-height`/`opacity` transition pattern; add `.inline-form-card.is-open`; write auth glassmorphism and gradient button rules.
    - _Requirements: 4.4, 4.5, 4.7, 5.1, 5.2, 5.5, 6.1_

  - [ ]* 1.5 Write property test — CSS custom properties preserved (Property 1)
    - **Property 1: Existing CSS Custom Properties Preserved**
    - Verify that all 21 original custom property names still appear in the updated `:root` block.
    - **Validates: Requirements 1.6**

- [x] 2. Update `partials/sidebar.html` — Lucide icons, collapse toggle
  - Add `<script src="https://unpkg.com/lucide@latest/dist/umd/lucide.min.js"></script>` in the partial (before `</aside>` or in `<head>`).
  - Replace every `<span class="nav-icon">…emoji…</span>` with `<i data-lucide="<icon>" class="nav-icon" stroke-width="1.75" aria-hidden="true"></i>` using the mapping: `home`, `bar-chart-2`, `droplets`, `package`, `users`, `tag`, `zap`, `layers`, `shopping-cart`, `receipt`.
  - Add `aria-label="<Page name>"` to every nav anchor element.
  - Replace the `📊` logo emoji with `<i data-lucide="bar-chart-2" ...>` at 22 px, colored `var(--primary)`.
  - Add the collapse toggle button at the bottom of `.sidebar-nav`: `<button class="nav-item sidebar-toggle-btn" id="sidebar-toggle" aria-label="Collapse sidebar" onclick="toggleSidebar()"><i data-lucide="chevrons-left" ...></i><span class="nav-label">Collapse</span></button>`.
  - Add an inline `<script>` after `</aside>` that defines `toggleSidebar()` (for data-entry pages that don't load `app.js`) and calls `if (typeof lucide !== 'undefined') lucide.createIcons()`.
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.8, 2.9, 2.10, 3.4, 3.5, 7.7, 9.2, 9.3_

  - [x] 2.1 Add Lucide CDN tag, replace nav emoji icons, add aria-labels
    - Insert CDN script; swap all nav emoji spans for `<i data-lucide>` elements with `aria-hidden="true"` and add `aria-label` on anchors; replace logo emoji.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.8, 2.9, 7.7_

  - [x] 2.2 Add sidebar collapse toggle button and inline JS
    - Add toggle button HTML, inline `toggleSidebar()` definition, and `lucide.createIcons()` call guarded by `typeof lucide !== 'undefined'`.
    - _Requirements: 2.10, 3.4, 3.5, 9.3_

  - [ ]* 2.3 Write property test — Lucide icon-to-route mapping completeness (Property 2)
    - **Property 2: Lucide Icon-to-Route Mapping Completeness**
    - Verify that `partials/sidebar.html` contains a nav anchor for each of the 10 specified routes with the correct `data-lucide` value.
    - **Validates: Requirements 2.4**

  - [ ]* 2.4 Write property test — Lucide icon accessibility in navigation (Property 3)
    - **Property 3: Lucide Icon Accessibility in Navigation**
    - Verify that every `<i data-lucide>` inside a nav anchor has `aria-hidden="true"` and its anchor has `aria-label`.
    - **Validates: Requirements 2.9, 9.2**

- [x] 3. Update `partials/topbar.html` — Lucide icon replacements
  - Replace the `📊` dashboard-link and `📝` data-hub-link emoji/characters with `<i data-lucide="layout-dashboard">` and `<i data-lucide="database">` respectively, with `aria-hidden="true"`.
  - Retain `id="db-status"` on `.status-dot` and all existing `title` attributes unchanged.
  - _Requirements: 2.5, 7.1, 9.4_

  - [x] 3.1 Replace topbar emoji icons with Lucide icons
    - Swap both emoji/character button contents for `<i data-lucide>` elements; preserve all existing `id`, `title`, and `class` attributes.
    - _Requirements: 2.5, 7.1, 9.4_

- [x] 4. Update `app.js` — sidebar init, toggle, and `toggleForm` update
  - Add `toggleSidebar()` function: toggles `body.sidebar-collapsed`, persists to `localStorage` (wrapped in try/catch), updates `aria-label` on `#sidebar-toggle`, swaps `data-lucide` between `chevrons-left`/`chevrons-right` on `#sidebar-toggle-icon`, calls `lucide.createIcons()` guarded by `typeof lucide !== 'undefined'`.
  - Add `initSidebar()` IIFE immediately after the function: reads `localStorage.getItem('rg_sidebar_collapsed')`, applies `body.sidebar-collapsed` if `'true'`, updates `aria-label` and `data-lucide` accordingly; wrap entire IIFE in try/catch.
  - Update `toggleForm` so it toggles `is-open` class instead of `hidden` and swaps button label using `data-open-label` / `data-close-label` attributes.
  - Do NOT remove or alter any existing dashboard logic (`boot`, `loadSection`, chart builders, `apiFetch`, `$`, `fmt`, `PALETTE`, `showEmptyState`, etc.).
  - _Requirements: 3.4, 3.5, 4.6, 6.2_

  - [x] 4.1 Add `toggleSidebar()` and `initSidebar()` IIFE to `app.js`
    - Write the two sidebar functions with localStorage guards and icon re-render; insert at the top of the file after existing globals.
    - _Requirements: 3.4, 3.5_

  - [x] 4.2 Update `toggleForm` in `app.js`
    - Change class toggle from `hidden` to `is-open`; add button label swap via `data-open-label`/`data-close-label`.
    - _Requirements: 4.6, 6.2_

- [x] 5. Update `index.html` — Lucide CDN, icon replacements in sidebar copy and topbar
  - Add `<script src="https://unpkg.com/lucide@latest/dist/umd/lucide.min.js">` in `<head>` or before `</body>`.
  - In the inline sidebar copy within `index.html`, replace all emoji `<span class="nav-icon">` with `<i data-lucide>` using the same mapping as Task 2; add `aria-label` on anchors and `aria-hidden="true"` on icons.
  - In the topbar area, replace the `＋` / `↻` buttons/characters with `<i data-lucide="plus">` and `<i data-lucide="refresh-cw">` respectively; retain `id="refresh-btn"` and all `title` attributes.
  - Retain `id="db-status"`, `id="loading-overlay"`, `id="empty-state"`, and all `.nav-item[data-section]` elements unchanged so existing `app.js` bindings continue to work.
  - _Requirements: 2.1, 2.6, 2.8, 7.2, 7.3_

  - [x] 5.1 Add Lucide CDN tag and replace emoji icons in `index.html`
    - Insert CDN script; replace all emoji nav icons and topbar emoji/characters with `<i data-lucide>` elements; preserve all existing IDs and data attributes.
    - _Requirements: 2.1, 2.6, 2.8, 7.2, 7.3_

- [x] 6. Update `login.html` and `signup.html` — Lucide CDN, logo icon, gradient body
  - Add Lucide CDN `<script>` tag to both files.
  - Replace `<span class="logo-icon">📊</span>` with `<i data-lucide="bar-chart-2" class="logo-icon" style="color:var(--primary);width:22px;height:22px;" aria-hidden="true"></i>` in both files.
  - Ensure `.auth-body` carries the class or inline style that triggers the gradient background (the CSS rule `background: var(--gradient-primary)` already covers it via the class; verify class is present).
  - Preserve ALL Jinja2 variables (`{{ email|default('') }}`, `{{ full_name|default('') }}`, `{{ company_name|default('') }}`), all `{% with messages … %}` flash blocks, `method="POST"`, `action="/login"`, `action="/signup"`, all `<label for>` / `<input id>` associations, `required` attributes, the password strength bar, and `checkStrength()` in `signup.html` — unchanged.
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.6, 5.7, 9.1, 9.8_

  - [x] 6.1 Update `login.html` — Lucide CDN, logo icon replacement
    - Add CDN script; replace logo emoji; verify all Jinja2 variables and form attributes are untouched.
    - _Requirements: 5.3, 5.6, 9.1_

  - [x] 6.2 Update `signup.html` — Lucide CDN, logo icon replacement
    - Add CDN script; replace logo emoji; verify `checkStrength()`, strength bar, and all form markup are untouched.
    - _Requirements: 5.3, 5.6, 5.7, 9.1, 9.8_

  - [ ]* 6.3 Write property test — Jinja2 variables and form attributes preserved (Property 5)
    - **Property 5: Jinja2 Template Variables and Form Attributes Preserved**
    - Verify that all original `{{ ... }}`, `{% ... %}`, `action`, `method`, and `name` attributes exist verbatim in the modified auth templates.
    - **Validates: Requirements 5.6, 6.7**

- [x] 7. Update `data/hub.html` — Lucide CDN and hub card icon replacements
  - Add Lucide CDN `<script>` tag.
  - Replace each emoji `div.hub-icon` content with the corresponding `<i data-lucide="<icon>" aria-hidden="true">` element using the mapping from Task 2 (Hub → `zap`, Categories → `layers`, Products → `package`, Customers → `users`, Discounts → `tag`, Orders → `shopping-cart`, Refunds → `receipt`).
  - Replace the `hub-arrow` emoji (→) with `<i data-lucide="chevron-right" aria-hidden="true">`.
  - _Requirements: 2.7, 2.8, 8.3_

  - [x] 7.1 Add Lucide CDN and replace hub card emoji icons
    - Insert CDN script; replace all `.hub-icon` emoji contents and `.hub-arrow` emoji with `<i data-lucide>` elements.
    - _Requirements: 2.7, 2.8_

- [ ] 8. Update all data-entry pages — Lucide CDN, `is-open` toggle, trash-2, inbox icons
  - Apply to: `categories.html`, `products.html`, `customers.html`, `discounts.html`, `orders.html`, `refunds.html`, `order_detail.html`.
  - Add Lucide CDN `<script>` tag to each file.
  - Update every "Add …" / toggle button to add `data-open-label="+ Add …"` and `data-close-label="Close"` attributes, and change `onclick="toggleForm('id')"` to `onclick="toggleForm('id', this)"`.
  - Remove `class="hidden"` from every `.inline-form-card` (replace with nothing — closed state is now driven by the absence of `is-open`).
  - Add `<i data-lucide="trash-2" aria-hidden="true" style="width:13px;height:13px;vertical-align:middle;"></i>` before the label text inside every `.btn-danger-sm` button.
  - Add `<i data-lucide="inbox" aria-hidden="true" style="width:28px;height:28px;display:block;margin:0 auto 8px;"></i>` inside every `.empty-row` table cell.
  - Preserve all Jinja2 loop variables (`{% for c in custs %}`, `{% for c in codes %}`, `{% for o in orders_list %}`, `{% for p in prods %}`, `{% for c in cats %}`, `{% for r in rows %}`), all `action` URLs, all `name` attributes, all `<label for>` / `<input id>` pairs, and all `required` attributes unchanged.
  - On `order_detail.html`, confirm the `.order-summary-strip .osf` elements are present (CSS border-right separators apply automatically from Task 1).
  - _Requirements: 2.1, 2.8, 4.4, 4.5, 4.6, 6.2, 6.4, 6.5, 6.7, 9.1, 9.8_

  - [x] 8.1 Update `data/categories.html`
    - Add Lucide CDN; update toggle button attrs; remove `.hidden` from form panel; add trash-2 to delete buttons; add inbox to empty row.
    - _Requirements: 2.1, 4.6, 6.2, 6.4, 6.5, 9.1_

  - [x] 8.2 Update `data/products.html`
    - Same as 8.1; preserve `{% for p in prods %}` and all product-specific Jinja2 variables.
    - _Requirements: 2.1, 4.6, 6.2, 6.4, 6.5, 6.7, 9.1_

  - [x] 8.3 Update `data/customers.html`
    - Same as 8.1; preserve `{% for c in custs %}` and all customer-specific Jinja2 variables.
    - _Requirements: 2.1, 4.6, 6.2, 6.4, 6.5, 6.7, 9.1_

  - [x] 8.4 Update `data/discounts.html`
    - Same as 8.1; preserve `{% for c in codes %}` and all discount-specific Jinja2 variables.
    - _Requirements: 2.1, 4.6, 6.2, 6.4, 6.5, 6.7, 9.1_

  - [x] 8.5 Update `data/orders.html`
    - Same as 8.1; preserve `{% for o in orders_list %}` and order-specific Jinja2 variables; update `data-open-label`/`data-close-label` on Add Order button.
    - _Requirements: 2.1, 4.6, 6.2, 6.4, 6.5, 6.7, 9.1_

  - [ ] 8.6 Update `data/refunds.html`
    - Same as 8.1; preserve `{% for r in rows %}` and refund-specific Jinja2 variables.
    - _Requirements: 2.1, 4.6, 6.2, 6.4, 6.5, 6.7, 9.1_

  - [ ] 8.7 Update `data/order_detail.html`
    - Add Lucide CDN; add trash-2 to any delete buttons; add inbox to empty rows; confirm `.osf` structure is present for CSS separator rules.
    - _Requirements: 2.1, 6.4, 6.5, 6.6, 9.1_

  - [ ]* 8.8 Write property test — delete buttons include trash-2 icon (Property 6)
    - **Property 6: Delete Buttons Include Lucide trash-2 Icon**
    - Verify that every `.btn-danger-sm` element in modified templates contains a child `<i data-lucide="trash-2">`.
    - **Validates: Requirements 6.4**

  - [ ]* 8.9 Write property test — empty-row cells include inbox icon (Property 7)
    - **Property 7: Empty-Row Cells Include Lucide inbox Icon**
    - Verify that every `.empty-row` table cell in modified templates contains a child `<i data-lucide="inbox">` with `width:28px;height:28px`.
    - **Validates: Requirements 6.5**

  - [ ]* 8.10 Write property test — form label/input associations preserved (Property 8)
    - **Property 8: Form Label/Input ID Associations Preserved**
    - Verify that every `<label for="X">` from original templates still has a matching `<input id="X">` in the modified files.
    - **Validates: Requirements 9.1**

  - [ ]* 8.11 Write property test — native form validation attributes preserved (Property 9)
    - **Property 9: Native Form Validation Attributes Preserved**
    - Verify that every input with `required` in the original templates still carries `required` in the modified files.
    - **Validates: Requirements 9.8**

- [ ] 9. Final checkpoint
  - Ensure all templates load without Jinja2 render errors.
  - Verify no Python/backend file has been modified (check `app/auth.py`, `app/routes.py`, `app/models.py`, `app/db.py`, `app/data.py`, `app/config.py`, `app/__init__.py`, `run.py`).
  - Confirm `id="refresh-btn"`, `id="db-status"`, `id="loading-overlay"`, `id="empty-state"`, and all `.nav-item[data-section]` elements are still present in `index.html`.
  - Ensure all tests pass, ask the user if questions arise.

---

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP.
- All property tests (1.5, 2.3, 2.4, 6.3, 8.8–8.11) validate cross-cutting invariants across multiple files — run them after completing the relevant task group.
- The `toggleForm` on data-entry pages already uses an inline `<script>` per template; Task 4.2 updates the function definition in `app.js`, and Task 8 updates every call site in the templates.
- The sidebar `toggleSidebar()` definition lives in two places: `app.js` (for the dashboard) and an inline `<script>` in `partials/sidebar.html` (for data-entry pages that don't load `app.js`). Both must be kept in sync.
- No new CSS files, no new JS dependencies beyond Lucide CDN, no backend changes.

---

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3", "1.4"] },
    { "id": 1, "tasks": ["2.1", "2.2", "3.1", "4.1", "4.2"] },
    { "id": 2, "tasks": ["5.1", "6.1", "6.2", "7.1"] },
    { "id": 3, "tasks": ["8.1", "8.2", "8.3", "8.4", "8.5", "8.6", "8.7"] },
    { "id": 4, "tasks": ["1.5", "2.3", "2.4", "6.3", "8.8", "8.9", "8.10", "8.11"] }
  ]
}
```
