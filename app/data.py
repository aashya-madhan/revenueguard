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
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, jsonify, abort
)
from flask_login import login_required, current_user
from app.db import uquery, uquery_one, uexecute, uexecute_returning

bp = Blueprint("data", __name__, url_prefix="/data")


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
    except Exception:
        flash("A category with that name already exists.", "error")
    return redirect(url_for("data.categories"))


@bp.post("/categories/<int:cat_id>/delete")
@login_required
def categories_delete(cat_id):
    rows = uexecute(uid(),
        "DELETE FROM categories WHERE category_id=%s AND user_id=%s",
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
        LEFT JOIN categories c ON p.category_id=c.category_id
        WHERE p.user_id=%s ORDER BY p.name
    """, (uid(),))
    cats = uquery(uid(),
        "SELECT * FROM categories WHERE user_id=%s ORDER BY name", (uid(),))
    return render_template("data/products.html", rows=rows, cats=cats)


@bp.post("/products")
@login_required
def products_post():
    f = request.form
    name       = f.get("name","").strip()
    sku        = f.get("sku","").strip()
    cat_id     = f.get("category_id") or None
    unit_price = f.get("unit_price","0")
    cost_price = f.get("cost_price","0")
    stock_qty  = f.get("stock_qty","0")

    if not name or not sku:
        flash("Product name and SKU are required.", "error")
        return redirect(url_for("data.products"))
    try:
        uexecute_returning(uid(), """
            INSERT INTO products
              (user_id, category_id, name, sku, unit_price, cost_price, stock_qty)
            VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (uid(), cat_id, name, sku,
              float(unit_price), float(cost_price), int(stock_qty)))
        flash(f'Product "{name}" added.', "success")
    except Exception as e:
        flash(f"Could not add product: duplicate SKU or invalid data.", "error")
    return redirect(url_for("data.products"))


