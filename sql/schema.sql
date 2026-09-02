-- ============================================================
--  RevenueGuard  |  E-Commerce Sales & Revenue Leakage DB
--  PostgreSQL Schema  v2  (multi-tenant with auth)
-- ============================================================

-- Drop in reverse dependency order
DROP TABLE IF EXISTS refunds        CASCADE;
DROP TABLE IF EXISTS order_items    CASCADE;
DROP TABLE IF EXISTS orders         CASCADE;
DROP TABLE IF EXISTS products       CASCADE;
DROP TABLE IF EXISTS categories     CASCADE;
DROP TABLE IF EXISTS customers      CASCADE;
DROP TABLE IF EXISTS discount_codes CASCADE;
DROP TABLE IF EXISTS users          CASCADE;

-- ─────────────────────────────────────────────
--  USERS  (auth + tenant root)
-- ─────────────────────────────────────────────
CREATE TABLE users (
    user_id       SERIAL PRIMARY KEY,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(200) UNIQUE NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    company_name  VARCHAR(200),
    created_at    TIMESTAMP DEFAULT NOW()
);

-- ─────────────────────────────────────────────
--  CATEGORIES  (per user)
-- ─────────────────────────────────────────────
CREATE TABLE categories (
    category_id   SERIAL PRIMARY KEY,
    user_id       INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    name          VARCHAR(100) NOT NULL,
    created_at    TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, name)
);

-- ─────────────────────────────────────────────
--  PRODUCTS  (per user)
-- ─────────────────────────────────────────────
CREATE TABLE products (
    product_id    SERIAL PRIMARY KEY,
    user_id       INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    category_id   INT REFERENCES categories(category_id) ON DELETE SET NULL,
    name          VARCHAR(200) NOT NULL,
    sku           VARCHAR(50)  NOT NULL,
    unit_price    NUMERIC(10,2) NOT NULL,
    cost_price    NUMERIC(10,2) NOT NULL,
    stock_qty     INT DEFAULT 0,
    created_at    TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, sku)
);

-- ─────────────────────────────────────────────
--  CUSTOMERS  (per user)
-- ─────────────────────────────────────────────
CREATE TABLE customers (
    customer_id   SERIAL PRIMARY KEY,
    user_id       INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(200),
    country       VARCHAR(100),
    segment       VARCHAR(50) CHECK (segment IN ('New','Returning','VIP')),
    created_at    TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, email)
);

-- ─────────────────────────────────────────────
--  DISCOUNT CODES  (per user)
-- ─────────────────────────────────────────────
CREATE TABLE discount_codes (
    code_id        SERIAL PRIMARY KEY,
    user_id        INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    code           VARCHAR(50) NOT NULL,
    discount_type  VARCHAR(20) CHECK (discount_type IN ('percentage','fixed')),
    discount_value NUMERIC(10,2) NOT NULL,
    max_uses       INT DEFAULT 100,
    times_used     INT DEFAULT 0,
    expires_at     TIMESTAMP,
    UNIQUE (user_id, code)
);

