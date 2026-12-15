"""
The stock unit lock (R9) and the unit rules, through every writer that sets an
item's units: item update, product update, both CSV imports, and duplicates.

The lock itself is tested in test_item_unit_service.py. These tests check that
each writer goes through it, and that a refused unit changes nothing.
"""
import uuid
from decimal import Decimal as D

import pytest
from fastapi import HTTPException

from app.models.inventory import Inventory
from app.models.product import Product
from app.models.product_unit import ProductUnit
from app.models.uom import UnitOfMeasure
from app.services import data_import_service, item_service, product_service
from app.services import item_unit_service as units
from app.services.item_import_service import import_items_from_csv


def _sku(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _stock(db, product, on_hand=500):
    db.add(Inventory(product_id=product.id, location_id=1, on_hand_quantity=D(on_hand), allocated_quantity=D(0)))
    db.flush()


@pytest.fixture
def stocked_filament(db, make_product):
    item = make_product(sku=_sku("LOCK-FIL"), item_type="material", unit="G", purchase_uom="KG",
                        purchase_factor=D("1000"))
    _stock(db, item)
    return item


class TestProductUpdate:
    def test_a_locked_unit_is_refused(self, db, stocked_filament):
        with pytest.raises(HTTPException) as exc_info:
            product_service.update_product(db, stocked_filament.id, data={"unit": "KG"})
        assert exc_info.value.status_code == 400
        db.refresh(stocked_filament)
        assert stocked_filament.unit == "G"

    def test_an_unlocked_unit_changes_and_the_factor_follows(self, db, make_product):
        item = make_product(sku=_sku("LOCK-FREE"), item_type="material", unit="G", purchase_uom="KG",
                            purchase_factor=D("1000"))
        product_service.update_product(db, item.id, data={"unit": "KG"})
        db.refresh(item)
        assert item.unit == "KG"
        assert D(str(item.purchase_factor)) == D("1")


class TestItemCsvImport:
    def _run(self, db, csv_text):
        return import_items_from_csv(db, file_content=csv_text.encode(), update_existing=True)

    def test_a_locked_unit_skips_the_row(self, db, stocked_filament):
        result = self._run(db, f"SKU,Name,Unit\n{stocked_filament.sku},Renamed,KG\n")
        assert result["skipped"] == 1
        assert "cannot change from G to KG" in result["errors"][0]["error"]
        db.refresh(stocked_filament)
        assert stocked_filament.unit == "G"
        assert stocked_filament.name != "Renamed"

    def test_the_same_unit_in_another_spelling_is_not_a_change(self, db, stocked_filament):
        result = self._run(db, f"SKU,Name,Unit\n{stocked_filament.sku},Renamed,grams\n")
        assert result["updated"] == 1, result["errors"]
        db.refresh(stocked_filament)
        assert stocked_filament.unit == "G"

    def test_an_unknown_unit_on_a_new_item_skips_the_row(self, db):
        sku = _sku("LOCK-NEW")
        result = self._run(db, f"SKU,Name,Unit\n{sku},New thing,FURLONG\n")
        assert result["skipped"] == 1
        assert result["created"] == 0
        assert db.query(Product).filter(Product.sku == sku).first() is None

    def test_a_blank_unit_cell_changes_nothing(self, db, stocked_filament):
        result = self._run(db, f"SKU,Name,Unit\n{stocked_filament.sku},Renamed,\n")
        assert result["updated"] == 1, result["errors"]
        db.refresh(stocked_filament)
        assert stocked_filament.unit == "G"


class TestProductCsvImport:
    HEADER = "SKU,Name,Item Type,Procurement Type,Unit\n"

    def test_a_locked_unit_is_reported(self, db, stocked_filament):
        result = data_import_service.import_products(
            db, self.HEADER + f"{stocked_filament.sku},Filament,material,buy,KG\n")
        assert result["updated"] == 0
        assert "cannot change from G to KG" in result["errors"][0]
        db.refresh(stocked_filament)
        assert stocked_filament.unit == "G"

    def test_a_blank_unit_cell_changes_nothing(self, db, stocked_filament):
        result = data_import_service.import_products(
            db, self.HEADER + f"{stocked_filament.sku},Filament,material,buy,\n")
        assert result["updated"] == 1, result["errors"]
        db.refresh(stocked_filament)
        assert stocked_filament.unit == "G"

    def test_an_unknown_unit_on_a_new_item_is_reported(self, db):
        sku = _sku("LOCK-NEWP")
        result = data_import_service.import_products(db, self.HEADER + f"{sku},Thing,supply,buy,FURLONG\n")
        assert result["created"] == 0
        assert result["errors"]
        assert db.query(Product).filter(Product.sku == sku).first() is None

    def test_a_new_material_in_grams_is_bought_in_kilograms(self, db):
        sku = _sku("LOCK-NEWG")
        result = data_import_service.import_products(db, self.HEADER + f"{sku},PLA,material,buy,G\n")
        assert result["created"] == 1, result["errors"]
        item = db.query(Product).filter(Product.sku == sku).one()
        assert (item.unit, item.purchase_uom) == ("G", "KG")
        assert D(str(item.purchase_factor)) == D("1000")


class TestDuplicate:
    def test_a_duplicate_carries_the_items_own_units(self, db, make_product):
        source = make_product(sku=_sku("LOCK-SRC"), item_type="supply", unit="EA", purchase_uom="EA")
        units.set_item_unit(db, source, "BOX", stock_units_per_unit=D("12"))
        db.flush()

        result = item_service.duplicate_item(db, source.id, new_sku=_sku("LOCK-DUP"), new_name="Copy")

        rows = db.query(ProductUnit).filter(ProductUnit.product_id == result["id"]).all()
        assert [(row.unit_code, D(str(row.stock_units_per_unit))) for row in rows] == [("BOX", D("12"))]


class TestPurchaseUnitWithNoSize:
    """A purchase unit nothing gives a size for is refused by every writer.

    It used to clear purchase_factor, and cost readers then took a price per
    BOX as a price per EA: off by the pack size.
    """

    @pytest.fixture
    def screw(self, make_product):
        return make_product(sku=_sku("SIZE-SCREW"), item_type="supply", unit="EA", purchase_uom="EA",
                            purchase_factor=D("1"))

    def test_item_update_refuses_and_changes_nothing(self, db, screw):
        with pytest.raises(HTTPException) as exc_info:
            item_service.update_item(db, screw.id, data={"purchase_uom": "BOX", "name": "Renamed"})
        assert exc_info.value.status_code == 400
        assert "Set how many EA are in one BOX" in exc_info.value.detail
        # Refused before anything was set on the item.
        assert screw.purchase_uom == "EA"
        assert screw.name != "Renamed"
        assert D(str(screw.purchase_factor)) == D("1")

    def test_item_update_with_a_size_of_its_own_goes_through(self, db, screw):
        units.set_item_unit(db, screw, "BOX", stock_units_per_unit=D("12"))
        db.flush()
        item_service.update_item(db, screw.id, data={"purchase_uom": "BOX"})
        db.refresh(screw)
        assert screw.purchase_uom == "BOX"
        assert D(str(screw.purchase_factor)) == D("12")

    def test_item_create_refuses_a_pack_with_no_size(self, db):
        sku = _sku("SIZE-NEW")
        with pytest.raises(HTTPException) as exc_info:
            item_service.create_item(db, data={"sku": sku, "name": "Bolt", "item_type": "supply",
                                               "unit": "EA", "purchase_uom": "BOX"})
        assert "one BOX" in exc_info.value.detail
        assert db.query(Product).filter(Product.sku == sku).first() is None

    def test_item_create_with_its_size_goes_through(self, db):
        sku = _sku("SIZE-NEW2")
        item = item_service.create_item(db, data={
            "sku": sku, "name": "Bolt", "item_type": "supply", "unit": "EA", "purchase_uom": "BOX",
            "units": [{"unit_code": "BOX", "stock_units_per_unit": D("50")}],
        })
        assert D(str(item.purchase_factor)) == D("50")

    def test_a_stock_unit_change_takes_the_purchase_unit_along(self, db, screw):
        item_service.update_item(db, screw.id, data={"unit": "M"})
        db.refresh(screw)
        assert (screw.unit, screw.purchase_uom) == ("M", "M")
        assert D(str(screw.purchase_factor)) == D("1")

    def test_product_update_takes_the_purchase_unit_along(self, db, screw):
        product_service.update_product(db, screw.id, data={"unit": "M"})
        db.refresh(screw)
        assert (screw.unit, screw.purchase_uom) == ("M", "M")

    def test_product_create_refuses_a_pack_with_no_size(self, db):
        with pytest.raises(HTTPException):
            product_service.create_product(db, data={"sku": _sku("SIZE-P"), "name": "Nut", "unit": "EA",
                                                     "purchase_uom": "BOX"})

    def test_item_csv_import_skips_a_pack_with_no_size(self, db):
        sku = _sku("SIZE-CSV")
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Unit,Purchase UOM\n{sku},Washer,EA,BOX\n".encode(), update_existing=True
        )
        assert result["created"] == 0
        assert "one BOX" in result["errors"][0]["error"]
        assert db.query(Product).filter(Product.sku == sku).first() is None

    def test_item_csv_import_with_no_purchase_unit_buys_in_the_stock_unit(self, db):
        sku = _sku("SIZE-CSV2")
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Unit\n{sku},Cord,M\n".encode(), update_existing=True
        )
        assert result["created"] == 1, result["errors"]
        item = db.query(Product).filter(Product.sku == sku).one()
        assert item.purchase_uom in ("M", "FT")
        assert item.purchase_factor is not None

    def test_item_csv_import_update_refuses_and_changes_nothing(self, db, screw):
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Purchase UOM\n{screw.sku},Renamed,BOX\n".encode(), update_existing=True
        )
        assert result["skipped"] == 1
        db.refresh(screw)
        assert screw.purchase_uom == "EA"
        assert screw.name != "Renamed"


