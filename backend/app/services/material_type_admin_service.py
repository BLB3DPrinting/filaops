"""
Material type catalog administration: list, create, update, deactivate.

Material types are only created today by the materials CSV import and the
seed scripts. This service gives admins a way to maintain them by hand.

Rules:
- ``code`` is set at creation and never changes: products, colours and
  inventory rows refer to a type by id, but variant metadata, imports and
  integrations refer to it by code.
- Codes are stored in one standard form (``normalize_code``): upper case,
  with spaces and hyphens turned into underscores, so "ABS GF", "ABS-GF"
  and "abs_gf" are the same type.
- Nothing is hard-deleted. Deleting a type deactivates it, because
  products and inventory keep foreign keys to it and its colour links
  cascade on delete.
"""
from __future__ import annotations

import re
from typing import Any, List

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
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

# Fields an update may not clear: NOT NULL columns, plus nullable columns the
# existing readers (``/api/v1/materials`` dropdowns, pricing) treat as always
# set, e.g. ``float(price_multiplier)``.
_REQUIRED_FIELDS = frozenset(
    {
        "name",
        "base_material",
        "process_type",
        "density",
        "filament_diameter",
        "base_price_per_kg",
        "price_multiplier",
        "requires_enclosure",
        "is_customer_visible",
        "display_order",
        "active",
    }
)


_SEPARATORS = re.compile(r"[\s\-.]+")
_UNDERSCORES = re.compile(r"_+")


def normalize_code(raw: str) -> str:
    """Standard form of a material type code: ``"abs-gf "`` -> ``"ABS_GF"``."""
    code = _SEPARATORS.sub("_", (raw or "").strip().upper())
    return _UNDERSCORES.sub("_", code).strip("_")


def _normalized_code_sql(column):
    """SQL twin of ``normalize_code`` for codes already stored, which may
    predate it (e.g. ``ABS-GF``, ``ABS--GF`` or ``PA6.CF`` from an earlier
    CSV import): runs of spaces, hyphens, periods and underscores become one
    underscore, and underscores at either end are dropped."""
    return func.upper(
        func.btrim(func.regexp_replace(column, r"[\s._-]+", "_", "g"), "_")
    )


def find_by_code(db: Session, code: str) -> MaterialType | None:
    """The type whose code matches ``code`` once both are normalized."""
    return (
        db.query(MaterialType)
        .filter(_normalized_code_sql(MaterialType.code) == normalize_code(code))
        .order_by(MaterialType.id)
        .first()
    )


def list_material_types(db: Session, include_inactive: bool = True) -> List[MaterialType]:
    query = db.query(MaterialType)
    if not include_inactive:
        query = query.filter(MaterialType.active.is_(True))
    return query.order_by(MaterialType.display_order, MaterialType.name).all()


def find_duplicate_groups(db: Session) -> List[List[MaterialType]]:
    """Types whose codes are the same once normalized (e.g. ``ABS GF`` and
    ``ABS-GF``), oldest first in each group. Read only: merging them means
    moving items and inventory, which is an owner decision."""
    groups: dict[str, List[MaterialType]] = {}
    for mt in db.query(MaterialType).order_by(MaterialType.id).all():
        groups.setdefault(normalize_code(mt.code), []).append(mt)
    return [group for group in groups.values() if len(group) > 1]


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
    taken = find_by_code(db, code)
    if taken:
        raise HTTPException(
            status_code=400,
            detail=f"A material type with code '{taken.code}' already exists",
        )


def create_material_type(db: Session, data: dict[str, Any]) -> MaterialType:
    code = normalize_code(data["code"])
    if not code:
        raise HTTPException(status_code=400, detail="Code is required")
    _check_code_free(db, code)
    _check_ranges(data)
    material_type = MaterialType(
        code=code, **{k: v for k, v in data.items() if k in EDITABLE_FIELDS}
    )
    db.add(material_type)
    try:
        db.commit()
    except IntegrityError:
        # Two concurrent creates can both pass _check_code_free; the unique
        # index on ``code`` rejects the second. Report it as the same 400.
        db.rollback()
        raise HTTPException(
            status_code=400, detail=f"A material type with code '{code}' already exists"
        )
    db.refresh(material_type)
    return material_type


def update_material_type(
    db: Session, material_type_id: int, changes: dict[str, Any]
) -> MaterialType:
    # Lock the row so two concurrent edits cannot each pass the range check
    # against stale values and together store an inverted min/max.
    material_type = (
        db.query(MaterialType)
        .filter(MaterialType.id == material_type_id)
        .with_for_update()
        .first()
    )
    if material_type is None:
        raise HTTPException(status_code=404, detail="Material type not found")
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
