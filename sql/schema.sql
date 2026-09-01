-- ============================================================
--  RevenueGuard  |  E-Commerce Sales & Revenue Leakage DB
--  PostgreSQL Schema
-- ============================================================

-- Drop tables if they exist (safe re-run)
DROP TABLE IF EXISTS refunds        CASCADE;
DROP TABLE IF EXISTS order_items    CASCADE;
DROP TABLE IF EXISTS orders         CASCADE;
DROP TABLE IF EXISTS products       CASCADE;
DROP TABLE IF EXISTS categories     CASCADE;
DROP TABLE IF EXISTS customers      CASCADE;
DROP TABLE IF EXISTS discount_codes CASCADE;

-- ─────────────────────────────────────────────
--  CATEGORIES
-- ─────────────────────────────────────────────
CREATE TABLE categories (
    category_id   SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    created_at    TIMESTAMP DEFAULT NOW()
);

-- ─────────────────────────────────────────────
--  PRODUCTS
-- ─────────────────────────────────────────────
CREATE TABLE products (
    product_id    SERIAL PRIMARY KEY,
    category_id   INT REFERENCES categories(category_id),
    name          VARCHAR(200) NOT NULL,
    sku           VARCHAR(50)  UNIQUE NOT NULL,
    unit_price    NUMERIC(10,2) NOT NULL,
    cost_price    NUMERIC(10,2) NOT NULL,
    stock_qty     INT DEFAULT 0,
    created_at    TIMESTAMP DEFAULT NOW()
);

-- ─────────────────────────────────────────────
--  CUSTOMERS
-- ─────────────────────────────────────────────
CREATE TABLE customers (
    customer_id   SERIAL PRIMARY KEY,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(200) UNIQUE NOT NULL,
    country       VARCHAR(100),
    segment       VARCHAR(50) CHECK (segment IN ('New','Returning','VIP')),
    created_at    TIMESTAMP DEFAULT NOW()
);

-- ─────────────────────────────────────────────
--  DISCOUNT CODES
-- ─────────────────────────────────────────────
CREATE TABLE discount_codes (
    code_id        SERIAL PRIMARY KEY,
    code           VARCHAR(50) UNIQUE NOT NULL,
    discount_type  VARCHAR(20) CHECK (discount_type IN ('percentage','fixed')),
    discount_value NUMERIC(10,2) NOT NULL,
    max_uses       INT DEFAULT 100,
    times_used     INT DEFAULT 0,
    expires_at     TIMESTAMP
);

-- ─────────────────────────────────────────────
--  ORDERS
-- ─────────────────────────────────────────────
CREATE TABLE orders (
    order_id        SERIAL PRIMARY KEY,
    customer_id     INT REFERENCES customers(customer_id),
    code_id         INT REFERENCES discount_codes(code_id),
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
--  ORDER ITEMS
-- ─────────────────────────────────────────────
CREATE TABLE order_items (
    item_id       SERIAL PRIMARY KEY,
    order_id      INT REFERENCES orders(order_id),
    product_id    INT REFERENCES products(product_id),
    quantity      INT NOT NULL DEFAULT 1,
    unit_price    NUMERIC(10,2) NOT NULL,
    line_total    NUMERIC(10,2) GENERATED ALWAYS AS (quantity * unit_price) STORED
);

-- ─────────────────────────────────────────────
--  REFUNDS
-- ─────────────────────────────────────────────
CREATE TABLE refunds (
    refund_id     SERIAL PRIMARY KEY,
    order_id      INT REFERENCES orders(order_id),
    refund_date   TIMESTAMP NOT NULL,
    amount        NUMERIC(10,2) NOT NULL,
    reason        VARCHAR(200),
    created_at    TIMESTAMP DEFAULT NOW()
);

-- ============================================================
--  VIEWS – used by Python app & Power BI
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
GROUP BY 1
ORDER BY 1;

-- Revenue leakage breakdown
CREATE OR REPLACE VIEW vw_revenue_leakage AS
SELECT
    'Cancellations'    AS leakage_type,
    COUNT(*)           AS order_count,
    SUM(gross_revenue) AS leakage_amount
FROM orders WHERE status = 'Cancelled'
UNION ALL
SELECT
    'Returns'          AS leakage_type,
    COUNT(*)           AS order_count,
    SUM(gross_revenue) AS leakage_amount
FROM orders WHERE status = 'Returned'
UNION ALL
SELECT
    'Refunds'          AS leakage_type,
    COUNT(*)           AS order_count,
    SUM(r.amount)      AS leakage_amount
FROM refunds r
JOIN orders o ON r.order_id = o.order_id
UNION ALL
SELECT
    'Excess Discounts' AS leakage_type,
    COUNT(*)           AS order_count,
    SUM(discount_amount) AS leakage_amount
FROM orders
WHERE discount_amount > (gross_revenue * 0.30);

-- Product performance
CREATE OR REPLACE VIEW vw_product_performance AS
SELECT
    p.product_id,
    p.name         AS product_name,
    c.name         AS category,
    SUM(oi.quantity)                      AS units_sold,
    SUM(oi.line_total)                    AS revenue,
    SUM(oi.quantity * p.cost_price)       AS total_cost,
    SUM(oi.line_total) - SUM(oi.quantity * p.cost_price) AS gross_profit,
    ROUND(
        (SUM(oi.line_total) - SUM(oi.quantity * p.cost_price))
        / NULLIF(SUM(oi.line_total),0) * 100, 2
    )                                     AS profit_margin_pct
FROM order_items oi
JOIN products  p ON oi.product_id = p.product_id
JOIN categories c ON p.category_id = c.category_id
JOIN orders    o ON oi.order_id   = o.order_id
WHERE o.status = 'Completed'
GROUP BY 1,2,3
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
WHERE o.status = 'Completed'
GROUP BY 1,2,3,4
ORDER BY lifetime_value DESC;

-- Discount effectiveness
CREATE OR REPLACE VIEW vw_discount_effectiveness AS
SELECT
    dc.code,
    dc.discount_type,
    dc.discount_value,
    COUNT(o.order_id)       AS times_applied,
    SUM(o.discount_amount)  AS total_discount_given,
    SUM(o.net_revenue)      AS revenue_generated,
    ROUND(
        SUM(o.discount_amount) / NULLIF(SUM(o.gross_revenue),0) * 100, 2
    )                       AS discount_rate_pct
FROM discount_codes dc
JOIN orders o ON dc.code_id = o.code_id
WHERE o.status = 'Completed'
GROUP BY 1,2,3
ORDER BY total_discount_given DESC;
