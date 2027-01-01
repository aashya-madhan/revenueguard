# Architecture and migration

Flask serves Jinja templates and same-origin JSON APIs. Flask-Login resolves the user by ID. State-changing forms use session-backed CSRF tokens. Each PostgreSQL transaction closes its connection and binds the current tenant with a transaction-local setting for views. Direct queries also constrain joins and references by tenant. This is application isolation, and the application role can still access its tables directly.

Order headers are entered before lines. A line insert resolves the order and product in the same statement. Refund creation locks the owned order row, reads cumulative refunds after acquiring the lock, checks the total and inserts in one transaction. Keep refund writers on that locking protocol. Discount-code usage checks similarly lock the code. Local authentication throttling is per client-address and normalized email, per process. A shared deployment limiter can apply consistent limits across workers.

## Upgrade an existing installation

Start with a backup and an isolated restore. Confirm the existing schema already has users and user_id on all business tables. Run the read-only sql/preflight_tenant_references.sql and review mismatches. Test sql/migrate_reporting.sql against the copy before scheduling an approved upgrade. It creates reconciliation views and replaces product, customer and discount view definitions without changing business rows. Legacy analytics views in an existing database may remain for older clients. The app uses the new views and the reporting API.

The legacy sql/migrate_add_users.sql assigns ownership and is not a general upgrade command. Review its model and historical data separately before use.

For a follow-up database enforcement migration, add referenced unique keys on (user_id, entity_id), then add and validate composite foreign keys after the preflight returns zero mismatches and required null references have been reviewed. Preserve nullable customer, discount and product links and their existing delete behavior. PostgreSQL versions supporting column-specific SET NULL can null the entity ID while retaining user_id. Stage validation and confirm locking and cascade behavior on a restored copy. Resolve historical records only with explicit data-owner approval.

## Financial history and readiness

Refund creation and order deletion both acquire the owned order's row lock. Under read committed, the subsequent delete check sees any refund committed by the transaction that held the lock first. Orders with recorded refunds are retained. Ordinary refund deletion is disabled, with a tenant-bound compatibility handler. Privileged direct database writers remain subject to operational access controls. Audited correction and reversal workflows and a complete retention policy remain future work.

The reporting migration updates the product performance view while retaining its existing column names and types. It changes reporting semantics to preserve historical lines and withhold incomplete cost estimates. Rehearse against a safe branch-base restoration before deploying.

Production validates the explicit database TLS mode at startup. Use the provider hostname and verified CA with verify-full where supported. The readiness endpoint uses a two-second connection timeout. It applies the 1.5-second PostgreSQL statement timeout with SET LOCAL inside the same read-only transaction as the probe, so the setting is excluded from the connection startup packet and reverts when the transaction ends. A transaction pooler can queue the transaction before PostgreSQL applies the timeout. The endpoint closes the connection and returns only a generic status. The application data and tenant reporting routes retain their authentication behavior.
