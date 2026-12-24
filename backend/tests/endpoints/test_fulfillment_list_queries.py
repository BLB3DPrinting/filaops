"""The fulfillment list runs a fixed number of queries and covers every order (#849)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import event

from app.db.session import engine
from app.models.inventory import Inventory
from app.models.quote import Quote
from app.models.sales_order import SalesOrderLine
from app.services.inventory_service import get_or_create_default_location

ORDERS = "/api/v1/sales-orders"


@pytest.fixture
def order_with_lines(db, make_product, make_sales_order):
    """A ready_to_ship order: one product with stock, one line per quantity."""
    count = [0]

    def _factory(*quantities, status="ready_to_ship", stock=True):
        count[0] += 1
        product = make_product(
            selling_price=Decimal("10.00"), standard_cost=Decimal("4.00")
        )
        if stock:
            db.add(Inventory(
                product_id=product.id,
                location_id=get_or_create_default_location(db).id,
                on_hand_quantity=Decimal("100"),
                allocated_quantity=Decimal("0"),
            ))
        total = sum(quantities)
        stamp = f"{datetime.now(timezone.utc):%H%M%S%f}-{count[0]}"
        quote = Quote(
            user_id=1, quote_number=f"Q-{stamp}", quantity=total,
            material_type="PLA", file_format=".stl", file_size_bytes=1,
            total_price=Decimal("10.00"), status="approved", product_id=product.id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        db.add(quote)
        db.flush()
        order = make_sales_order(
            product_id=product.id, quantity=total, status=status, quote_id=quote.id,
            shipping_address_line1="1 Ship Way", shipping_city="Portland",
            shipping_state="OR", shipping_zip="97201",
        )
        db.add_all([
            SalesOrderLine(
                sales_order_id=order.id, product_id=product.id, quantity=qty,
                unit_price=Decimal("10.00"), total=Decimal("10.00") * qty,
            )
            for qty in quantities
        ])
        db.flush()
        db.refresh(order)
        return order

    return _factory


class TestFulfillmentListQueries:
    def count(self, client, db):
        statements = []

        def listen(conn, cursor, statement, *args):
            statements.append(statement)

        db.flush()
        db.expire_all()
        event.listen(engine, "before_cursor_execute", listen)
        try:
            resp = client.get(
                ORDERS, params={"include_fulfillment": True, "limit": 100}
            )
        finally:
            event.remove(engine, "before_cursor_execute", listen)
        assert resp.status_code == 200, resp.text
        return len(statements)

    def test_query_count_does_not_scale_with_order_count(
        self, client, db, order_with_lines
    ):
        order_with_lines(1, 2)
        few = self.count(client, db)
        for _ in range(8):
            order_with_lines(1, 2)
        assert self.count(client, db) == few

    def test_blocked_order_keeps_its_estimated_date(
        self, client, db, order_with_lines, make_vendor, make_purchase_order
    ):
        from app.models.purchase_order import PurchaseOrderLine

        order = order_with_lines(5, status="confirmed", stock=False)
        for number, (status, day) in enumerate(
            [("ordered", 10), ("ordered", 20), ("received", 30)], start=1
        ):
            po = make_purchase_order(
                vendor_id=make_vendor().id, status=status,
                expected_date=date(2027, 1, day),
            )
            db.add(PurchaseOrderLine(
                purchase_order_id=po.id, line_number=number,
                product_id=order.product_id, quantity_ordered=5,
                unit_cost=Decimal("1"), line_total=Decimal("5"),
            ))
        db.flush()
        resp = client.get(ORDERS, params={"include_fulfillment": True, "limit": 100})
        [row] = [o for o in resp.json() if o["id"] == order.id]
        assert row["fulfillment"]["state"] == "blocked"
        assert row["fulfillment"]["estimated_complete_date"] == "2027-01-20"

    def test_filter_reaches_orders_past_the_first_hundred(
        self, client, db, order_with_lines, make_product, make_sales_order
    ):
        old = order_with_lines(1, status="confirmed")
        old.lines[0].allocated_quantity = Decimal("1")
        old.created_at = datetime(2020, 1, 1)
        product = make_product()
        for _ in range(100):
            make_sales_order(product_id=product.id, status="confirmed")
        db.flush()
        resp = client.get(
            ORDERS, params={"fulfillment_state": "ready_to_ship", "limit": 100}
        )
        assert old.id in [o["id"] for o in resp.json()]
