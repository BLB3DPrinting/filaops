"""A stock movement worth less than a cent moves stock and posts no journal entry.

The amount columns hold cents and the database refuses a line that is zero on
both sides, so an entry for an item with no cost failed and took every other
row in the same transaction with it.
"""
from decimal import Decimal

import pytest

from app.models.accounting import GLJournalEntry, GLJournalEntryLine
from app.models.inventory import Inventory
from app.services.inventory_transaction_service import batch_update_inventory
from app.services.transaction_service import ReceiptItem, TransactionService


def _entries(db):
    return db.query(GLJournalEntry).count()


def _on_hand(db, product):
    db.expire_all()
    return db.query(Inventory).filter(Inventory.product_id == product.id).one().on_hand_quantity


@pytest.fixture
def free_item(make_product):
    return make_product(item_type="component", unit="EA", standard_cost=None, average_cost=None, last_cost=None)


@pytest.fixture
def cheap_grams(make_product):
    """$0.02 a gram: 0.2 g is $0.004."""
    return make_product(item_type="material", unit="G", is_raw_material=True, average_cost=Decimal("0.02"))


@pytest.mark.parametrize("item, change", [("free_item", "5"), ("cheap_grams", "0.2"), ("cheap_grams", "-0.2")])
def test_a_count_worth_nothing_moves_stock_only(db, request, item, change):
    product, before = request.getfixturevalue(item), _entries(db)
    start = Decimal("100")
    txn, entry = TransactionService(db).cycle_count_adjustment(
        product_id=product.id, expected_qty=start, actual_qty=start + Decimal(change), reason="count")
    db.flush()
    assert entry is None and txn.journal_entry_id is None
    assert txn.quantity == Decimal(change) and _entries(db) == before


def test_half_a_cent_still_posts(db, cheap_grams):
    _, entry = TransactionService(db).cycle_count_adjustment(
        product_id=cheap_grams.id, expected_qty=Decimal("0"), actual_qty=Decimal("0.25"), reason="count")
    db.flush()
    lines = db.query(GLJournalEntryLine).filter(GLJournalEntryLine.journal_entry_id == entry.id).all()
    db.expire_all()
    assert sorted((x.debit_amount, x.credit_amount) for x in lines) == [(Decimal("0.00"), Decimal("0.01")), (Decimal("0.01"), Decimal("0.00"))]


def test_one_worthless_row_does_not_undo_the_batch(db, free_item, cheap_grams):
    out = batch_update_inventory(
        db, items=[{"product_id": free_item.id, "counted_quantity": Decimal("5"), "reason": "found"},
                   {"product_id": cheap_grams.id, "counted_quantity": Decimal("500"), "reason": "found"}],
        location_id=None, count_reference="Count", admin_id=1)
    assert [(r["success"], r["journal_entry_id"] is None) for r in out["results"]] == [(True, True), (True, False)]
    assert _on_hand(db, free_item) == 5 and _on_hand(db, cheap_grams) == 500


def test_a_free_receipt_and_a_costed_one_share_an_entry(db, free_item, cheap_grams):
    before = _entries(db)
    ts = TransactionService(db)
    _, entry = ts.receive_purchase_order(purchase_order_id=990001, items=[
        ReceiptItem(product_id=free_item.id, quantity=Decimal("5"), unit_cost=Decimal("0")),
        ReceiptItem(product_id=cheap_grams.id, quantity=Decimal("500"), unit_cost=Decimal("0.02"))])
    db.flush()
    assert entry is not None and _entries(db) == before + 1
    txns, entry = ts.receive_purchase_order(purchase_order_id=990002, items=[
        ReceiptItem(product_id=free_item.id, quantity=Decimal("5"), unit_cost=Decimal("0"))])
    db.flush()
    assert entry is None and txns[0].journal_entry_id is None and _on_hand(db, free_item) == 10


def _post(db, *lines):
    entry = TransactionService(db).create_journal_entry("t", [(code, Decimal(amount), side) for code, amount, side in lines])
    db.flush()
    if entry is None:
        return None
    rows = db.query(GLJournalEntryLine).filter(GLJournalEntryLine.journal_entry_id == entry.id).order_by(
        GLJournalEntryLine.line_order).all()
    db.expire_all()
    return [str(x.debit_amount or -x.credit_amount) for x in rows]


@pytest.mark.parametrize("lines, stored", [
    # A receipt whose small lines vanish still adds up to what is owed.
    ([("1230", "0.007", "DR"), ("1220", "0.004", "DR"), ("1200", "0.004", "DR"), ("2000", "0.015", "CR")], ["0.01", "0.01", "-0.02"]),
    ([("1230", "0.004", "DR"), ("1220", "0.004", "DR"), ("1200", "1.00", "DR"), ("2000", "1.008", "CR")], ["0.01", "1.00", "-1.01"]),
    ([("1230", "0.004", "DR"), ("1220", "0.004", "DR"), ("2000", "0.008", "CR")], ["0.01", "-0.01"]),
    # Lines that all round up don't add cents nobody owes.
    ([("1200", "0.006", "DR")] * 10 + [("2000", "0.06", "CR")], ["0.01"] * 6 + ["-0.06"]),
    # A cent of difference between the sides was always tolerated. It is no longer stored.
    ([("1200", "0.99", "DR"), ("2000", "1.00", "CR")], ["1.00", "-1.00"]),
    ([("1200", "12.34", "DR"), ("1230", "0.66", "DR"), ("2000", "13", "CR")], ["12.34", "0.66", "-13.00"]),
    ([("1200", "0", "DR"), ("2000", "0", "CR")], None),
])
def test_what_is_stored_balances_to_the_cent(db, lines, stored):
    assert _post(db, *lines) == stored


@pytest.mark.parametrize("lines", [
    [("1200", "5", "DR"), ("5030", "4", "CR")],
    [("1200", "0.004", "DR"), ("5030", "0.10", "CR")],
    [("5030", "0.10", "CR")],
    [("1200", "0.00", "DR"), ("5030", "0.01", "CR")],
])
def test_entries_that_do_not_balance_are_still_refused(db, lines):
    before = _entries(db)
    with pytest.raises(ValueError, match="not balanced"):
        _post(db, *lines)
    assert _entries(db) == before
