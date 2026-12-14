"""
Material Types admin API: maintain the material type catalog by hand.

Admin only. The read endpoints in ``/api/v1/materials`` (dropdowns, pricing)
are unchanged; this router adds create, edit and deactivate.
"""
from __future__ import annotations

from decimal import Decimal
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_admin_user
from app.db.session import get_db
from app.services import material_type_admin_service as service
from app.services.material_type_admin_service import normalize_code

router = APIRouter(
    prefix="/material-types",
    tags=["material-types"],
    dependencies=[Depends(get_current_admin_user)],
)

_CODE_PATTERN = r"^[A-Z0-9][A-Z0-9_]*$"


def _upper_stripped(value):
    if isinstance(value, str):
        value = value.strip().upper()
    return value


def _stripped_or_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class _MaterialTypeFields(BaseModel):
    """Editable fields, shared by create and update. All optional here."""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    base_material: Optional[str] = Field(None, min_length=1, max_length=20)
    process_type: Optional[str] = Field(None, min_length=1, max_length=20)
    density: Optional[Decimal] = Field(None, gt=0, lt=100, decimal_places=4)
    volumetric_flow_limit: Optional[Decimal] = Field(None, gt=0, lt=10000, decimal_places=2)
    nozzle_temp_min: Optional[int] = Field(None, ge=0, le=600)
    nozzle_temp_max: Optional[int] = Field(None, ge=0, le=600)
    bed_temp_min: Optional[int] = Field(None, ge=0, le=300)
    bed_temp_max: Optional[int] = Field(None, ge=0, le=300)
    requires_enclosure: Optional[bool] = None
    filament_diameter: Optional[Literal[1.75, 2.85]] = None
    base_price_per_kg: Optional[Decimal] = Field(None, ge=0, lt=Decimal("100000000"), decimal_places=2)
    price_multiplier: Optional[Decimal] = Field(None, gt=0, lt=100, decimal_places=2)
    description: Optional[str] = None
    strength_rating: Optional[int] = Field(None, ge=1, le=10)
    is_customer_visible: Optional[bool] = None
    display_order: Optional[int] = Field(None, ge=0, le=1_000_000)
    active: Optional[bool] = None

    _upper = field_validator("base_material", "process_type", mode="before")(_upper_stripped)
    _strip = field_validator("name", "description", mode="before")(_stripped_or_none)


class MaterialTypeCreate(_MaterialTypeFields):
    code: str = Field(..., min_length=1, max_length=50, pattern=_CODE_PATTERN)
    name: str = Field(..., min_length=1, max_length=100)
    base_material: str = Field(..., min_length=1, max_length=20)
    process_type: str = Field("FDM", min_length=1, max_length=20)
    density: Decimal = Field(..., gt=0, lt=100, decimal_places=4)
    filament_diameter: Literal[1.75, 2.85] = 1.75
    base_price_per_kg: Decimal = Field(..., ge=0, lt=Decimal("100000000"), decimal_places=2)
    price_multiplier: Decimal = Field(Decimal("1.00"), gt=0, lt=100, decimal_places=2)
    requires_enclosure: bool = False
    is_customer_visible: bool = True
    display_order: int = Field(100, ge=0, le=1_000_000)
    active: bool = True

    # Standard form before the pattern check: "abs-gf" and "ABS GF" -> "ABS_GF".
    _code = field_validator("code", mode="before")(
        lambda v: normalize_code(v) if isinstance(v, str) else v
    )


class MaterialTypeUpdate(_MaterialTypeFields):
    """Partial update: only the fields sent are changed. ``code`` cannot change."""

    model_config = ConfigDict(extra="forbid")


class MaterialTypeAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    base_material: str
    process_type: str
    density: Decimal
    volumetric_flow_limit: Optional[Decimal]
    nozzle_temp_min: Optional[int]
    nozzle_temp_max: Optional[int]
    bed_temp_min: Optional[int]
    bed_temp_max: Optional[int]
    requires_enclosure: Optional[bool]
    filament_diameter: Decimal
    base_price_per_kg: Decimal
    price_multiplier: Optional[Decimal]
    description: Optional[str]
    strength_rating: Optional[int]
    is_customer_visible: Optional[bool]
    display_order: Optional[int]
    active: Optional[bool]


@router.get("", response_model=List[MaterialTypeAdminResponse])
def list_material_types(
    include_inactive: bool = True,
    db: Session = Depends(get_db),
):
    """List material types, inactive ones included unless asked otherwise."""
    return service.list_material_types(db, include_inactive=include_inactive)


@router.get("/duplicates", response_model=List[List[MaterialTypeAdminResponse]])
def list_duplicate_material_types(db: Session = Depends(get_db)):
    """Groups of types whose codes match once normalized, e.g. ABS GF and
    ABS-GF. Read only; nothing is merged."""
    return service.find_duplicate_groups(db)


@router.get("/{material_type_id}", response_model=MaterialTypeAdminResponse)
def get_material_type(material_type_id: int, db: Session = Depends(get_db)):
    return service.get_material_type(db, material_type_id)


@router.post("", response_model=MaterialTypeAdminResponse, status_code=201)
def create_material_type(body: MaterialTypeCreate, db: Session = Depends(get_db)):
    """Create a material type. Its code cannot be changed afterwards."""
    return service.create_material_type(db, body.model_dump())


@router.patch("/{material_type_id}", response_model=MaterialTypeAdminResponse)
def update_material_type(
    material_type_id: int,
    body: MaterialTypeUpdate,
    db: Session = Depends(get_db),
):
    """Change the fields sent. Send ``active: false`` to deactivate, ``true`` to reactivate."""
    changes = {k: getattr(body, k) for k in body.model_fields_set}
    return service.update_material_type(db, material_type_id, changes)


@router.delete("/{material_type_id}", response_model=MaterialTypeAdminResponse)
def deactivate_material_type(material_type_id: int, db: Session = Depends(get_db)):
    """Deactivate (soft delete). Products and inventory keep their link to it."""
    return service.deactivate_material_type(db, material_type_id)
