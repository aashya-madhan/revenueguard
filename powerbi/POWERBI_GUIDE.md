# Power BI reporting guide

RevenueGuard supplies a reporting contract and PostgreSQL views. A PBIX report is not included. Validate any workbook against the application and the same date range before sharing it.

## Prepare a controlled extract

Prefer sanitized synthetic fixtures or an authorized per-tenant export. A trusted exporter should use a read-only reporting role and explicitly set the tenant in the transaction. Export the order-grain data from vw_order_reconciliation and refund-grain data from vw_recorded_refunds separately. Remove personal data and unnecessary identifiers. If including product lines, export completed tenant-owned lines with the current cost used for estimates. Keep workspaces and extracts isolated per tenant and apply appropriate Power BI access controls. Never publish a privileged database connection or provide interactive users access to cross-tenant source tables.

## Model the date axes

Use Orders with one row per order_id and Refunds with one row per refund_id. Create date-only columns from order_date and refund_date without reinterpreting the source timezone. Create a contiguous Date dimension spanning both sets of dates. Relate Date[Date] to Orders[Order Day] and Refunds[Refund Day] with one-way filtering from Date. Keep Orders and Refunds disconnected from each other on this reporting model so selecting an order month does not suppress refunds recorded in another month. For order review, use cumulative_refunds provided by the order-level SQL view. Keep refunds with unavailable order references in the refund totals and show their count separately.

## Core measures

    Booked Order Value = COALESCE(SUM(Orders[gross_revenue]), 0)
    Orders = COUNTROWS(Orders)
    Completed Orders = CALCULATE([Orders], KEEPFILTERS(Orders[status] = "Completed"))

    Completed Gross Merchandise =
        CALCULATE([Booked Order Value], KEEPFILTERS(Orders[status] = "Completed"))

    Completed Discounts =
        COALESCE(CALCULATE(SUM(Orders[discount_amount]),
            KEEPFILTERS(Orders[status] = "Completed")), 0)

    Completed Net Merchandise Before Refunds =
        COALESCE(CALCULATE(SUMX(FILTER(Orders,
            NOT ISBLANK(Orders[gross_revenue]) && NOT ISBLANK(Orders[discount_amount])),
            Orders[gross_revenue] - Orders[discount_amount]),
            KEEPFILTERS(Orders[status] = "Completed")), 0)

    Completed Shipping Component =
        COALESCE(CALCULATE(SUM(Orders[shipping_cost]),
            KEEPFILTERS(Orders[status] = "Completed")), 0)

    Completed Tax Component =
        COALESCE(CALCULATE(SUM(Orders[tax_amount]),
            KEEPFILTERS(Orders[status] = "Completed")), 0)

    Cancellation Exposure =
        CALCULATE([Booked Order Value], KEEPFILTERS(Orders[status] = "Cancelled"))

    Return Exposure =
        CALCULATE([Booked Order Value], KEEPFILTERS(Orders[status] = "Returned"))

    Recorded Refunds = COALESCE(SUM(Refunds[amount]), 0)

    Discount Review Count =
        COALESCE(COUNTROWS(FILTER(Orders, Orders[gross_revenue] > 0 &&
            Orders[discount_amount] > Orders[gross_revenue] * 0.30)), 0)

    Cancellation Rate =
        DIVIDE(CALCULATE([Orders], KEEPFILTERS(Orders[status] = "Cancelled")), [Orders])

Use reconstructed_order_total and order_total_variance from the order extract. Treat reconciliation review candidates as investigative records. Keep cancellation exposure, return exposure, refund activity and discount review separate. Net merchandise after refunds is unavailable because the application does not allocate refund components.

## Performance

Customer counts use distinct, nonblank customer IDs with completed orders. For segment reporting, use tenant-local customer attributes. Average completed merchandise divides the completed merchandise measure by completed orders with both reported gross and discount fields present. Category and product gross sum completed order line totals. Estimated product profit subtracts quantity times current unit cost from those line totals. It excludes refunds, discounts, fulfillment costs and historical cost variations. Divide by line-item gross for estimated margin.

Use Fixed Decimal Number for monetary columns and show two decimals without applying a currency symbol. Format DAX rate measures as Percentage without multiplying by 100. For PostgreSQL percentage fields already scaled to 100, divide by 100 before applying the same formatting. Display positive and negative variance and distinguish unavailable values from zero. Keep date slicers on the reporting Date dimension.

## Merchandise bridge and historical products

Build the waterfall from a single eligible set: completed order rows where gross_revenue and discount_amount are both present. Sum gross and discount over that set and subtract them to obtain the bridge net. Show the complete-order count out of the total completed-order count, and report the difference as incomplete. Show the eligible coverage alongside the waterfall and suppress its amounts when there are no complete records. Keep the independent headline measures above.

Export completed line facts with tenant-safe optional product and category attributes. Keep the original line gross when metadata is missing, and group unavailable product and category details under explicit labels. Use a missing-cost indicator or count in the export. Return blank for estimated profit and margin whenever any included line lacks cost. Present undefined margins and rates as unavailable.