class TestImportsSettleUnitsAsTheRowLeavesTheItem:
    """Both imports read the row's item type and purchase unit before the units."""

    @pytest.fixture
    def cord(self, make_product):
        return make_product(sku=_sku("ROW-CORD"), item_type="supply", unit="EA", purchase_uom="EA",
                            purchase_factor=D("1"))

    def test_product_import_buys_a_new_material_in_g_by_the_kg(self, db, cord):
        result = data_import_service.import_products(
            db, TestProductCsvImport.HEADER + f"{cord.sku},Cord,material,buy,G\n")
        assert result["updated"] == 1, result["errors"]
        db.refresh(cord)
        assert (cord.item_type, cord.unit, cord.purchase_uom) == ("material", "G", "KG")
        assert D(str(cord.purchase_factor)) == D("1000")

    def test_product_import_keeps_the_stored_type_for_a_blank_cell(self, db, cord):
        result = data_import_service.import_products(
            db, TestProductCsvImport.HEADER + f"{cord.sku},Cord,,buy,M\n")
        assert result["updated"] == 1, result["errors"]
        db.refresh(cord)
        assert (cord.item_type, cord.unit, cord.purchase_uom) == ("supply", "M", "M")

    def test_item_import_buys_a_new_material_in_g_by_the_kg(self, db, cord):
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Type,Unit\n{cord.sku},Cord,material,G\n".encode(), update_existing=True
        )
        assert result["updated"] == 1, result["errors"]
        db.refresh(cord)
        assert (cord.item_type, cord.unit, cord.purchase_uom) == ("material", "G", "KG")
        assert D(str(cord.purchase_factor)) == D("1000")

    def test_item_import_checks_a_purchase_unit_sent_unchanged(self, db, cord):
        # EA sent as the purchase unit stays EA: M stocked, EA bought, and no
        # size for an EA in M, so the row is refused rather than turned into M/M.
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Unit,Purchase UOM\n{cord.sku},Renamed,M,EA\n".encode(),
            update_existing=True,
        )
        assert result["skipped"] == 1
        assert "one EA" in result["errors"][0]["error"]
        db.refresh(cord)
        assert (cord.unit, cord.purchase_uom, cord.name) == ("EA", "EA", cord.name)
        assert cord.name != "Renamed"


