"""
Data Entry Blueprint  —  /data/*
All routes require login. Every INSERT/UPDATE/DELETE is scoped to current_user.id.

Entities:
  Categories     GET/POST /data/categories
  Products       GET/POST /data/products          DELETE /data/products/<id>
  Customers      GET/POST /data/customers          DELETE /data/customers/<id>
  Discount Codes GET/POST /data/discounts          DELETE /data/discounts/<id>
  Orders         GET/POST /data/orders             DELETE /data/orders/<id>
  Order Items    POST     /data/orders/<id>/items  DELETE /data/items/<id>
  Refunds        GET/POST /data/refunds            DELETE /data/refunds/<id>
"""
from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation

from psycopg2 import IntegrityError
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, jsonify, abort
)
from flask_login import login_required, current_user
from app.db import transaction, uquery, uquery_one, uexecute, uexecute_returning

bp = Blueprint("data", __name__, url_prefix="/data")


def money(value):
    try:
        amount = Decimal(value or "0")
        if amount.is_finite() and 0 <= amount <= Decimal("99999999.99"):
            rounded = amount.quantize(Decimal("0.01"))
            if rounded == amount:
                return rounded
    except InvalidOperation:
        pass
    raise ValueError("Enter a nonnegative amount with at most two decimal places.")


def reference(value):
    if not value:
        return None
    identifier = int(value)
    if not 0 < identifier <= 2147483647:
        raise ValueError("Invalid record reference.")
    return identifier


def uid() -> int:
    return current_user.id


# ═══════════════════════════════════════════════════════════
#  MAIN DATA ENTRY HUB
# ═══════════════════════════════════════════════════════════
@bp.get("/")
@login_required
def hub():
    """Landing page — shows record counts for each entity."""
    counts = uquery_one(uid(), """
        SELECT
          (SELECT COUNT(*) FROM categories    WHERE user_id=%s) AS cats,
          (SELECT COUNT(*) FROM products      WHERE user_id=%s) AS prods,
          (SELECT COUNT(*) FROM customers     WHERE user_id=%s) AS custs,
          (SELECT COUNT(*) FROM discount_codes WHERE user_id=%s) AS codes,
          (SELECT COUNT(*) FROM orders        WHERE user_id=%s) AS ords,
          (SELECT COUNT(*) FROM refunds       WHERE user_id=%s) AS refs
    """, (uid(),)*6)
    return render_template("data/hub.html", counts=counts)


# ═══════════════════════════════════════════════════════════
#  CATEGORIES
# ═══════════════════════════════════════════════════════════
@bp.get("/categories")
@login_required
def categories():
    rows = uquery(uid(),
        "SELECT * FROM categories WHERE user_id=%s ORDER BY name", (uid(),))
    return render_template("data/categories.html", rows=rows)


@bp.post("/categories")
@login_required
def categories_post():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Category name is required.", "error")
        return redirect(url_for("data.categories"))
    try:
        uexecute_returning(uid(),
            "INSERT INTO categories (user_id, name) VALUES (%s,%s) RETURNING *",
            (uid(), name))
        flash(f'Category "{name}" added.', "success")
    except IntegrityError:
        flash("A category with that name already exists.", "error")
    return redirect(url_for("data.categories"))


@bp.post("/categories/<int:cat_id>/delete")
@login_required
def categories_delete(cat_id):
    rows = uexecute(uid(),
        """DELETE FROM categories c WHERE c.category_id=%s AND c.user_id=%s
           AND NOT EXISTS (SELECT 1 FROM products p WHERE p.category_id=c.category_id
                           AND p.user_id<>c.user_id)""",
        (cat_id, uid()))
    flash("Category deleted." if rows else "Not found.", "success" if rows else "error")
    return redirect(url_for("data.categories"))


# ═══════════════════════════════════════════════════════════
#  PRODUCTS
# ═══════════════════════════════════════════════════════════
@bp.get("/products")
@login_required
def products():
    rows = uquery(uid(), """
        SELECT p.*, COALESCE(c.name,'—') AS category_name
        FROM products p
        LEFT JOIN categories c ON p.category_id=c.category_id AND p.user_id=c.user_id
        WHERE p.user_id=%s ORDER BY p.name
    """, (uid(),))
    cats = uquery(uid(),
        "SELECT * FROM categories WHERE user_id=%s ORDER BY name", (uid(),))
    return render_template("data/products.html", rows=rows, cats=cats)


