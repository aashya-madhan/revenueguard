# Requirements Document

## Introduction

This feature delivers a full premium visual overhaul of the RevenueGuard frontend — a Flask/Jinja2-rendered, dark-themed SaaS analytics dashboard. The redesign targets every user-facing surface: authentication pages (login, signup), the analytics dashboard (index.html), the collapsible sidebar, the topbar, all six data-entry pages (categories, products, customers, discounts, orders, refunds), the order-detail page, and the shared partials. The backend (Flask routes, authentication, Jinja2 template variables, form action URLs, SQL, Chart.js API calls, and Power BI integration) MUST remain completely unchanged. All visual changes are contained in `style.css`, `app.js`, and the HTML template files.

The overhaul has four pillars:
1. **Premium palette and depth** — richer color system with gradient accents, layered surfaces, glow effects, and editorial typography.
2. **Lucide SVG icons** — replace every emoji icon across all 13 templates using Lucide Icons loaded via CDN (no build step).
3. **Collapsible sidebar** — desktop sidebar collapses to a 64 px icon-only rail; expands on hover or explicit click; controlled via a single CSS custom property.
4. **Entrance animations** — KPI cards stagger-fade in, chart cards slide up on load, inline form panels animate open/close; implemented with CSS `@keyframes` plus minimal JS class toggling.

---

## Glossary

- **Dashboard**: The `index.html` single-page analytics view served at `/`.
- **Data Entry Pages**: The six Jinja2-rendered pages under `/data/` (categories, products, customers, discounts, orders, refunds) plus the order-detail page at `/data/orders/<id>`.
- **Sidebar**: The fixed left navigation panel rendered by `partials/sidebar.html`, included in every data-entry page and within `index.html` itself.
- **Topbar**: The sticky header rendered by `partials/topbar.html` (data-entry pages) and the inline header in `index.html`.
- **KPI Card**: A metric tile in the `.kpi-card` / `.kpi-grid` pattern on the dashboard Overview and Leakage sections.
- **Chart Card**: A `.chart-card` container wrapping a Chart.js `<canvas>`.
- **Inline Form Panel**: A `.inline-form-card` element toggled visible/hidden by `toggleForm()` on data-entry pages.
- **Icon Rail**: The collapsed 64 px sidebar state showing only icons, no labels.
- **Lucide Icons**: SVG icon library loaded from the Lucide CDN (`https://unpkg.com/lucide@latest`) and instantiated via `lucide.createIcons()`.
- **style.css**: The single stylesheet at `app/static/css/style.css`.
- **app.js**: The single dashboard script at `app/static/js/app.js`.
- **Stagger Animation**: CSS-driven sequential entrance where each KPI card receives a progressively longer `animation-delay`.
- **Sidebar Rail**: The collapsed 64 px state of the sidebar, showing only icon buttons.

---

## Requirements

### Requirement 1 — Premium Color System and Visual Depth

**User Story:** As a user, I want the dashboard to feel like a polished SaaS product, so that I have confidence in the data it presents.

#### Acceptance Criteria

1. THE `style.css` SHALL define an expanded CSS custom-property palette that includes at minimum: two deeper background surface levels (`--surface-deep`, `--surface-raised`), one gradient accent variable (`--gradient-primary`) used for decorative elements, and a subtle card glow variable (`--glow-primary`).
2. WHEN a `.kpi-card` or `.chart-card` is rendered, THE Dashboard SHALL display a visible top-edge gradient accent bar using `--gradient-primary` instead of a flat single-color bar.
3. THE `style.css` SHALL apply `--glow-primary` as a `box-shadow` on interactive elements (`.btn-primary`, focused form inputs) to reinforce depth.
4. THE `style.css` SHALL increase base typographic hierarchy by setting the page-heading font size to at least 20 px, KPI value font size to at least 28 px, and nav-section-label letter-spacing to at least 1.2 px.
5. WHEN any `.kpi-card` or `.hub-card` is hovered, THE Dashboard SHALL raise the element by 3 px via `transform: translateY(-3px)` and intensify the `box-shadow` to be visually distinct from the resting state.
6. THE `style.css` SHALL NOT alter or remove any existing CSS custom property that Jinja2 templates or `app.js` reference by name (`--bg`, `--surface`, `--border`, `--text`, `--primary`, `--green`, `--blue`, `--orange`, `--red`, `--purple`, `--yellow`, `--teal`, `--radius`, `--radius-sm`, `--sidebar-w`, `--transition`).

---

### Requirement 2 — Lucide SVG Icon System

**User Story:** As a user, I want clean, consistent vector icons instead of emoji throughout the interface, so that the UI looks professional on all screen densities.

#### Acceptance Criteria

