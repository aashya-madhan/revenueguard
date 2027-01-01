"""
Main dashboard Blueprint
  GET /          → serves the SPA (requires login)
  GET /api/*     → JSON endpoints, all scoped to current_user.id
"""
from __future__ import annotations
from datetime import date
from flask import Blueprint, jsonify, render_template, abort, request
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


def reporting_period():
    try:
        start = date.fromisoformat(request.args["start"]) if request.args.get("start") else None
        end = date.fromisoformat(request.args["end"]) if request.args.get("end") else None
    except ValueError:
        abort(400, "Use YYYY-MM-DD for reporting dates.")
    if start and end and start > end:
        abort(400, "Start date must precede or equal end date.")
    return start, end


@bp.get("/api/kpis")
@login_required
def kpis():
    start, end = reporting_period()
    row = uquery_one(uid(), """
        WITH scoped_orders AS (
            SELECT * FROM vw_order_reconciliation
            WHERE order_date >= COALESCE(%s::date,'-infinity')
              AND order_date < COALESCE(%s::date + INTERVAL '1 day','infinity')
        ), by_status AS (
            SELECT status, COUNT(*) AS orders, COALESCE(SUM(gross_revenue),0) AS booked
            FROM scoped_orders GROUP BY status
        )
        SELECT COUNT(*) AS total_orders,
               COUNT(*) FILTER (WHERE status='Completed') AS completed,
               COUNT(*) FILTER (WHERE status='Cancelled') AS cancelled,
               COUNT(*) FILTER (WHERE status='Returned') AS returned,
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
               JSON_BUILD_OBJECT(
                   'eligible_orders', COUNT(*) FILTER (WHERE status='Completed'),
                   'complete_records', COUNT(gross_revenue-discount_amount) FILTER (WHERE status='Completed'),
                   'incomplete_records', COUNT(*) FILTER (WHERE status='Completed'
                       AND (gross_revenue IS NULL OR discount_amount IS NULL)),
                   'gross', SUM(gross_revenue) FILTER (WHERE status='Completed' AND discount_amount IS NOT NULL),
                   'discounts', SUM(discount_amount) FILTER (WHERE status='Completed' AND gross_revenue IS NOT NULL),
                   'net', SUM(gross_revenue-discount_amount) FILTER (WHERE status='Completed')
               ) AS merchandise_bridge,
               ROUND(AVG(gross_revenue-discount_amount) FILTER (WHERE status='Completed'),2) AS avg_order_value,
               ROUND(COUNT(*) FILTER (WHERE status='Cancelled')::numeric / NULLIF(COUNT(*),0)*100,2)
                   AS cancellation_rate,
               ROUND(COUNT(*) FILTER (WHERE status='Returned')::numeric / NULLIF(COUNT(*),0)*100,2)
                   AS return_rate,
               (SELECT COALESCE(JSON_AGG(by_status ORDER BY status),'[]') FROM by_status) AS status_breakdown,
               (SELECT COALESCE(SUM(amount),0) FROM vw_recorded_refunds
                WHERE refund_date >= COALESCE(%s::date,'-infinity')
                  AND refund_date < COALESCE(%s::date + INTERVAL '1 day','infinity')) AS recorded_refunds,
               NULL::numeric AS net_merchandise_after_refunds
        FROM scoped_orders
    """, (start, end, start, end))
    return jsonify(_j(row))