-- ─────────────────────────────────────────────
--  ORDERS  (per user)
-- ─────────────────────────────────────────────
CREATE TABLE orders (
    order_id        SERIAL PRIMARY KEY,
    user_id         INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    customer_id     INT REFERENCES customers(customer_id) ON DELETE SET NULL,
    code_id         INT REFERENCES discount_codes(code_id) ON DELETE SET NULL,
    order_date      TIMESTAMP NOT NULL,
    status          VARCHAR(30) CHECK (status IN (
                        'Completed','Cancelled','Returned',
                        'Pending','Processing')),
    shipping_cost   NUMERIC(10,2) DEFAULT 0,
    tax_amount      NUMERIC(10,2) DEFAULT 0,
    discount_amount NUMERIC(10,2) DEFAULT 0,
    gross_revenue   NUMERIC(10,2) DEFAULT 0,
    net_revenue     NUMERIC(10,2) DEFAULT 0,
    payment_method  VARCHAR(50),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ─────────────────────────────────────────────
--  ORDER ITEMS  (per user via order)
-- ─────────────────────────────────────────────
CREATE TABLE order_items (
    item_id       SERIAL PRIMARY KEY,
    user_id       INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    order_id      INT REFERENCES orders(order_id) ON DELETE CASCADE,
    product_id    INT REFERENCES products(product_id) ON DELETE SET NULL,
    quantity      INT NOT NULL DEFAULT 1,
    unit_price    NUMERIC(10,2) NOT NULL,
    line_total    NUMERIC(10,2) GENERATED ALWAYS AS (quantity * unit_price) STORED
);

-- ─────────────────────────────────────────────
--  REFUNDS  (per user via order)
-- ─────────────────────────────────────────────
CREATE TABLE refunds (
    refund_id     SERIAL PRIMARY KEY,
    user_id       INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    order_id      INT REFERENCES orders(order_id) ON DELETE CASCADE,
    refund_date   TIMESTAMP NOT NULL,
    amount        NUMERIC(10,2) NOT NULL,
    reason        VARCHAR(200),
    created_at    TIMESTAMP DEFAULT NOW()
);

-- ============================================================
--  INDEXES for tenant-scoped queries
-- ============================================================
CREATE INDEX idx_categories_user    ON categories    (user_id);
CREATE INDEX idx_products_user      ON products      (user_id);
CREATE INDEX idx_customers_user     ON customers     (user_id);
CREATE INDEX idx_discount_codes_user ON discount_codes (user_id);
CREATE INDEX idx_orders_user        ON orders        (user_id);
CREATE INDEX idx_orders_date        ON orders        (user_id, order_date);
CREATE INDEX idx_order_items_user   ON order_items   (user_id);
CREATE INDEX idx_refunds_user       ON refunds       (user_id);

-- ============================================================
--  VIEWS  (parameterized by user — called with SET app.current_user_id)
--  All views filter by current_setting('app.current_user_id')::INT
-- ============================================================

-- Monthly revenue summary
CREATE OR REPLACE VIEW vw_monthly_revenue AS
SELECT
    DATE_TRUNC('month', order_date) AS month,
    COUNT(*)                        AS total_orders,
    SUM(gross_revenue)              AS gross_revenue,
    SUM(discount_amount)            AS total_discounts,
    SUM(shipping_cost)              AS total_shipping,
    SUM(tax_amount)                 AS total_tax,
    SUM(net_revenue)                AS net_revenue
FROM orders
WHERE status = 'Completed'
  AND user_id = current_setting('app.current_user_id', true)::INT
GROUP BY 1
ORDER BY 1;

-- Revenue leakage breakdown
CREATE OR REPLACE VIEW vw_revenue_leakage AS
SELECT
    'Cancellations'    AS leakage_type,
    COUNT(*)           AS order_count,
    COALESCE(SUM(gross_revenue), 0) AS leakage_amount
FROM orders
WHERE status = 'Cancelled'
  AND user_id = current_setting('app.current_user_id', true)::INT
UNION ALL
SELECT
    'Returns'          AS leakage_type,
    COUNT(*)           AS order_count,
    COALESCE(SUM(gross_revenue), 0) AS leakage_amount
FROM orders
WHERE status = 'Returned'
  AND user_id = current_setting('app.current_user_id', true)::INT
UNION ALL
SELECT
    'Refunds'          AS leakage_type,
    COUNT(r.refund_id) AS order_count,
    COALESCE(SUM(r.amount), 0) AS leakage_amount
FROM refunds r
WHERE r.user_id = current_setting('app.current_user_id', true)::INT
UNION ALL
SELECT
    'Excess Discounts' AS leakage_type,
    COUNT(*)           AS order_count,
    COALESCE(SUM(discount_amount), 0) AS leakage_amount
FROM orders
WHERE discount_amount > (gross_revenue * 0.30)
  AND user_id = current_setting('app.current_user_id', true)::INT;

-- Product performance
CREATE OR REPLACE VIEW vw_product_performance AS
SELECT
    p.product_id,
    p.name         AS product_name,
    COALESCE(c.name, 'Uncategorised') AS category,
    SUM(oi.quantity)                              AS units_sold,
    SUM(oi.line_total)                            AS revenue,
    SUM(oi.quantity * p.cost_price)               AS total_cost,
    SUM(oi.line_total) - SUM(oi.quantity * p.cost_price) AS gross_profit,
    ROUND(
        (SUM(oi.line_total) - SUM(oi.quantity * p.cost_price))
        / NULLIF(SUM(oi.line_total), 0) * 100, 2
    )                                             AS profit_margin_pct
FROM order_items oi
JOIN products   p  ON oi.product_id  = p.product_id
LEFT JOIN categories c ON p.category_id = c.category_id
JOIN orders     o  ON oi.order_id    = o.order_id
WHERE o.status  = 'Completed'
  AND oi.user_id = current_setting('app.current_user_id', true)::INT
GROUP BY 1, 2, 3
ORDER BY revenue DESC;

-- Customer lifetime value
CREATE OR REPLACE VIEW vw_customer_ltv AS
SELECT
    cu.customer_id,
    cu.full_name,
    cu.segment,
    cu.country,
    COUNT(DISTINCT o.order_id)  AS total_orders,
    SUM(o.net_revenue)          AS lifetime_value,
    AVG(o.net_revenue)          AS avg_order_value,
    MAX(o.order_date)           AS last_order_date
FROM customers cu
JOIN orders o ON cu.customer_id = o.customer_id
WHERE o.status  = 'Completed'
  AND cu.user_id = current_setting('app.current_user_id', true)::INT
GROUP BY 1, 2, 3, 4
ORDER BY lifetime_value DESC;

-- Discount effectiveness
CREATE OR REPLACE VIEW vw_discount_effectiveness AS
SELECT
    dc.code,
    dc.discount_type,
    dc.discount_value,
    COUNT(o.order_id)              AS times_applied,
    COALESCE(SUM(o.discount_amount), 0) AS total_discount_given,
    COALESCE(SUM(o.net_revenue), 0)     AS revenue_generated,
    ROUND(
        COALESCE(SUM(o.discount_amount), 0)
        / NULLIF(COALESCE(SUM(o.gross_revenue), 0), 0) * 100, 2
    )                              AS discount_rate_pct
FROM discount_codes dc
LEFT JOIN orders o ON dc.code_id = o.code_id AND o.status = 'Completed'
WHERE dc.user_id = current_setting('app.current_user_id', true)::INT
GROUP BY 1, 2, 3
ORDER BY total_discount_given DESC;
