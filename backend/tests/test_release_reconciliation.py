"""Reconcile physical movements and general ledger entries using synthetic orders."""
from collections import defaultdict
from decimal import Decimal

import pytest

from app.models.accounting import GLAccount, GLJournalEntry, GLJournalEntryLine
from app.models.inventory import Inventory
from app.models.invoice import Invoice
from app.models.payment import Payment
from app.services import inventory_service as stock
from app.services.invoice_service import create_invoice


def net(db, source, source_id):
    totals = defaultdict(Decimal)
    rows = (db.query(GLAccount.account_code, GLJournalEntryLine.debit_amount,
                     GLJournalEntryLine.credit_amount)
            .join(GLJournalEntryLine, GLJournalEntryLine.account_id == GLAccount.id)
            .join(GLJournalEntry, GLJournalEntry.id == GLJournalEntryLine.journal_entry_id)
            .filter(GLJournalEntry.source_type == source, GLJournalEntry.source_id == source_id,
                    GLJournalEntry.status == "posted").all())
    for code, debit, credit in rows:
        totals[code] += (debit or Decimal(0)) - (credit or Decimal(0))
    assert sum(totals.values()) == 0
    return totals


@pytest.mark.parametrize("invoice_first", [False, True])
def test_payment_and_invoice_converge(db, client, make_product, make_sales_order, invoice_first):
    price = Decimal("49.99")
    product = make_product(selling_price=price)
    order = make_sales_order(product_id=product.id, unit_price=price, status="confirmed",
                             payment_status="pending")
    if invoice_first:
        create_invoice(db, order.id)
    response = client.post("/api/v1/payments", json={
        "sales_order_id": order.id, "amount": "49.99", "payment_method": "cash",
    })
    assert response.status_code == 201, response.text
    payment = db.query(Payment).filter_by(sales_order_id=order.id).one()
    receipt = net(db, "payment", payment.id)
    assert receipt["1000"] == price and receipt["1100"] == -price
    if not invoice_first:
        create_invoice(db, order.id)
    invoice = db.query(Invoice).filter_by(sales_order_id=order.id).one()
    assert invoice.status == "paid" and invoice.amount_paid == price
    accrual = net(db, "invoice", invoice.id)
    assert accrual["4000"] == -price
    assert accrual["1100"] + receipt["1100"] == 0


def test_all_kit_materials_in_issue_location(db, make_product, make_production_order, make_bom):
    main = stock.get_or_create_default_location(db)
    fg = make_product(cost_method="standard", standard_cost=Decimal("18.50"))
    lines = []
    for amount, cost, unit in (("8", "0.15", "EA"), ("2", "2.50", "EA"),
                               ("1", "4.25", "EA"), ("1", "1.50", "EA"), ("0.2", "12", "ROLL")):
        raw = make_product(item_type="supply", unit=unit, purchase_uom=unit, cost_method="standard",
                           standard_cost=Decimal(cost))
        db.add(Inventory(product_id=raw.id, location_id=main.id, on_hand_quantity=Decimal("10"),
                         allocated_quantity=Decimal("0")))
        lines.append(dict(component_id=raw.id, quantity=Decimal(amount), unit=unit))
    make_bom(product_id=fg.id, lines=lines)
    po = make_production_order(product_id=fg.id, status="in_progress", quantity=1)
    moves, receipt, _ = stock.process_production_completion(db, po, Decimal("1"))
    db.flush()
    ledger = net(db, "production_order", po.id)
    assert len(moves) == 5 and not any(t.requires_approval for t in moves)
    assert receipt.quantity == 1
    assert sum(abs(t.quantity) * t.cost_per_unit for t in moves) == Decimal("14.35")
    assert ledger["1210"] == 0 and ledger["5200"] == Decimal("-4.15")
    assert ledger["1220"] == Decimal("18.50")
    for line in lines:
        balances = db.query(Inventory).filter_by(product_id=line["component_id"]).all()
        assert sum(i.on_hand_quantity for i in balances) == Decimal("10") - line["quantity"]


def test_paid_shipment_reconciles_once_invoiced(db, client, make_product, make_sales_order):
    from app.services.sales_order_fulfillment_service import ship_order

    price = Decimal("49.99")
    product = make_product(selling_price=price, standard_cost=Decimal("18.50"), cost_method="standard")
    loc = stock.get_or_create_default_location(db)
    db.add(Inventory(product_id=product.id, location_id=loc.id, on_hand_quantity=Decimal("3"),
                     allocated_quantity=Decimal("0")))
    order = make_sales_order(product_id=product.id, unit_price=price, status="ready_to_ship",
                             payment_status="pending", shipping_address_line1="1 Test Way",
                             shipping_city="Test City")
    response = client.post("/api/v1/payments", json={
        "sales_order_id": order.id, "amount": "49.99", "payment_method": "cash",
    })
    assert response.status_code == 201, response.text
    payment = db.query(Payment).filter_by(sales_order_id=order.id).one()
    ship_order(db, order.id, 1, "test@example.com")
    db.flush()
    invoice = db.query(Invoice).filter_by(sales_order_id=order.id).one_or_none()
    balance = db.query(Inventory).filter_by(product_id=product.id, location_id=loc.id).one()
    assert balance.on_hand_quantity == Decimal("2")
    shipment = net(db, "sales_order", order.id)
    assert shipment["5000"] == Decimal("18.50")
    assert shipment["1220"] == Decimal("-18.50")
    # Exercise the existing manual invoice path after payment and shipment.
    if invoice is None:
        invoice = create_invoice(db, order.id)
    assert invoice.status == "paid" and invoice.amount_paid == price
    assert net(db, "invoice", invoice.id)["4000"] == -price
    assert net(db, "invoice", invoice.id)["1100"] + net(db, "payment", payment.id)["1100"] == 0
