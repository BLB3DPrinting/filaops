"""Packaging used when a sales order ships.

A box belongs to the order, not to each product in it: several units share one,
and so can several products. So each shipping-stage component is added up over
the whole order and rounded up once.

What one unit uses comes from the production order's own rows when the sale has
one, else from the product's active routing (PACK/SHIP/LABEL steps), plus any
shipping-stage BOM line for a component the routing doesn't have. Units sold
from stock count the same as units made for the order. Whatever the order has
already used is taken off, so nothing is charged twice.
"""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Dict, Iterable, List, NamedTuple, Optional

from sqlalchemy.orm import Session

from app.logging_config import get_logger
from app.models.bom import BOM, BOMLine
from app.models.inventory import InventoryTransaction
from app.models.manufacturing import Routing, RoutingOperation, RoutingOperationMaterial
from app.models.product import Product
from app.models.production_order import ProductionOrder, ProductionOrderOperationMaterial
from app.models.sales_order import SalesOrder
from app.services.counted_units import exact_share, whole_pieces
from app.services.operation_material_mapping import load_operation_type_stage_map, resolve_consume_stages
from app.services.production_order_quantity_change import (
    required_quantity_for_routing_material,
    round_up_counted_units,
)
from app.services.uom_service import UOMConversionError

logger = get_logger(__name__)

STAGE = "shipping"
_STORED = Decimal("0.000001")
_RECORDED = Decimal("0.0001")  # InventoryTransaction.quantity is Numeric(18, 4)


class Use(NamedTuple):
    """How much of a component some units of one product need."""
    component_id: int
    unit: Optional[str]
    quantity: Fraction
    from_bom: bool = False


def is_shipping_step(operation, type_map: Dict[str, List[str]]) -> bool:
    """Whether an operation's materials are used when the order ships."""
    return operation is not None and STAGE in resolve_consume_stages(
        type_map, getattr(operation, "operation_type", None), operation.operation_code
    )


def _template_use(rom: RoutingOperationMaterial, component_id: int, units: Fraction) -> Use:
    scrap = 1 + Fraction(Decimal(str(rom.scrap_factor or 0))) / 100
    each = exact_share(rom.quantity or 0, rom.unit)
    return Use(component_id, rom.unit, each * (units if rom.quantity_per == "unit" else 1) * scrap)


def _still_says(rom: Optional[RoutingOperationMaterial], row: ProductionOrderOperationMaterial, ordered: Decimal) -> bool:
    """Whether the routing line still gives what the order was created with.

    The order keeps its own figure; an edit to the routing is for later orders.
    The second figure is what an order created before shares were read as 1/n has.
    """
    if rom is None or (rom.unit or "").upper() != (row.unit or "").upper():
        return False
    if rom.updated_at and row.created_at and rom.updated_at > row.created_at:
        return False  # 1/6 and 1/12 both ask for one box for six units, so the figure alone can't tell
    planned = Decimal(str(row.quantity_required or 0)).quantize(_STORED)
    return planned in {
        Decimal(required_quantity_for_routing_material(rom, ordered)).quantize(_STORED),
        round_up_counted_units(rom.calculate_required_quantity(ordered), rom.unit).quantize(_STORED),
    }


def _uses_from_orders(rows: List[ProductionOrderOperationMaterial], units: Fraction) -> List[Use]:
    """From the sale's own production orders, each speaking for its part of the units.

    An order that makes only some of them speaks for the rest too. A quantity
    per batch or per order counts once however many orders the sale is split into.
    """
    ordered = {
        row.operation.production_order_id: Fraction(Decimal(str(row.operation.production_order.quantity_ordered or 0)))
        for row in rows
    }
    total = sum(ordered.values())
    uses, counted_once = [], set()
    for row in rows:
        made = ordered[row.operation.production_order_id]
        part = units * made / total if total else units
        rom = row.routing_material
        if _still_says(rom, row, row.operation.production_order.quantity_ordered or 0):
            if rom.quantity_per != "unit":
                if (rom.id, row.component_id) in counted_once:
                    continue
                counted_once.add((rom.id, row.component_id))
            uses.append(_template_use(rom, row.component_id, part))
        else:
            required = Fraction(Decimal(str(row.quantity_required or 0)))
            uses.append(Use(row.component_id, row.unit, required / made * part if made else required))
    return uses


