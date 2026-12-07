"""
Material type catalog administration: list, create, update, deactivate.

Material types are only created today by the materials CSV import and the
seed scripts. This service gives admins a way to maintain them by hand.

Rules:
- ``code`` is set at creation and never changes: products, colours and
  inventory rows refer to a type by id, but variant metadata, imports and
  integrations refer to it by code.
- Nothing is hard-deleted. Deleting a type deactivates it, because
  products and inventory keep foreign keys to it and its colour links
  cascade on delete.
"""
from __future__ import annotations

from typing import Any, List

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.utils import get_or_404
from app.models.material import MaterialType

# Fields an update may change. ``code`` is deliberately absent.
EDITABLE_FIELDS = (
    "name",
    "base_material",
    "process_type",
    "density",
    "volumetric_flow_limit",
    "nozzle_temp_min",
    "nozzle_temp_max",
    "bed_temp_min",
    "bed_temp_max",
    "requires_enclosure",
    "filament_diameter",
    "base_price_per_kg",
    "price_multiplier",
    "description",
    "strength_rating",
    "is_customer_visible",
    "display_order",
    "active",
)

# Columns that are NOT NULL in the table: an update may not clear them.
_REQUIRED_FIELDS = frozenset(
    {"name", "base_material", "process_type", "density", "filament_diameter", "base_price_per_kg"}
)


def list_material_types(db: Session, include_inactive: bool = True) -> List[MaterialType]:
    query = db.query(MaterialType)
    if not include_inactive:
        query = query.filter(MaterialType.active.is_(True))
    return query.order_by(MaterialType.display_order, MaterialType.name).all()


def get_material_type(db: Session, material_type_id: int) -> MaterialType:
    return get_or_404(db, MaterialType, material_type_id, detail="Material type not found")


def _check_ranges(values: dict[str, Any]) -> None:
    for low, high, label in (
        ("nozzle_temp_min", "nozzle_temp_max", "Nozzle temperature"),
        ("bed_temp_min", "bed_temp_max", "Bed temperature"),
    ):
        lo, hi = values.get(low), values.get(high)
        if lo is not None and hi is not None and lo > hi:
            raise HTTPException(
                status_code=400,
                detail=f"{label}: the minimum ({lo}) is above the maximum ({hi})",
            )


def _check_code_free(db: Session, code: str) -> None:
    taken = (
        db.query(MaterialType.id)
        .filter(func.upper(MaterialType.code) == code.upper())
        .first()
    )
    if taken:
        raise HTTPException(
            status_code=400, detail=f"A material type with code '{code}' already exists"
        )


def create_material_type(db: Session, data: dict[str, Any]) -> MaterialType:
    code = data["code"]
    _check_code_free(db, code)
    _check_ranges(data)
    material_type = MaterialType(
        code=code, **{k: v for k, v in data.items() if k in EDITABLE_FIELDS}
    )
    db.add(material_type)
    db.commit()
    db.refresh(material_type)
    return material_type


def update_material_type(
    db: Session, material_type_id: int, changes: dict[str, Any]
) -> MaterialType:
    material_type = get_material_type(db, material_type_id)
    unknown = set(changes) - set(EDITABLE_FIELDS)
    if unknown:
        raise HTTPException(
            status_code=400, detail=f"Cannot change: {', '.join(sorted(unknown))}"
        )
    cleared = [k for k in _REQUIRED_FIELDS if k in changes and changes[k] is None]
    if cleared:
        raise HTTPException(
            status_code=400, detail=f"Required, cannot be empty: {', '.join(sorted(cleared))}"
        )
    merged = {f: getattr(material_type, f) for f in EDITABLE_FIELDS}
    merged.update(changes)
    _check_ranges(merged)
    for field, value in changes.items():
        setattr(material_type, field, value)
    db.commit()
    db.refresh(material_type)
    return material_type


def deactivate_material_type(db: Session, material_type_id: int) -> MaterialType:
    return update_material_type(db, material_type_id, {"active": False})
