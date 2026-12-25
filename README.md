# 📊 RevenueGuard — E-Commerce Sales & Revenue Leakage Analysis

Live Demo - https://revenueguard-0yi6.onrender.com

A full-stack analytics dashboard that connects **PostgreSQL** data to a **Python / Flask** web UI and integrates with **Power BI** for executive reporting.

---

## Tech Stack

| Layer       | Technology                                        |
|-------------|---------------------------------------------------|
| Database    | PostgreSQL 15+                                    |
| Backend     | Python 3.11+ · Flask 3 · Flask-Login · Werkzeug  |
| Frontend    | Vanilla JS · Chart.js 4 · CSS Grid               |
| BI Tool     | Power BI Desktop (optional)                       |

---

## Project Structure

```
revenueguard/
│
├── sql/
│   ├── schema.sql              # Tables + views — run first (v2 with users table)
│   ├── seed.sql                # Optional demo data
│   ├── migrate_add_users.sql   # Upgrade script for existing v1 databases
│   └── queries.sql             # Standalone analysis queries
│
├── app/
│   ├── __init__.py             # Flask app factory + Flask-Login setup
│   ├── config.py               # DB + app config (reads .env)
│   ├── db.py                   # psycopg2 helpers (raw + tenant-scoped)
│   ├── models.py               # User model + load_user callback
│   ├── auth.py                 # /signup  /login  /logout
│   ├── routes.py               # Dashboard API endpoints (all @login_required)
│   ├── data.py                 # Data entry CRUD  /data/*
│   ├── templates/
│   │   ├── login.html          # Sign-in page
│   │   ├── signup.html         # Registration + password strength meter
│   │   ├── index.html          # Analytics SPA dashboard
│   │   ├── partials/           # sidebar, topbar, flashes (shared)
│   │   └── data/               # Hub + 7 data-entry pages
│   └── static/
│       ├── css/style.css       # Full dark-theme design system
│       └── js/app.js           # Chart.js + auth-aware fetch
│
├── powerbi/
│   └── POWERBI_GUIDE.md        # Connection steps + 20+ DAX measures
│
├── run.py                      # Flask entry point
├── requirements.txt
├── .env.example
└── README.md
```

---

## Dashboard Sections

| Section           | What it shows                                                        |
|-------------------|----------------------------------------------------------------------|
| Sales Overview    | KPI cards, monthly revenue trend, category split, payment methods   |
| Revenue Leakage   | Cancellations, returns, refunds, excess discounts — $ and %         |
| Products          | Top 10 by revenue, profit margin scatter, full product table        |
| Customers         | Lifetime value, segment revenue breakdown, top 20 customers         |
| Discounts         | Code effectiveness, discount rate %, revenue generated per code     |

---

## Quick Start

### Step 1 — PostgreSQL setup

Open **pgAdmin** or **psql** and run:

```sql
-- 1. Create the database
CREATE DATABASE revenueguard;

-- 2. Connect to it
\c revenueguard

-- 3. Create schema (tables + views)
\i path/to/sql/schema.sql

-- 4. Load sample data
\i path/to/sql/seed.sql
```

Or from the command line:

```bash
psql -U postgres -c "CREATE DATABASE revenueguard;"
psql -U postgres -d revenueguard -f sql/schema.sql
psql -U postgres -d revenueguard -f sql/seed.sql
```

---

### Step 2 — Python environment

```bash
# Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### Step 3 — Configure environment

```bash
# Copy the example file
copy .env.example .env       # Windows
cp .env.example .env         # macOS/Linux

# Edit .env with your PostgreSQL credentials
```

`.env` contents:

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=revenueguard
DB_USER=postgres
DB_PASSWORD=your_password
FLASK_DEBUG=true
SECRET_KEY=change-me-in-production
```

---

### Step 4 — Run the app

```bash
python run.py
```

Open your browser at: **http://localhost:5000**

---

## API Endpoints

| Method | Endpoint                     | Description                          |
|--------|------------------------------|--------------------------------------|
| GET    | `/`                          | Dashboard SPA                        |
| GET    | `/api/kpis`                  | Core KPIs (revenue, rates, counts)   |
| GET    | `/api/monthly-revenue`       | Month-by-month revenue breakdown     |
| GET    | `/api/leakage`               | Revenue leakage by type              |
| GET    | `/api/products`              | Product performance + margins        |
| GET    | `/api/customers`             | Top 20 customers by LTV              |
| GET    | `/api/customers/segments`    | Revenue & orders by segment          |
| GET    | `/api/discounts`             | Discount code effectiveness          |
| GET    | `/api/categories`            | Revenue by product category          |
| GET    | `/api/payments`              | Orders & revenue by payment method   |
| GET    | `/api/cancellation-trend`    | Monthly cancellation rate            |

All endpoints return **JSON**.

---

## Power BI Integration

See [`powerbi/POWERBI_GUIDE.md`](powerbi/POWERBI_GUIDE.md) for:

- PostgreSQL connection steps
- Star schema data model diagram
- Relationship configuration
- `dim_date` DAX table
- 20+ ready-to-use DAX measures
- Suggested report pages and slicer fields

---

## Database Schema

### Tables

| Table            | Rows (seed) | Description                         |
|------------------|-------------|-------------------------------------|
| `categories`     | 6           | Product categories                  |
| `products`       | 19          | SKUs with cost & unit prices        |
| `customers`      | 20          | New / Returning / VIP segments      |
| `discount_codes` | 7           | Percentage and fixed-value codes    |
| `orders`         | 120         | 18-month order history              |
| `order_items`    | ~130        | Line items per order                |
| `refunds`        | 12          | Refund records with reasons         |

### Views

| View                        | Purpose                          |
|-----------------------------|----------------------------------|
| `vw_monthly_revenue`        | Month-by-month revenue summary   |
| `vw_revenue_leakage`        | Leakage grouped by type          |
| `vw_product_performance`    | Revenue, cost, margin per product|
| `vw_customer_ltv`           | Lifetime value per customer      |
| `vw_discount_effectiveness` | Revenue impact of each code      |

---

## Screenshots

> After launching the app at `http://localhost:5000` you will see:

- **Sidebar** navigation with 5 sections
- **Dark-themed** cards, charts and tables
- **10 interactive Chart.js charts** (line, bar, donut, scatter)
- **Live data** pulled directly from PostgreSQL on every page visit

---

## Troubleshooting

| Problem                         | Fix                                                        |
|---------------------------------|------------------------------------------------------------|
| `psycopg2` install fails        | Use `psycopg2-binary` (already in requirements.txt)        |
| `could not connect to server`   | Check DB_HOST, DB_PORT and that PostgreSQL is running      |
| `relation does not exist`       | Re-run `schema.sql` before `seed.sql`                     |
| Charts not loading              | Open browser DevTools → check for API errors in Network tab|
| Port 5000 already in use        | Change port in `run.py`: `app.run(port=5001)`             |

---

## License

MIT — free to use, modify and distribute.
