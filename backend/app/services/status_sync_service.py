"""
Status Sync Service - Auto-update parent entities when children complete

This module handles automatic status transitions:
- SalesOrder status updates when all ProductionOrders complete
- Fulfillment status updates when production is ready
- Sales order line allocated_quantity updates when production completes

Triggered by production_orders.py when a PO is completed.
"""
from decimal import Decimal
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.sales_order import SalesOrder, SalesOrderLine
from app.models.production_order import ProductionOrder
from app.logging_config import get_logger

logger = get_logger(__name__)

COMPLETED_STATUSES = ("complete", "completed", "closed")


def lock_sale_before_receipt(db: Session, sales_order_id: int | None) -> None:
    """Match shipping's lock order before taking any receipt journal locks.

    The transaction keeps the row lock through posting. Status sync then
    refreshes the sale, including when invoked without an inventory posting.
    """
    if sales_order_id:
        db.query(SalesOrder.id).filter(
            SalesOrder.id == sales_order_id
        ).with_for_update(of=SalesOrder).first()


def production_ready_to_ship(
    db: Session, sales_order: SalesOrder, current: ProductionOrder
) -> bool:
    """Check each linked order under the parent sales order lock.

    The caller may not have flushed the current order yet. An overrun on one
    order cannot cover another's shortage. Only sales close-short can accept it.
    """
    if (
        sales_order.status not in ("pending", "confirmed", "in_production")
        or current.status not in COMPLETED_STATUSES
        or current.quantity_completed < current.quantity_ordered
    ):
        return False

    blocking_sibling = db.query(ProductionOrder.id).filter(
        ProductionOrder.sales_order_id == sales_order.id,
        ProductionOrder.id != current.id,
        or_(
            ProductionOrder.status.notin_(COMPLETED_STATUSES),
            ProductionOrder.quantity_completed < ProductionOrder.quantity_ordered,
        ),
    ).first()
    return blocking_sibling is None


def sync_on_production_complete(db: Session, production_order: ProductionOrder) -> bool:
    """
    Called when a production order is completed.
    Updates parent SalesOrder if ALL production orders for it are filled.
    Also updates allocated_quantity on the linked sales order line.

    Args:
        db: Database session
        production_order: The just-completed production order

    Returns:
        True if SalesOrder was updated, False otherwise
    """
    if not production_order.sales_order_id:
        return False

    sales_order = db.query(SalesOrder).filter(
        SalesOrder.id == production_order.sales_order_id
    ).with_for_update(of=SalesOrder).populate_existing().first()

    if not sales_order:
        logger.warning(
            f"Production order {production_order.code} references non-existent "
            f"sales order {production_order.sales_order_id}"
        )
        return False

    updated = False

    # Update allocated_quantity on the linked sales order line (if any)
    # This reflects that production has created inventory ready to ship
    if production_order.sales_order_line_id:
        line = db.query(SalesOrderLine).filter(
            SalesOrderLine.id == production_order.sales_order_line_id
        ).first()
        if line:
            # Sum all completed quantities from production orders for this line
            completed_qty = db.query(
                func.coalesce(func.sum(ProductionOrder.quantity_completed), 0)
            ).filter(
                ProductionOrder.sales_order_line_id == line.id,
                ProductionOrder.status.in_(COMPLETED_STATUSES)
            ).scalar()

            old_allocated = float(line.allocated_quantity or 0)
            new_allocated = float(completed_qty or 0)

            if new_allocated != old_allocated:
                line.allocated_quantity = Decimal(str(new_allocated))
                logger.info(
                    f"Updated SO line {line.id} allocated_quantity: {old_allocated} -> {new_allocated} "
                    f"(from production order {production_order.code})"
                )
                updated = True

    if not production_ready_to_ship(db, sales_order, production_order):
        return updated

    # Update fulfillment_status if pending
    if sales_order.fulfillment_status == "pending":
        sales_order.fulfillment_status = "ready"
        logger.info(
            f"Auto-updated {sales_order.order_number} fulfillment_status to 'ready' "
            "(all production orders filled)"
        )

    old_status = sales_order.status
    sales_order.status = "ready_to_ship"
    logger.info(
        f"Auto-updated {sales_order.order_number} status from '{old_status}' to 'ready_to_ship' "
        "(all production orders filled)"
    )
    return True


def check_sales_order_production_status(db: Session, sales_order_id: int) -> dict:
    """
    Check the production status for a sales order.

    Args:
        db: Database session
        sales_order_id: ID of the sales order

    Returns:
        Dict with production status info
    """
    production_orders = db.query(ProductionOrder).filter(
        ProductionOrder.sales_order_id == sales_order_id
    ).all()

    if not production_orders:
        return {
            "has_production_orders": False,
            "total": 0,
            "completed": 0,
            "in_progress": 0,
            "pending": 0,
            "all_complete": False,
        }

    # Note: production orders use "complete" (not "completed")
    completed = sum(1 for po in production_orders if po.status in COMPLETED_STATUSES)
    in_progress = sum(1 for po in production_orders if po.status in ("in_progress", "short"))
    pending = sum(1 for po in production_orders if po.status in ("pending", "scheduled", "draft", "released"))

    return {
        "has_production_orders": True,
        "total": len(production_orders),
        "completed": completed,
        "in_progress": in_progress,
        "pending": pending,
        "all_complete": completed == len(production_orders),
    }
