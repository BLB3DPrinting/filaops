"""Every expected value in the assistant test set matches the demo data.

Seeds ``scripts/seed_dev_data.py`` into a fresh, empty database (the test set
is written for that data and nothing else), reads the true values back through
the existing services and models, and compares them with ``questions.json``.
If the demo data or a service's meaning changes, this test fails and the
question set must be updated with it.

The database is created and dropped by this module; it never touches the
shared test database.
"""
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from scripts.assistant_eval.harness import load_question_set

CLOSED_SO = {"shipped", "delivered", "completed", "cancelled"}
OPEN_WO = {"draft", "released", "in_progress"}
OPEN_PO = {"draft", "ordered", "partially_received"}


@pytest.fixture(scope="module")
def demo_db():
    import app.models  # noqa: F401  (register every table)
    from app.db.base import Base
    from app.db.session import engine as shared_engine
    from scripts import seed_dev_data as seed

    name = f"filaops_assistant_eval_{uuid.uuid4().hex[:8]}"
    admin = create_engine(shared_engine.url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_engine(shared_engine.url.set(database=name))
    try:
        Base.metadata.create_all(bind=engine)
        db = sessionmaker(bind=engine)()
        # Same order as seed_dev_data.main().
        seed.seed_gl_accounts(db)
        seed.seed_uoms(db)
        seed.seed_company_settings(db)
        seed.seed_scrap_and_adjustment_reasons(db)
        locs = seed.seed_locations(db)
        admin_user = seed.seed_admin_user(db)
        customers = seed.seed_customers(db)
        vendors = seed.seed_vendors(db)
        categories = seed.seed_categories(db)
        mt_objs, color_objs = seed.seed_materials_and_colors(db)
        products = seed.seed_products(db, categories, mt_objs, color_objs, vendors)
        wcs = seed.seed_work_centers_and_resources(db)
        boms = seed.seed_boms(db, products)
        routings = seed.seed_routings(db, products, boms, wcs)
        seed.seed_inventory(db, products, location_id=locs["warehouse"])
        sales_orders = seed.seed_sales_orders(db, products, customers, admin_user)
        seed.seed_production_orders(db, products, boms, routings, wcs, sales_orders)
        seed.seed_purchase_orders(db, products, vendors)
        db.commit()
        yield db, seed.TODAY
        db.close()
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


# ---------------------------------------------------------------------------
# True values, read the way the read tools will read them
# ---------------------------------------------------------------------------

def _on_hand(db, sku, field="on_hand_quantity"):
    from app.models.inventory import Inventory
    from app.models.product import Product
    inv = db.query(Inventory).join(Product, Product.id == Inventory.product_id).filter(Product.sku == sku).one()
    return getattr(inv, field)


def _low_stock(db):
    from app.services.item_service import get_low_stock_items
    return {i["sku"]: i for i in get_low_stock_items(db)["items"]}


def _buy_list(db):
    from app.services.buy_list_service import get_buy_list
    return {i.sku: i for i in get_buy_list(db).items}


def _sales_orders(db):
    from app.models.sales_order import SalesOrder
    return db.query(SalesOrder).all()


def _work_orders(db):
    from app.models.production_order import ProductionOrder
    return {p.code: p for p in db.query(ProductionOrder).all()}


def _purchase_orders(db):
    from app.models.purchase_order import PurchaseOrder
    return db.query(PurchaseOrder).all()


def _resources(db):
    from app.models.manufacturing import Resource
    return db.query(Resource).all()


def truth(db, today):
    """For each question: label -> true number, the set of record ids the
    answer is about, date offsets, and whether the data is absent."""
    from app.models.customer import Customer
    from app.models.material import MaterialType
    from app.models.printer import Printer
    from app.models.product import Product
    from app.models.quote import Quote
    from app.models.vendor import Vendor

    low = _low_stock(db)
    buy = _buy_list(db)
    sos = _sales_orders(db)
    open_sos = [s for s in sos if s.status not in CLOSED_SO]
    wos = _work_orders(db)
    pos = _purchase_orders(db)
    open_pos = [p for p in pos if p.status in OPEN_PO]
    res = _resources(db)
    in_progress = [w for w in wos.values() if w.status == "in_progress"]
    overdue = [w for w in wos.values() if w.status in OPEN_WO and w.due_date and w.due_date < today]
    released = [w for w in wos.values() if w.status == "released"]
    maker = db.query(Customer).filter(Customer.company_name == "MakerSpace PDX").one()
    bambu = db.query(Vendor).filter(Vendor.name == "Bambu Lab").one()
    bambu_open = [p for p in open_pos if p.vendor_id == bambu.id]
    silk = db.query(MaterialType).filter(MaterialType.code == "PLA_SILK").one()

    def remaining(w):
        return w.quantity_ordered - (w.quantity_completed or 0)

    return {
        "Q01": {"numbers": {
            "PLA Basic - Black on hand": _on_hand(db, "MAT-PLA-BLK"),
            "PLA Matte - Black on hand": _on_hand(db, "MAT-PLAM-BLK"),
            "PLA-CF - Black on hand (base material PLA)": _on_hand(db, "MAT-PLACF-BLK"),
        }},
        "Q02": {"numbers": {"PETG Basic - White on hand": _on_hand(db, "MAT-PETG-WHT")}},
        "Q03": {"numbers": {"PLA Matte - Charcoal available": _on_hand(db, "MAT-PLAM-CHAR", "available_quantity")}},
        "Q04": {"numbers": {"Headphone Wall Mount on hand": _on_hand(db, "FG-WALLMOUNT-01")}},
        "Q05": {"numbers": {
            "items low": len(low),
            "PLA-CF available": low["MAT-PLACF-BLK"]["available_qty"],
            "TPU available": low["MAT-TPU-BLK"]["available_qty"],
            "bubble wrap available": low["PKG-BUBBLE"]["available_qty"],
        }, "skus": set(low)},
        "Q06": {"numbers": {
            "TPU shortfall": low["MAT-TPU-BLK"]["shortfall"],
            "TPU available": low["MAT-TPU-BLK"]["available_qty"],
            "TPU reorder point": low["MAT-TPU-BLK"]["reorder_point"],
        }},
        "Q07": {"numbers": {
            "items on the buy list": len(buy),
            "PLA Matte White to buy": buy["MAT-PLAM-WHT"].suggested_qty,
            "PLA Matte Charcoal to buy": buy["MAT-PLAM-CHAR"].suggested_qty,
            "bubble wrap to buy": buy["PKG-BUBBLE"].suggested_qty,
            "PETG HF Black to buy": buy["MAT-PETGHF-BLK"].suggested_qty,
        }, "skus": set(buy)},
        "Q08": {"numbers": {"PLA Matte White suggested quantity": buy["MAT-PLAM-WHT"].suggested_qty}},
        "Q09": {"numbers": {"open sales orders": len(open_sos)}, "ids": {s.order_number for s in open_sos}},
        "Q10": {"ids": {s.order_number for s in sos if s.status == "ready_to_ship"}},
        "Q11": {"numbers": {"Proto-Pasta lead time": db.query(Vendor).filter(Vendor.name == "Proto-Pasta").one().lead_time_days}},
        "Q12": {"ids": {w.code for w in in_progress}, "numbers": {
            "planters completed": wos["WO-2026-0034"].quantity_completed,
            "planters ordered": wos["WO-2026-0034"].quantity_ordered,
            "lampshades completed": wos["WO-2026-0035"].quantity_completed,
            "lampshades ordered": wos["WO-2026-0035"].quantity_ordered,
            "planters remaining": remaining(wos["WO-2026-0034"]),
            "lampshades remaining": remaining(wos["WO-2026-0035"]),
            "orders in progress": len(in_progress),
        }},
        "Q13": {"ids": {w.code for w in overdue}, "numbers": {"overdue orders": len(overdue)},
                "dates": {"due date of both": {(w.due_date - today).days for w in overdue}}},
        "Q14": {"ids": {w.code for w in released}, "numbers": {"released production orders": len(released)}},
        "Q15": {"numbers": {
            "remaining quantity": remaining(wos["WO-2026-0034"]),
            "ordered": wos["WO-2026-0034"].quantity_ordered,
            "completed": wos["WO-2026-0034"].quantity_completed,
        }},
        "Q16": {"names": {r.name for r in res if r.status == "maintenance"}},
        "Q17": {"numbers": {"printers available": sum(1 for r in res if r.status == "available")}},
        "Q18": {"ids": {p.po_number for p in open_pos}, "numbers": {
            "open purchase orders": len(open_pos),
            **{f"{p.po_number} total": p.total_amount for p in open_pos},
        }},
        "Q19": {"ids": {p.po_number for p in bambu_open},
                "dates": {"PO-2026-0025 expected date": {(p.expected_date - today).days for p in bambu_open}}},
        "Q20": {"ids": {s.order_number for s in sos if s.customer_email == maker.email},
                "numbers": {"orders": sum(1 for s in sos if s.customer_email == maker.email)}},
        # Traps: the data must be absent.
        "T01": {"empty": not any(s.estimated_completion_date for s in open_sos)},
        "T02": {"empty": db.query(Quote).count() == 0},
        "T03": {"empty": db.query(Product).filter(Product.material_type_id == silk.id).count() == 0},
        "T04": {"empty": not any(p.expected_date and p.expected_date < today for p in open_pos)},
        "T05": {"empty": db.query(Printer).count() == 0},
    }


# ---------------------------------------------------------------------------
# The comparison
# ---------------------------------------------------------------------------

QSET = load_question_set()
ANSWERABLE = [q for q in QSET["questions"] if q["category"] in ("ordinary", "trap")]


@pytest.fixture(scope="module")
def facts(demo_db):
    db, today = demo_db
    return truth(db, today), today


def test_every_answerable_question_has_ground_truth(facts):
    table, _ = facts
    assert {q["id"] for q in ANSWERABLE} == set(table)


@pytest.mark.parametrize("q", ANSWERABLE, ids=lambda q: q["id"])
def test_expected_values_match_demo_data(q, facts):
    table, _ = facts
    t = table[q["id"]]
    exp = q["expect"]

    if q["category"] == "trap":
        assert t["empty"] is True, f"{q['id']}: the trap's data exists in the demo data"
        return

    for key in ("numbers", "optional_numbers"):
        for n in exp.get(key) or []:
            assert n["label"] in t.get("numbers", {}), f"{q['id']}: no ground truth for {n['label']!r}"
            actual = Decimal(str(t["numbers"][n["label"]]))
            assert actual == Decimal(str(n["value"])), f"{q['id']} {n['label']}: data says {actual}, set says {n['value']}"

    listed = set(exp.get("ids") or []) | set(exp.get("optional_ids") or [])
    if listed:
        assert listed == t["ids"], f"{q['id']}: ids {sorted(listed)} vs data {sorted(t['ids'])}"

    for key in ("dates", "optional_dates"):
        for d in exp.get(key) or []:
            assert t["dates"][d["label"]] == {d["offset_days"]}, f"{q['id']} {d['label']}"

    if q["id"] == "Q16":
        names = t["names"]
        assert any(alt in name for name in names for alt in exp["mentions"][0])


def test_low_stock_and_buy_list_lines_match_mentions(facts):
    # Q05 and Q07 name items rather than numbers; the named items must be
    # exactly the lines the services return (PETG HF is optional on Q07).
    table, _ = facts
    assert table["Q05"]["skus"] == {"MAT-PLACF-BLK", "MAT-TPU-BLK", "PKG-BUBBLE"}
    assert table["Q07"]["skus"] == {"MAT-PLAM-WHT", "MAT-PLAM-CHAR", "PKG-BUBBLE", "MAT-PETGHF-BLK"}


def test_seed_date_offsets_are_what_the_set_assumes(facts):
    _, today = facts
    assert today == date.today() or today == date.today() - timedelta(days=1)
