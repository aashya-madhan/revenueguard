"""
Flask routes – all API endpoints return JSON.
The single-page dashboard is served from index.html.
"""
from flask import Blueprint, jsonify, render_template
from app.db import query, query_one
from decimal import Decimal
import json

bp = Blueprint("main", __name__)


# ── serialisation helper ──────────────────────────────────────────────────────
class _Encoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        return super().default(o)


def _json(data):
    return json.loads(json.dumps(data, cls=_Encoder))


# ── PAGE ──────────────────────────────────────────────────────────────────────
@bp.get("/")
def index():
    return render_template("index.html")


# ── KPI OVERVIEW ─────────────────────────────────────────────────────────────
@bp.get("/api/kpis")
def kpis():
    row = query_one("""
        SELECT
            COUNT(*)                                              AS total_orders,
            COUNT(*) FILTER (WHERE status='Completed')           AS completed,
            COUNT(*) FILTER (WHERE status='Cancelled')           AS cancelled,
            COUNT(*) FILTER (WHERE status='Returned')            AS returned,
            ROUND(SUM(gross_revenue)::NUMERIC, 2)                AS gross_revenue,
            ROUND(SUM(net_revenue)::NUMERIC, 2)                  AS net_revenue,
            ROUND(SUM(discount_amount)::NUMERIC, 2)              AS total_discounts,
            ROUND(AVG(net_revenue) FILTER (WHERE status='Completed'), 2) AS avg_order_value,
            ROUND(
                COUNT(*) FILTER (WHERE status='Cancelled')::NUMERIC
                / NULLIF(COUNT(*),0) * 100, 1)                   AS cancellation_rate,
            ROUND(
                COUNT(*) FILTER (WHERE status='Returned')::NUMERIC
                / NULLIF(COUNT(*),0) * 100, 1)                   AS return_rate
        FROM orders
    """)
    return jsonify(_json(row))


# ── MONTHLY REVENUE TREND ─────────────────────────────────────────────────────
@bp.get("/api/monthly-revenue")
def monthly_revenue():
    rows = query("""
        SELECT
            TO_CHAR(month, 'Mon YYYY')  AS month_label,
            total_orders,
            ROUND(gross_revenue::NUMERIC, 2)   AS gross_revenue,
            ROUND(net_revenue::NUMERIC, 2)     AS net_revenue,
            ROUND(total_discounts::NUMERIC, 2) AS total_discounts,
            ROUND(total_shipping::NUMERIC, 2)  AS total_shipping
        FROM vw_monthly_revenue
        ORDER BY month
    """)
    return jsonify(_json(rows))


# ── REVENUE LEAKAGE ───────────────────────────────────────────────────────────
@bp.get("/api/leakage")
def leakage():
    rows = query("""
        SELECT
            leakage_type,
            order_count,
            ROUND(leakage_amount::NUMERIC, 2) AS leakage_amount
        FROM vw_revenue_leakage
        ORDER BY leakage_amount DESC
    """)

    # total leakage for % calc
    total_gross = query_one(
        "SELECT ROUND(SUM(gross_revenue)::NUMERIC,2) AS g FROM orders"
    )["g"] or 1

    result = []
    for r in rows:
        r["pct_of_gross"] = round(
            float(r["leakage_amount"] or 0) / float(total_gross) * 100, 2
        )
        result.append(r)
    return jsonify(_json(result))


# ── PRODUCT PERFORMANCE ───────────────────────────────────────────────────────
@bp.get("/api/products")
def products():
    rows = query("""
        SELECT
            product_name, category,
            units_sold,
            ROUND(revenue::NUMERIC, 2)        AS revenue,
            ROUND(gross_profit::NUMERIC, 2)   AS gross_profit,
            profit_margin_pct
        FROM vw_product_performance
        ORDER BY revenue DESC
    """)
    return jsonify(_json(rows))


# ── CUSTOMER INSIGHTS ─────────────────────────────────────────────────────────
@bp.get("/api/customers")
def customers():
    rows = query("""
        SELECT
            full_name, segment, country,
            total_orders,
            ROUND(lifetime_value::NUMERIC, 2)   AS lifetime_value,
            ROUND(avg_order_value::NUMERIC, 2)  AS avg_order_value,
            TO_CHAR(last_order_date, 'DD Mon YYYY') AS last_order
        FROM vw_customer_ltv
        ORDER BY lifetime_value DESC
        LIMIT 20
    """)
    return jsonify(_json(rows))


@bp.get("/api/customers/segments")
def customer_segments():
    rows = query("""
        SELECT
            cu.segment,
            COUNT(DISTINCT cu.customer_id)       AS customers,
            COUNT(o.order_id)                    AS orders,
            ROUND(SUM(o.net_revenue)::NUMERIC, 2)AS revenue,
            ROUND(AVG(o.net_revenue)::NUMERIC, 2)AS avg_order_value
        FROM customers cu
        JOIN orders o ON cu.customer_id = o.customer_id
        WHERE o.status = 'Completed'
        GROUP BY 1
        ORDER BY revenue DESC
    """)
    return jsonify(_json(rows))


# ── DISCOUNT EFFECTIVENESS ────────────────────────────────────────────────────
@bp.get("/api/discounts")
def discounts():
    rows = query("""
        SELECT
            code, discount_type,
            discount_value,
            times_applied,
            ROUND(total_discount_given::NUMERIC, 2) AS total_discount_given,
            ROUND(revenue_generated::NUMERIC, 2)    AS revenue_generated,
            discount_rate_pct
        FROM vw_discount_effectiveness
        ORDER BY total_discount_given DESC
    """)
    return jsonify(_json(rows))


# ── CATEGORY REVENUE ──────────────────────────────────────────────────────────
@bp.get("/api/categories")
def categories():
    rows = query("""
        SELECT
            c.name                               AS category,
            COUNT(DISTINCT oi.order_id)          AS orders,
            SUM(oi.quantity)                     AS units_sold,
            ROUND(SUM(oi.line_total)::NUMERIC, 2)AS revenue
        FROM order_items oi
        JOIN products p  ON oi.product_id = p.product_id
        JOIN categories c ON p.category_id = c.category_id
        JOIN orders o     ON oi.order_id   = o.order_id
        WHERE o.status = 'Completed'
        GROUP BY 1
        ORDER BY revenue DESC
    """)
    return jsonify(_json(rows))


# ── PAYMENT METHOD SPLIT ──────────────────────────────────────────────────────
@bp.get("/api/payments")
def payments():
    rows = query("""
        SELECT
            payment_method,
            COUNT(*)                           AS orders,
            ROUND(SUM(net_revenue)::NUMERIC,2) AS revenue
        FROM orders
        WHERE status = 'Completed'
        GROUP BY 1
        ORDER BY revenue DESC
    """)
    return jsonify(_json(rows))


# ── CANCELLATION RATE BY MONTH ────────────────────────────────────────────────
@bp.get("/api/cancellation-trend")
def cancellation_trend():
    rows = query("""
        SELECT
            TO_CHAR(DATE_TRUNC('month', order_date), 'Mon YYYY') AS month_label,
            COUNT(*)                                             AS total_orders,
            COUNT(*) FILTER (WHERE status='Cancelled')          AS cancelled,
            ROUND(
                COUNT(*) FILTER (WHERE status='Cancelled')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 2
            )                                                    AS cancellation_rate_pct
        FROM orders
        GROUP BY DATE_TRUNC('month', order_date)
        ORDER BY DATE_TRUNC('month', order_date)
    """)
    return jsonify(_json(rows))
