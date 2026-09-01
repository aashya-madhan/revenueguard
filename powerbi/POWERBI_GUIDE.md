# RevenueGuard — Power BI Integration Guide

## 1. Connect Power BI to PostgreSQL

### Prerequisites
- Power BI Desktop (free) — https://powerbi.microsoft.com/desktop
- **Npgsql** PostgreSQL ODBC driver installed on your machine
  Download: https://github.com/npgsql/npgsql/releases (pick the `.msi` installer)

### Steps
1. Open **Power BI Desktop**
2. Click **Home → Get Data → More…**
3. Search for **PostgreSQL** → click **Connect**
4. Fill in the connection dialog:

| Field    | Value                  |
|----------|------------------------|
| Server   | `localhost`            |
| Database | `revenueguard`         |

5. Select **Database** authentication tab
   - Username: `postgres`
   - Password: *(your postgres password)*
6. Click **Connect**
7. In the Navigator, tick these tables and views:

```
☑ orders
☑ order_items
☑ products
☑ categories
☑ customers
☑ discount_codes
☑ refunds
☑ vw_monthly_revenue
☑ vw_revenue_leakage
☑ vw_product_performance
☑ vw_customer_ltv
☑ vw_discount_effectiveness
```

8. Click **Transform Data** to open Power Query

---

## 2. Recommended Data Model (Star Schema)

```
                ┌──────────────┐
                │  dim_date    │  (auto-generated, see DAX below)
                └──────┬───────┘
                       │
┌──────────────┐  ┌────┴──────────┐  ┌──────────────┐
│  customers   │──│    orders     │──│ discount_codes│
└──────────────┘  └────┬──────────┘  └──────────────┘
                       │
              ┌────────┴────────┐
              │   order_items   │
              └────────┬────────┘
                       │
              ┌────────┴────────┐
              │    products     │
              └────────┬────────┘
                       │
              ┌────────┴────────┐
              │   categories    │
              └─────────────────┘
```

### Relationships to set (Manage Relationships)

| From table / column           | To table / column          | Cardinality  |
|-------------------------------|----------------------------|--------------|
| `orders[customer_id]`         | `customers[customer_id]`   | Many → One   |
| `orders[code_id]`             | `discount_codes[code_id]`  | Many → One   |
| `order_items[order_id]`       | `orders[order_id]`         | Many → One   |
| `order_items[product_id]`     | `products[product_id]`     | Many → One   |
| `products[category_id]`       | `categories[category_id]`  | Many → One   |
| `orders[order_date]`          | `dim_date[Date]`           | Many → One   |

---

## 3. Create a Date Dimension Table (DAX)

In **Home → New Table**, paste:

```dax
dim_date =
ADDCOLUMNS(
    CALENDAR( DATE(2025,1,1), DATE(2026,12,31) ),
    "Year",        YEAR([Date]),
    "Month",       MONTH([Date]),
    "MonthName",   FORMAT([Date], "MMM YYYY"),
    "Quarter",     "Q" & QUARTER([Date]),
    "WeekNum",     WEEKNUM([Date]),
    "DayOfWeek",   FORMAT([Date], "ddd"),
    "IsWeekend",   IF( WEEKDAY([Date],2) >= 6, TRUE, FALSE )
)
```

---

## 4. DAX Measures

Create a dedicated **Measures** table:
> **Modeling → New Table** → `Measures = {0}` (empty placeholder)

Then add each measure below via **New Measure**.

---

### 4.1 Core Revenue Measures

```dax
-- Total Gross Revenue
Gross Revenue =
CALCULATE(
    SUM( orders[gross_revenue] ),
    orders[status] = "Completed"
)

-- Total Net Revenue
Net Revenue =
CALCULATE(
    SUM( orders[net_revenue] ),
    orders[status] = "Completed"
)

-- Total Discount Given
Total Discounts =
CALCULATE(
    SUM( orders[discount_amount] ),
    orders[status] = "Completed"
)

-- Average Order Value
Avg Order Value =
DIVIDE(
    [Net Revenue],
    CALCULATE( COUNTROWS(orders), orders[status] = "Completed" )
)

-- Revenue MoM Growth %
Revenue MoM Growth % =
VAR CurrentMonth  = [Net Revenue]
VAR PreviousMonth = CALCULATE( [Net Revenue], DATEADD( dim_date[Date], -1, MONTH ) )
RETURN
    DIVIDE( CurrentMonth - PreviousMonth, PreviousMonth ) * 100
```

---

### 4.2 Order & Leakage Measures

