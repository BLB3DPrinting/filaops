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
    assert txn.quantity == Decimal("-0.8335")


@pytest.mark.parametrize("made", [False, True])
@pytest.mark.parametrize("unit, each", [("G", "0.166633"), ("KG", "0.000167")])
def test_a_second_call_takes_no_sliver_of_a_measured_material(db, shop, make_product, unit, each, made):
    """0.166633 g is recorded as 0.1666. The 0.000033 left over is not a second use."""
    tape = make_product(item_type="supply", unit="G", average_cost=Decimal("0.01"))
    shop.stock(tape, 100)
    item = shop.product(each, component_id=tape.id, unit=unit)
    so = shop.sale((item, 7))
    if made:
        shop.make(item, 7, so)
    seen = []
    for _ in range(3):
        inventory_service.consume_shipping_materials(db, so)
        db.flush()
        db.expire_all()
        seen.append([t.quantity for t in db.query(InventoryTransaction).filter(
            InventoryTransaction.product_id == tape.id, InventoryTransaction.transaction_type == "consumption")])
    assert len(seen[0]) == 1 and seen[0][0] and seen[0] == seen[1] == seen[2]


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
    assert [exact_share(x, "EA") for x in ("0.17", "0.3", "2")] == [Decimal("0.17"), Decimal("0.3"), 2]
    assert whole_pieces(exact_share("0.17", "EA") * 6, "EA") == 2 and whole_pieces(exact_share("0.333", "ea") * 3, "ea") == 1
    assert exact_share("0.1667", "G") == Decimal("0.1667") and exact_share("0.499", "KG") == Decimal("0.499")


def _pack_line(db, item):
    return db.query(RoutingOperationMaterial).join(RoutingOperation).join(Routing).filter(Routing.product_id == item.id).one()


@pytest.mark.parametrize("edit", [{"quantity": Decimal("1")}, {"unit": "BOX"}, {"scrap_factor": Decimal("50")}])
def test_editing_the_routing_does_not_change_an_order_already_made(db, shop, edit):
    item = shop.product()
    so = shop.sale((item, 12))
    shop.make(item, 12, so)
    for field, value in edit.items():
        setattr(_pack_line(db, item), field, value)
    db.flush()
    shop.ship(so)
    assert shop.boxes() == (2, 0)


def test_an_edit_that_rounds_the_same_does_not_change_an_order_either(db, shop):
    a, b = shop.product(), shop.product()
    so = shop.sale((a, 6), (b, 6))
    shop.make(a, 6, so)
    shop.make(b, 6, so)
    for item in (a, b):
        _pack_line(db, item).quantity = Decimal("0.083333")          # twelve to a box from now on
    db.flush()
    shop.ship(so)
    assert shop.boxes() == (2, 0)


def test_an_order_made_before_the_update_ships_the_right_number(db, shop):
    item = shop.product()
    so = shop.sale((item, 12))
    po = shop.make(item, 12, so)
    next(m for op in po.operations for m in op.materials).quantity_required = Decimal("3")      # 12 x 0.1667, rounded up as it was
    db.flush()
    shop.ship(so)
    assert shop.boxes() == (2, 0)


def test_two_routing_versions_each_speak_for_their_own_units(db, shop):
    item = shop.product()
    so = shop.sale((item, 12))
    shop.make(item, 6, so)
    old = db.query(Routing).filter(Routing.product_id == item.id).one()
    old.is_active, old.product_id = False, None                      # the second version is another routing for the same item
    twin = shop.product()
    db.query(Routing).filter(Routing.product_id == twin.id).one().product_id = item.id
    db.flush()
    shop.make(item, 6, so)
    shop.ship(so)
    assert shop.boxes() == (2, 0)


@pytest.mark.parametrize("status", ["cancelled", "scrapped"])
def test_an_order_that_made_nothing_asks_for_nothing(db, shop, make_product, status):
    """Its replacement was made after the box on the routing changed: only the new box is used."""
    item, bigger = shop.product(), make_product(item_type="packaging", average_cost=Decimal("0.80"))
    shop.stock(bigger, 100)
    so = shop.sale((item, 12))
    shop.make(item, 12, so).status = status
    _pack_line(db, item).component_id = bigger.id
    db.flush()
    db.expire_all()
    shop.make(item, 12, so)
    shop.ship(so)
    assert shop.boxes() == (0, 0)
    assert db.query(Inventory).filter(Inventory.product_id == bigger.id).one().on_hand_quantity == 98


def test_a_step_that_was_turned_off_uses_nothing(db, shop):
    item = shop.product()
    _pack_line(db, item).routing_operation.is_active = False
    db.flush()
    shop.ship(shop.sale((item, 6)))
    assert shop.boxes() == (0, 0)


def test_a_unit_that_cannot_be_converted_is_skipped_and_the_order_ships(shop):
    bad, good = shop.product(unit="G"), shop.product()
    shop.ship(shop.sale((bad, 6)))
    assert shop.boxes() == (0, 0)
    shop.ship(shop.sale((bad, 6), (good, 6)))
    assert shop.boxes() == (1, 0)


@pytest.mark.parametrize("beside_a_good_one", [True, False])
def test_a_made_to_order_unit_that_cannot_be_converted_is_marked_and_the_order_ships(db, shop, beside_a_good_one):
    bad, good = shop.product(unit="G"), shop.product()
    so = shop.sale(*[(bad, 6), (good, 6)][:1 + beside_a_good_one])
    po = shop.make(bad, 6, so)
    if beside_a_good_one:
        shop.make(good, 6, so)
    shop.ship(so)
    assert shop.boxes()[0] == (1 if beside_a_good_one else 0)
    assert [m.status for op in po.operations for m in op.materials] == ["error"]


def test_a_second_call_leaves_other_orders_reservations_alone(db, shop):
    item = shop.product()
    so, other = shop.sale((item, 12)), shop.sale((item, 30))
    shop.make(item, 12, so)
    shop.make(item, 30, other)
    assert shop.boxes() == (0, 7)
    for _ in range(2):
        inventory_service.consume_shipping_materials(db, so)
        db.flush()
        assert shop.boxes() == (2, 5)
