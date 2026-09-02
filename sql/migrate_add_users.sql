-- ============================================================
--  RevenueGuard  |  Migration: Add multi-tenant user support
--  Run this ONLY if you have an EXISTING database from v1.
--  If starting fresh, just run schema.sql + seed.sql instead.
-- ============================================================

-- 1. Create users table
CREATE TABLE IF NOT EXISTS users (
    user_id       SERIAL PRIMARY KEY,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(200) UNIQUE NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    company_name  VARCHAR(200),
    created_at    TIMESTAMP DEFAULT NOW()
);

-- 2. Insert a "migration owner" user — update password_hash via the app signup
INSERT INTO users (full_name, email, password_hash, company_name)
VALUES ('Admin', 'admin@example.com', 'CHANGE_VIA_SIGNUP', 'My Company')
ON CONFLICT (email) DO NOTHING;

-- 3. Add user_id columns to all tables (default = 1 = the migration owner)
ALTER TABLE categories    ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;
ALTER TABLE products      ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;
ALTER TABLE customers     ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;
ALTER TABLE discount_codes ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;
ALTER TABLE orders        ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;
ALTER TABLE order_items   ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;
ALTER TABLE refunds       ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE DEFAULT 1;

-- 4. Make user_id NOT NULL after backfill
ALTER TABLE categories     ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE products       ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE customers      ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE discount_codes ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE orders         ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE order_items    ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE refunds        ALTER COLUMN user_id SET NOT NULL;

-- 5. Drop old unique constraints that didn't include user_id, re-add scoped ones
ALTER TABLE customers      DROP CONSTRAINT IF EXISTS customers_email_key;
ALTER TABLE discount_codes DROP CONSTRAINT IF EXISTS discount_codes_code_key;
ALTER TABLE products       DROP CONSTRAINT IF EXISTS products_sku_key;

ALTER TABLE customers      ADD CONSTRAINT customers_user_email_unique      UNIQUE (user_id, email);
ALTER TABLE discount_codes ADD CONSTRAINT discount_codes_user_code_unique  UNIQUE (user_id, code);
ALTER TABLE products       ADD CONSTRAINT products_user_sku_unique         UNIQUE (user_id, sku);

-- 6. Add indexes
CREATE INDEX IF NOT EXISTS idx_categories_user     ON categories    (user_id);
CREATE INDEX IF NOT EXISTS idx_products_user       ON products      (user_id);
CREATE INDEX IF NOT EXISTS idx_customers_user      ON customers     (user_id);
CREATE INDEX IF NOT EXISTS idx_discount_codes_user ON discount_codes(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_user         ON orders        (user_id);
CREATE INDEX IF NOT EXISTS idx_orders_date         ON orders        (user_id, order_date);
CREATE INDEX IF NOT EXISTS idx_order_items_user    ON order_items   (user_id);
CREATE INDEX IF NOT EXISTS idx_refunds_user        ON refunds       (user_id);

-- 7. Recreate all views with user_id filter (same as schema.sql views)
-- Run schema.sql views section manually or re-run from schema.sql line 100 onward.
