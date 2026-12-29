"""A box belongs to the order (#1154).

Six units fit in a box, typed 0.1667 on the pack step the way a person types it.
Everything runs through the real doors: create_production_order, start and
complete each operation, ship_order.
"""
from decimal import Decimal

import pytest

from app.models.accounting import GLAccount, GLJournalEntryLine
from app.models.inventory import Inventory, InventoryTransaction
from app.models.manufacturing import Routing, RoutingOperation, RoutingOperationMaterial
from app.models.sales_order import SalesOrderLine
from app.models.work_center import WorkCenter
from app.services import inventory_service, operation_status
from app.services.counted_units import exact_share, whole_pieces
from app.services.production_order_service import create_production_order
from app.services.sales_order_fulfillment_service import ship_order


@pytest.fixture
def shop(db, make_product, make_sales_order):
    class Shop:
        box = make_product(item_type="packaging", average_cost=Decimal("0.50"))
        place = inventory_service.get_or_create_default_location(db)

        def product(self, share="0.1667", bom=None, step="PACK", **material):
            item = make_product(cost_method="standard", standard_cost=Decimal("1.00"))
            self.stock(item, 100)
            if share is not None:
                routing = Routing(product_id=item.id, code=f"R-{item.sku}")
                center = WorkCenter(code=f"WC-{item.sku}"[:50], name="Bench")
                db.add_all([routing, center])
                db.flush()
                for sequence, code in ((10, "PRINT"), (20, step)):
                    op = RoutingOperation(routing_id=routing.id, work_center_id=center.id, sequence=sequence,
                                          operation_code=code, operation_name=code, run_time_minutes=1)
                    db.add(op)
                    db.flush()
                material = {"component_id": self.box.id, "unit": "EA", **material}
                db.add(RoutingOperationMaterial(routing_operation_id=op.id, quantity=Decimal(share), **material))
            if bom:
                from app.models.bom import BOM, BOMLine
                head = BOM(product_id=item.id, name=f"B-{item.sku}", active=True)
                db.add(head)
                db.flush()
                db.add(BOMLine(bom_id=head.id, component_id=self.box.id, quantity=Decimal(bom), unit="EA",
                               sequence=10, consume_stage="shipping"))
            db.flush()
            return item

        def stock(self, item, quantity):
            db.add(Inventory(product_id=item.id, location_id=self.place.id, on_hand_quantity=Decimal(quantity),
                             allocated_quantity=Decimal("0")))
            db.flush()

        def sale(self, *lines):
            so = make_sales_order(status="ready_to_ship", shipping_address_line1="1 Main St", shipping_city="Huntington")
            for item, quantity in lines:
                db.add(SalesOrderLine(sales_order_id=so.id, product_id=item.id, quantity=Decimal(quantity),
                                      unit_price=Decimal("3"), total=Decimal("3") * quantity))
            db.flush()
            db.refresh(so)
            return so

        def make(self, item, quantity, sale=None, pack=True):
            routing = db.query(Routing).filter(Routing.product_id == item.id).one()
            po = create_production_order(db, product_id=item.id, quantity_ordered=quantity, created_by="t@example.com",
                                         routing_id=routing.id, sales_order_id=sale.id if sale else None)
            po.status = "released"
            db.flush()
            for op in sorted(po.operations, key=lambda o: o.sequence):
                if op.sequence == 20 and not pack:
                    operation_status.skip_operation(db, po.id, op.id, reason="later")
                    continue
                operation_status.start_operation(db, po.id, op.id)
                operation_status.complete_operation(db, po.id, op.id, Decimal(quantity))
            db.flush()
            return po

        def ship(self, so):
            ship_order(db, so.id, user_id=1, user_email="t@example.com")
            db.flush()

        def boxes(self):
            db.expire_all()
            row = db.query(Inventory).filter(Inventory.product_id == self.box.id).one()
            return 100 - row.on_hand_quantity, row.allocated_quantity

    shop = Shop()
    shop.stock(shop.box, 100)
    return shop


@pytest.mark.parametrize("quantity, boxes", [(1, 1), (5, 1), (6, 1), (7, 2), (12, 2), (60, 10)])
def test_sold_from_stock_uses_whole_boxes(shop, quantity, boxes):
    shop.ship(shop.sale((shop.product(), quantity)))
    assert shop.boxes() == (boxes, 0)


@pytest.mark.parametrize("typed", ["0.166667", "0.1667", "0.1666", "0.167"])
def test_however_a_sixth_is_typed(shop, typed):
    shop.ship(shop.sale((shop.product(typed), 12)))
    assert shop.boxes() == (2, 0)


@pytest.mark.parametrize("first, second, boxes", [(6, 6, 2), (3, 3, 1), (1, 6, 2)])
@pytest.mark.parametrize("source", ["routing", "bom", "one of each"])
def test_two_products_share_boxes(shop, first, second, boxes, source):
    routed, on_bom = {"share": "0.1667"}, {"share": None, "bom": "0.1667"}
    a, b = {"routing": (routed, routed), "bom": (on_bom, on_bom), "one of each": (routed, on_bom)}[source]
    shop.ship(shop.sale((shop.product(**a), first), (shop.product(**b), second)))
    assert shop.boxes() == (boxes, 0)


