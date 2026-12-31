"""Core receipt regressions. These tests need no printer, extension or external services."""
import asyncio
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.admin import fulfillment_queue as queue
from app.services import operation_status


def test_receipt_error_prevents_sales_sync(monkeypatch):
    po = SimpleNamespace(
        status="in_progress", actual_end=None, completed_at=None, qc_status=None, code="TEST",
        quantity_ordered=24, quantity_completed=24, sales_order_id=None,
        operations=[SimpleNamespace(status="complete")],
    )
    receipt = Mock(side_effect=RuntimeError("simulated post failure"))
    sync = Mock()
    monkeypatch.setattr(operation_status, "process_production_completion", receipt)
    monkeypatch.setattr(operation_status, "sync_on_production_complete", sync)
    with pytest.raises(operation_status.OperationError) as error:
        operation_status.update_po_status(Mock(), po)
    assert error.value.status_code == 500
    assert error.value.__cause__ is receipt.side_effect
    sync.assert_not_called()


@pytest.mark.parametrize("good,scrap", [(22, 2), (0, 24), (24, 0), (26, 0)])
def test_qc_uses_saved_quantity_and_holds_short_shipments(monkeypatch, good, scrap):
    po = SimpleNamespace(
        id=1, code="TEST", status="printed", quantity_ordered=Decimal(24),
        quantity_completed=Decimal(good), quantity_scrapped=Decimal(scrap),
        product_id=1, sales_order_id=2,
    )
    sales = SimpleNamespace(id=2, status="in_production")
    product = SimpleNamespace(standard_cost=Decimal("1.00"), sku="TEST")
    rows = {queue.ProductionOrder: po, queue.ProductionOrder.id: None,
            queue.ProductionOrder.sales_order_id: None, queue.SalesOrder.id: None,
            queue.SalesOrder: sales, queue.Product: product,
            queue.Inventory: SimpleNamespace(on_hand_quantity=good)}
    db = Mock()

    def query(model):
        result = Mock()
        result.filter.return_value = result
        result.with_for_update.return_value = result
        result.populate_existing.return_value = result
        result.first.return_value = rows[model]
        return result

    db.query.side_effect = query
    service = Mock()
    service.return_value.receipt_finished_good.return_value = (None, None)
    monkeypatch.setattr(queue, "TransactionService", service)
    result = asyncio.run(queue.pass_quality_check(1, db=db, current_admin=Mock()))
    receipt = service.return_value.receipt_finished_good
    if good:
        receipt.assert_called_once()
        assert receipt.call_args.kwargs["quantity"] == Decimal(good)
        assert result["finished_goods_added"]["quantity_added"] == good
    else:
        receipt.assert_not_called()
        assert result["finished_goods_added"] is None
    assert sales.status == ("ready_to_ship" if good >= 24 else "in_production")
    db.commit.assert_called_once()
    with pytest.raises(HTTPException) as error:
        asyncio.run(queue.pass_quality_check(1, db=db, current_admin=Mock()))
    assert error.value.status_code == 400
    db.commit.assert_called_once()


def test_legacy_print_without_counts_requires_review():
    db = Mock()
    query = db.query.return_value.filter.return_value.with_for_update.return_value
    query.populate_existing.return_value.first.return_value = SimpleNamespace(
        status="printed", quantity_completed=0, quantity_scrapped=0,
    )
    with pytest.raises(HTTPException) as error:
        asyncio.run(queue.pass_quality_check(1, db=db, current_admin=Mock()))
    assert error.value.status_code == 409
    db.commit.assert_not_called()


@pytest.mark.parametrize("payload", [{"qty_bad": 2}, {"qty_good": 0, "qty_bad": 0}])
def test_incomplete_print_report_does_not_advance_order(payload):
    db = Mock()
    po = SimpleNamespace(status="in_progress", quantity=24)
    query = db.query.return_value.filter.return_value.with_for_update.return_value
    query.populate_existing.return_value.first.return_value = po
    with pytest.raises(HTTPException) as error:
        request = queue.CompleteProductionRequest(**payload)
        asyncio.run(queue.complete_print(1, request, db=db, current_admin=Mock()))
    assert error.value.status_code == 422
    assert po.status == "in_progress"
    db.commit.assert_not_called()