def _uses_from_routing(db: Session, product_id: int, units: Fraction, type_map) -> List[Use]:
    routing = db.query(Routing).filter(Routing.product_id == product_id, Routing.is_active.is_(True)).first()
    if routing is None:
        return []
    steps = db.query(RoutingOperation).filter(
        RoutingOperation.routing_id == routing.id, RoutingOperation.is_active.is_(True)
    ).order_by(RoutingOperation.sequence)
    return [
        _template_use(rom, rom.component_id, units)
        for step in steps if is_shipping_step(step, type_map)
        for rom in step.materials if not rom.is_cost_only
    ]


def _uses_from_bom(db: Session, product_id: int, units: Fraction, covered: Iterable[int]) -> List[Use]:
    bom = db.query(BOM).filter(BOM.product_id == product_id, BOM.active.is_(True)).first()
    if bom is None:
        return []
    lines = db.query(BOMLine).filter(BOMLine.bom_id == bom.id, BOMLine.consume_stage == STAGE).all()
    return [
        Use(line.component_id, line.unit, exact_share(line.quantity or 0, line.unit) * units, from_bom=True)
        for line in lines if not line.is_cost_only and line.component_id not in covered
    ]


def _units_by_product(sales_order: SalesOrder) -> Dict[int, Fraction]:
    units: Dict[int, Fraction] = defaultdict(Fraction)
    if sales_order.lines:
        for line in sales_order.lines:
            if line.product_id:
                units[line.product_id] += Fraction(Decimal(str(line.quantity or 0)))
    elif sales_order.product_id:
        units[sales_order.product_id] = Fraction(Decimal(str(sales_order.quantity or 1)))
    return units


def _in_stock_unit(db: Session, use: Use, component: Product, order_number: str) -> Fraction:
    """A use in the component's stock unit. Raises UOMConversionError."""
    from app.services.inventory_service import convert_and_generate_notes

    stock = (component.unit or "EA").upper().strip()
    unit = (use.unit or stock).upper().strip()
    if unit == stock:
        return use.quantity
    amount = Decimal(use.quantity.numerator) / Decimal(use.quantity.denominator)
    converted, _ = convert_and_generate_notes(
        db=db, bom_qty=amount, line_unit=unit, component_unit=stock, component_name=component.name,
        component_sku=component.sku, reference_prefix="Shipping materials for SO#", reference_code=order_number,
    )
    return Fraction(Decimal(str(converted)))


def _already_used(db: Session, sales_order: SalesOrder, rows: List[ProductionOrderOperationMaterial]) -> Dict[int, Fraction]:
    """What this order has used so far: on the sale itself, and at a pack step of its production orders."""
    linked = [r.inventory_transaction_id for r in rows if r.status == "consumed" and r.inventory_transaction_id]
    used: Dict[int, Fraction] = defaultdict(Fraction)
    txns = db.query(InventoryTransaction).filter(
        # A use the shelf can't cover is held for approval as a negative_adjustment. It still happened.
        InventoryTransaction.transaction_type.in_(("consumption", "negative_adjustment")),
        InventoryTransaction.voided_by.is_(None),
        InventoryTransaction.id.in_(linked)
        | ((InventoryTransaction.reference_type == "sales_order") & (InventoryTransaction.reference_id == sales_order.id)),
    )
    for txn in txns:
        used[txn.product_id] += abs(Fraction(Decimal(str(txn.quantity))))
    return used


