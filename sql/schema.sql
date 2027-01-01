-- RevenueGuard schema for an empty database.
BEGIN;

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
CREATE OR REPLACE VIEW vw_order_reconciliation AS
WITH tenant AS (
    SELECT NULLIF(current_setting('app.current_user_id', true), '')::integer AS user_id
), items AS (
    SELECT i.order_id, COUNT(*) AS item_count, SUM(i.line_total) AS line_gross,
           BOOL_OR(p.product_id IS NULL OR i.quantity IS NULL OR i.quantity <= 0
                   OR i.unit_price IS NULL OR i.unit_price < 0) AS invalid_item
    FROM order_items i
    JOIN tenant t USING (user_id)
    LEFT JOIN products p ON p.product_id=i.product_id AND p.user_id=i.user_id
    GROUP BY i.order_id
), refunds_by_order AS (
    SELECT r.order_id, COUNT(*) AS refund_count, SUM(r.amount) AS cumulative_refunds,
           MIN(r.refund_date) AS first_refund_date,
           BOOL_OR(r.amount <= 0) AS invalid_refund
    FROM refunds r JOIN tenant t USING (user_id)
    GROUP BY r.order_id
), totals AS (
    SELECT o.*, COALESCE(i.item_count,0) AS item_count, i.line_gross,
           COALESCE(r.refund_count,0) AS refund_count,
           COALESCE(r.cumulative_refunds,0) AS cumulative_refunds,
           r.first_refund_date, r.invalid_refund, i.invalid_item,
           o.gross_revenue-o.discount_amount+o.shipping_cost+o.tax_amount AS reconstructed_order_total,
           (o.customer_id IS NOT NULL AND c.customer_id IS NULL)
             OR (o.code_id IS NOT NULL AND d.code_id IS NULL) AS invalid_header_reference
    FROM orders o JOIN tenant t USING (user_id)
    LEFT JOIN items i USING (order_id)
    LEFT JOIN refunds_by_order r USING (order_id)
    LEFT JOIN customers c ON c.customer_id=o.customer_id AND c.user_id=o.user_id
    LEFT JOIN discount_codes d ON d.code_id=o.code_id AND d.user_id=o.user_id
)
SELECT totals.*,
       net_revenue-reconstructed_order_total AS order_total_variance,
       ARRAY_REMOVE(ARRAY[
           CASE WHEN net_revenue <> reconstructed_order_total THEN
               CASE WHEN status='Returned' AND net_revenue=0
                    THEN 'Possible historical zero-total return convention'
                    ELSE 'Stored order total differs from reconstruction' END END,
           CASE WHEN item_count > 0 AND gross_revenue <> line_gross
                THEN 'Header gross differs from line-item total' END,
           CASE WHEN status IN ('Completed','Returned') AND item_count=0
                THEN 'No line items on completed or returned order' END,
           CASE WHEN discount_amount < 0 OR discount_amount > gross_revenue
                THEN 'Invalid recorded discount' END,
           CASE WHEN gross_revenue > 0 AND discount_amount > gross_revenue * 0.30
                THEN 'Recorded discount above 30%' END,
           CASE WHEN refund_count > 0 AND cumulative_refunds > reconstructed_order_total
                THEN 'Cumulative refunds exceed reconstructed order total' END,
           CASE WHEN refund_count > 0 AND status IS DISTINCT FROM 'Completed'
                     AND status IS DISTINCT FROM 'Returned'
                THEN 'Refund on order outside completed or returned status' END,
           CASE WHEN first_refund_date::date < order_date::date
                THEN 'Refund date precedes order date' END,
           CASE WHEN reconstructed_order_total IS NULL OR net_revenue IS NULL OR status IS NULL
                     OR gross_revenue < 0 OR shipping_cost < 0 OR tax_amount < 0
                     OR invalid_header_reference OR invalid_item OR invalid_refund
                THEN 'Missing or invalid financial record or reference' END
       ], NULL) AS review_candidates
FROM totals;

CREATE OR REPLACE VIEW vw_recorded_refunds AS
SELECT r.refund_id, r.refund_date, r.amount, o.order_id,
       o.order_id IS NULL AS order_reference_unavailable
FROM refunds r
LEFT JOIN orders o ON o.order_id=r.order_id AND o.user_id=r.user_id
WHERE r.user_id=NULLIF(current_setting('app.current_user_id', true), '')::integer;

CREATE OR REPLACE VIEW vw_product_performance AS
SELECT
    p.product_id,
    COALESCE(p.name, 'Product unavailable')::varchar(200) AS product_name,
    CASE WHEN p.product_id IS NULL THEN 'Product unavailable'
         ELSE COALESCE(c.name, 'Category unavailable') END AS category,
    SUM(oi.quantity)                              AS units_sold,
    SUM(oi.line_total)                            AS revenue,
    CASE WHEN COUNT(*) = COUNT(oi.quantity * p.cost_price)
         THEN SUM(oi.quantity * p.cost_price) END AS total_cost,
    CASE WHEN COUNT(*) = COUNT(oi.quantity * p.cost_price)
         THEN SUM(oi.line_total) - SUM(oi.quantity * p.cost_price) END AS gross_profit,
    CASE WHEN COUNT(*) = COUNT(oi.quantity * p.cost_price) THEN ROUND(
        (SUM(oi.line_total) - SUM(oi.quantity * p.cost_price))
        / NULLIF(SUM(oi.line_total), 0) * 100, 2
    ) END                                         AS profit_margin_pct
FROM order_items oi
LEFT JOIN products p ON oi.product_id = p.product_id AND oi.user_id=p.user_id
LEFT JOIN categories c ON p.category_id = c.category_id AND p.user_id=c.user_id
JOIN orders     o  ON oi.order_id = o.order_id AND oi.user_id=o.user_id
WHERE o.status  = 'Completed'
  AND oi.user_id = NULLIF(current_setting('app.current_user_id', true), '')::INT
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
    SUM(o.gross_revenue-o.discount_amount)          AS lifetime_value,
    AVG(o.gross_revenue-o.discount_amount)          AS avg_order_value,
    MAX(o.order_date)           AS last_order_date
FROM customers cu
JOIN orders o ON cu.customer_id = o.customer_id AND cu.user_id=o.user_id
WHERE o.status  = 'Completed'
  AND cu.user_id = NULLIF(current_setting('app.current_user_id', true), '')::INT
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
    COALESCE(SUM(o.gross_revenue-o.discount_amount), 0)     AS revenue_generated,
    ROUND(
        COALESCE(SUM(o.discount_amount), 0)
        / NULLIF(COALESCE(SUM(o.gross_revenue), 0), 0) * 100, 2
    )                              AS discount_rate_pct
FROM discount_codes dc
LEFT JOIN orders o ON dc.code_id = o.code_id AND dc.user_id=o.user_id AND o.status = 'Completed'
WHERE dc.user_id = NULLIF(current_setting('app.current_user_id', true), '')::INT
GROUP BY 1, 2, 3
ORDER BY total_discount_given DESC;

COMMIT;