1. THE `index.html` and every data-entry template SHALL load the Lucide CDN script tag (`<script src="https://unpkg.com/lucide@latest/dist/umd/lucide.min.js"></script>`) in the `<head>` or just before `</body>`.
2. THE `partials/sidebar.html` SHALL load the Lucide CDN script tag exactly once and SHALL call `lucide.createIcons()` after the DOM is ready.
3. WHEN the page loads, THE Sidebar SHALL render each navigation link icon as a Lucide `<i data-lucide="...">` element with a `stroke-width="1.75"` attribute, replacing the corresponding emoji span.
4. THE `partials/sidebar.html` navigation links SHALL use the following icon-to-route mappings: Dashboard → `home`, Overview → `bar-chart-2`, Leakage → `droplets`, Products → `package`, Customers → `users`, Discounts → `tag`, Hub → `zap`, Categories → `layers`, Orders → `shopping-cart`, Refunds → `receipt`.
5. THE `partials/topbar.html` icon buttons (dashboard link, data-hub link, status dot area) SHALL replace any emoji characters with equivalent Lucide icons.
6. THE `index.html` topbar area SHALL replace the `＋`, `↻` emoji/character buttons with Lucide `plus` and `refresh-cw` icons respectively.
7. THE `data/hub.html` hub cards SHALL replace each emoji `div.hub-icon` content with the corresponding Lucide icon matching the same icon-to-route mapping defined in Acceptance Criterion 4.
8. WHEN `lucide.createIcons()` has executed, THE Dashboard SHALL show no raw `<i data-lucide="...">` text — all icons SHALL be rendered as inline SVG.
9. THE Lucide icon elements in navigation links SHALL have `aria-hidden="true"` and the containing anchor elements SHALL have a descriptive `aria-label` attribute to preserve accessibility.
10. IF the Lucide CDN script fails to load, THEN THE Dashboard SHALL degrade gracefully — nav items SHALL remain navigable and labels SHALL remain visible without broken SVG elements blocking layout.

---

### Requirement 3 — Collapsible Sidebar

**User Story:** As a user, I want to collapse the sidebar to gain more screen space for charts and tables, so that I can focus on data without scrolling.

#### Acceptance Criteria

1. THE `style.css` SHALL define the sidebar's expanded width as 230 px via `--sidebar-w: 230px` (unchanged) and the collapsed-rail width as 64 px, controlled by a `body.sidebar-collapsed` class that overrides `--sidebar-w: 64px`.
2. WHEN `body.sidebar-collapsed` is set, THE Sidebar SHALL hide all `.nav-item` text labels and `.nav-section-label` elements, leaving only icon elements visible, with no horizontal overflow or text clipping artefacts.
3. WHEN `body.sidebar-collapsed` is set, THE Sidebar SHALL align icon elements to the center of the 64 px rail using `justify-content: center` on `.nav-item`.
4. THE Sidebar SHALL render a toggle button (Lucide `chevrons-left` / `chevrons-right`) at the bottom of `.sidebar-nav` that, WHEN clicked, toggles `body.sidebar-collapsed` and persists the state to `localStorage` under the key `rg_sidebar_collapsed`.
5. WHEN the page loads, THE Dashboard SHALL read `localStorage.getItem('rg_sidebar_collapsed')` and apply `body.sidebar-collapsed` if the stored value is `'true'`, so the user's preference is restored across page navigations.
6. WHILE `body.sidebar-collapsed` is set on desktop (viewport ≥ 769 px), THE Sidebar SHALL expand to its full 230 px width on hover (`sidebar:hover`) and restore to 64 px when the pointer leaves, without altering `localStorage`.
7. THE `.main` content area SHALL update its `margin-left` reactively whenever `--sidebar-w` changes, using the same `margin-left: var(--sidebar-w)` rule already in `style.css`, so no additional layout JS is required.
8. WHEN the viewport width is ≤ 768 px (mobile breakpoint), THE collapsible sidebar behaviour SHALL be disabled — the sidebar SHALL use the existing mobile-hidden pattern (`display: none`), unaffected by `body.sidebar-collapsed`.

---

### Requirement 4 — Entrance Animations

**User Story:** As a user, I want smooth entrance animations when sections load, so that the interface feels alive and responsive to navigation.

#### Acceptance Criteria