def consume_for_shipment(
    db: Session, sales_order: SalesOrder, created_by: Optional[str] = None
) -> List[InventoryTransaction]:
    """Use the order's packaging. Safe to call twice: the second call finds it already used.

    Raises MaterialConsumptionError when packaging was reserved for a product
    and nothing says how much of it the order uses.
    """
    from app.services import inventory_service as inventory

    type_map = load_operation_type_stage_map(db)
    location = inventory.get_or_create_default_location(db)
    all_rows: List[ProductionOrderOperationMaterial] = []
    pending: List[ProductionOrderOperationMaterial] = []
    need: Dict[int, Fraction] = defaultdict(Fraction)
    components: Dict[int, Product] = {}

    for product_id, units in _units_by_product(sales_order).items():
        orders = db.query(ProductionOrder).filter(
            ProductionOrder.sales_order_id == sales_order.id, ProductionOrder.product_id == product_id
        ).order_by(ProductionOrder.id).all()
        rows, live, reserved = [], [], set()
        for po in orders:
            po_rows = [r for r in inventory._get_all_op_material_rows(db, po.id) if is_shipping_step(r.operation, type_map)]
            rows += po_rows
            if po.status not in ("cancelled", "scrapped"):
                live += po_rows
            stage_ids = inventory._get_stage_component_ids(db, po, STAGE, type_map)
            net = inventory._get_net_reserved_by_component(db, po.id)
            reserved |= {c for c, quantity in net.items() if quantity > 0 and c in stage_ids}
            inventory.release_production_reservations(db, po, created_by, component_ids=stage_ids)
        all_rows += rows

        pending += [row for row in live if row.status != "consumed"]
        uses = _uses_from_orders(live, units) if live else _uses_from_routing(db, product_id, units, type_map)
        uses += _uses_from_bom(db, product_id, units, {u.component_id for u in uses})
        if reserved and not uses:
            raise inventory.MaterialConsumptionError(
                f"No shipping-stage material was consumed for product {product_id} on SO "
                f"{sales_order.order_number} despite an existing reservation.",
                product_id=product_id, stage=STAGE,
            )
        for use in uses:
            component = components.get(use.component_id) or db.get(Product, use.component_id)
            if component is None:
                logger.error("Shipping material %s not found for SO %s, skipping", use.component_id, sales_order.order_number)
                continue
            try:
                amount = _in_stock_unit(db, use, component, sales_order.order_number)
            except UOMConversionError as error:
                if use.from_bom:
                    raise
                logger.error("Shipping material %s on SO %s skipped: %s", component.sku, sales_order.order_number, error)
                continue
            components[component.id] = component
            need[component.id] += amount

    # What each waiting row could give, in stock units. A row whose unit can't be
    # converted is marked and left out; the rest of the order still ships.
    available: Dict[int, Fraction] = {}
    for row in pending:
        component = components.get(row.component_id) or db.get(Product, row.component_id)
        if component is None:
            continue
        planned = Use(row.component_id, row.unit, Fraction(Decimal(str(row.quantity_required or 0))))
        try:
            available[row.id] = _in_stock_unit(db, planned, component, sales_order.order_number)
        except UOMConversionError as error:
            logger.error("Packaging row %s on SO %s skipped: %s", row.id, sales_order.order_number, error)
            row.status, row.updated_at = "error", datetime.now(timezone.utc)

    used = _already_used(db, sales_order, all_rows)
    transactions = []
    for component_id, quantity in need.items():
        component = components[component_id]
        left = max(_as_recorded(whole_pieces(quantity, component.unit)) - used[component_id], Fraction(0))
        # The production orders' own rows first, so each keeps its transaction.
        for row in pending:
            if row.component_id != component_id or row.id not in available:
                continue
            take = min(left, _as_recorded(available[row.id]))
            if take <= 0:
                # Another product's box covers it: settled, with nothing taken.
                row.status, row.quantity_consumed = "consumed", Decimal("0")
                row.consumed_at = row.updated_at = datetime.now(timezone.utc)
                continue
            txn = inventory.consume_operation_material(
                db=db, material=row, production_order=row.operation.production_order, created_by=created_by,
                # In the row's unit and not rounded: 0.0000005 kg is already 0.0005 g, enough to be recorded.
                quantity=_decimal(Fraction(Decimal(str(row.quantity_required))) * take / available[row.id]),
            )
            if txn:
                transactions.append(txn)
                left -= take
        if left <= 0:
            continue
        amount = _decimal(left).quantize(_RECORDED)
        transactions.append(inventory.create_inventory_transaction(
            db=db, product_id=component_id, location_id=location.id, transaction_type="consumption",
            quantity=amount, reference_type="sales_order", reference_id=sales_order.id,
            notes=f"Shipping materials for SO#{sales_order.order_number}: {amount.normalize():f} "
                  f"{(component.unit or 'EA').upper()} of {component.name}",
            cost_per_unit=inventory.get_effective_cost_per_inventory_unit(component), created_by=created_by,
        ))
    return transactions


def _decimal(value: Fraction) -> Decimal:
    return Decimal(value.numerator) / Decimal(value.denominator)


def _as_recorded(quantity) -> Fraction:
    """A quantity as an inventory transaction records it.

    What is needed is compared with what was recorded. At different precision
    a sliver is always left, and every later call would post it.
    """
    return Fraction(_decimal(Fraction(quantity)).quantize(_RECORDED, rounding=ROUND_HALF_UP))
