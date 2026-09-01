-- ============================================================
--  RevenueGuard  |  Analysis Queries
--  Run these in psql or any PostgreSQL client
-- ============================================================

-- ── 1. SALES OVERVIEW KPIs ───────────────────────────────
SELECT
    COUNT(*)                                     AS total_orders,
    COUNT(*) FILTER (WHERE status='Completed')   AS completed_orders,
    COUNT(*) FILTER (WHERE status='Cancelled')   AS cancelled_orders,
    COUNT(*) FILTER (WHERE status='Returned')    AS returned_orders,
    ROUND(SUM(gross_revenue)::NUMERIC, 2)        AS total_gross_revenue,
    ROUND(SUM(net_revenue)::NUMERIC, 2)          AS total_net_revenue,
    ROUND(AVG(net_revenue) FILTER (WHERE status='Completed'), 2) AS avg_order_value
FROM orders;

-- ── 2. MONTHLY REVENUE TREND ─────────────────────────────
SELECT * FROM vw_monthly_revenue;

-- ── 3. REVENUE LEAKAGE SUMMARY ───────────────────────────
SELECT * FROM vw_revenue_leakage ORDER BY leakage_amount DESC;

-- ── 4. TOP 10 PRODUCTS BY REVENUE ────────────────────────
SELECT
    product_name, category,
    units_sold, revenue,
    gross_profit, profit_margin_pct
FROM vw_product_performance
LIMIT 10;

-- ── 5. BOTTOM 5 PRODUCTS (LOWEST MARGIN) ─────────────────
SELECT
    product_name, category,
    units_sold, revenue, profit_margin_pct
FROM vw_product_performance
ORDER BY profit_margin_pct ASC
LIMIT 5;

-- ── 6. CUSTOMER LIFETIME VALUE – TOP 10 ──────────────────
SELECT * FROM vw_customer_ltv LIMIT 10;

-- ── 7. REVENUE BY CUSTOMER SEGMENT ───────────────────────
SELECT
    cu.segment,
    COUNT(DISTINCT cu.customer_id)  AS customers,
    COUNT(o.order_id)               AS orders,
    ROUND(SUM(o.net_revenue), 2)    AS revenue,
    ROUND(AVG(o.net_revenue), 2)    AS avg_order_value
FROM customers cu
JOIN orders o ON cu.customer_id = o.customer_id
WHERE o.status = 'Completed'
GROUP BY 1
ORDER BY revenue DESC;

-- ── 8. REVENUE BY PAYMENT METHOD ─────────────────────────
SELECT
    payment_method,
    COUNT(*)                       AS orders,
    ROUND(SUM(net_revenue), 2)     AS revenue,
    ROUND(AVG(net_revenue), 2)     AS avg_order_value
FROM orders
WHERE status = 'Completed'
GROUP BY 1
ORDER BY revenue DESC;

-- ── 9. DISCOUNT EFFECTIVENESS ────────────────────────────
SELECT * FROM vw_discount_effectiveness;

-- ── 10. CANCELLATION RATE BY MONTH ────────────────────────
SELECT
    DATE_TRUNC('month', order_date)  AS month,
    COUNT(*)                         AS total_orders,
    COUNT(*) FILTER (WHERE status='Cancelled') AS cancelled,
    ROUND(
        COUNT(*) FILTER (WHERE status='Cancelled')::NUMERIC
        / COUNT(*) * 100, 2
    )                                AS cancellation_rate_pct
FROM orders
GROUP BY 1
ORDER BY 1;

-- ── 11. REPEAT PURCHASE RATE ──────────────────────────────
SELECT
    segment,
    COUNT(DISTINCT customer_id)                         AS customers,
    COUNT(DISTINCT customer_id) FILTER (
        WHERE order_count > 1)                          AS repeat_customers,
    ROUND(
        COUNT(DISTINCT customer_id) FILTER (
            WHERE order_count > 1)::NUMERIC
        / COUNT(DISTINCT customer_id) * 100, 1
    )                                                   AS repeat_rate_pct
FROM (
    SELECT cu.customer_id, cu.segment, COUNT(o.order_id) AS order_count
    FROM customers cu
    LEFT JOIN orders o ON cu.customer_id = o.customer_id
                       AND o.status = 'Completed'
    GROUP BY 1, 2
) sub
GROUP BY 1;

-- ── 12. REVENUE AT RISK (pending + processing) ────────────
SELECT
    status,
    COUNT(*)                       AS orders,
    ROUND(SUM(gross_revenue), 2)   AS revenue_at_risk
FROM orders
WHERE status IN ('Pending','Processing')
GROUP BY 1;