1. THE `style.css` SHALL define a `@keyframes fadeSlideUp` animation that moves an element from `opacity: 0; transform: translateY(16px)` to `opacity: 1; transform: translateY(0)` over a duration of 320 ms with `ease-out` timing.
2. WHEN the Overview section data is rendered, THE Dashboard SHALL apply `.kpi-card` entrance stagger by assigning `animation-delay` values from 0 ms to at most 300 ms across the six KPI cards via `nth-child` CSS selectors, using the `fadeSlideUp` animation.
3. WHEN any analytics section becomes active (`.section.active`), THE Dashboard SHALL apply the `fadeSlideUp` animation to all `.chart-card` elements within that section using a uniform 160 ms delay.
4. WHEN `toggleForm()` is called to open an `.inline-form-card`, THE Data Entry Pages SHALL animate the panel open using a CSS transition on `max-height` from `0` to a defined maximum (e.g., `600px`) over 280 ms with `ease` timing, replacing the current instant `.hidden` class toggle.
5. WHEN `toggleForm()` is called to close an `.inline-form-card`, THE Data Entry Pages SHALL animate the panel closed by reversing the `max-height` transition to `0` before applying the `hidden` state.
6. THE `app.js` toggle functions on data-entry pages SHALL be updated to remove/add a `is-open` class on `.inline-form-card` elements rather than toggling `.hidden` directly, so CSS transitions can run.
7. THE `style.css` SHALL define `.inline-form-card` with `max-height: 0; overflow: hidden; transition: max-height 280ms ease` in its resting state, and `.inline-form-card.is-open` with `max-height: 600px`.
8. THE animations SHALL use `will-change: transform, opacity` on `.kpi-card` and `.chart-card` to hint the browser compositor, scoped only to those elements.
9. WHEN a user has `prefers-reduced-motion: reduce` set in their OS, THE Dashboard SHALL apply `animation: none; transition: none` to all animated elements via a `@media (prefers-reduced-motion: reduce)` block in `style.css`.

---

### Requirement 5 — Authentication Page Redesign

**User Story:** As a new or returning user, I want the login and signup pages to feel premium and trustworthy, so that I am confident in the product from first contact.

#### Acceptance Criteria

1. THE `login.html` and `signup.html` SHALL apply a full-viewport gradient background using `--gradient-primary` or a multi-stop CSS gradient, replacing the flat `--bg` solid colour.
2. THE `.auth-card` SHALL receive a semi-transparent `backdrop-filter: blur(20px)` glassmorphism treatment with a border of `1px solid rgba(255,255,255,0.08)`.
3. THE `login.html` and `signup.html` SHALL display the RevenueGuard logo mark using a Lucide `bar-chart-2` icon alongside the wordmark, replacing the `📊` emoji.
4. WHEN a form input within `.auth-form` receives focus, THE Authentication Pages SHALL highlight the input with `border-color: var(--primary)` and a `box-shadow: 0 0 0 3px var(--primary-glow)` ring — identical behaviour to the existing focus style, but extended to all auth inputs consistently.
5. THE `.btn-primary.btn-full` submit button on auth pages SHALL use a gradient fill (`background: var(--gradient-primary)`) and display a subtle scale-up on hover (`transform: scale(1.01)`).
6. THE `login.html` and `signup.html` SHALL preserve all Jinja2 template variables (`{{ email|default('') }}`, `{{ full_name|default('') }}`, `{{ company_name|default('') }}`), flash-message rendering (`{% with messages = get_flashed_messages(...) %}`), form `method="POST"` attributes, and `action` URLs (`/login`, `/signup`) without modification.
7. THE password strength bar and `checkStrength()` JavaScript in `signup.html` SHALL be retained unchanged.

---

### Requirement 6 — Data Entry Page and Form Refinements

**User Story:** As a user entering store data, I want forms and tables to look polished and feel easy to use, so that data entry is efficient and error-free.

#### Acceptance Criteria

1. THE `style.css` SHALL style the `.inline-form-card` with a left accent border (`border-left: 3px solid var(--primary)`) when in the `is-open` state, to visually distinguish the open form from the surrounding page.
2. WHEN a `.btn-primary` "Add …" button is clicked to open a form, THE Data Entry Pages SHALL change the button's label text to "Close" and restore the original label when the form closes, using the existing `toggleForm()` JS pattern extended with a `data-open-label` / `data-close-label` attribute approach.
3. THE table row hover state on all data-entry tables SHALL use `background: var(--surface-raised)` (new palette token) for a clearly visible row highlight that is distinct from the resting row background.
4. THE `.btn-danger-sm` delete buttons in all tables SHALL display a Lucide `trash-2` icon in addition to the existing "Delete" / "Del" / "Remove" text, with the icon rendered before the label.
5. THE `.empty-row` table placeholder SHALL display a Lucide `inbox` icon above the text, centred, with the icon rendered at 28 px.
6. THE order-detail page (`.order-summary-strip`) SHALL style each `.osf` metric tile with a visible `border-right: 1px solid var(--border)` separator between tiles (last tile excepted), improving scanability.
7. WHEN a data-entry form is submitted via `method="POST"`, THE Data Entry Pages SHALL preserve all existing `action` URLs, `name` attributes on inputs, and Jinja2 loop variables (`{% for c in custs %}`, `{% for c in codes %}`, `{% for o in orders_list %}`, `{% for p in prods %}`, `{% for c in cats %}`, `{% for r in rows %}`) without modification.