@bp.post("/products")
@login_required
def products_post():
    f = request.form
    name = f.get("name", "").strip()
    sku = f.get("sku", "").strip()
    unit_price = f.get("unit_price", "0")
    cost_price = f.get("cost_price", "0")
    try:
        if not name or not sku:
            raise ValueError("Name and SKU are required.")
        category = reference(f.get("category_id"))
        stock = int(f.get("stock_qty", "0"))
        if stock < 0:
            raise ValueError("Stock must be nonnegative.")
        created = uexecute_returning(uid(), """
            INSERT INTO products
              (user_id, category_id, name, sku, unit_price, cost_price, stock_qty)
            SELECT %s,%s,%s,%s,%s,%s,%s
            WHERE %s::int IS NULL OR EXISTS (
                SELECT 1 FROM categories WHERE category_id=%s AND user_id=%s
            ) RETURNING product_id
        """, (uid(), category, name, sku, money(unit_price), money(cost_price),
              stock, category, category, uid()))
        if not created:
            raise ValueError("Category is unavailable.")
        flash(f'Product "{name}" added.', "success")
    except (ValueError, IntegrityError):
        flash("Check the SKU, category and product amounts.", "error")
    return redirect(url_for("data.products"))


@bp.post("/products/<int:prod_id>/delete")
@login_required
def products_delete(prod_id):
    rows = uexecute(uid(),
        """DELETE FROM products p WHERE p.product_id=%s AND p.user_id=%s
           AND NOT EXISTS (SELECT 1 FROM order_items i WHERE i.product_id=p.product_id
                           AND i.user_id<>p.user_id)""",
        (prod_id, uid()))
    flash("Product deleted." if rows else "Not found.", "success" if rows else "error")
    return redirect(url_for("data.products"))


# ═══════════════════════════════════════════════════════════
#  CUSTOMERS
# ═══════════════════════════════════════════════════════════
@bp.get("/customers")
@login_required
def customers():
    rows = uquery(uid(),
        "SELECT * FROM customers WHERE user_id=%s ORDER BY full_name", (uid(),))
    return render_template("data/customers.html", rows=rows)


@bp.post("/customers")
@login_required
def customers_post():
    f = request.form
    full_name = f.get("full_name","").strip()
    email     = f.get("email","").strip() or None
    country   = f.get("country","").strip() or None
    segment   = f.get("segment","New")

    if not full_name:
        flash("Customer name is required.", "error")
        return redirect(url_for("data.customers"))
    try:
        uexecute_returning(uid(), """
            INSERT INTO customers (user_id, full_name, email, country, segment)
            VALUES (%s,%s,%s,%s,%s) RETURNING *
        """, (uid(), full_name, email, country, segment))
        flash(f'Customer "{full_name}" added.', "success")
    except IntegrityError:
        flash("A customer with that email already exists.", "error")
    return redirect(url_for("data.customers"))


@bp.post("/customers/<int:cust_id>/delete")
@login_required
def customers_delete(cust_id):
    rows = uexecute(uid(),
        """DELETE FROM customers c WHERE c.customer_id=%s AND c.user_id=%s
           AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id=c.customer_id
                           AND o.user_id<>c.user_id)""",
        (cust_id, uid()))
    flash("Customer deleted." if rows else "Not found.", "success" if rows else "error")
    return redirect(url_for("data.customers"))


# ═══════════════════════════════════════════════════════════
#  DISCOUNT CODES
# ═══════════════════════════════════════════════════════════
@bp.get("/discounts")
@login_required
def discounts():
    rows = uquery(uid(),
        "SELECT * FROM discount_codes WHERE user_id=%s ORDER BY code", (uid(),))
    return render_template("data/discounts.html", rows=rows)


