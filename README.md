# RevenueGuard

A Flask and PostgreSQL workspace for e-commerce operators and analysts who need to reconcile recorded order totals, review refund activity and understand merchandise performance. It supports account signup, tenant-scoped data entry and deletion, order details, overview and reconciliation reports, and product, customer and discount analysis.

## Local setup

1. Create an empty PostgreSQL database and a local role with access to it. Run `psql -v ON_ERROR_STOP=1 -d revenueguard -f sql/schema.sql` against that empty database.
2. Run `python -m venv .venv`, activate it and run `python -m pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` if no local environment file exists. Set `APP_ENV=development`, your database credentials and a stable signing key (generate one with `python -c "import secrets; print(secrets.token_hex(32))"`).
4. Run `python run.py`. Open [the local dashboard](http://localhost:5000/) and sign up. The dashboard explains how to start entering data when the account is empty.

The historical `sql/seed.sql` contains synthetic sample records and predates the current tenant schema. Use independent synthetic fixtures for tests. See the architecture guide before upgrading any existing database.

## Reporting API

The dashboard uses authenticated, same-origin GET endpoints.

| Endpoint | Response |
|---|---|
| /api/kpis | Booked and completed measures, status breakdown, order-date exposures, refund-date total and rates |
| /api/monthly-revenue | Completed monthly merchandise trend and calendar month-over-month percentage |
| /api/reconciliation | Object with `orders`, `refunds_without_order`, and `items_without_order` |
| /api/products, /api/categories | Completed line-item gross and product estimates |
| /api/customers, /api/customers/segments | Completed merchandise after discounts by customer and segment |
| /api/discounts | Completed order discount usage |
| /api/payments, /api/cancellation-trend, /api/health | Payment grouping, status trend and account counts |

The first three endpoints accept inclusive `start` and `end` dates as YYYY-MM-DD. Performance tabs and auxiliary overview charts are all-time. `/api/leakage` is a compatibility URL for the new reconciliation object. Clients using its old array or the ambiguous revenue keys must update. The review response includes up to 200 rows per collection. `orders` uses order date, `refunds_without_order` uses refund date, and `items_without_order` is all-time. `/api/kpis` adds `merchandise_bridge` with eligible, complete, and incomplete order counts and complete-record amounts. A bridge without complete records returns null amounts.

## Tests and deployment

Run `python -B -m unittest discover -s tests -v`. PostgreSQL integration tests require `REVENUEGUARD_TEST_DSN` pointing to a **dedicated, empty database** and `REVENUEGUARD_TEST_ISOLATED=1`. They create and remove a uniquely named test schema inside that database.

For isolated browser testing see [Browser regression tests](tests/browser/README.md). Desktop overview, reconciliation and mobile captures use synthetic data and are written to the ignored browser artifacts folder.

Production defaults to debug off and secure session and remember-me cookies. Configure a randomly generated `SECRET_KEY`, serve over HTTPS, and explicitly configure the database TLS mode. Render build command is `python -m pip install -r requirements.txt`. For a low-concurrency portfolio deployment, start with `gunicorn --workers 1 --worker-class sync --threads 1 --bind 0.0.0.0:$PORT run:app` and configure the HTTP health check at `/readyz`. Pin a supported Python 3.11 patch version on the deployment.

Production accepts one explicit database TCP host. With `DATABASE_URL`, set `sslmode` in the DSN. With individual settings, set `DB_SSLMODE`. Both paths accept `require`, `verify-ca`, or `verify-full`. Prefer `verify-full` with the provider hostname and trusted CA. Follow provider directives for the CA location and connectivity. The live provider and TLS settings must be verified before release. Use `APP_ENV=development` for local PostgreSQL without TLS.

On Neon, either connection option uses Render's `DATABASE_URL`:

- **Direct URL:** A practical starting point for a low-concurrency portfolio app. Start with one Render instance and the single synchronous worker above. Check the Neon compute and role connection limits, leaving capacity for other clients, health checks, migrations, and overlapping deployments before scaling workers or instances.
- **Pooled URL:** Use the Neon pooler hostname after verifying `/readyz` and authenticated tenant reporting with the exact release against an authorized non-production Neon endpoint. Continue to use a direct connection for migrations and backups.

Unauthenticated `GET /readyz` returns 200 when the read-only probe succeeds and 503 on database failure. It uses a two-second libpq connection timeout and applies a 1.5-second PostgreSQL statement timeout with `SET LOCAL` inside the probe transaction. The statement timeout applies once PostgreSQL runs the statement. Pool queue time is separate. The authenticated `/api/health` still reports tenant counts.

Recorded refunds cannot be hard-deleted through data management. Orders with recorded refunds are retained. Completed order lines remain reportable when product metadata is unavailable. Profit estimates require complete product-cost coverage. Audited corrections, reversals, product archival, composite tenant foreign keys, shared authentication throttling, and refund-component allocation remain future work. Monetary API values still use binary float serialization after database Decimal/NUMERIC calculations.

The [existing Render demo](https://revenueguard-0yi6.onrender.com) represents a separate deployment. Review the migration and provision production secrets before deploying these changes. Previously tracked secrets remain in Git history and any real credentials must be rotated through the credential owner.

- [Financial metrics](docs/FINANCIAL_METRICS.md)
- [Architecture and migration](docs/ARCHITECTURE.md)
- [Power BI reporting guide](powerbi/POWERBI_GUIDE.md)
