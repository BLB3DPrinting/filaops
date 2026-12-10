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


def test_default_sku_owned_by_another_material_is_not_reused(client, db):
    """A shop SKU on PETG/RED that looks like PLA/BLK's default must not make
    a PLA/BLK request update the PETG/RED item."""
    mt, color = _type_and_color(db)
    other_mt, other_color = _type_and_color(db)
    taken = f"MAT-FDM-{mt.code}-{color.code}"
    first = client.post(
        URL,
        json={"material_type_code": other_mt.code, "color_code": other_color.code,
              "sku": taken, "cost_per_kg": "30"},
    )
    assert first.status_code in (200, 201), first.text
    resp = client.post(
        URL,
        json={"material_type_code": mt.code, "color_code": color.code, "cost_per_kg": "99"},
    )
    assert resp.status_code == 409, resp.text
    assert "Enter your own SKU" in resp.json()["detail"]
    owner = db.query(Product).filter(Product.sku == taken).one()
    assert owner.material_type_id == other_mt.id
    assert owner.standard_cost == Decimal("30")


def test_finished_good_linked_to_the_type_is_not_treated_as_material(client, db, make_product):
    mt, color = _type_and_color(db)
    fg = make_product(item_type="finished_good", unit="EA")
    fg.material_type_id = mt.id
    fg.color_id = color.id
    db.flush()
    resp = client.post(
        URL, json={"material_type_code": mt.code, "color_code": color.code, "initial_qty_kg": 1}
    )
    assert resp.status_code in (200, 201), resp.text
    assert resp.json()["id"] != fg.id
    assert resp.json()["sku"] == f"MAT-FDM-{mt.code}-{color.code}"


def _long_type_and_color(db, type_len, color_len):
    tag = uuid.uuid4().hex.upper()
    mt = MaterialType(
        code=("L" + tag * 3)[:type_len], name=f"Long {tag[:6]}", base_material="PLA",
        process_type="FDM", density=Decimal("1.24"), base_price_per_kg=Decimal("20"), active=True,
    )
    color = Color(code=("C" + tag)[:color_len], name=f"Long colour {tag[:6]}",
                  hex_code="#000000", active=True)
    db.add_all([mt, color])
    db.flush()
    db.add(MaterialColor(material_type_id=mt.id, color_id=color.id, active=True))
    db.flush()
    return mt, color


def test_long_default_sku_falls_back_to_the_shorter_format(client, db):
    # MAT-FDM-{30}-{14} is 52 characters; MAT-{30}-{14} is 48.
    mt, color = _long_type_and_color(db, 30, 14)
    resp = client.post(URL, json={"material_type_code": mt.code, "color_code": color.code})
    assert resp.status_code in (200, 201), resp.text
    assert resp.json()["sku"] == f"MAT-{mt.code}-{color.code}"


def test_default_sku_too_long_for_any_format_asks_for_own_sku(client, db):
    mt, color = _long_type_and_color(db, 40, 20)
    resp = client.post(URL, json={"material_type_code": mt.code, "color_code": color.code})
    assert resp.status_code == 400, resp.text
    assert "Enter your own SKU" in resp.json()["detail"]
    ok = client.post(
        URL, json={"material_type_code": mt.code, "color_code": color.code, "sku": "OWN-" + color.code}
    )
    assert ok.status_code in (200, 201), ok.text


def test_concurrent_shop_sku_returns_409_not_500(client, db, make_product, monkeypatch):
    """The pre-checks pass, then another request's row takes the SKU: the
    unique index refuses it and the caller gets a 409."""
    mt, color = _type_and_color(db)
    other = make_product()
    real_query = db.query

    class _Blind:
        def __init__(self, q):
            self._q = q

        def filter(self, *a, **k):
            return _Blind(self._q.filter(*a, **k))

        def first(self):
            return None

    def query(*entities):
        q = real_query(*entities)
        if len(entities) == 1 and entities[0] is Product.id:
            return _Blind(q)  # hide the SKU from both pre-checks
        return q

    monkeypatch.setattr(db, "query", query)
    resp = client.post(
        URL, json={"material_type_code": mt.code, "color_code": color.code, "sku": other.sku}
    )
    monkeypatch.undo()
    assert resp.status_code == 409, resp.text
    assert db.query(Product).filter(Product.sku == other.sku).count() == 1


def test_diameter_patch_reports_the_stored_process(client, db):
    mt, _ = _type_and_color(db, process="RESIN")
    resp = client.patch(f"/api/v1/materials/types/{mt.code}", json={"filament_diameter": 2.85})
    assert resp.status_code == 200, resp.text
    assert resp.json()["process_type"] == "RESIN"
