-- Read-only preflight. A nonzero count needs investigation before adding tenant
-- foreign keys. Run under an authorized maintenance role in an approved copy.
SELECT 'products.category' AS reference, COUNT(*) AS mismatches
FROM products p JOIN categories c USING (category_id) WHERE p.user_id <> c.user_id
UNION ALL
SELECT 'orders.customer', COUNT(*)
FROM orders o JOIN customers c USING (customer_id) WHERE o.user_id <> c.user_id
UNION ALL
SELECT 'orders.discount', COUNT(*)
FROM orders o JOIN discount_codes c USING (code_id) WHERE o.user_id <> c.user_id
UNION ALL
SELECT 'order_items.order', COUNT(*)
FROM order_items i LEFT JOIN orders o USING (order_id)
WHERE o.order_id IS NULL OR i.user_id <> o.user_id
UNION ALL
SELECT 'order_items.product', COUNT(*)
FROM order_items i JOIN products p USING (product_id) WHERE i.user_id <> p.user_id
UNION ALL
SELECT 'refunds.order', COUNT(*)
FROM refunds r LEFT JOIN orders o USING (order_id)
WHERE o.order_id IS NULL OR r.user_id <> o.user_id;
