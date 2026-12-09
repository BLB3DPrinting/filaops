"""POST /api/v1/items/material: SKU default and the shop's own SKU."""
from __future__ import annotations

import uuid
from decimal import Decimal

from app.models.material import Color, MaterialColor, MaterialType
from app.models.product import Product

URL = "/api/v1/items/material"


def _type_and_color(db, process="FDM"):
    tag = uuid.uuid4().hex[:6].upper()
    mt = MaterialType(
        code=f"SKU_T_{tag}", name=f"SKU Type {tag}", base_material="PLA",
        process_type=process, density=Decimal("1.24"),
        base_price_per_kg=Decimal("20"), active=True,
    )
    color = Color(code=f"C{tag}", name=f"Colour {tag}", hex_code="#000000", active=True)
    db.add_all([mt, color])
    db.flush()
    db.add(MaterialColor(material_type_id=mt.id, color_id=color.id, active=True))
    db.flush()
    return mt, color


def test_default_sku_has_the_process(client, db):
    mt, color = _type_and_color(db, process="RESIN")
    resp = client.post(URL, json={"material_type_code": mt.code, "color_code": color.code})
    assert resp.status_code in (200, 201), resp.text
    assert resp.json()["sku"] == f"MAT-RESIN-{mt.code}-{color.code}"


def test_shop_sku_is_used_as_given(client, db):
    mt, color = _type_and_color(db)
    own = f"FIL-{uuid.uuid4().hex[:6].upper()}"
    resp = client.post(
        URL, json={"material_type_code": mt.code, "color_code": color.code, "sku": own}
    )
    assert resp.status_code in (200, 201), resp.text
    assert resp.json()["sku"] == own


def test_shop_sku_already_used_is_refused(client, db, make_product):
    mt, color = _type_and_color(db)
    other = make_product()
    resp = client.post(
        URL,
        json={"material_type_code": mt.code, "color_code": color.code, "sku": other.sku},
    )
    assert resp.status_code == 400
    assert "already used" in resp.json()["detail"]


def test_existing_item_keeps_its_sku(client, db):
    mt, color = _type_and_color(db)
    first = client.post(
        URL, json={"material_type_code": mt.code, "color_code": color.code, "sku": "KEEP-" + mt.code}
    )
    assert first.status_code in (200, 201), first.text
    # A later call for the same type and colour updates that item; it does
    # not rename it to the default format.
    again = client.post(URL, json={"material_type_code": mt.code, "color_code": color.code})
    assert again.status_code in (200, 201), again.text
    assert again.json()["sku"] == "KEEP-" + mt.code
    assert db.query(Product).filter(Product.sku.like(f"%{mt.code}%")).count() == 1