---

### Requirement 7 — Topbar and Navigation Polish

**User Story:** As a user navigating between sections, I want the topbar and navigation to feel integrated with the premium design, so that the overall experience is cohesive.

#### Acceptance Criteria

1. THE `partials/topbar.html` topbar SHALL display the page title and subtitle with refined typography: title at 18 px, weight 700; subtitle at 12 px, `color: var(--text-muted)`.
2. THE `index.html` topbar `.btn-icon` buttons (Add Data, Refresh) SHALL display Lucide icons and retain their existing `id` attributes (`refresh-btn`) and `title` attributes, so `app.js` event listeners bound to `$('refresh-btn')` continue to function.
3. THE `.status-dot` element in the topbar SHALL be retained with its existing `id="db-status"` attribute and green/red state classes, as `app.js` references it via `$('db-status')`.
4. THE active `.nav-item.active` state in `partials/sidebar.html` SHALL use `background: var(--primary-dim)` and `color: var(--primary)` (already defined) with the addition of a `border-left: 2px solid var(--primary)` indicator for clearer active-page identification.
5. WHEN the sidebar is in the collapsed rail state, THE active nav item indicator SHALL switch from `border-left` to an `outline` or `background` highlight that remains visible at 64 px width.
6. THE `partials/sidebar.html` Jinja2 conditional active-class logic (`{% if request.path == '/' %}active{% endif %}`) SHALL be preserved without modification.
7. THE sidebar logo area SHALL replace the `📊` emoji with a Lucide `bar-chart-2` icon, styled to `22 px` and colored `var(--primary)`.

---

### Requirement 8 — Responsive Design and Mobile Behaviour

**User Story:** As a user on a smaller screen, I want the UI to adapt gracefully, so that I can view dashboards and enter data on mobile or tablet.

#### Acceptance Criteria

1. WHILE the viewport width is ≤ 768 px, THE Dashboard SHALL apply the existing mobile responsive rules (sidebar hidden, single-column KPI grid, stacked charts row, single-column forms) and these rules SHALL NOT be regressed by the redesign.
2. WHEN the sidebar is hidden on mobile, THE `.main` content area SHALL use `margin-left: 0` so content fills the full viewport width.
3. THE `data/hub.html` hub-grid SHALL collapse to a single column at 480 px viewport width or below, with each `.hub-card` displaying in a row layout (icon, body text, arrow) that does not overflow horizontally.
4. THE auth pages (`.auth-body`, `.auth-card`) SHALL remain centred and legible at viewport widths ≥ 320 px with a minimum horizontal padding of 16 px on the card.
5. THE `.kpi-grid` on the dashboard SHALL use `grid-template-columns: 1fr 1fr` at viewport widths ≤ 768 px (current behaviour retained).
6. THE `.form-row-two`, `.form-row-three`, `.form-row-four` grid layouts SHALL collapse to a single column at viewport widths ≤ 600 px, with the exception of `.form-row-two` on the signup page which SHALL collapse at ≤ 480 px.

---

### Requirement 9 — Accessibility and Code Quality

**User Story:** As a user relying on keyboard navigation or assistive technologies, I want the redesigned UI to remain accessible, so that I can use all features regardless of how I interact with the page.

#### Acceptance Criteria

1. THE redesigned templates SHALL retain all existing `<label for="...">` / `<input id="...">` associations on every form field across login, signup, and data-entry pages.
2. THE Lucide icon elements injected into navigation links SHALL have `aria-hidden="true"` so screen readers announce only the visible text label of each nav item.
3. THE sidebar toggle button SHALL have `aria-label="Collapse sidebar"` when expanded and `aria-label="Expand sidebar"` when collapsed, updated programmatically on each toggle.
4. THE `.status-dot` element SHALL retain its existing `title` attribute (`"Connected"` / `"DB error – check console"`) as a tooltip for users who inspect UI state.
5. THE colour contrast ratio for body text (`--text`) against card backgrounds (`--surface`, `--surface-deep`) SHALL meet WCAG AA minimum (4.5:1 for normal text) — the existing dark-theme palette already satisfies this and SHALL NOT be regressed.
6. THE `style.css` `@media (prefers-reduced-motion: reduce)` block (defined in Requirement 4, AC 9) SHALL also cover CSS transitions on `.inline-form-card`, `.kpi-card` hover transforms, and `.hub-card` hover transforms.
7. THE redesigned templates SHALL not introduce any new inline `style` attributes that override CSS custom properties in a way that breaks theme consistency or makes future theming harder.
8. WHEN any `<form>` element is submitted, THE Data Entry Pages SHALL preserve the browser's native form validation (`required` attributes on mandatory fields) as currently implemented.
