-- Additive reporting migration. No historical rows are changed.
BEGIN;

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
