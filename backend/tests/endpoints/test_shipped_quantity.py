"""Every ship path writes SalesOrderLine.shipped_quantity (#911)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.api.v1.endpoints.admin import fulfillment_shipping
from app.models.inventory import Inventory
from app.models.quote import Quote
from app.models.sales_order import SalesOrderLine
from app.services.inventory_service import get_or_create_default_location

SHIP = "/api/v1/admin/fulfillment"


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


@pytest.fixture
def label(monkeypatch):
    """Buying a label succeeds without calling the carrier."""
    result = SimpleNamespace(
        success=True, error=None, tracking_number="T1", carrier="USPS",
        rate=Decimal("8.00"), label_url="https://example.com/label",
    )
    monkeypatch.setattr(
        fulfillment_shipping.shipping_service, "buy_label", lambda **kw: result
    )


def shipped(db, order):
    db.expire_all()
    lines = sorted(order.lines, key=lambda line: line.id)
    return [int(line.shipped_quantity or 0) for line in lines]


class TestShippedQuantity:
    def test_mark_shipped(self, client, db, order_with_lines):
        order = order_with_lines(2, 3)
        resp = client.post(
            f"{SHIP}/ship/{order.id}/mark-shipped",
            json={"tracking_number": "T1", "carrier": "UPS"},
        )
        assert resp.status_code == 200, resp.text
        assert shipped(db, order) == [2, 3]

    def test_buy_label(self, client, db, order_with_lines, label):
        order = order_with_lines(2, 3)
        resp = client.post(
            f"{SHIP}/ship/{order.id}/buy-label?rate_id=r&shipment_id=s"
        )
        assert resp.status_code == 200, resp.text
        assert shipped(db, order) == [2, 3]

    def test_ship_from_stock(self, client, db, order_with_lines, label):
        order = order_with_lines(2, 3)
        resp = client.post(
            f"{SHIP}/ship-from-stock/{order.id}/ship",
            json={"rate_id": "r", "shipment_id": "s"},
        )
        assert resp.status_code == 200, resp.text
        assert shipped(db, order) == [2, 3]

    def test_consolidated_label(self, client, db, order_with_lines, label):
        first, second = order_with_lines(2, 3), order_with_lines(4)
        resp = client.post(
            f"{SHIP}/ship/consolidate/buy-label",
            params={"rate_id": "r", "shipment_id": "s"},
            json=[first.id, second.id],
        )
        assert resp.status_code == 200, resp.text
        assert shipped(db, first) == [2, 3]
        assert shipped(db, second) == [4]

    def test_never_passes_the_ordered_quantity(self, db, order_with_lines):
        from app.services.transaction_service import record_shipped_quantity

        order = order_with_lines(2, 3)
        product_id = order.lines[0].product_id
        record_shipped_quantity(order, product_id, Decimal("4"))
        db.flush()
        assert shipped(db, order) == [2, 2]
        record_shipped_quantity(order, product_id, Decimal("9"))
        db.flush()
        assert shipped(db, order) == [2, 3]
