"""
Main dashboard Blueprint
  GET /          → serves the SPA (requires login)
  GET /api/*     → JSON endpoints, all scoped to current_user.id
"""
from __future__ import annotations
from flask import Blueprint, jsonify, render_template, abort
from flask_login import login_required, current_user
from app.db import uquery, uquery_one
from decimal import Decimal
import json

bp = Blueprint("main", __name__)


# ── serialisation helper ──────────────────────────────────────────────────────
class _Encoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        return super().default(o)


def _j(data):
    """Decimal-safe json round-trip before jsonify."""
    return json.loads(json.dumps(data, cls=_Encoder))


def uid() -> int:
    """Shorthand for the authenticated user's id."""
    return current_user.id


# ── page ──────────────────────────────────────────────────────────────────────
@bp.get("/")
@login_required
def index():
    return render_template("index.html", user=current_user)


# ── KPI overview ──────────────────────────────────────────────────────────────
@bp.get("/api/kpis")
@login_required
def kpis():
    row = uquery_one(uid(), """
        SELECT
            COUNT(*)                                                AS total_orders,
            COUNT(*) FILTER (WHERE status = 'Completed')           AS completed,
            COUNT(*) FILTER (WHERE status = 'Cancelled')           AS cancelled,
            COUNT(*) FILTER (WHERE status = 'Returned')            AS returned,
            ROUND(COALESCE(SUM(gross_revenue),  0)::NUMERIC, 2)    AS gross_revenue,
            ROUND(COALESCE(SUM(net_revenue),    0)::NUMERIC, 2)    AS net_revenue,
            ROUND(COALESCE(SUM(discount_amount),0)::NUMERIC, 2)    AS total_discounts,
            ROUND(
                COALESCE(AVG(net_revenue) FILTER (WHERE status = 'Completed'), 0),
                2
            )                                                       AS avg_order_value,
            ROUND(
                COUNT(*) FILTER (WHERE status = 'Cancelled')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 1
            )                                                       AS cancellation_rate,
            ROUND(
                COUNT(*) FILTER (WHERE status = 'Returned')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 1
            )                                                       AS return_rate
        FROM orders
        WHERE user_id = %s
    """, (uid(),))
    return jsonify(_j(row))


# ── monthly revenue ───────────────────────────────────────────────────────────
@bp.get("/api/monthly-revenue")
@login_required
def monthly_revenue():
    rows = uquery(uid(), """
        SELECT
            TO_CHAR(month, 'Mon YYYY')                       AS month_label,
            total_orders,
            ROUND(gross_revenue::NUMERIC,    2)              AS gross_revenue,
            ROUND(net_revenue::NUMERIC,      2)              AS net_revenue,
            ROUND(total_discounts::NUMERIC,  2)              AS total_discounts,
            ROUND(total_shipping::NUMERIC,   2)              AS total_shipping
        FROM vw_monthly_revenue
        ORDER BY month
    """)
    return jsonify(_j(rows))


# ── revenue leakage ───────────────────────────────────────────────────────────
@bp.get("/api/leakage")
@login_required
def leakage():
    rows = uquery(uid(), """
        SELECT leakage_type,
               order_count,
               ROUND(leakage_amount::NUMERIC, 2) AS leakage_amount
        FROM vw_revenue_leakage
        ORDER BY leakage_amount DESC
    """)

    total_gross = (uquery_one(uid(), """
        SELECT ROUND(COALESCE(SUM(gross_revenue), 0)::NUMERIC, 2) AS g
        FROM orders WHERE user_id = %s
    """, (uid(),)) or {}).get("g") or 1

    result = []
    for r in rows:
        r["pct_of_gross"] = round(
            float(r["leakage_amount"] or 0) / float(total_gross) * 100, 2
        )
        result.append(r)
    return jsonify(_j(result))


# ── product performance ───────────────────────────────────────────────────────
@bp.get("/api/products")
@login_required
def products():
    rows = uquery(uid(), """
        SELECT product_name,
               category,
               units_sold,
               ROUND(revenue::NUMERIC,        2) AS revenue,
               ROUND(gross_profit::NUMERIC,   2) AS gross_profit,
               profit_margin_pct
        FROM vw_product_performance
        ORDER BY revenue DESC
    """)
    return jsonify(_j(rows))


