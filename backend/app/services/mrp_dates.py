"""
MRP planned-order dates: demand due dates and the lead-time chain.

Used by ``services.mrp``. Kept in its own module so ``mrp.py`` stays under
the backend file-size limit (DEBT-1).

DUE DATE
--------
A planned order is due on the earliest *dated* demand behind its shortage:
a production order's ``due_date`` or a sales order's
``estimated_completion_date``. Demand without a date does not count, even
though MRP passes ``today`` (or the horizon) as the explosion date for it.
When no demand behind a shortage is dated, the order falls back to
``today + DEFAULT_DUE_OFFSET_DAYS``, exactly as before.

The start date is the due date minus the lead time. A start date before
today is clamped to today and the due date moved out to keep the full lead
time, exactly as before.

LEAD TIME
---------
First positive value wins:

1. ``product.lead_time_days``
2. the preferred vendor's ``lead_time_days``, for bought items only
3. ``DEFAULT_LEAD_TIME_DAYS``

Zero and ``None`` both mean "not set", matching the old ``or 7``.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, Iterable, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.vendor import Vendor

DEFAULT_LEAD_TIME_DAYS = 7
DEFAULT_DUE_OFFSET_DAYS = 14

LEAD_TIME_SOURCE_PRODUCT = "product"
LEAD_TIME_SOURCE_VENDOR = "vendor"
LEAD_TIME_SOURCE_DEFAULT = "default"


def _positive(value) -> Optional[int]:
    if value is None:
        return None
    value = int(value)
    return value if value > 0 else None


def preferred_vendor_lead_times(
    db: Session, products: Iterable
) -> Dict[int, Optional[int]]:
    """Vendor id -> lead_time_days for the products' preferred vendors.

    One query for the whole batch.
    """
    vendor_ids = {
        p.preferred_vendor_id for p in products
        if getattr(p, "preferred_vendor_id", None)
    }
    if not vendor_ids:
        return {}
    rows = db.query(Vendor.id, Vendor.lead_time_days).filter(
        Vendor.id.in_(vendor_ids)
    ).all()
    return {row.id: row.lead_time_days for row in rows}


def resolve_lead_time(
    product,
    *,
    is_made: bool,
    vendor_lead_times: Dict[int, Optional[int]],
) -> Tuple[int, str]:
    """Return ``(lead_time_days, source)`` for a product."""
    days = _positive(product.lead_time_days)
    if days is not None:
        return days, LEAD_TIME_SOURCE_PRODUCT

    if not is_made and product.preferred_vendor_id:
        days = _positive(vendor_lead_times.get(product.preferred_vendor_id))
        if days is not None:
            return days, LEAD_TIME_SOURCE_VENDOR

    return DEFAULT_LEAD_TIME_DAYS, LEAD_TIME_SOURCE_DEFAULT


def earlier(a: Optional[date], b: Optional[date]) -> Optional[date]:
    """The earlier of two optional dates; None means no date."""
    if a is None:
        return b
    if b is None:
        return a
    return min(a, b)


def merge_requirements(all_requirements: Dict, requirements, demand_due_date: Optional[date]) -> None:
    """Add exploded requirements into ``all_requirements``, keyed by product.

    Quantities add up. ``demand_due_date`` keeps the earliest dated demand;
    pass None for demand that has no date of its own.
    """
    for req in requirements:
        existing = all_requirements.get(req.product_id)
        if existing is not None:
            existing.gross_quantity += req.gross_quantity
            existing.demand_due_date = earlier(existing.demand_due_date, demand_due_date)
        else:
            req.demand_due_date = earlier(req.demand_due_date, demand_due_date)
            all_requirements[req.product_id] = req


def planned_order_dates(
    demand_due_date: Optional[date], lead_time: int, today: date
) -> Tuple[date, date]:
    """Return ``(start_date, due_date)`` for a planned order that is not a
    cascaded sub-assembly."""
    if demand_due_date is not None:
        due_date = demand_due_date
    else:
        due_date = today + timedelta(days=DEFAULT_DUE_OFFSET_DAYS)
    start_date = due_date - timedelta(days=lead_time)

    # Don't create orders with start dates in the past; keep the lead time.
    if start_date < today:
        start_date = today
        if due_date < start_date + timedelta(days=lead_time):
            due_date = start_date + timedelta(days=lead_time)

    return start_date, due_date
