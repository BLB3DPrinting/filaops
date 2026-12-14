"""Material types admin API: /api/v1/admin/material-types."""
from __future__ import annotations

import uuid

import pytest

from app.models.material import MaterialType

BASE = "/api/v1/admin/material-types"


def _code() -> str:
    return f"TEST_{uuid.uuid4().hex[:8].upper()}"


def _payload(**overrides):
    body = {
        "code": _code(),
        "name": "Test PLA",
        "base_material": "pla",
        "density": "1.24",
        "base_price_per_kg": "19.99",
    }
    body.update(overrides)
    return body


@pytest.fixture
def created(client):
    resp = client.post(BASE, json=_payload())
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestNormalizeCode:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("ABS GF", "ABS_GF"),
            ("ABS-GF", "ABS_GF"),
            ("abs_gf", "ABS_GF"),
            ("  pla - matte ", "PLA_MATTE"),
            ("PETG--HF", "PETG_HF"),
            ("PA6.CF", "PA6_CF"),
        ],
    )
    def test_standard_form(self, raw, expected):
        from app.services.material_type_admin_service import normalize_code

        assert normalize_code(raw) == expected


def _insert_raw(db, code):
    """A type stored before codes were normalized, as the CSV import did."""
    from decimal import Decimal

    mt = MaterialType(
        code=code, name=code.title(), base_material="ABS",
        density=Decimal("1.04"), base_price_per_kg=Decimal("20"),
    )
    db.add(mt)
    db.flush()
    return mt


class TestCodeStandardForm:
    def test_spaces_and_hyphens_become_underscores(self, client):
        tag = uuid.uuid4().hex[:6].upper()
        resp = client.post(BASE, json=_payload(code=f"abs gf-{tag}"))
        assert resp.status_code == 201, resp.text
        assert resp.json()["code"] == f"ABS_GF_{tag}"

    def test_hyphen_variant_of_existing_code_is_refused(self, client, db):
        tag = uuid.uuid4().hex[:6].upper()
        _insert_raw(db, f"ABS-GF-{tag}")
        resp = client.post(BASE, json=_payload(code=f"ABS GF {tag}"))
        assert resp.status_code == 400
        assert f"ABS-GF-{tag}" in resp.json()["detail"]

    def test_duplicates_lists_codes_that_match_once_normalized(self, client, db):
        tag = uuid.uuid4().hex[:6].upper()
        a = _insert_raw(db, f"DUP GF {tag}")
        b = _insert_raw(db, f"DUP-GF-{tag}")
        resp = client.get(f"{BASE}/duplicates")
        assert resp.status_code == 200, resp.text
        groups = [[m["id"] for m in g] for g in resp.json()]
        assert [a.id, b.id] in groups


class TestCreate:
    def test_creates_with_defaults(self, client, db):
        body = _payload(code="  test_lower_" + uuid.uuid4().hex[:6] + " ")
        resp = client.post(BASE, json=body)
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["code"] == body["code"].strip().upper()
        assert data["base_material"] == "PLA"
        assert data["process_type"] == "FDM"
        assert float(data["filament_diameter"]) == 1.75
        assert float(data["price_multiplier"]) == 1.0
        assert data["active"] is True
        assert db.query(MaterialType).filter_by(code=data["code"]).one().id == data["id"]

    def test_duplicate_code_is_refused_case_insensitively(self, client, created):
        resp = client.post(BASE, json=_payload(code=created["code"].lower()))
        assert resp.status_code == 400
        assert "already exists" in resp.json()["detail"]

    def test_concurrent_duplicate_code_returns_400_not_500(self, client, created, monkeypatch):
        # Simulate the race: the pre-check passes, the unique index refuses.
        from app.services import material_type_admin_service as svc

        monkeypatch.setattr(svc, "_check_code_free", lambda db, code: None)
        resp = client.post(BASE, json=_payload(code=created["code"]))
        assert resp.status_code == 400, resp.text
        assert "already exists" in resp.json()["detail"]

    @pytest.mark.parametrize(
        "overrides",
        [
            {"code": "BAD$CODE"},
            {"code": " - "},
            {"density": "0"},
            {"base_price_per_kg": "-1"},
            {"filament_diameter": 3.0},
            {"strength_rating": 11},
            {"name": "   "},
        ],
    )
    def test_invalid_input_is_refused(self, client, overrides):
        resp = client.post(BASE, json=_payload(**overrides))
        assert resp.status_code in (400, 422), resp.text

    def test_min_above_max_is_refused(self, client):
        resp = client.post(BASE, json=_payload(nozzle_temp_min=230, nozzle_temp_max=200))
        assert resp.status_code == 400
        assert "Nozzle temperature" in resp.json()["detail"]