# ── customer insights ─────────────────────────────────────────────────────────
@bp.get("/api/customers")
@login_required
def customers():
    rows = uquery(uid(), """
        SELECT full_name,
               segment,
               country,
               total_orders,
               ROUND(lifetime_value::NUMERIC,  2) AS lifetime_value,
               ROUND(avg_order_value::NUMERIC, 2) AS avg_order_value,
               TO_CHAR(last_order_date, 'DD Mon YYYY') AS last_order
        FROM vw_customer_ltv
        ORDER BY lifetime_value DESC
        LIMIT 20
    """)
    return jsonify(_j(rows))


@bp.get("/api/customers/segments")
@login_required
def customer_segments():
    rows = uquery(uid(), """
        SELECT
            cu.segment,
            COUNT(DISTINCT cu.customer_id)            AS customers,
            COUNT(o.order_id)                         AS orders,
            ROUND(COALESCE(SUM(o.net_revenue),0)::NUMERIC, 2) AS revenue,
            ROUND(COALESCE(AVG(o.net_revenue),0)::NUMERIC, 2) AS avg_order_value
        FROM customers cu
        JOIN orders o ON cu.customer_id = o.customer_id
        WHERE o.status  = 'Completed'
          AND cu.user_id = %s
        GROUP BY 1
        ORDER BY revenue DESC
    """, (uid(),))
    return jsonify(_j(rows))


# ── discount effectiveness ────────────────────────────────────────────────────
@bp.get("/api/discounts")
@login_required
def discounts():
    rows = uquery(uid(), """
        SELECT code,
               discount_type,
               discount_value,
               times_applied,
               ROUND(total_discount_given::NUMERIC, 2) AS total_discount_given,
               ROUND(revenue_generated::NUMERIC,    2) AS revenue_generated,
               discount_rate_pct
        FROM vw_discount_effectiveness
        ORDER BY total_discount_given DESC
    """)
    return jsonify(_j(rows))


# ── category revenue ──────────────────────────────────────────────────────────
@bp.get("/api/categories")
@login_required
def categories():
    rows = uquery(uid(), """
        SELECT
            COALESCE(c.name, 'Uncategorised')        AS category,
            COUNT(DISTINCT oi.order_id)               AS orders,
            SUM(oi.quantity)                          AS units_sold,
            ROUND(SUM(oi.line_total)::NUMERIC, 2)    AS revenue
        FROM order_items oi
        JOIN products   p  ON oi.product_id  = p.product_id
        LEFT JOIN categories c ON p.category_id = c.category_id
        JOIN orders     o  ON oi.order_id    = o.order_id
        WHERE o.status  = 'Completed'
          AND oi.user_id = %s
        GROUP BY 1
        ORDER BY revenue DESC
    """, (uid(),))
    return jsonify(_j(rows))


# ── payment method split ──────────────────────────────────────────────────────
@bp.get("/api/payments")
@login_required
def payments():
    rows = uquery(uid(), """
        SELECT
            payment_method,
            COUNT(*)                                   AS orders,
            ROUND(SUM(net_revenue)::NUMERIC, 2)       AS revenue
        FROM orders
        WHERE status  = 'Completed'
          AND user_id = %s
        GROUP BY 1
        ORDER BY revenue DESC
    """, (uid(),))
    return jsonify(_j(rows))


# ── cancellation trend ────────────────────────────────────────────────────────
@bp.get("/api/cancellation-trend")
@login_required
def cancellation_trend():
    rows = uquery(uid(), """
        SELECT
            TO_CHAR(DATE_TRUNC('month', order_date), 'Mon YYYY') AS month_label,
            COUNT(*)                                              AS total_orders,
            COUNT(*) FILTER (WHERE status = 'Cancelled')         AS cancelled,
            ROUND(
                COUNT(*) FILTER (WHERE status = 'Cancelled')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 2
            )                                                     AS cancellation_rate_pct
        FROM orders
        WHERE user_id = %s
        GROUP BY DATE_TRUNC('month', order_date)
        ORDER BY DATE_TRUNC('month', order_date)
    """, (uid(),))
    return jsonify(_j(rows))


# ── data health check (used by topbar status dot) ────────────────────────────
@bp.get("/api/health")
@login_required
def health():
    """Returns basic counts so the dashboard knows data exists."""
    row = uquery_one(uid(), """
        SELECT
            (SELECT COUNT(*) FROM orders        WHERE user_id = %s) AS orders,
            (SELECT COUNT(*) FROM products      WHERE user_id = %s) AS products,
            (SELECT COUNT(*) FROM customers     WHERE user_id = %s) AS customers
    """, (uid(), uid(), uid()))
    return jsonify(_j(row))