@bp.post("/products/<int:prod_id>/delete")
@login_required
def products_delete(prod_id):
    rows = uexecute(uid(),
        "DELETE FROM products WHERE product_id=%s AND user_id=%s",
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
    except Exception:
        flash("A customer with that email already exists.", "error")
    return redirect(url_for("data.customers"))


@bp.post("/customers/<int:cust_id>/delete")
@login_required
def customers_delete(cust_id):
    rows = uexecute(uid(),
        "DELETE FROM customers WHERE customer_id=%s AND user_id=%s",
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
    code       = f.get("code","").strip().upper()
    dtype      = f.get("discount_type","percentage")
    dvalue     = f.get("discount_value","0")
    max_uses   = f.get("max_uses","100")
    expires_at = f.get("expires_at") or None

    if not code:
        flash("Discount code is required.", "error")
        return redirect(url_for("data.discounts"))
    try:
        uexecute_returning(uid(), """
            INSERT INTO discount_codes
              (user_id, code, discount_type, discount_value, max_uses, expires_at)
            VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (uid(), code, dtype, float(dvalue), int(max_uses), expires_at))
        flash(f'Discount code "{code}" added.', "success")
    except Exception:
        flash("A discount code with that name already exists.", "error")
    return redirect(url_for("data.discounts"))


@bp.post("/discounts/<int:code_id>/delete")
@login_required
def discounts_delete(code_id):
    rows = uexecute(uid(),
        "DELETE FROM discount_codes WHERE code_id=%s AND user_id=%s",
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
        LEFT JOIN customers     cu ON o.customer_id = cu.customer_id
        LEFT JOIN discount_codes dc ON o.code_id    = dc.code_id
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
    customer_id     = f.get("customer_id")     or None
    code_id         = f.get("code_id")         or None
    order_date      = f.get("order_date",      "")
    status          = f.get("status",          "Completed")
    gross_revenue   = float(f.get("gross_revenue",   "0") or 0)
    discount_amount = float(f.get("discount_amount", "0") or 0)
    shipping_cost   = float(f.get("shipping_cost",   "0") or 0)
    tax_amount      = float(f.get("tax_amount",      "0") or 0)
    net_revenue     = gross_revenue - discount_amount + shipping_cost + tax_amount
    payment_method  = f.get("payment_method",  "").strip() or None

    if not order_date:
        flash("Order date is required.", "error")
        return redirect(url_for("data.orders"))

    row = uexecute_returning(uid(), """
        INSERT INTO orders
          (user_id, customer_id, code_id, order_date, status,
           gross_revenue, discount_amount, shipping_cost, tax_amount,
           net_revenue, payment_method)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING order_id
    """, (uid(), customer_id, code_id, order_date, status,
          gross_revenue, discount_amount, shipping_cost, tax_amount,
          net_revenue, payment_method))
    flash(f'Order #{row["order_id"]} created.', "success")
    return redirect(url_for("data.orders"))


@bp.post("/orders/<int:order_id>/delete")
@login_required
def orders_delete(order_id):
    rows = uexecute(uid(),
        "DELETE FROM orders WHERE order_id=%s AND user_id=%s",
        (order_id, uid()))
    flash("Order deleted." if rows else "Not found.", "success" if rows else "error")
    return redirect(url_for("data.orders"))


# ── Order Items (sub-resource of Orders) ─────────────────────────────────────
@bp.post("/orders/<int:order_id>/items")
@login_required
def items_post(order_id):
    """Add a line-item to an existing order."""
    # verify ownership
    order = uquery_one(uid(),
        "SELECT order_id FROM orders WHERE order_id=%s AND user_id=%s",
        (order_id, uid()))
    if not order:
        abort(404)

    f          = request.form
    product_id = f.get("product_id") or None
    quantity   = int(f.get("quantity", "1") or 1)
    unit_price = float(f.get("unit_price", "0") or 0)

    uexecute_returning(uid(), """
        INSERT INTO order_items (user_id, order_id, product_id, quantity, unit_price)
        VALUES (%s,%s,%s,%s,%s) RETURNING item_id
    """, (uid(), order_id, product_id, quantity, unit_price))
    flash("Line item added.", "success")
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
        LEFT JOIN customers      cu ON o.customer_id = cu.customer_id
        LEFT JOIN discount_codes dc ON o.code_id     = dc.code_id
        WHERE o.order_id=%s AND o.user_id=%s
    """, (order_id, uid()))
    if not order:
        abort(404)
    items = uquery(uid(), """
        SELECT oi.*, COALESCE(p.name,'—') AS product_name
        FROM order_items oi
        LEFT JOIN products p ON oi.product_id = p.product_id
        WHERE oi.order_id=%s AND oi.user_id=%s
    """, (order_id, uid()))
    prods = uquery(uid(),
        "SELECT product_id, name, unit_price FROM products WHERE user_id=%s ORDER BY name",
        (uid(),))
    return render_template("data/order_detail.html",
                           order=order, items=items, prods=prods)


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
        JOIN orders o ON r.order_id = o.order_id
        LEFT JOIN customers cu ON o.customer_id = cu.customer_id
        WHERE r.user_id=%s
        ORDER BY r.refund_date DESC
    """, (uid(),))
    orders_list = uquery(uid(),
        "SELECT order_id, order_date, gross_revenue FROM orders WHERE user_id=%s ORDER BY order_date DESC LIMIT 200",
        (uid(),))
    return render_template("data/refunds.html", rows=rows, orders_list=orders_list)


@bp.post("/refunds")
@login_required
def refunds_post():
    f           = request.form
    order_id    = f.get("order_id")
    refund_date = f.get("refund_date","")
    amount      = f.get("amount","0")
    reason      = f.get("reason","").strip() or None

    if not order_id or not refund_date:
        flash("Order and refund date are required.", "error")
        return redirect(url_for("data.refunds"))

    # verify order belongs to this user
    order = uquery_one(uid(),
        "SELECT order_id FROM orders WHERE order_id=%s AND user_id=%s",
        (order_id, uid()))
    if not order:
        flash("Order not found.", "error")
        return redirect(url_for("data.refunds"))

    uexecute_returning(uid(), """
        INSERT INTO refunds (user_id, order_id, refund_date, amount, reason)
        VALUES (%s,%s,%s,%s,%s) RETURNING refund_id
    """, (uid(), order_id, refund_date, float(amount), reason))
    flash("Refund recorded.", "success")
    return redirect(url_for("data.refunds"))


@bp.post("/refunds/<int:refund_id>/delete")
@login_required
def refunds_delete(refund_id):
    rows = uexecute(uid(),
        "DELETE FROM refunds WHERE refund_id=%s AND user_id=%s",
        (refund_id, uid()))
    flash("Refund deleted." if rows else "Not found.", "success" if rows else "error")
    return redirect(url_for("data.refunds"))