@bp.post("/discounts")
@login_required
def discounts_post():
    f = request.form
    code = f.get("code", "").strip().upper()
    dtype = f.get("discount_type", "percentage")
    expires_at = f.get("expires_at") or None
    try:
        value = money(f.get("discount_value"))
        uses = int(f.get("max_uses", "100"))
        if (not code or dtype not in {"percentage", "fixed"} or not 0 <= uses <= 2147483647
                or (dtype == "percentage" and value > 100)):
            raise ValueError("Invalid discount code.")
        if expires_at:
            expires_at = date.fromisoformat(expires_at)
        uexecute_returning(uid(), """
            INSERT INTO discount_codes
              (user_id, code, discount_type, discount_value, max_uses, expires_at)
            VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (uid(), code, dtype, value, uses, expires_at))
        flash(f'Discount code "{code}" added.', "success")
    except (ValueError, IntegrityError):
        flash("Check the discount code, value, expiry and usage limit.", "error")
    return redirect(url_for("data.discounts"))


@bp.post("/discounts/<int:code_id>/delete")
@login_required
def discounts_delete(code_id):
    rows = uexecute(uid(),
        """DELETE FROM discount_codes d WHERE d.code_id=%s AND d.user_id=%s
           AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.code_id=d.code_id
                           AND o.user_id<>d.user_id)""",
        (code_id, uid()))
    flash("Discount code deleted." if rows else "Not found.", "success" if rows else "error")
    return redirect(url_for("data.discounts"))


# ═══════════════════════════════════════════════════════════
#  ORDERS
# ═══════════════════════════════════════════════════════════
@bp.get("/orders")
@login_required
def orders():
    rows = uquery(uid(), """
        SELECT o.*,
               COALESCE(cu.full_name,'—')  AS customer_name,
               COALESCE(dc.code,'—')       AS discount_code
        FROM orders o
        LEFT JOIN customers     cu ON o.customer_id = cu.customer_id AND o.user_id=cu.user_id
        LEFT JOIN discount_codes dc ON o.code_id    = dc.code_id AND o.user_id=dc.user_id
        WHERE o.user_id=%s
        ORDER BY o.order_date DESC
        LIMIT 200
    """, (uid(),))
    custs  = uquery(uid(),
        "SELECT customer_id, full_name FROM customers WHERE user_id=%s ORDER BY full_name",
        (uid(),))
    codes  = uquery(uid(),
        "SELECT code_id, code FROM discount_codes WHERE user_id=%s ORDER BY code",
        (uid(),))
    return render_template("data/orders.html", rows=rows, custs=custs, codes=codes)


@bp.post("/orders")
@login_required
def orders_post():
    f = request.form
    try:
        customer = reference(f.get("customer_id"))
        code = reference(f.get("code_id"))
        order_date = date.fromisoformat(f.get("order_date", ""))
        status = f.get("status", "Completed")
        if status not in {"Completed", "Cancelled", "Returned", "Pending", "Processing"}:
            raise ValueError("Choose a valid status.")
        gross, discount, shipping, tax = (
            money(f.get(field)) for field in
            ("gross_revenue", "discount_amount", "shipping_cost", "tax_amount")
        )
        if discount > gross:
            raise ValueError("The discount cannot exceed gross merchandise.")
        total = money(str(gross - discount + shipping + tax))
        payment = f.get("payment_method", "").strip() or None
        with transaction(uid()) as cursor:
            if customer is not None:
                cursor.execute("SELECT 1 FROM customers WHERE customer_id=%s AND user_id=%s FOR KEY SHARE",
                               (customer, uid()))
                if not cursor.fetchone():
                    raise ValueError("Customer is unavailable.")
            if code is not None:
                cursor.execute("""
                    SELECT discount_type, discount_value, max_uses, expires_at::date AS expires_at
                    FROM discount_codes WHERE code_id=%s AND user_id=%s FOR UPDATE
                """, (code, uid()))
                rule = cursor.fetchone()
                if not rule or (rule["expires_at"] and rule["expires_at"] < order_date):
                    raise ValueError("Discount code is unavailable for the order date.")
                allowed = rule["discount_value"]
                if rule["discount_type"] == "percentage":
                    allowed = (gross * allowed / 100).quantize(Decimal("0.01"))
                if discount > allowed:
                    raise ValueError("Discount exceeds the code allowance.")
                cursor.execute("SELECT COUNT(*) AS uses FROM orders WHERE user_id=%s AND code_id=%s",
                               (uid(), code))
                if rule["max_uses"] is not None and cursor.fetchone()["uses"] >= rule["max_uses"]:
                    raise ValueError("Discount code usage limit reached.")
            cursor.execute("""
                INSERT INTO orders
                  (user_id, customer_id, code_id, order_date, status, gross_revenue,
                   discount_amount, shipping_cost, tax_amount, net_revenue, payment_method)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING order_id
            """, (uid(), customer, code, order_date, status, gross, discount, shipping, tax, total, payment))
            order_id = cursor.fetchone()["order_id"]
        flash(f"Order #{order_id} created.", "success")
    except (ValueError, IntegrityError):
        flash("Check the order date, amounts, status and selected records.", "error")
    return redirect(url_for("data.orders"))

@bp.post("/orders/<int:order_id>/delete")
@login_required
def orders_delete(order_id):
    with transaction(uid()) as cursor:
        cursor.execute("SELECT order_id FROM orders WHERE order_id=%s AND user_id=%s FOR UPDATE",
                       (order_id, uid()))
        if not cursor.fetchone():
            flash("Order not found.", "error")
        else:
            cursor.execute("SELECT EXISTS (SELECT 1 FROM refunds WHERE order_id=%s) AS has_refunds",
                           (order_id,))
            if cursor.fetchone()["has_refunds"]:
                flash("This order cannot be deleted because it has recorded refunds.", "error")
            else:
                cursor.execute("""
                    DELETE FROM orders o WHERE o.order_id=%s AND o.user_id=%s
                    AND NOT EXISTS (SELECT 1 FROM order_items i WHERE i.order_id=o.order_id
                                    AND i.user_id<>o.user_id)
                    AND NOT EXISTS (SELECT 1 FROM refunds r WHERE r.order_id=o.order_id)
                """, (order_id, uid()))
                if cursor.rowcount:
                    flash("Order deleted.", "success")
                else:
                    flash("This order has related records that prevent deletion.", "error")
    return redirect(url_for("data.orders"))

# ── Order Items (sub-resource of Orders) ─────────────────────────────────────
@bp.post("/orders/<int:order_id>/items")
@login_required
def items_post(order_id):
    try:
        product_id = reference(request.form.get("product_id"))
        quantity = int(request.form.get("quantity", "1"))
        unit_price = money(request.form.get("unit_price"))
        if not 0 < quantity <= 2147483647:
            raise ValueError("Quantity must be positive.")
        money(str(quantity * unit_price))
        item = uexecute_returning(uid(), """
            INSERT INTO order_items (user_id, order_id, product_id, quantity, unit_price)
            SELECT o.user_id, o.order_id, p.product_id, %s, %s
            FROM orders o
            JOIN products p ON p.user_id=o.user_id AND p.product_id=%s
            WHERE o.order_id=%s AND o.user_id=%s RETURNING item_id
        """, (quantity, unit_price, product_id, order_id, uid()))
        if item is None:
            abort(404)
        flash("Line item added.", "success")
    except (ValueError, IntegrityError):
        flash("Check the quantity and unit price.", "error")
    return redirect(url_for("data.order_detail", order_id=order_id))

@bp.post("/items/<int:item_id>/delete")
@login_required
def items_delete(item_id):
    row = uquery_one(uid(),
        "SELECT order_id FROM order_items WHERE item_id=%s AND user_id=%s",
        (item_id, uid()))
    if not row:
        abort(404)
    order_id = row["order_id"]
    uexecute(uid(),
        "DELETE FROM order_items WHERE item_id=%s AND user_id=%s",
        (item_id, uid()))
    flash("Line item removed.", "success")
    return redirect(url_for("data.order_detail", order_id=order_id))


@bp.get("/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    order = uquery_one(uid(), """
        SELECT o.*,
               COALESCE(cu.full_name,'—')  AS customer_name,
               COALESCE(dc.code,'—')       AS discount_code
        FROM orders o
        LEFT JOIN customers      cu ON o.customer_id = cu.customer_id AND o.user_id=cu.user_id
        LEFT JOIN discount_codes dc ON o.code_id     = dc.code_id AND o.user_id=dc.user_id
        WHERE o.order_id=%s AND o.user_id=%s
    """, (order_id, uid()))
    if not order:
        abort(404)
    items = uquery(uid(), """
        SELECT oi.*, COALESCE(p.name,'—') AS product_name
        FROM order_items oi
        LEFT JOIN products p ON oi.product_id = p.product_id AND oi.user_id=p.user_id
        WHERE oi.order_id=%s AND oi.user_id=%s
    """, (order_id, uid()))
    prods = uquery(uid(),
        "SELECT product_id, name, unit_price FROM products WHERE user_id=%s ORDER BY name",
        (uid(),))
    review = uquery_one(uid(), """
        SELECT reconstructed_order_total, order_total_variance, line_gross,
               cumulative_refunds, review_candidates
        FROM vw_order_reconciliation WHERE order_id=%s AND user_id=%s
    """, (order_id, uid()))
    recorded_refunds = uquery(uid(), """
        SELECT refund_date, amount, reason
        FROM refunds WHERE order_id=%s AND user_id=%s
        ORDER BY refund_date DESC, refund_id DESC
    """, (order_id, uid()))
    return render_template("data/order_detail.html", order=order, items=items,
                           prods=prods, review=review, recorded_refunds=recorded_refunds)


# ═══════════════════════════════════════════════════════════
#  REFUNDS
# ═══════════════════════════════════════════════════════════
@bp.get("/refunds")
@login_required
def refunds():
    rows = uquery(uid(), """
        SELECT r.*, o.order_date,
               COALESCE(cu.full_name,'—') AS customer_name
        FROM refunds r
        JOIN orders o ON r.order_id = o.order_id AND r.user_id=o.user_id
        LEFT JOIN customers cu ON o.customer_id = cu.customer_id AND o.user_id=cu.user_id
        WHERE r.user_id=%s
        ORDER BY r.refund_date DESC
    """, (uid(),))
    orders_list = uquery(uid(), """
        SELECT order_id, order_date, gross_revenue FROM orders WHERE user_id=%s
          AND status IN ('Completed','Returned') ORDER BY order_date DESC LIMIT 200
    """, (uid(),))
    return render_template("data/refunds.html", rows=rows, orders_list=orders_list)


@bp.post("/refunds")
@login_required
def refunds_post():
    f = request.form
    try:
        order_id = reference(f.get("order_id"))
        refund_date = date.fromisoformat(f.get("refund_date", ""))
        amount = money(f.get("amount"))
        if not order_id or amount <= 0:
            raise ValueError("A positive refund and an order are required.")
        with transaction(uid()) as cursor:
            cursor.execute("""
                SELECT status, order_date::date AS order_day,
                       gross_revenue-discount_amount+shipping_cost+tax_amount AS order_total
                FROM orders WHERE order_id=%s AND user_id=%s FOR UPDATE
            """, (order_id, uid()))
            order = cursor.fetchone()
            if not order or order["status"] not in {"Completed", "Returned"}:
                raise ValueError("Choose a completed or returned order.")
            if refund_date < order["order_day"] or order["order_total"] is None:
                raise ValueError("Check the refund date and order amounts.")
            cursor.execute("""
                SELECT COALESCE(SUM(amount),0) AS refunded,
                       COALESCE(BOOL_OR(amount <= 0 OR amount = 'NaN'::numeric),false) AS invalid
                FROM refunds WHERE order_id=%s AND user_id=%s
            """, (order_id, uid()))
            refunds = cursor.fetchone()
            if (refunds["invalid"] or not order["order_total"].is_finite()
                    or refunds["refunded"] + amount > order["order_total"]):
                raise ValueError("The cumulative refund exceeds the reconstructed order total.")
            cursor.execute("""
                INSERT INTO refunds (user_id, order_id, refund_date, amount, reason)
                VALUES (%s,%s,%s,%s,%s)
            """, (uid(), order_id, refund_date, amount, f.get("reason", "").strip() or None))
        flash("Refund recorded.", "success")
    except ValueError:
        flash("Check the refund date, order status and remaining refundable amount.", "error")
    except IntegrityError:
        flash("The refund could not be recorded.", "error")
    return redirect(url_for("data.refunds"))

@bp.post("/refunds/<int:refund_id>/delete")
@login_required
def refunds_delete(refund_id):
    refund = uquery_one(uid(), "SELECT refund_id FROM refunds WHERE refund_id=%s AND user_id=%s",
                        (refund_id, uid()))
    if not refund:
        abort(404)
    flash("Recorded refunds are retained and cannot be deleted.", "error")
    return redirect(url_for("data.refunds"))