class TestReadAndUpdate:
    def test_list_includes_inactive_by_default(self, client, created):
        client.delete(f"{BASE}/{created['id']}")
        ids = [m["id"] for m in client.get(BASE).json()]
        assert created["id"] in ids
        active_ids = [m["id"] for m in client.get(BASE, params={"include_inactive": False}).json()]
        assert created["id"] not in active_ids

    def test_get_one_and_404(self, client, created):
        assert client.get(f"{BASE}/{created['id']}").json()["code"] == created["code"]
        assert client.get(f"{BASE}/999999999").status_code == 404

    def test_patch_changes_only_sent_fields(self, client, created):
        resp = client.patch(
            f"{BASE}/{created['id']}",
            json={"name": "Renamed", "nozzle_temp_min": 190, "description": ""},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["name"] == "Renamed"
        assert data["nozzle_temp_min"] == 190
        assert data["description"] is None
        assert data["base_material"] == created["base_material"]
        assert data["density"] == created["density"]

    def test_code_cannot_change(self, client, created):
        resp = client.patch(f"{BASE}/{created['id']}", json={"code": "OTHER"})
        assert resp.status_code == 422

    @pytest.mark.parametrize(
        "field",
        ["density", "price_multiplier", "requires_enclosure", "is_customer_visible", "display_order", "active"],
    )
    def test_required_field_cannot_be_cleared(self, client, created, field):
        resp = client.patch(f"{BASE}/{created['id']}", json={field: None})
        assert resp.status_code == 400
        assert field in resp.json()["detail"]

    def test_materials_reader_still_works_after_edits(self, client, created):
        client.patch(f"{BASE}/{created['id']}", json={"price_multiplier": None})
        resp = client.get("/api/v1/materials/types", params={"customer_visible_only": False})
        assert resp.status_code == 200
        assert created["code"] in [m["code"] for m in resp.json()["materials"]]

    def test_optional_bounds_can_be_cleared(self, client, created):
        client.patch(f"{BASE}/{created['id']}", json={"nozzle_temp_min": 190})
        resp = client.patch(f"{BASE}/{created['id']}", json={"nozzle_temp_min": None})
        assert resp.status_code == 200
        assert resp.json()["nozzle_temp_min"] is None

    def test_range_checked_against_stored_values(self, client, created):
        client.patch(f"{BASE}/{created['id']}", json={"bed_temp_max": 60})
        resp = client.patch(f"{BASE}/{created['id']}", json={"bed_temp_min": 80})
        assert resp.status_code == 400

    def test_delete_deactivates_and_patch_reactivates(self, client, db, created):
        resp = client.delete(f"{BASE}/{created['id']}")
        assert resp.status_code == 200
        assert resp.json()["active"] is False
        assert db.get(MaterialType, created["id"]) is not None
        resp = client.patch(f"{BASE}/{created['id']}", json={"active": True})
        assert resp.json()["active"] is True


class TestAccess:
    def test_unauthenticated_is_401(self, unauthed_client):
        assert unauthed_client.get(BASE).status_code == 401
        assert unauthed_client.get(f"{BASE}/duplicates").status_code == 401
        assert unauthed_client.post(BASE, json=_payload()).status_code == 401

    @pytest.mark.parametrize("account_type", ["operator", "customer"])
    def test_non_admin_is_403(self, unauthed_client, role_headers, account_type):
        headers = role_headers(account_type)
        assert unauthed_client.get(BASE, headers=headers).status_code == 403
        assert unauthed_client.get(f"{BASE}/duplicates", headers=headers).status_code == 403
        assert unauthed_client.post(BASE, json=_payload(), headers=headers).status_code == 403
        assert unauthed_client.patch(f"{BASE}/1", json={"name": "x"}, headers=headers).status_code == 403
        assert unauthed_client.delete(f"{BASE}/1", headers=headers).status_code == 403
