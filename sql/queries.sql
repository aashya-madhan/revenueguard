-- Set app.current_user_id transaction-locally through a trusted parameterized
-- client before running these queries. Without a tenant, both views return no rows.

-- Order-date measures, one row per calendar month and status.
SELECT DATE_TRUNC('month', order_date)::date AS order_month, status,
       COUNT(*) AS orders,
       COALESCE(SUM(gross_revenue),0) AS booked_order_value,
       COALESCE(SUM(gross_revenue) FILTER (WHERE status='Completed'),0) AS completed_gross_merchandise,
       COALESCE(SUM(discount_amount) FILTER (WHERE status='Completed'),0) AS completed_discounts,
       COALESCE(SUM(gross_revenue-discount_amount) FILTER (WHERE status='Completed'),0)
           AS completed_net_merchandise_before_refunds,
       COALESCE(SUM(shipping_cost) FILTER (WHERE status='Completed'),0) AS completed_shipping_component,
       COALESCE(SUM(tax_amount) FILTER (WHERE status='Completed'),0) AS completed_tax_component,
       COALESCE(SUM(gross_revenue) FILTER (WHERE status='Cancelled'),0) AS cancellation_exposure,
       COALESCE(SUM(gross_revenue) FILTER (WHERE status='Returned'),0) AS return_exposure,
       COUNT(*) FILTER (WHERE gross_revenue>0 AND discount_amount>gross_revenue*0.30)
           AS discount_exceptions,
       NULL::numeric AS net_merchandise_after_refunds
FROM vw_order_reconciliation
GROUP BY 1,2 ORDER BY 1,2;

-- Refund-date measures, independent of order dates and statuses.
SELECT DATE_TRUNC('month', refund_date)::date AS refund_month,
       SUM(amount) AS recorded_refunds, COUNT(*) AS refund_records,
       COUNT(*) FILTER (WHERE order_reference_unavailable) AS unlinked_refunds
FROM vw_recorded_refunds GROUP BY 1 ORDER BY 1;

SELECT order_id, order_date, status, gross_revenue, net_revenue AS stored_order_total,
       line_gross, reconstructed_order_total, order_total_variance,
       cumulative_refunds, review_candidates
FROM vw_order_reconciliation
WHERE cardinality(review_candidates)>0
ORDER BY order_date DESC, order_id DESC;
