"""`scheduled` is a real production order status, and start and end times are stored (#865)."""
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

SHIP = "/api/v1/admin/fulfillment"


class TestScheduledProductionStatus:
    def test_transitions_match_the_services(self):
        from app.core.status_config import (
            get_allowed_production_order_transitions as allowed,
        )

        assert "scheduled" in allowed("draft")
        assert set(allowed("scheduled")) == {"released", "in_progress", "cancelled"}

    def test_dashboard_counts_scheduled_orders(
        self, client, make_product, make_production_order
    ):
        def counts():
            resp = client.get("/api/v1/admin/dashboard/summary")
            assert resp.status_code == 200, resp.text
            production = resp.json()["production"]
            return [production[key] for key in ("draft", "released", "scheduled")]

        draft, released, scheduled = counts()
        product_id = make_product().id
        make_production_order(product_id=product_id, status="scheduled")
        assert counts() == [draft, released, scheduled + 1]
        make_production_order(product_id=product_id, status="released")
        make_production_order(product_id=product_id, status="draft")
        assert counts() == [draft + 1, released + 1, scheduled + 1]

    def test_bulk_update_stores_start_and_end(
        self, client, db, make_product, make_production_order
    ):
        po = make_production_order(product_id=make_product().id, status="scheduled")
        for status in ("in_progress", "completed"):
            resp = client.post(
                f"{SHIP}/bulk-update",
                json={"production_order_ids": [po.id], "new_status": status},
            )
            assert resp.status_code == 200, resp.text
        db.expire_all()
        assert po.actual_start is not None
        assert po.actual_end is not None

    def test_recorded_times_are_kept(
        self, client, db, make_product, make_production_order
    ):
        start, end = datetime(2026, 1, 5, 9), datetime(2026, 1, 5, 17)
        po = make_production_order(product_id=make_product().id, status="scheduled")
        po.actual_start, po.actual_end = start, end
        db.flush()

        resp = client.post(f"{SHIP}/queue/{po.id}/start", json={})
        assert resp.status_code == 200, resp.text
        assert resp.json()["started_at"] == "2026-01-05T09:00:00+00:00"

        for status in ("scheduled", "in_progress", "completed"):
            resp = client.post(
                f"{SHIP}/bulk-update",
                json={"production_order_ids": [po.id], "new_status": status},
            )
            assert resp.status_code == 200, resp.text
        db.expire_all()
        assert (po.actual_start, po.actual_end) == (start, end)

    def test_operation_list_returns_the_schedule(
        self, client, db, make_product, make_production_order, make_work_center
    ):
        from app.models.production_order import ProductionOrderOperation

        po = make_production_order(product_id=make_product().id, status="scheduled")
        start = datetime(2026, 1, 5, 9)
        db.add(ProductionOrderOperation(
            production_order_id=po.id, work_center_id=make_work_center().id,
            sequence=10, status="pending", planned_run_minutes=60,
            scheduled_start=start, scheduled_end=start + timedelta(hours=1),
        ))
        db.flush()
        resp = client.get(f"/api/v1/production-orders/{po.id}/operations")
        assert resp.status_code == 200, resp.text
        [operation] = resp.json()
        assert operation["scheduled_start"].startswith("2026-01-05T09:00")
        assert operation["scheduled_end"].startswith("2026-01-05T10:00")

    @pytest.mark.parametrize("path", ["complete-print", "bulk-update", "pass-qc"])
    def test_finished_goods_are_received_once(
        self, client, db, make_product, make_production_order, make_work_center, path
    ):
        """An end time stored by fulfillment neither blocks nor repeats the receipt."""
        from app.models.inventory import InventoryTransaction
        from app.models.production_order import ProductionOrderOperation
        from app.services.operation_status import update_po_status

        product = make_product(standard_cost=Decimal("5"))
        po = make_production_order(product_id=product.id, status="in_progress", quantity=4)
        operation = ProductionOrderOperation(
            production_order_id=po.id, work_center_id=make_work_center().id,
            sequence=10, status="running", planned_run_minutes=60,
        )
        db.add(operation)
        db.flush()

        if path == "bulk-update":
            resp = client.post(
                f"{SHIP}/bulk-update",
                json={"production_order_ids": [po.id], "new_status": "completed"},
            )
            po.quantity_completed = 4
            db.flush()
        else:
            resp = client.post(f"{SHIP}/queue/{po.id}/complete-print", json={"qty_good": 4})
            if path == "pass-qc":
                assert resp.status_code == 200, resp.text
                resp = client.post(f"{SHIP}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200, resp.text
        db.refresh(po)
        printed_at = po.actual_end
        assert printed_at is not None

        operation.status = "complete"
        db.flush()
        db.refresh(po, ["operations"])
        update_po_status(db, po, created_by="test")
        db.flush()

        received = db.query(InventoryTransaction).filter(
            InventoryTransaction.reference_type == "production_order",
            InventoryTransaction.reference_id == po.id,
            InventoryTransaction.product_id == product.id,
            InventoryTransaction.transaction_type == "receipt",
        )
        if path == "complete-print":
            # The parts still need QC, which is what receives them.
            assert po.status == "printed"
            assert received.count() == 0
            resp = client.post(f"{SHIP}/queue/{po.id}/pass-qc")
            assert resp.status_code == 200, resp.text
            db.refresh(po)

        receipts = received.all()
        assert [int(txn.quantity) for txn in receipts] == [4]
        assert po.completed_at is not None
        assert po.actual_end == printed_at

    def test_operation_completion_locks_and_reloads_the_order(
        self, db, make_product, make_production_order, make_work_center, make_sales_order
    ):
        """QC can post the receipt after this session loaded the order."""
        from sqlalchemy import event, update

        from app.models.inventory import InventoryTransaction
        from app.models.production_order import ProductionOrder, ProductionOrderOperation
        from app.services.operation_status import complete_operation

        po = make_production_order(
            product_id=make_product().id, status="in_progress", quantity=4,
            sales_order_id=make_sales_order().id,
        )
        operation = ProductionOrderOperation(
            production_order_id=po.id, work_center_id=make_work_center().id,
            sequence=10, status="running", planned_run_minutes=60,
        )
        db.add(operation)
        db.flush()
        db.refresh(po)
        received_at = datetime(2026, 1, 5, 17)
        db.execute(
            update(ProductionOrder).where(ProductionOrder.id == po.id)
            .values(status="completed", completed_at=received_at)
            .execution_options(synchronize_session=False)
        )
        assert po.completed_at is None  # still the stale copy

        statements = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        connection = db.connection()
        event.listen(connection, "before_cursor_execute", record)
        try:
            complete_operation(db, po.id, operation.id, quantity_completed=Decimal("4"))
        finally:
            event.remove(connection, "before_cursor_execute", record)

        locks = [text for text in statements if "FOR UPDATE OF" in text]
        assert "FOR UPDATE OF sales_orders" in locks[0]
        assert "FOR UPDATE OF production_orders" in locks[1]
        assert po.completed_at == received_at
        assert db.query(InventoryTransaction).filter(
            InventoryTransaction.reference_type == "production_order",
            InventoryTransaction.reference_id == po.id,
            InventoryTransaction.transaction_type == "receipt",
        ).count() == 0

    def test_printed_order_waits_for_qc_while_operations_run(
        self, client, db, make_product, make_production_order, make_work_center,
        make_sales_order,
    ):
        """Starting a leftover operation must not take the order out of QC."""
        from sqlalchemy import event

        from app.models.production_order import ProductionOrderOperation
        from app.services.operation_status import update_po_status

        product = make_product(standard_cost=Decimal("5"))
        po = make_production_order(
            product_id=product.id, status="in_progress", quantity=4,
            sales_order_id=make_sales_order().id,
        )
        work_center = make_work_center()
        for sequence, status in ((10, "complete"), (20, "running")):
            db.add(ProductionOrderOperation(
                production_order_id=po.id, work_center_id=work_center.id,
                sequence=sequence, status=status, planned_run_minutes=60,
            ))
        db.flush()
        resp = client.post(f"{SHIP}/queue/{po.id}/complete-print", json={"qty_good": 4})
        assert resp.status_code == 200, resp.text
        db.refresh(po)
        update_po_status(db, po, created_by="test")
        assert po.status == "printed"
        db.flush()

        locks = []

        def record(conn, cursor, statement, *args):
            if "FOR UPDATE OF" in statement:
                locks.append(statement)

        connection = db.connection()
        event.listen(connection, "before_cursor_execute", record)
        try:
            resp = client.post(f"{SHIP}/queue/{po.id}/pass-qc")
        finally:
            event.remove(connection, "before_cursor_execute", record)
        assert resp.status_code == 200, resp.text
        assert "FOR UPDATE OF sales_orders" in locks[0]
        assert "FOR UPDATE OF production_orders" in locks[1]
