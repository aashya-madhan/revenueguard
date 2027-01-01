# Financial metric contract

Monetary values are recorded units with two decimal places. The schema has no currency identifier or conversion rate. Report only comparable units together. PostgreSQL NUMERIC and Python Decimal handle calculations. Display amounts to two places. Dates are stored without timezone metadata. The reporting period includes both selected calendar dates.

| Metric | Definition and source | Eligible records and date |
|---|---|---|
| Booked order value | Sum of orders.gross_revenue. Status breakdown includes order count and booked gross. | All orders by order_date |
| Completed gross merchandise | Sum of orders.gross_revenue. | Completed by order_date |
| Completed discounts | Sum of orders.discount_amount. | Completed by order_date |
| Completed net merchandise before refunds | Sum of orders.gross_revenue minus orders.discount_amount per order. | Completed by order_date |
| Completed shipping component | Sum of orders.shipping_cost. The app adds it to the reconstructed order total. The source does not classify it as income or expense. | Completed by order_date |
| Completed tax component | Sum of orders.tax_amount. | Completed by order_date |
| Reconstructed order total | orders.gross_revenue − discount_amount + shipping_cost + tax_amount. | All orders by order_date |
| Recorded refunds | Sum of refunds.amount. Includes recorded amounts whose order cannot be resolved, with separate reference review. | Refund rows by refund_date |
| Cancellation exposure | Sum of orders.gross_revenue for cancelled orders. | Cancelled by order_date |
| Return exposure | Sum of orders.gross_revenue for returned orders. | Returned by order_date |
| Discount exceptions | Count of orders with positive gross and discount_amount greater than 30% of gross. Review threshold, distinct from code eligibility. | All statuses by order_date |
| Order-total variance | orders.net_revenue (stored order total) minus reconstructed order total. | All orders by order_date |
| Net merchandise after refunds | Unavailable. Refund records have no component allocation. | Unavailable |

Sum and count measures have no denominator. Averages use the count of eligible completed orders with defined merchandise values. Cancellation and return rates divide the corresponding status count by all orders. Month-over-month percentage divides the change in completed merchandise after discounts by the prior calendar month's comparable amount in the selected range. Missing or zero denominators return null. A partial month can be compared with another partial or full month, so review the selected dates before drawing conclusions.

Customer merchandise totals and segment averages use completed orders. Segment customer counts include distinct customers with completed orders. Category and product gross use completed order_items.line_total. Estimated product profit subtracts quantity × current products.cost_price from line-item gross. The margin denominator is the same line-item gross. Neither historical cost, allocated discounts, refunds nor fulfillment costs are recorded at item level.

Reconciliation compares independently aggregated quantity × unit price line totals with header gross and compares lifetime recorded refunds per order with its full reconstructed total. The review table is filtered by order date, while cumulative refunds include all dates for each shown order. A zero stored total for a returned order with a different reconstruction is surfaced as a possible historical convention. Header-first orders can have missing or incomplete lines. Missing references are assessed within the tenant, and linked refunds outside Completed or Returned status or dated before the order are flagged for review.

Return and cancellation exposure describe recorded order statuses. Refunds describe separate recorded money movements. Review candidates can overlap, so the platform reports these measures independently. Payment settlements, refund-component allocation, status history and historical costs require additional source data.

## Merchandise bridge coverage

The headline completed metrics keep their separate SQL populations. The waterfall uses only completed orders with both gross merchandise and discount present. It sums gross, discounts and gross minus discounts over those same rows. The API reports eligible, complete and incomplete counts. The dashboard labels partial coverage and suppresses the waterfall if there are no complete records. Missing amounts stay null for the bridge.

Completed product and category reporting retains historical order lines when product references are deleted, unavailable or owned by another tenant. Those lines appear under Product unavailable and their cost estimates are unavailable. A retained product with no accessible category uses Category unavailable. Profit and margin are unavailable for a group if any included line lacks cost data. Undefined rates stay null. PostgreSQL uses NUMERIC and Python uses Decimal, while the current JSON representation serializes monetary values as floats.