def test_two_lines_of_one_product_are_packed_together(shop):
    item = shop.product()
    shop.ship(shop.sale((item, 3), (item, 3)))
    assert shop.boxes() == (1, 0)


@pytest.mark.parametrize("pack", [True, False])
def test_building_for_stock_uses_and_holds_no_boxes(shop, pack):
    """Completing the pack step used to take boxes for units nobody had bought,
    and closing the order without it left them reserved for good."""
    item = shop.product()
    shop.make(item, 12, pack=pack)
    assert shop.boxes() == (0, 0)
    shop.ship(shop.sale((item, 12)))
    assert shop.boxes() == (2, 0)


@pytest.mark.parametrize("pack", [True, False])
@pytest.mark.parametrize("made", [12, 6])
def test_made_for_the_order_wholly_or_in_part(shop, made, pack):
    item = shop.product()
    so = shop.sale((item, 12))
    shop.make(item, made, so, pack=pack)
    shop.ship(so)
    assert shop.boxes() == (2, 0)


def test_two_made_to_order_products_share_a_box(shop):
    a, b = shop.product(), shop.product()
    so = shop.sale((a, 3), (b, 3))
    shop.make(a, 3, so)
    shop.make(b, 3, so)
    shop.ship(so)
    assert shop.boxes() == (1, 0)


def test_boxes_a_pack_step_took_before_the_update_are_not_taken_again(db, shop):
    item = shop.product()
    so = shop.sale((item, 12))
    po = shop.make(item, 12, so, pack=False)
    row = next(m for op in po.operations for m in op.materials)
    inventory_service.consume_operation_material(db, row, po)                # what completing the step did
    shop.ship(so)
    assert shop.boxes() == (2, 0)


def test_a_second_call_takes_nothing(db, shop):
    so = shop.sale((shop.product(), 7), (shop.product(share=None, bom="0.1667"), 7))
    assert len(inventory_service.consume_shipping_materials(db, so)) == 1
    db.flush()
    assert inventory_service.consume_shipping_materials(db, so) == []
    assert shop.boxes() == (3, 0)


def test_a_box_on_both_the_routing_and_the_bom_counts_once(shop):
    shop.ship(shop.sale((shop.product(bom="0.1667"), 6)))
    assert shop.boxes() == (1, 0)


def test_one_per_batch_is_one_whatever_the_quantity(shop):
    shop.ship(shop.sale((shop.product("1", quantity_per="batch"), 40)))
    assert shop.boxes() == (1, 0)


def test_cost_only_and_production_steps_are_left_alone(shop):
    shop.ship(shop.sale((shop.product(is_cost_only=True), 6), (shop.product(step="ASSEMBLE"), 6)))
    assert shop.boxes() == (0, 0)


def test_measured_materials_are_not_rounded(db, shop, make_product):
    tape = make_product(item_type="supply", unit="G", average_cost=Decimal("0.01"))
    shop.stock(tape, 100)
    shop.ship(shop.sale((shop.product("0.1667", component_id=tape.id, unit="G"), 5)))
    txn = db.query(InventoryTransaction).filter(InventoryTransaction.product_id == tape.id).one()
    assert Decimal("-0.84") < txn.quantity < Decimal("-0.83")


def test_the_books_get_the_boxes(db, shop):
    so = shop.sale((shop.product(), 12))
    shop.ship(so)
    txn = db.query(InventoryTransaction).filter(InventoryTransaction.product_id == shop.box.id).one()
    assert (txn.reference_type, txn.reference_id, txn.quantity) == ("sales_order", so.id, -2)
    lines = db.query(GLAccount.account_code, GLJournalEntryLine.debit_amount, GLJournalEntryLine.credit_amount).join(
        GLJournalEntryLine, GLJournalEntryLine.account_id == GLAccount.id
    ).filter(GLJournalEntryLine.journal_entry_id == txn.journal_entry_id).all()
    assert ("5010", Decimal("1.00"), Decimal("0.00")) in lines and ("1230", Decimal("0.00"), Decimal("1.00")) in lines


@pytest.mark.parametrize("quantity, needs", [(1, 1), (6, 1), (12, 2), (13, 3)])
def test_a_production_order_asks_for_the_boxes_it_will_use(shop, quantity, needs):
    po = shop.make(shop.product(), quantity, pack=False)
    assert [m.quantity_required for op in po.operations for m in op.materials] == [needs]


def test_shares_that_are_not_one_over_n_stay_as_typed():
    assert exact_share("0.17") == Decimal("0.17") and exact_share("0.3") == Decimal("0.3") and exact_share("2") == 2
    assert whole_pieces(exact_share("0.17") * 6, "EA") == 2 and whole_pieces(exact_share("0.333") * 3, "ea") == 1
