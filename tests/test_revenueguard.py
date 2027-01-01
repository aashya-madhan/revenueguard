import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import MagicMock, call, patch
from uuid import uuid4

import psycopg2
from psycopg2 import sql

from app import create_app
from app.config import Config
from app.data import money
from app.db import execute, query_one, transaction
from app.models import User


ROOT = Path(__file__).resolve().parents[1]
TEST_CONFIG = {"TESTING": True, "SECRET_KEY": "isolated-test-signing-key"}


def csrf(client, route):
    response = client.get(route)
    if response.status_code != 200:
        raise AssertionError(response.status_code)
    with client.session_transaction() as session:
        return session["_csrf_token"]


class WebTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TEST_CONFIG)
        self.client = self.app.test_client()

    def test_readiness_connection_failure(self):
        with patch("app.db.get_connection", side_effect=psycopg2.OperationalError("internal detail")) as connect:
            response = self.client.get("/readyz")
        connect.assert_called_once_with(connect_timeout=2)
        self.assertEqual((response.status_code, response.get_data(as_text=True)),
                         (503, "Service unavailable"))

    def test_readiness_sets_timeout_in_read_only_transaction(self):
        for query_error in (None, psycopg2.errors.QueryCanceled("internal detail")):
            with self.subTest(query_error=type(query_error).__name__):
                connection = MagicMock()
                cursor = connection.cursor.return_value.__enter__.return_value
                cursor.execute.side_effect = [None, query_error]
                with patch("app.db.get_connection", return_value=connection) as connect:
                    response = self.client.get("/readyz")
                connect.assert_called_once_with(connect_timeout=2)
                connection.set_session.assert_called_once_with(readonly=True, autocommit=False)
                self.assertEqual(cursor.execute.call_args_list, [
                    call("SET LOCAL statement_timeout = '1500ms'"), call("SELECT 1"),
                ])
                connection.__enter__.assert_called_once_with()
                connection.__exit__.assert_called_once()
                self.assertIs(connection.__exit__.call_args.args[0],
                              type(query_error) if query_error else None)
                connection.close.assert_called_once_with()
                self.assertEqual((response.status_code, response.get_data(as_text=True)),
                                 (503, "Service unavailable") if query_error else (200, "OK"))

    def test_production_tls_requires_encrypted_connection(self):
        for url, mode, valid in (
            (None, "prefer", False),
            (None, "verify-full", True),
            ("postgresql://example.test/db", "verify-full", False),
            ("postgresql://example.test/db?sslmode=disable", "verify-full", False),
            ("postgresql://example.test/db?sslmode=verify-full", "disable", True),
            ("postgresql://host1.test,host2.test/db?sslmode=require", "require", False),
        ):
            with self.subTest(url=url, mode=mode), patch.multiple(
                Config, DATABASE_URL=url, DB_SSLMODE=mode, DB_HOST="example.test"
            ):
                if valid:
                    Config.validate_database_tls()
                else:
                    with self.assertRaises(RuntimeError):
                        Config.validate_database_tls()

    def test_money(self):
        self.assertEqual(str(money("0.10") + money("0.20")), "0.30")
        for bad in ("NaN", "Infinity", "-1", "0.001", "100000000"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                money(bad)

    def test_csrf_and_logout(self):
        for route in ("/login", "/signup", "/logout", "/data/orders"):
            self.assertEqual(self.client.post(route).status_code, 400)
        self.assertEqual(self.client.get("/logout").status_code, 405)
        self.assertEqual(self.client.get("/api/kpis").status_code, 302)

    def test_login_redirect(self):
        user = User({"user_id": 1, "full_name": "Test Analyst", "email": "test@example.test",
                     "password_hash": "mocked"})
        for destination, expected in (("//example.test", "/"), ("/data/orders", "/data/orders")):
            client = self.app.test_client()
            token = csrf(client, "/login")
            with patch("app.auth.User.get_by_email", return_value=user), patch(
                    "app.auth.check_password_hash", return_value=True):
                response = client.post("/login", query_string={"next": destination},
                                       data={"email": user.email, "password": "password", "_csrf_token": token})
            self.assertEqual(response.headers["Location"], expected)


@unittest.skipUnless(os.getenv("REVENUEGUARD_TEST_DSN") and
                     os.getenv("REVENUEGUARD_TEST_ISOLATED") == "1",
                     "dedicated PostgreSQL DSN and isolation acknowledgement required")
class PostgreSQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ["REVENUEGUARD_TEST_DSN"]
        cls.schema = "revenueguard_test_" + uuid4().hex
        with psycopg2.connect(cls.dsn) as conn, conn.cursor() as cur:
            cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        conn.close()
        cls.addClassCleanup(cls.drop_schema)
        cls.patch = patch("app.db.get_connection", side_effect=cls.connect)
        cls.patch.start()
        cls.addClassCleanup(cls.patch.stop)
        with transaction() as cur:
            cur.execute((ROOT / "sql/schema.sql").read_text(encoding="utf-8-sig"))
            cur.execute((ROOT / "sql/migrate_reporting.sql").read_text(encoding="utf-8-sig"))
        cls.app = create_app(TEST_CONFIG)

    @classmethod
    def connect(cls, *, connect_timeout=5):
        options = "-c search_path=" + cls.schema
        return psycopg2.connect(cls.dsn, options=options, connect_timeout=connect_timeout)

    @classmethod
    def drop_schema(cls):
        with psycopg2.connect(cls.dsn) as conn, conn.cursor() as cur:
            cur.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(cls.schema)))
        conn.close()

    def setUp(self):
        execute("TRUNCATE users RESTART IDENTITY CASCADE")
        for name in ("one", "two"):
            execute("INSERT INTO users (full_name,email,password_hash) VALUES (%s,%s,'unused')",
                    (name, name + "@example.test"))
        self.client = self.signed_in(1)

    def signed_in(self, tenant):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(tenant)
            session["_csrf_token"] = "test"
        return client

    def order(self, status="Completed", gross="100", discount="10", shipping="8", tax="7",
              stored="105", tenant=1):
        return query_one("""
            INSERT INTO orders (user_id, order_date, status, gross_revenue, discount_amount,
                                shipping_cost, tax_amount, net_revenue)
            VALUES (%s,'2025-01-05',%s,%s,%s,%s,%s,%s) RETURNING order_id
        """, (tenant, status, gross, discount, shipping, tax, stored))["order_id"]

    def refund(self, order, amount, day="2025-02-06"):
        execute("INSERT INTO refunds (user_id,order_id,refund_date,amount) VALUES (1,%s,%s,%s)",
                (order, day, amount))

    def product(self, tenant):
        return query_one("""
            INSERT INTO products (user_id,name,sku,unit_price,cost_price)
            VALUES (%s,'Test product','test',50,20) RETURNING product_id
        """, (tenant,))["product_id"]

    def test_financial_contract_and_independent_join_grains(self):
        example = self.order()
        product = self.product(1)
        for _ in range(2):
            execute("INSERT INTO order_items (user_id,order_id,product_id,quantity,unit_price) VALUES (1,%s,%s,1,50)",
                    (example, product))
        self.refund(example, "20")
        self.refund(example, "75")
        full = self.order(discount="0", stored="115")
        self.refund(full, "115")
        returned = self.order("Returned", stored="0")
        self.refund(returned, "105")
        self.order("Cancelled", gross="45", discount="0", stored="60")
        self.order("Processing", gross="35", discount="0", stored="50")
        self.order(tenant=2, gross="999", stored="1004")
        january = self.client.get("/api/kpis?start=2025-01-01&end=2025-01-31").get_json()
        self.assertEqual(january["booked_order_value"], 380)
        self.assertEqual(january["completed_gross_merchandise"], 200)
        self.assertEqual(january["completed_discounts"], 10)
        self.assertEqual(january["completed_net_merchandise_before_refunds"], 190)
        self.assertEqual(january["completed_shipping_component"], 16)
        self.assertEqual(january["completed_tax_component"], 14)
        self.assertEqual(january["return_exposure"], 100)
        self.assertEqual(january["cancellation_exposure"], 45)
        self.assertEqual(january["recorded_refunds"], 0)
        self.assertIsNone(january["net_merchandise_after_refunds"])
        february = self.client.get("/api/kpis?start=2025-02-01&end=2025-02-28").get_json()
        self.assertEqual(february["recorded_refunds"], 315)
        self.assertEqual(february["completed_gross_merchandise"], 0)
        self.assertIsNone(february["cancellation_rate"])
        with transaction(1) as cur:
            cur.execute("""
                SELECT item_count, line_gross, cumulative_refunds, review_candidates
                FROM vw_order_reconciliation WHERE order_id=%s
            """, (example,))
            row = cur.fetchone()
        self.assertEqual((row["item_count"], row["line_gross"], row["cumulative_refunds"]), (2, 100, 95))
        self.assertEqual(row["review_candidates"], [])
        reviews = self.client.get("/api/reconciliation").get_json()["orders"]
        return_review = next(row for row in reviews if row["order_id"] == returned)
        self.assertIn("Possible historical zero-total return convention", return_review["review_candidates"])

    def test_historical_discrepancies_and_empty_period(self):
        empty = self.client.get("/api/kpis").get_json()
        self.assertEqual(empty["booked_order_value"], 0)
        self.assertIsNone(empty["avg_order_value"])
        bad = self.order(discount="110", stored="11")
        self.refund(bad, "6")
        self.refund(bad, "7")
        row = self.client.get("/api/reconciliation").get_json()["orders"][0]
        self.assertEqual(row["order_total_variance"], 6)
        self.assertIn("Invalid recorded discount", row["review_candidates"])
        self.assertIn("Cumulative refunds exceed reconstructed order total", row["review_candidates"])
        self.assertEqual(query_one("SELECT net_revenue FROM orders WHERE order_id=%s", (bad,))["net_revenue"], 11)

    def test_tenant_associations_and_reads(self):
        order = self.order()
        own_product = self.product(1)
        other_product = self.product(2)
        other = self.signed_in(2)
        self.assertEqual(other.get(f"/data/orders/{order}").status_code, 404)
        payload = {"_csrf_token": "test", "product_id": other_product, "quantity": "2", "unit_price": "50"}
        self.assertEqual(self.client.post(f"/data/orders/{order}/items", data=payload).status_code, 404)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM order_items")["n"], 0)
        payload["product_id"] = own_product
        self.assertEqual(self.client.post(f"/data/orders/{order}/items", data=payload).status_code, 302)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM order_items")["n"], 1)

    def test_concurrent_refund_and_rollback(self):
        order = self.order()
        barrier = Barrier(2)
        def submit(_):
            client = self.signed_in(1)
            barrier.wait(timeout=10)
            return client.post("/data/refunds", data={"_csrf_token": "test", "order_id": order,
                               "refund_date": "2025-01-15", "amount": "95"}).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(submit, range(2))), [302, 302])
        self.assertEqual(query_one("SELECT SUM(amount) AS total FROM refunds")["total"], 95)
        with self.assertRaises(RuntimeError):
            with transaction(1) as cur:
                cur.execute("INSERT INTO refunds (user_id,order_id,refund_date,amount) VALUES (1,%s,NOW(),1)", (order,))
                raise RuntimeError("trigger rollback")
        self.assertEqual(query_one("SELECT SUM(amount) AS total FROM refunds")["total"], 95)

    def test_header_first_entry_and_dashboard_templates(self):
        customer = query_one("""
            INSERT INTO customers (user_id, full_name) VALUES (1,'Local customer') RETURNING customer_id
        """)["customer_id"]
        other_category = query_one("""
            INSERT INTO categories (user_id, name) VALUES (2,'Other category') RETURNING category_id
        """)["category_id"]
        code = query_one("""
            INSERT INTO discount_codes (user_id, code, discount_type, discount_value, max_uses, expires_at)
            VALUES (1,'FIRST','fixed',10,1,'2025-01-31') RETURNING code_id
        """)["code_id"]
        response = self.client.post("/data/products", data={"_csrf_token": "test",
            "category_id": other_category, "name": "Unauthorized", "sku": "excluded",
            "unit_price": "2.00", "cost_price": "1.00", "stock_qty": "3"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM products")["n"], 0)
        form = {"_csrf_token": "test", "customer_id": customer, "code_id": code,
                "status": "Completed", "order_date": "2025-01-05", "gross_revenue": "40.12",
                "discount_amount": "10.00", "shipping_cost": "3.99", "tax_amount": "4.11"}
        for _ in range(2):
            self.assertEqual(self.client.post("/data/orders", data=form).status_code, 302)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM orders")["n"], 1)
        order = query_one("SELECT order_id, net_revenue FROM orders")
        self.assertEqual(str(order["net_revenue"]), "38.22")
        for route in ("/", "/data/", "/data/categories", "/data/products", "/data/customers",
                      "/data/discounts", "/data/orders", f"/data/orders/{order['order_id']}", "/data/refunds"):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 200)

    def test_monthly_comparison_and_invalid_period(self):
        january = self.order()
        february = self.order(gross="190", stored="195")
        execute("UPDATE orders SET order_date='2025-02-05' WHERE order_id=%s", (february,))
        rows = self.client.get("/api/monthly-revenue").get_json()
        self.assertEqual([row["month_label"] for row in rows], ["Jan 2025", "Feb 2025"])
        self.assertIsNone(rows[0]["mom_change_pct"])
        self.assertEqual(rows[1]["mom_change_pct"], 100)
        self.assertEqual(self.client.get("/api/kpis?start=2025-02-02&end=2025-01-02").status_code, 400)
        execute("UPDATE orders SET gross_revenue=discount_amount WHERE order_id=%s", (january,))
        self.assertIsNone(self.client.get("/api/monthly-revenue").get_json()[1]["mom_change_pct"])

    def test_historical_cross_tenant_cascade_is_blocked(self):
        order = self.order()
        product = self.product(2)
        execute("INSERT INTO order_items (user_id,order_id,product_id,quantity,unit_price) VALUES (2,%s,%s,1,50)",
                (order, product))
        response = self.client.post(f"/data/orders/{order}/delete", data={"_csrf_token": "test"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM orders")["n"], 1)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM order_items")["n"], 1)

    def test_readiness_works_without_login(self):
        response = self.app.test_client().get("/readyz")
        self.assertEqual((response.status_code, response.get_data(as_text=True)), (200, "OK"))

    def test_bridge_has_complete_record_coverage(self):
        self.order(gross="100", discount=None, stored=None)
        complete = self.order(gross="50", discount="10", stored="55")
        self.order(status="Cancelled", gross="500", discount="20")
        kpis = self.client.get("/api/kpis").get_json()
        self.assertEqual((kpis["completed_gross_merchandise"], kpis["completed_discounts"],
                          kpis["completed_net_merchandise_before_refunds"]), (150, 10, 40))
        self.assertEqual(kpis["merchandise_bridge"], {
            "eligible_orders": 2, "complete_records": 1, "incomplete_records": 1,
            "gross": 50, "discounts": 10, "net": 40,
        })
        execute("UPDATE orders SET gross_revenue=NULL WHERE order_id=%s", (complete,))
        self.assertEqual(self.client.get("/api/kpis").get_json()["merchandise_bridge"], {
            "eligible_orders": 2, "complete_records": 0, "incomplete_records": 2,
            "gross": None, "discounts": None, "net": None,
        })

    def test_historical_lines_survive_product_and_category_deletion(self):
        order, product = self.order(), self.product(1)
        foreign = self.product(2)
        category = query_one("""
            INSERT INTO categories (user_id, name) VALUES (1,'Known category') RETURNING category_id
        """)["category_id"]
        execute("UPDATE products SET category_id=%s WHERE product_id=%s", (category, product))
        execute("INSERT INTO order_items (user_id,order_id,product_id,quantity,unit_price) "
                "VALUES (1,%s,%s,2,25),(1,%s,%s,1,10)", (order, product, order, foreign))
        def reports():
            products = {row["product_name"]: row for row in self.client.get("/api/products").get_json()}
            categories = {row["category"]: row["revenue"] for row in self.client.get("/api/categories").get_json()}
            return products, categories
        products, categories = reports()
        self.assertEqual(categories, {"Known category": 50, "Product unavailable": 10})
        self.assertEqual(products["Test product"]["gross_profit"], 10)
        self.assertIsNone(products["Product unavailable"]["profit_margin_pct"])
        self.assertEqual(self.client.post(f"/data/categories/{category}/delete",
                                          data={"_csrf_token": "test"}).status_code, 302)
        self.assertEqual(reports()[1], {"Category unavailable": 50, "Product unavailable": 10})
        self.assertEqual(self.client.post(f"/data/products/{product}/delete",
                                          data={"_csrf_token": "test"}).status_code, 302)
        products, categories = reports()
        self.assertEqual(categories, {"Product unavailable": 60})
        self.assertEqual(products["Product unavailable"]["revenue"], 60)
        self.assertIsNone(products["Product unavailable"]["gross_profit"])
        self.assertIsNone(products["Product unavailable"]["profit_margin_pct"])
        self.assertEqual(self.signed_in(2).get("/api/products").get_json(), [])

    def test_financial_history_cannot_be_deleted(self):
        order = self.order()
        self.refund(order, "10")
        refund_id = query_one("SELECT refund_id FROM refunds")["refund_id"]
        token = {"_csrf_token": "test"}
        result = self.client.post(f"/data/refunds/{refund_id}/delete", data=token, follow_redirects=True)
        self.assertIn(b"Recorded refunds are retained", result.data)
        self.assertEqual(self.signed_in(2).post(f"/data/refunds/{refund_id}/delete", data=token).status_code, 404)
        result = self.client.post(f"/data/orders/{order}/delete", data=token, follow_redirects=True)
        self.assertIn(b"because it has recorded refunds", result.data)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM refunds")["n"], 1)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM orders")["n"], 1)
        unrelated = self.order()
        self.assertEqual(self.client.post(f"/data/orders/{unrelated}/delete", data=token).status_code, 302)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM orders")["n"], 1)

    def test_refund_creation_and_order_deletion_serialize(self):
        order = self.order()
        barrier = Barrier(2)

        def submit(path, fields):
            client = self.signed_in(1)
            barrier.wait(timeout=10)
            return client.post(path, data={"_csrf_token": "test", **fields}).status_code

        with ThreadPoolExecutor(2) as pool:
            refund = pool.submit(submit, "/data/refunds",
                                 {"order_id": order, "refund_date": "2025-02-06", "amount": "10"})
            delete = pool.submit(submit, f"/data/orders/{order}/delete", {})
            self.assertEqual((refund.result(), delete.result()), (302, 302))
        counts = query_one("SELECT (SELECT COUNT(*) FROM orders) AS orders, "
                           "(SELECT COUNT(*) FROM refunds) AS refunds")
        self.assertIn((counts["orders"], counts["refunds"]), ((0, 0), (1, 1)))