@bp.get("/api/monthly-revenue")
@login_required
def monthly_revenue():
    start, end = reporting_period()
    rows = uquery(uid(), """
        WITH monthly AS (
            SELECT DATE_TRUNC('month',order_date) AS month, COUNT(*) AS total_orders,
                   SUM(gross_revenue) AS completed_gross_merchandise,
                   SUM(discount_amount) AS completed_discounts,
                   SUM(gross_revenue-discount_amount) AS completed_net_merchandise_before_refunds
            FROM vw_order_reconciliation
            WHERE status='Completed' AND order_date >= COALESCE(%s::date,'-infinity')
              AND order_date < COALESCE(%s::date + INTERVAL '1 day','infinity')
            GROUP BY 1
        )
        SELECT TO_CHAR(current.month,'Mon YYYY') AS month_label, current.total_orders,
               current.completed_gross_merchandise, current.completed_discounts,
               current.completed_net_merchandise_before_refunds,
               ROUND((current.completed_net_merchandise_before_refunds
                    - prior.completed_net_merchandise_before_refunds)
                     / NULLIF(prior.completed_net_merchandise_before_refunds,0)*100,2) AS mom_change_pct
        FROM monthly current
        LEFT JOIN monthly prior ON prior.month=current.month - INTERVAL '1 month'
        ORDER BY current.month
    """, (start, end))
    return jsonify(_j(rows))


@bp.get("/api/leakage")
@bp.get("/api/reconciliation")
@login_required
def reconciliation():
    start, end = reporting_period()
    orders = uquery(uid(), """
        SELECT order_id, order_date::date AS order_day, status, net_revenue AS stored_order_total,
               reconstructed_order_total, order_total_variance,
               line_gross, cumulative_refunds, review_candidates
        FROM vw_order_reconciliation
        WHERE cardinality(review_candidates)>0
          AND order_date >= COALESCE(%s::date,'-infinity')
          AND order_date < COALESCE(%s::date + INTERVAL '1 day','infinity')
        ORDER BY order_date DESC, order_id DESC
        LIMIT 200
    """, (start, end))
    for order in orders:
        order["order_day"] = order["order_day"].isoformat()
    refunds = uquery(uid(), """
        SELECT refund_id, TO_CHAR(refund_date,'YYYY-MM-DD') AS refund_day, amount
        FROM vw_recorded_refunds
        WHERE order_reference_unavailable
          AND refund_date >= COALESCE(%s::date,'-infinity')
          AND refund_date < COALESCE(%s::date + INTERVAL '1 day','infinity')
        ORDER BY refund_date DESC, refund_id DESC
        LIMIT 200
    """, (start, end))
    unlinked_items = uquery(uid(), """
        SELECT i.item_id
        FROM order_items i
        LEFT JOIN orders o ON o.order_id=i.order_id AND o.user_id=i.user_id
        WHERE i.user_id=%s AND o.order_id IS NULL
        ORDER BY i.item_id DESC LIMIT 200
    """, (uid(),))
    return jsonify(_j({"orders": orders, "refunds_without_order": refunds,
                       "items_without_order": unlinked_items}))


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
            ROUND(COALESCE(SUM(o.gross_revenue-o.discount_amount),0)::NUMERIC, 2) AS revenue,
            ROUND(COALESCE(AVG(o.gross_revenue-o.discount_amount),0)::NUMERIC, 2) AS avg_order_value
        FROM customers cu
        JOIN orders o ON cu.customer_id = o.customer_id AND cu.user_id=o.user_id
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
            CASE WHEN p.product_id IS NULL THEN 'Product unavailable'
                 ELSE COALESCE(c.name, 'Category unavailable') END        AS category,
            COUNT(DISTINCT oi.order_id)               AS orders,
            SUM(oi.quantity)                          AS units_sold,
            ROUND(SUM(oi.line_total)::NUMERIC, 2)    AS revenue
        FROM order_items oi
        LEFT JOIN products p ON oi.product_id = p.product_id AND oi.user_id=p.user_id
        LEFT JOIN categories c ON p.category_id = c.category_id AND p.user_id=c.user_id
        JOIN orders     o  ON oi.order_id = o.order_id AND oi.user_id=o.user_id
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
            ROUND(SUM(gross_revenue-discount_amount)::NUMERIC, 2)       AS revenue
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
            (SELECT COUNT(*) FROM customers     WHERE user_id = %s) AS customers,
            (SELECT COUNT(*) FROM refunds WHERE user_id = %s) AS refunds
    """, (uid(), uid(), uid(), uid()))
    return jsonify(_j(row))
