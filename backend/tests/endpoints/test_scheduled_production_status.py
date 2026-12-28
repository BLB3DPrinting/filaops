"""`scheduled` is a real production order status, and start and end times are stored (#865)."""
from datetime import datetime, timedelta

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
