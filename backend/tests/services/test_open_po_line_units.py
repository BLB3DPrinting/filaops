"""
What an open purchase order still has to deliver, in the item's stock unit.

A purchase order line's quantities are in the unit it was ordered in: 5 KG of
filament is stored as 5. Stock and demand are in the stock unit (G). Every
reader that nets open purchase orders against stock converts the line first,
so 5 KG on order counts as 5000 G, not 5 G. A pair the unit table cannot
convert (a BOX on an item stocked by the each) is counted as it is written,
which is how receiving books it today.
"""
import uuid
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.models.purchase_order import PurchaseOrder, PurchaseOrderLine
from app.services import blocking_issues, item_demand, operation_blocking
from app.services.line_units import open_po_quantity_in_stock_unit
from app.services.mrp import MRPService
from app.services.supply_netting import get_projected_available, get_projected_available_bulk


def _order(db, vendor, product, quantity, unit, received=D("0"), status="ordered"):
    po = PurchaseOrder(
        po_number=f"PO-UNIT-{uuid.uuid4().hex[:8]}",
        vendor_id=vendor.id,
        status=status,
        created_by="1",
        expected_date=date.today() + timedelta(days=3),
    )
    db.add(po)
    db.flush()
    db.add(PurchaseOrderLine(
        purchase_order_id=po.id,
        product_id=product.id,
        line_number=1,
        quantity_ordered=quantity,
        quantity_received=received,
        purchase_unit=unit,
        unit_cost=D("20.00"),
        line_total=quantity * D("20.00"),
    ))
    db.flush()
    return po


@pytest.fixture
def petg(make_product):
    return make_product(item_type="supply", unit="G", purchase_uom="KG", purchase_factor=D("1000"))


@pytest.fixture
def screw(make_product):
    return make_product(item_type="supply", unit="EA", purchase_uom="EA")


class TestTheHelper:
    def test_kg_into_grams(self, db):
        assert open_po_quantity_in_stock_unit(db, D("5"), "KG", "G") == D("5000")

    def test_the_stock_unit_is_unchanged(self, db):
        assert open_po_quantity_in_stock_unit(db, D("5"), "G", "G") == D("5")

    def test_no_line_unit_is_taken_as_the_stock_unit(self, db):
        assert open_po_quantity_in_stock_unit(db, D("5"), None, "G") == D("5")

    def test_a_pair_the_table_cannot_convert_is_kept(self, db):
        assert open_po_quantity_in_stock_unit(db, D("2"), "BOX", "EA") == D("2")


class TestSupplyNetting:
    def test_five_kg_on_order_is_5000_grams(self, db, petg, make_vendor):
        _order(db, make_vendor(), petg, D("5"), "KG")
        assert get_projected_available(db, petg.id).incoming_qty == D("5000")

    def test_only_the_part_still_to_come(self, db, petg, make_vendor):
        _order(db, make_vendor(), petg, D("5"), "KG", received=D("2"))
        assert get_projected_available(db, petg.id).incoming_qty == D("3000")

    def test_bulk_matches(self, db, petg, screw, make_vendor):
        vendor = make_vendor()
        _order(db, vendor, petg, D("5"), "KG")
        _order(db, vendor, screw, D("2"), "BOX")
        result = get_projected_available_bulk(db, [petg.id, screw.id])
        assert result[petg.id].incoming_qty == D("5000")
        assert result[screw.id].incoming_qty == D("2")


class TestItemDemand:
    def test_incoming_is_in_grams(self, db, petg, make_vendor):
        _order(db, make_vendor(), petg, D("5"), "KG")
        incoming = item_demand.get_incoming_supply(db, petg.id)
        assert [D(str(row.quantity)) for row in incoming] == [D("5000")]


class TestPendingPurchaseOrders:
    @pytest.mark.parametrize("module", [blocking_issues, operation_blocking])
    def test_remaining_is_in_grams(self, db, petg, make_vendor, module):
        _order(db, make_vendor(), petg, D("5"), "KG")
        assert [remaining for _, remaining in module.get_pending_purchase_orders(db, petg.id)] == [D("5000")]


class TestMrp:
    def test_incoming_supply_is_in_grams(self, db, petg, make_vendor):
        vendor = make_vendor()
        _order(db, vendor, petg, D("5"), "KG")
        _order(db, vendor, petg, D("500"), "G")
        assert MRPService(db)._get_incoming_supply([petg.id])[petg.id] == D("5500")

    def test_supplies_on_the_timeline_are_in_grams(self, db, petg, make_vendor):
        _order(db, make_vendor(), petg, D("5"), "KG")
        supplies = MRPService(db)._get_product_supplies(petg.id, date.today() + timedelta(days=30))
        assert [D(str(row["quantity"])) for row in supplies if row["source_type"] == "purchase_order"] == [D("5000")]