class TestASizeTooSmallToRecord:
    def test_it_is_refused_before_anything_is_set(self, db, make_product, monkeypatch):
        item = make_product(sku=_sku("TINY"), item_type="supply", unit="G", purchase_uom="G",
                            purchase_factor=D("1"))
        monkeypatch.setattr(units, "stock_units_per", lambda *args, **kwargs: D("1E-9"))
        with pytest.raises(units.ItemUnitError, match="too small to record"):
            units.require_purchase_size(db, item, unit="KG", purchase_uom="G")
        assert (item.unit, item.purchase_uom) == ("G", "G")


class TestAGuessedPurchaseUnitTheInstallDoesNotKnow:
    def test_it_gives_way_to_the_stock_unit(self, db):
        db.query(UnitOfMeasure).filter(UnitOfMeasure.code == "EA").update({"active": False})
        db.flush()
        sku = _sku("GUESS")
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Type,Unit\n{sku},Rope,supply,M\n".encode(), update_existing=True
        )
        assert result["created"] == 1, result["errors"]
        item = db.query(Product).filter(Product.sku == sku).one()
        assert (item.unit, item.purchase_uom) == ("M", "M")

    def test_one_sent_in_the_file_is_still_refused(self, db):
        db.query(UnitOfMeasure).filter(UnitOfMeasure.code == "EA").update({"active": False})
        db.flush()
        sku = _sku("GUESS2")
        result = import_items_from_csv(
            db, file_content=f"SKU,Name,Type,Unit,Purchase UOM\n{sku},Rope,supply,M,EA\n".encode(),
            update_existing=True,
        )
        assert result["created"] == 0
        assert db.query(Product).filter(Product.sku == sku).first() is None