```dax
-- Total Orders
Total Orders = COUNTROWS( orders )

-- Completed Orders
Completed Orders =
CALCULATE( COUNTROWS(orders), orders[status] = "Completed" )

-- Cancelled Orders
Cancelled Orders =
CALCULATE( COUNTROWS(orders), orders[status] = "Cancelled" )

-- Returned Orders
Returned Orders =
CALCULATE( COUNTROWS(orders), orders[status] = "Returned" )

-- Cancellation Rate %
Cancellation Rate % =
DIVIDE( [Cancelled Orders], [Total Orders] ) * 100

-- Return Rate %
Return Rate % =
DIVIDE( [Returned Orders], [Total Orders] ) * 100

-- Revenue Lost to Cancellations
Cancellation Leakage =
CALCULATE(
    SUM( orders[gross_revenue] ),
    orders[status] = "Cancelled"
)

-- Revenue Lost to Returns
Return Leakage =
CALCULATE(
    SUM( orders[gross_revenue] ),
    orders[status] = "Returned"
)

-- Total Refund Amount
Total Refunds =
SUM( refunds[amount] )

-- Excess Discount Leakage (discount > 30% of gross)
Excess Discount Leakage =
CALCULATE(
    SUM( orders[discount_amount] ),
    orders[discount_amount] > orders[gross_revenue] * 0.30
)

-- Total Revenue Leakage
Total Leakage =
[Cancellation Leakage] + [Return Leakage] + [Total Refunds] + [Excess Discount Leakage]

-- Leakage as % of Gross Revenue
Leakage % of Gross =
DIVIDE( [Total Leakage], SUM( orders[gross_revenue] ) ) * 100
```

---

### 4.3 Product Measures

```dax
-- Units Sold
Units Sold = SUM( order_items[quantity] )

-- Product Revenue
Product Revenue = SUM( order_items[line_total] )

-- Gross Profit
Gross Profit =
SUMX(
    order_items,
    order_items[line_total]
      - ( order_items[quantity] * RELATED( products[cost_price] ) )
)

-- Profit Margin %
Profit Margin % =
DIVIDE( [Gross Profit], [Product Revenue] ) * 100
```

---

### 4.4 Customer Measures

```dax
-- Unique Customers
Unique Customers =
DISTINCTCOUNT( orders[customer_id] )

-- Customer Lifetime Value (avg per customer)
Avg Customer LTV =
DIVIDE( [Net Revenue], [Unique Customers] )

-- Repeat Customer Rate %
Repeat Customer Rate % =
VAR RepeatCustomers =
    CALCULATE(
        DISTINCTCOUNT( orders[customer_id] ),
        FILTER(
            SUMMARIZE( orders, orders[customer_id], "cnt", COUNTROWS(orders) ),
            [cnt] > 1
        )
    )
RETURN
    DIVIDE( RepeatCustomers, [Unique Customers] ) * 100
```

---

### 4.5 Discount Measures

```dax
-- Discount Rate %
Discount Rate % =
DIVIDE( [Total Discounts], SUM( orders[gross_revenue] ) ) * 100

-- Revenue per Discount Dollar
Revenue per Discount $ =
DIVIDE( [Net Revenue], [Total Discounts] )
```

---

## 5. Suggested Report Pages

| Page              | Visuals                                                                                   |
|-------------------|-------------------------------------------------------------------------------------------|
| **Executive KPIs**| Card: Gross Revenue, Net Revenue, AOV, Cancellation %, Leakage % · Line: Revenue trend    |
| **Leakage**       | Donut: leakage breakdown · Bar: monthly leakage · Table: detail by type                  |
| **Products**      | Bar: top 10 by revenue · Scatter: margin vs units · Table: product performance            |
| **Customers**     | Donut: revenue by segment · Bar: orders by country · Table: top LTV customers            |
| **Discounts**     | Clustered bar: discount given vs revenue · Bar: discount rate % by code                  |

---

## 6. Useful Slicer Fields

- `dim_date[Year]`
- `dim_date[Quarter]`
- `dim_date[MonthName]`
- `customers[segment]`
- `categories[name]`
- `orders[status]`
- `orders[payment_method]`
- `discount_codes[code]`

---

## 7. Scheduled Refresh (Power BI Service)

1. Publish the `.pbix` to your Power BI workspace
2. In Power BI Service → Dataset settings → **Gateway connection**
3. Install the **On-premises Data Gateway** on the machine running PostgreSQL
4. Configure the gateway data source with your credentials
5. Set a daily/hourly refresh schedule under **Scheduled Refresh**
