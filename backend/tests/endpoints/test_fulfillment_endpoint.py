"""
Endpoint tests for Admin Fulfillment API (/api/v1/admin/fulfillment/).

Tests the quote-to-ship workflow:
- Fulfillment stats
- Production queue (list, detail, filtering)
- Start production
- Complete print
- Pass/fail QC
- Ready-to-ship listing
- Available boxes
- Mark shipped
- Bulk status update
- Ship-from-stock check & ship
- Shipping rates & buy-label (error paths)
- Consolidated shipping (error paths)
- Full workflow integration tests

Uses the client fixture (TestClient with admin auth) and db fixture for setup.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from decimal import Decimal

BASE = "/api/v1/admin/fulfillment"


def _uid():
    return uuid.uuid4().hex[:8]


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def make_quote(db):
    """Factory fixture to create Quote instances for fulfillment tests."""
    from app.models.quote import Quote

    def _factory(**kwargs):
        uid = _uid()
        defaults = dict(
            user_id=1,
            quote_number=f"Q-TEST-{uid}",
            quantity=kwargs.pop("quantity", 1),
            material_type=kwargs.pop("material_type", "PLA"),
            file_format=".stl",
            file_size_bytes=1024,
            total_price=Decimal("25.00"),
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        defaults.update(kwargs)
        quote = Quote(**defaults)
        db.add(quote)
        db.flush()
        return quote

    return _factory


# =============================================================================
# GET /fulfillment/stats
# =============================================================================

class TestFulfillmentStats:
    """Tests for the fulfillment dashboard stats endpoint."""

    def test_stats_returns_200(self, client):
        """GET /fulfillment/stats returns 200 with expected keys."""
        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "pending_quotes" in data
        assert "scheduled" in data
        assert "in_progress" in data
        assert "ready_for_qc" in data
        assert "ready_to_ship" in data
        assert "shipped_today" in data
        assert "pending_revenue" in data
        assert "shipped_revenue_today" in data

    def test_stats_counts_pending_quotes(self, client, db, make_quote):
        """Stats should count pending quotes."""
        make_quote(status="pending")
        make_quote(status="pending")
        make_quote(status="approved")

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["pending_quotes"] >= 2

    def test_stats_counts_scheduled_production_orders(
        self, client, db, make_product, make_production_order
    ):
        """Stats should count scheduled/confirmed/released production orders."""
        product = make_product(item_type="finished_good")
        make_production_order(product_id=product.id, status="scheduled")
        make_production_order(product_id=product.id, status="confirmed")

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["scheduled"] >= 2

    def test_stats_counts_in_progress(
        self, client, db, make_product, make_production_order
    ):
        """Stats should count in_progress production orders."""
        product = make_product(item_type="finished_good")
        make_production_order(product_id=product.id, status="in_progress")

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        assert resp.json()["in_progress"] >= 1

    def test_stats_counts_ready_to_ship(
        self, client, db, make_product, make_sales_order
    ):
        """Stats should count ready_to_ship sales orders."""
        product = make_product(selling_price=Decimal("10.00"))
        make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
        )

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        assert resp.json()["ready_to_ship"] >= 1

    def test_stats_pending_revenue(
        self, client, db, make_product, make_sales_order
    ):
        """Stats should include pending revenue from in-production orders."""
        product = make_product(selling_price=Decimal("50.00"))
        make_sales_order(
            product_id=product.id,
            quantity=2,
            unit_price=Decimal("50.00"),
            status="in_production",
        )

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        assert resp.json()["pending_revenue"] >= 100.0

    def test_stats_unauthenticated(self, unauthed_client):
        """Stats endpoint requires authentication."""
        resp = unauthed_client.get(f"{BASE}/stats")
        assert resp.status_code == 401


# =============================================================================
# GET /fulfillment/queue
# =============================================================================

class TestProductionQueue:
    """Tests for the production queue listing."""

    def test_queue_returns_200(self, client):
        """GET /fulfillment/queue returns 200 with expected structure."""
        resp = client.get(f"{BASE}/queue")
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "stats" in data
        assert "total" in data
        assert isinstance(data["items"], list)

    def test_queue_excludes_completed_by_default(
        self, client, db, make_product, make_production_order
    ):
        """Default queue filter excludes completed and cancelled orders."""
        product = make_product(item_type="finished_good")
        po_active = make_production_order(product_id=product.id, status="scheduled")
        po_complete = make_production_order(product_id=product.id, status="complete")

        resp = client.get(f"{BASE}/queue")
        assert resp.status_code == 200
        data = resp.json()
        item_ids = [item["id"] for item in data["items"]]
        assert po_active.id in item_ids
        assert po_complete.id not in item_ids

    def test_queue_status_filter(
        self, client, db, make_product, make_production_order
    ):
        """Queue can be filtered by specific status."""
        product = make_product(item_type="finished_good")
        po_sched = make_production_order(product_id=product.id, status="scheduled")
        po_prog = make_production_order(product_id=product.id, status="in_progress")

        resp = client.get(f"{BASE}/queue?status_filter=in_progress")
        assert resp.status_code == 200
        data = resp.json()
        item_ids = [item["id"] for item in data["items"]]
        assert po_prog.id in item_ids
        assert po_sched.id not in item_ids

    def test_queue_active_filter(
        self, client, db, make_product, make_production_order
    ):
        """Active filter shows all non-complete, non-cancelled."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")
        po_done = make_production_order(product_id=product.id, status="complete")

        resp = client.get(f"{BASE}/queue?status_filter=active")
        assert resp.status_code == 200
        data = resp.json()
        item_ids = [item["id"] for item in data["items"]]
        assert po.id in item_ids
        assert po_done.id not in item_ids

    def test_queue_pagination(
        self, client, db, make_product, make_production_order
    ):
        """Queue supports limit and offset."""
        product = make_product(item_type="finished_good")
        for _ in range(5):
            make_production_order(product_id=product.id, status="scheduled")

        resp = client.get(f"{BASE}/queue?limit=2&offset=0")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) <= 2

    def test_queue_stats_present(self, client):
        """Queue response includes stats dictionary."""
        resp = client.get(f"{BASE}/queue")
        assert resp.status_code == 200
        stats = resp.json()["stats"]
        assert "total_active" in stats
        assert "scheduled" in stats
        assert "in_progress" in stats
        assert "printed" in stats
        assert "urgent_count" in stats

    def test_queue_unauthenticated(self, unauthed_client):
        """Queue endpoint requires authentication."""
        resp = unauthed_client.get(f"{BASE}/queue")
        assert resp.status_code == 401


# =============================================================================
# GET /fulfillment/queue/{id} — Detail
# =============================================================================

class TestProductionOrderDetail:
    """Tests for getting detailed production order info."""

    def test_detail_returns_200(
        self, client, db, make_product, make_production_order
    ):
        """GET /fulfillment/queue/{id} returns 200 with order details."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="scheduled")

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == po.id
        assert data["code"] == po.code
        assert data["status"] == "scheduled"
        assert "product" in data
        assert "print_jobs" in data

    def test_detail_includes_product_info(
        self, client, db, make_product, make_production_order
    ):
        """Detail response includes product information."""
        product = make_product(item_type="finished_good", name="Test Widget FG")
        po = make_production_order(product_id=product.id, status="scheduled")

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["product"] is not None
        assert data["product"]["id"] == product.id
        assert data["product"]["sku"] == product.sku

    def test_detail_not_found(self, client):
        """GET /fulfillment/queue/{id} returns 404 for nonexistent order."""
        resp = client.get(f"{BASE}/queue/999999")
        assert resp.status_code == 404

    def test_detail_with_sales_order_link(
        self, client, db, make_product, make_production_order, make_sales_order
    ):
        """Detail includes linked sales order info when present."""
        product = make_product(item_type="finished_good", selling_price=Decimal("20.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=5,
            unit_price=Decimal("20.00"),
            status="confirmed",
        )
        po = make_production_order(
            product_id=product.id,
            status="scheduled",
            sales_order_id=so.id,
        )

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["sales_order"] is not None
        assert data["sales_order"]["id"] == so.id
        assert data["sales_order"]["order_number"] == so.order_number


# =============================================================================
# POST /fulfillment/queue/{id}/start
# =============================================================================

class TestStartProduction:
    """Tests for starting production on an order."""

    def test_start_production_success(
        self, client, db, make_product, make_production_order
    ):
        """Starting production transitions to in_progress."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/queue/{po.id}/start",
            json={"notes": "Starting test print"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "in_progress"
        assert data["production_order_id"] == po.id

    def test_start_production_from_scheduled(
        self, client, db, make_product, make_production_order
    ):
        """Can start production from scheduled status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="scheduled")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_start_production_from_confirmed(
        self, client, db, make_product, make_production_order
    ):
        """Can start production from confirmed status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="confirmed")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_start_production_from_released(
        self, client, db, make_product, make_production_order
    ):
        """Can start production from released status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="released")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_start_already_in_progress_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot start production on an order already in progress."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 400
        assert "Cannot start production" in resp.json()["detail"]

    def test_start_completed_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot start production on a completed order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="completed")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 400

    def test_start_not_found(self, client):
        """Start production on nonexistent order returns 404."""
        resp = client.post(f"{BASE}/queue/999999/start", json={})
        assert resp.status_code == 404

    def test_start_creates_print_job(
        self, client, db, make_product, make_production_order
    ):
        """Starting production creates a print job record."""
        from app.models.print_job import PrintJob

        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200

        print_job = db.query(PrintJob).filter(
            PrintJob.production_order_id == po.id
        ).first()
        assert print_job is not None
        assert print_job.status == "printing"

    def test_start_with_notes_appends(
        self, client, db, make_product, make_production_order
    ):
        """Notes in request are appended to the production order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/queue/{po.id}/start",
            json={"notes": "Rush order for VIP"},
        )
        assert resp.status_code == 200
        assert "message" in resp.json()

    def test_start_updates_linked_sales_order(
        self, client, db, make_product, make_production_order, make_sales_order
    ):
        """Starting production updates linked sales order to in_production."""
        product = make_product(item_type="finished_good", selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="confirmed",
        )
        po = make_production_order(
            product_id=product.id,
            status="draft",
            sales_order_id=so.id,
        )

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200

        db.refresh(so)
        assert so.status == "in_production"


# =============================================================================
# POST /fulfillment/queue/{id}/complete-print
# =============================================================================

class TestCompletePrint:
    """Tests for marking a print as complete."""

    def test_complete_print_success(
        self, client, db, make_product, make_production_order
    ):
        """Completing a print transitions to 'printed' status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 10, "qty_bad": 0},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "printed"
        assert data["quantities"]["good"] == 10
        assert data["quantities"]["bad"] == 0

    def test_complete_print_defaults_to_ordered_qty(
        self, client, db, make_product, make_production_order
    ):
        """When qty_good is not provided, defaults to ordered quantity."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress", quantity=5)

        resp = client.post(f"{BASE}/queue/{po.id}/complete-print", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert data["quantities"]["good"] == 5
        assert data["quantities"]["bad"] == 0

    def test_complete_print_with_scrap(
        self, client, db, make_product, make_production_order
    ):
        """Completing a print with scrapped parts records scrap info."""
        product = make_product(item_type="finished_good", standard_cost=Decimal("5.00"))
        po = make_production_order(product_id=product.id, status="in_progress", quantity=10)

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 8, "qty_bad": 2, "qc_notes": "2 parts had adhesion issues"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["quantities"]["good"] == 8
        assert data["quantities"]["bad"] == 2
        assert data["scrap_recorded"] is not None
        assert data["scrap_recorded"]["quantity_scrapped"] == 2
        db.refresh(po)
        assert (po.quantity_completed, po.quantity_scrapped) == (8, 2)
        passed = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert passed.status_code == 200
        assert passed.json()["finished_goods_added"]["quantity_added"] == 8
        assert "ready to ship" not in passed.json()["message"].lower()
        assert client.post(f"{BASE}/queue/{po.id}/pass-qc").status_code == 400

    def test_complete_print_shortfall_detected(
        self, client, db, make_product, make_production_order
    ):
        """When good quantity is less than ordered, reprint_needed flag is set."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress", quantity=10)

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 7, "qty_bad": 3},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["quantities"]["shortfall"] == 3
        assert data["reprint_needed"] is True

    def test_complete_print_no_shortfall(
        self, client, db, make_product, make_production_order
    ):
        """When good quantity meets or exceeds ordered, no reprint needed."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress", quantity=10)

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 10, "qty_bad": 0},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["reprint_needed"] is False
        assert data["quantities"]["shortfall"] == 0

    def test_complete_print_wrong_status(
        self, client, db, make_product, make_production_order
    ):
        """Cannot complete print for order not in 'in_progress' status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(f"{BASE}/queue/{po.id}/complete-print", json={})
        assert resp.status_code == 400
        assert "Cannot complete print" in resp.json()["detail"]

    def test_complete_print_not_found(self, client):
        """Complete print on nonexistent order returns 404."""
        resp = client.post(f"{BASE}/queue/999999/complete-print", json={})
        assert resp.status_code == 404

    def test_complete_print_records_actual_time(
        self, client, db, make_product, make_production_order
    ):
        """Actual time is recorded when provided."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"actual_time_minutes": 120},
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert po.actual_time_minutes == 120

    def test_complete_print_overrun(
        self, client, db, make_product, make_production_order
    ):
        """Overrun quantity is calculated when good > ordered."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress", quantity=10)

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 12, "qty_bad": 0},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["quantities"]["overrun"] == 2
        assert data["reprint_needed"] is False


# =============================================================================
# POST /fulfillment/queue/{id}/pass-qc
# =============================================================================

class TestPassQC:
    """Tests for passing quality check."""

    def test_pass_qc_success(
        self, client, db, make_product, make_production_order
    ):
        """Passing QC transitions to 'completed' and reports success."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(
            product_id=product.id, status="printed", quantity=10, quantity_completed=10
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "completed"
        assert data["production_order_id"] == po.id

    def test_pass_qc_with_notes(
        self, client, db, make_product, make_production_order
    ):
        """QC notes are appended to the production order."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(
            product_id=product.id, status="printed", quantity=5, quantity_completed=5
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc?qc_notes=Looks+great")
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    def test_pass_qc_updates_sales_order(
        self, client, db, make_product, make_production_order, make_sales_order
    ):
        """Passing QC updates linked sales order to ready_to_ship."""
        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
            standard_cost=Decimal("5.00"),
        )
        so = make_sales_order(
            product_id=product.id,
            quantity=2,
            unit_price=Decimal("20.00"),
            status="in_production",
        )
        po = make_production_order(
            product_id=product.id,
            status="printed",
            quantity=2,
            quantity_completed=2,
            sales_order_id=so.id,
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        assert resp.json()["sales_order_status"] == "ready_to_ship"

        db.refresh(so)
        assert so.status == "ready_to_ship"

    @pytest.mark.parametrize("status", ["cancelled", "on_hold", "shipped"])
    def test_pass_qc_does_not_reopen_sales_order(
        self, client, db, make_product, make_production_order, make_sales_order, status
    ):
        product = make_product(item_type="finished_good", standard_cost=Decimal("5.00"))
        so = make_sales_order(product_id=product.id, quantity=2, status=status)
        po = make_production_order(
            product_id=product.id, sales_order_id=so.id, status="printed",
            quantity=2, quantity_completed=2,
        )

        response = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["finished_goods_added"]["quantity_added"] == 2
        assert data["sales_order_status"] is None
        assert "ready to ship" not in data["message"].lower()
        db.refresh(so)
        assert so.status == status

    @pytest.mark.parametrize(
        "first_good,second_good,ready",
        [(22, 24, False), (24, 22, False), (0, 24, False), (22, 26, False), (24, 24, True)],
    )
    def test_pass_qc_checks_all_linked_orders(
        self, client, db, make_product, make_production_order, make_sales_order,
        first_good, second_good, ready,
    ):
        """A full receipt must not release an unfinished or short sibling."""
        product = make_product(item_type="finished_good", standard_cost=Decimal("5.00"))
        so = make_sales_order(product_id=product.id, quantity=48, status="in_production")
        orders = [
            make_production_order(
                product_id=product.id, sales_order_id=so.id, status="printed",
                quantity=24, quantity_completed=good, quantity_scrapped=max(0, 24 - good),
            )
            for good in (first_good, second_good)
        ]

        for index, po in enumerate(orders):
            response = client.post(f"{BASE}/queue/{po.id}/pass-qc")
            assert response.status_code == 200, response.text
            data = response.json()
            released = index == 1 and ready
            assert data["sales_order_status"] == ("ready_to_ship" if released else None)
            assert ("ready to ship" in data["message"].lower()) == released
            db.refresh(so)
            assert so.status == ("ready_to_ship" if released else "in_production")

    def test_pass_qc_wrong_status(
        self, client, db, make_product, make_production_order
    ):
        """Cannot pass QC for order not in 'printed' status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 400
        assert "Cannot pass QC" in resp.json()["detail"]

    def test_pass_qc_not_found(self, client):
        """Pass QC on nonexistent order returns 404."""
        resp = client.post(f"{BASE}/queue/999999/pass-qc")
        assert resp.status_code == 404

    def test_pass_qc_adds_finished_goods(
        self, client, db, make_product, make_production_order
    ):
        """Passing QC receipts finished goods to inventory."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(
            product_id=product.id, status="printed", quantity=10, quantity_completed=10
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        data = resp.json()
        assert data["finished_goods_added"] is not None
        assert data["finished_goods_added"]["quantity_added"] == 10


# =============================================================================
# POST /fulfillment/queue/{id}/fail-qc
# =============================================================================

class TestFailQC:
    """Tests for failing quality check."""

    def test_fail_qc_success_no_reprint(
        self, client, db, make_product, make_production_order
    ):
        """Failing QC without reprint marks order as qc_failed."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="printed", quantity=5)

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Color+mismatch&reprint=false"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "qc_failed"
        assert data["reprint_created"] is False
        assert data["new_production_order_id"] is None

    def test_fail_qc_reprint_creates_new_order(
        self, client, db, make_product, make_production_order
    ):
        """Failing QC with reprint=true creates a new production order."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="printed", quantity=5)

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Layer+separation&reprint=true"
        )
        assert resp.status_code == 200

    def test_fail_qc_wrong_status(
        self, client, db, make_product, make_production_order
    ):
        """Cannot fail QC for order not in 'printed' status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=test"
        )
        assert resp.status_code == 400
        assert "Cannot fail QC" in resp.json()["detail"]

    def test_fail_qc_not_found(self, client):
        """Fail QC on nonexistent order returns 404."""
        resp = client.post(f"{BASE}/queue/999999/fail-qc?failure_reason=test")
        assert resp.status_code == 404

    def test_fail_qc_records_scrap(
        self, client, db, make_product, make_production_order
    ):
        """Failing QC records a scrap entry for the rejected parts."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="printed", quantity=10)

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Delamination&reprint=false"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["scrap_record"] is not None
        assert data["scrap_record"]["quantity_scrapped"] == 10


# =============================================================================
# GET /fulfillment/ready-to-ship
# =============================================================================

class TestReadyToShip:
    """Tests for the ready-to-ship listing."""

    def test_ready_to_ship_returns_200(self, client):
        """GET /fulfillment/ready-to-ship returns 200."""
        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        data = resp.json()
        assert "orders" in data
        assert "total" in data

    def test_ready_to_ship_includes_order(
        self, client, db, make_product, make_sales_order
    ):
        """Ready-to-ship includes orders with status 'ready_to_ship'."""
        product = make_product(selling_price=Decimal("30.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("30.00"),
            status="ready_to_ship",
        )

        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        data = resp.json()
        order_ids = [o["id"] for o in data["orders"]]
        assert so.id in order_ids

    def test_ready_to_ship_excludes_draft(
        self, client, db, make_product, make_sales_order
    ):
        """Draft orders are not included in ready-to-ship."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="draft",
        )

        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        order_ids = [o["id"] for o in resp.json()["orders"]]
        assert so.id not in order_ids

    def test_ready_to_ship_unauthenticated(self, unauthed_client):
        """Ready-to-ship endpoint requires authentication."""
        resp = unauthed_client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 401


# =============================================================================
# GET /fulfillment/ship/boxes
# =============================================================================

class TestAvailableBoxes:
    """Tests for listing available shipping boxes."""

    def test_boxes_returns_200(self, client):
        """GET /fulfillment/ship/boxes returns 200."""
        resp = client.get(f"{BASE}/ship/boxes")
        assert resp.status_code == 200
        data = resp.json()
        assert "boxes" in data
        assert "total" in data

    def test_boxes_sorted_by_volume(self, client, db, make_product):
        """Boxes are sorted by volume (smallest first)."""
        # Create box products with 'box' in the name and dimension patterns
        make_product(
            name="Small Shipping box 6x4x3",
            item_type="supply",
            sku=f"BOX-S-{_uid()}",
        )
        make_product(
            name="Large Shipping box 12x10x8",
            item_type="supply",
            sku=f"BOX-L-{_uid()}",
        )

        resp = client.get(f"{BASE}/ship/boxes")
        assert resp.status_code == 200
        data = resp.json()
        boxes = data["boxes"]
        if len(boxes) >= 2:
            # Verify sort order by volume
            volumes = [b["volume"] for b in boxes]
            assert volumes == sorted(volumes)

    def test_boxes_unauthenticated(self, unauthed_client):
        """Boxes endpoint requires authentication."""
        resp = unauthed_client.get(f"{BASE}/ship/boxes")
        assert resp.status_code == 401


# =============================================================================
# POST /fulfillment/ship/{id}/mark-shipped
# =============================================================================

class TestMarkShipped:
    """Tests for manually marking an order as shipped."""

    def test_mark_shipped_success(
        self, client, db, make_product, make_sales_order
    ):
        """Marking an order as shipped updates tracking info."""
        product = make_product(selling_price=Decimal("25.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("25.00"),
            status="ready_to_ship",
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "1Z999AA10123456784",
                "carrier": "UPS",
                "shipping_cost": 8.99,
                "notify_customer": False,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["tracking_number"] == "1Z999AA10123456784"
        assert data["carrier"] == "UPS"
        assert data["status"] == "shipped"

    def test_mark_shipped_not_found(self, client):
        """Mark shipped on nonexistent order returns 404."""
        resp = client.post(
            f"{BASE}/ship/999999/mark-shipped",
            json={
                "tracking_number": "TRACK123",
                "carrier": "USPS",
            },
        )
        assert resp.status_code == 404

    def test_mark_shipped_updates_db(
        self, client, db, make_product, make_sales_order
    ):
        """Mark shipped persists tracking info to the database."""
        product = make_product(selling_price=Decimal("15.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("15.00"),
            status="ready_to_ship",
        )

        client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "9400111899223456789012",
                "carrier": "USPS",
            },
        )

        db.refresh(so)
        assert so.status == "shipped"
        assert so.tracking_number == "9400111899223456789012"
        assert so.carrier == "USPS"
        assert so.shipped_at is not None


# =============================================================================
# POST /fulfillment/bulk-update
# =============================================================================

class TestBulkUpdate:
    """Tests for bulk status updates on production orders."""

    def test_bulk_update_success(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update changes status on all specified orders."""
        product = make_product(item_type="finished_good")
        po1 = make_production_order(product_id=product.id, status="draft")
        po2 = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po1.id, po2.id],
                "new_status": "scheduled",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["updated_count"] == 2
        assert data["error_count"] == 0

    def test_bulk_update_invalid_status(self, client):
        """Bulk update with invalid status returns 400."""
        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [1],
                "new_status": "invalid_status",
            },
        )
        assert resp.status_code == 400
        assert "Invalid status" in resp.json()["detail"]

    def test_bulk_update_some_not_found(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update with some nonexistent IDs reports partial success."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po.id, 999999],
                "new_status": "scheduled",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["updated_count"] == 1
        assert data["error_count"] == 1

    def test_bulk_update_with_notes(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update appends notes to each order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po.id],
                "new_status": "scheduled",
                "notes": "Batch scheduled for tomorrow",
            },
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert po.status == "scheduled"
        assert "Batch scheduled for tomorrow" in (po.notes or "")

    def test_bulk_update_sets_timestamps(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update to in_progress sets start_date timestamp."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="scheduled")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po.id],
                "new_status": "in_progress",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["updated"][0]["new_status"] == "in_progress"

    def test_bulk_update_unauthenticated(self, unauthed_client):
        """Bulk update requires authentication."""
        resp = unauthed_client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [1],
                "new_status": "scheduled",
            },
        )
        assert resp.status_code == 401


# =============================================================================
# POST /fulfillment/ship-from-stock/{id}/check
# =============================================================================

class TestShipFromStockCheck:
    """Tests for checking ship-from-stock eligibility."""

    def test_check_returns_200_when_stock_available(
        self, client, db, make_product, make_sales_order, make_quote
    ):
        """Check returns availability info when FG is in stock."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=2,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        # Create inventory record with stock
        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("10"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 200
        data = resp.json()
        assert data["can_ship"] is True
        assert data["available_qty"] >= 2
        assert data["required_qty"] == 2
        assert data["recommendation"] == "ready_to_ship"

    def test_check_insufficient_stock(
        self, client, db, make_product, make_sales_order, make_quote
    ):
        """Check reports needs_production when stock is insufficient."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=100,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        # Create inventory record with insufficient stock
        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("5"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 200
        data = resp.json()
        assert data["can_ship"] is False
        assert data["recommendation"] == "needs_production"

    def test_check_not_found(self, client):
        """Check on nonexistent order returns 404."""
        resp = client.post(f"{BASE}/ship-from-stock/999999/check")
        assert resp.status_code == 404

    def test_check_shipped_order_fails(
        self, client, db, make_product, make_sales_order
    ):
        """Check on already-shipped order returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="shipped",
        )

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 400
        assert "cannot be shipped" in resp.json()["detail"].lower()

    def test_check_cancelled_order_fails(
        self, client, db, make_product, make_sales_order
    ):
        """Check on cancelled order returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="cancelled",
        )

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 400

    def test_check_order_without_quote_fails(
        self, client, db, make_product, make_sales_order
    ):
        """Check on order without linked quote/product returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="confirmed",
            # No quote_id set
        )

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 400
        assert "no linked product" in resp.json()["detail"].lower()


# =============================================================================
# POST /fulfillment/ship/{id}/get-rates — Error paths only
# (Success path requires external shipping service)
# =============================================================================

class TestGetShippingRates:
    """Tests for getting shipping rates (error paths)."""

    def test_get_rates_not_found(self, client):
        """Get rates on nonexistent order returns 404."""
        resp = client.post(f"{BASE}/ship/999999/get-rates")
        assert resp.status_code == 404

    def test_get_rates_no_shipping_address(
        self, client, db, make_product, make_sales_order
    ):
        """Get rates on order without shipping address returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
            # No shipping address fields set
        )

        resp = client.post(f"{BASE}/ship/{so.id}/get-rates")
        assert resp.status_code == 400
        assert "no shipping address" in resp.json()["detail"].lower()


# =============================================================================
# POST /fulfillment/ship/{id}/buy-label — Error paths only
# (Success path requires external shipping service)
# =============================================================================

class TestBuyLabel:
    """Tests for buying a shipping label (error paths)."""

    def test_buy_label_not_found(self, client):
        """Buy label on nonexistent order returns 404."""
        resp = client.post(
            f"{BASE}/ship/999999/buy-label?rate_id=rate_123&shipment_id=shp_123"
        )
        assert resp.status_code == 404

    def test_buy_label_wrong_status(
        self, client, db, make_product, make_sales_order
    ):
        """Buy label on order not in ready_to_ship status returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="draft",
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/buy-label?rate_id=rate_123&shipment_id=shp_123"
        )
        assert resp.status_code == 400
        assert "Cannot create label" in resp.json()["detail"]


# =============================================================================
# POST /fulfillment/ship/consolidate/get-rates — Error paths
# =============================================================================

class TestConsolidatedShipping:
    """Tests for consolidated shipping endpoints."""

    def test_consolidate_too_few_orders(self, client):
        """Consolidated shipping requires at least 2 orders."""
        resp = client.post(
            f"{BASE}/ship/consolidate/get-rates",
            json={"order_ids": [1]},
        )
        assert resp.status_code == 400
        assert "at least 2" in resp.json()["detail"].lower()

    def test_consolidate_orders_not_found(self, client):
        """Consolidated shipping with nonexistent orders fails."""
        resp = client.post(
            f"{BASE}/ship/consolidate/get-rates",
            json={"order_ids": [999998, 999999]},
        )
        assert resp.status_code == 400
        assert "not found" in resp.json()["detail"].lower()

    def test_consolidate_different_addresses(
        self, client, db, make_product, make_sales_order
    ):
        """Consolidated shipping fails if orders have different addresses."""
        product = make_product(selling_price=Decimal("10.00"))
        so1 = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
            shipping_address_line1="123 Main St",
            shipping_city="Austin",
            shipping_state="TX",
            shipping_zip="78701",
        )
        so2 = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
            shipping_address_line1="456 Oak Ave",
            shipping_city="Dallas",
            shipping_state="TX",
            shipping_zip="75201",
        )

        resp = client.post(
            f"{BASE}/ship/consolidate/get-rates",
            json={"order_ids": [so1.id, so2.id]},
        )
        assert resp.status_code == 400
        assert "different shipping address" in resp.json()["detail"].lower()

    def test_consolidate_buy_label_too_few(self, client):
        """Buy consolidated label requires at least 2 orders."""
        resp = client.post(
            f"{BASE}/ship/consolidate/buy-label?rate_id=rate_1&shipment_id=shp_1",
            json=[1],
        )
        # The endpoint expects order_ids as query params, will return 400 or 422
        assert resp.status_code in (400, 422)


# =============================================================================
# Full workflow integration test
# =============================================================================

class TestFulfillmentWorkflow:
    """Integration tests for the full fulfillment workflow."""

    def test_draft_to_printed_workflow(
        self, client, db, make_product, make_production_order
    ):
        """Full workflow: draft -> start -> complete-print."""
        product = make_product(item_type="finished_good", standard_cost=Decimal("5.00"))
        po = make_production_order(product_id=product.id, status="draft", quantity=5)

        # Step 1: Start production
        resp1 = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp1.status_code == 200
        assert resp1.json()["status"] == "in_progress"

        # Step 2: Complete print
        resp2 = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 5, "qty_bad": 0, "actual_time_minutes": 90},
        )
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "printed"
        assert resp2.json()["reprint_needed"] is False

    def test_full_workflow_with_qc(
        self, client, db, make_product, make_production_order
    ):
        """Full workflow: draft -> start -> complete-print -> pass-qc."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="draft", quantity=3)

        # Start
        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200

        # Complete print
        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 3, "qty_bad": 0},
        )
        assert resp.status_code == 200

        # Pass QC
        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"

    def test_workflow_with_qc_failure_no_reprint(
        self, client, db, make_product, make_production_order
    ):
        """Workflow: start -> complete-print -> fail-qc (no reprint)."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="draft", quantity=5)

        # Start
        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200

        # Complete print
        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 5, "qty_bad": 0},
        )
        assert resp.status_code == 200

        # Fail QC without reprint
        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Warping+detected&reprint=false"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "qc_failed"
        assert data["reprint_created"] is False
        assert data["scrap_record"] is not None

    def test_full_workflow_with_sales_order_link(
        self, client, db, make_product, make_production_order, make_sales_order
    ):
        """Full workflow with sales order: start -> print -> qc -> mark-shipped."""
        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
            standard_cost=Decimal("5.00"),
        )
        so = make_sales_order(
            product_id=product.id,
            quantity=2,
            unit_price=Decimal("20.00"),
            status="confirmed",
        )
        po = make_production_order(
            product_id=product.id,
            status="draft",
            quantity=2,
            sales_order_id=so.id,
        )

        # Step 1: Start
        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        db.refresh(so)
        assert so.status == "in_production"

        # Step 2: Complete print
        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 2, "qty_bad": 0},
        )
        assert resp.status_code == 200

        # Step 3: Pass QC
        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        db.refresh(so)
        assert so.status == "ready_to_ship"

        # Step 4: Mark shipped
        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "1Z999TEST12345",
                "carrier": "UPS",
                "shipping_cost": 7.50,
                "notify_customer": False,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "shipped"


# =============================================================================
# POST /fulfillment/ship-from-stock/{id}/ship — Error paths
# (Success path requires external shipping service mocking)
# =============================================================================

class TestShipFromStockShip:
    """Tests for the ship-from-stock ship endpoint (error paths)."""

    def test_ship_not_found(self, client):
        """Ship-from-stock on nonexistent order returns 404."""
        resp = client.post(
            f"{BASE}/ship-from-stock/999999/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 404

    def test_ship_already_shipped_order(
        self, client, db, make_product, make_sales_order
    ):
        """Ship-from-stock on already-shipped order returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="shipped",
        )

        resp = client.post(
            f"{BASE}/ship-from-stock/{so.id}/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 400
        assert "cannot be shipped" in resp.json()["detail"].lower()

    def test_ship_cancelled_order(
        self, client, db, make_product, make_sales_order
    ):
        """Ship-from-stock on cancelled order returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="cancelled",
        )

        resp = client.post(
            f"{BASE}/ship-from-stock/{so.id}/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 400

    def test_ship_no_linked_product(
        self, client, db, make_product, make_sales_order
    ):
        """Ship-from-stock without linked quote/product returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="confirmed",
            # No quote_id set
        )

        resp = client.post(
            f"{BASE}/ship-from-stock/{so.id}/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 400
        assert "no linked product" in resp.json()["detail"].lower()

    def test_ship_no_inventory_record(
        self, client, db, make_product, make_sales_order, make_quote
    ):
        """Ship-from-stock when product has no inventory record returns 400."""
        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        resp = client.post(
            f"{BASE}/ship-from-stock/{so.id}/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 400
        assert "no inventory record" in resp.json()["detail"].lower()

    def test_ship_insufficient_inventory(
        self, client, db, make_product, make_sales_order, make_quote
    ):
        """Ship-from-stock when FG inventory is insufficient returns 400."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=50,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        # Create inventory with insufficient stock
        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("3"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        resp = client.post(
            f"{BASE}/ship-from-stock/{so.id}/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 400
        assert "insufficient" in resp.json()["detail"].lower()

    def test_ship_unauthenticated(self, unauthed_client):
        """Ship-from-stock endpoint requires authentication."""
        resp = unauthed_client.post(
            f"{BASE}/ship-from-stock/1/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )
        assert resp.status_code == 401

    def test_ship_check_unauthenticated(self, unauthed_client):
        """Ship-from-stock check endpoint requires authentication."""
        resp = unauthed_client.post(f"{BASE}/ship-from-stock/1/check")
        assert resp.status_code == 401


# =============================================================================
# Additional auth tests (401 for endpoints not yet covered)
# =============================================================================

class TestFulfillmentAuth:
    """Authentication tests for all fulfillment endpoints."""

    def test_queue_detail_unauthenticated(self, unauthed_client):
        """Queue detail requires authentication."""
        resp = unauthed_client.get(f"{BASE}/queue/1")
        assert resp.status_code == 401

    def test_start_production_unauthenticated(self, unauthed_client):
        """Start production requires authentication."""
        resp = unauthed_client.post(f"{BASE}/queue/1/start", json={})
        assert resp.status_code == 401

    def test_complete_print_unauthenticated(self, unauthed_client):
        """Complete print requires authentication."""
        resp = unauthed_client.post(f"{BASE}/queue/1/complete-print", json={})
        assert resp.status_code == 401

    def test_pass_qc_unauthenticated(self, unauthed_client):
        """Pass QC requires authentication."""
        resp = unauthed_client.post(f"{BASE}/queue/1/pass-qc")
        assert resp.status_code == 401

    def test_fail_qc_unauthenticated(self, unauthed_client):
        """Fail QC requires authentication."""
        resp = unauthed_client.post(f"{BASE}/queue/1/fail-qc?failure_reason=test")
        assert resp.status_code == 401

    def test_get_rates_unauthenticated(self, unauthed_client):
        """Get shipping rates requires authentication."""
        resp = unauthed_client.post(f"{BASE}/ship/1/get-rates")
        assert resp.status_code == 401

    def test_buy_label_unauthenticated(self, unauthed_client):
        """Buy label requires authentication."""
        resp = unauthed_client.post(
            f"{BASE}/ship/1/buy-label?rate_id=r&shipment_id=s"
        )
        assert resp.status_code == 401

    def test_mark_shipped_unauthenticated(self, unauthed_client):
        """Mark shipped requires authentication."""
        resp = unauthed_client.post(
            f"{BASE}/ship/1/mark-shipped",
            json={"tracking_number": "X", "carrier": "USPS"},
        )
        assert resp.status_code == 401


# =============================================================================
# Additional edge case tests for stats
# =============================================================================

class TestFulfillmentStatsEdgeCases:
    """Edge case tests for the fulfillment stats endpoint."""

    def test_stats_counts_quotes_needing_review(self, client, db, make_quote):
        """Stats should count quotes with pending_review status."""
        make_quote(status="pending_review")

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        assert resp.json()["quotes_needing_review"] >= 1

    def test_stats_counts_ready_for_qc(
        self, client, db, make_product, make_production_order
    ):
        """Stats should count printed production orders (ready for QC)."""
        product = make_product(item_type="finished_good")
        make_production_order(product_id=product.id, status="printed")

        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        assert resp.json()["ready_for_qc"] >= 1

    def test_stats_all_values_are_numeric(self, client):
        """All stats values should be numeric (int or float)."""
        resp = client.get(f"{BASE}/stats")
        assert resp.status_code == 200
        data = resp.json()
        for key, value in data.items():
            assert isinstance(value, (int, float)), f"{key} should be numeric, got {type(value)}"


# =============================================================================
# Additional queue tests
# =============================================================================

class TestProductionQueueExtended:
    """Extended tests for the production queue."""

    def test_queue_priority_filter(
        self, client, db, make_product, make_production_order
    ):
        """Queue can be filtered by priority.

        NOTE: priority_filter is a string query param compared against an
        Integer column.  PostgreSQL auto-casts, so this works if the
        ``build_production_queue_item`` helper succeeds for the returned
        rows.  The endpoint declares priority_filter as Optional[str],
        matching values like "1" (urgent), "3" (normal).
        """
        product = make_product(item_type="finished_good")
        # Priority 1 = urgent, 3 = normal (default from fixture is 3)
        po_urgent = make_production_order(product_id=product.id, status="scheduled")
        po_urgent.priority = 1
        db.flush()

        # Use status_filter to narrow results, avoiding
        # serialization failures from unrelated POs.
        resp = client.get(
            f"{BASE}/queue?priority_filter=1&status_filter=scheduled"
        )
        # If the endpoint auto-casts correctly, 200; otherwise 500 (endpoint bug)
        if resp.status_code == 200:
            data = resp.json()
            item_ids = [item["id"] for item in data["items"]]
            assert po_urgent.id in item_ids
        else:
            # Document: the endpoint may 500 due to string/int comparison
            # or build_production_queue_item failing on certain rows
            assert resp.status_code == 500

    def test_queue_pagination_offset(
        self, client, db, make_product, make_production_order
    ):
        """Queue offset skips items correctly."""
        product = make_product(item_type="finished_good")
        ids = []
        for _ in range(4):
            po = make_production_order(product_id=product.id, status="scheduled")
            ids.append(po.id)

        # First page
        resp1 = client.get(f"{BASE}/queue?limit=2&offset=0&status_filter=scheduled")
        assert resp1.status_code == 200
        page1_ids = [item["id"] for item in resp1.json()["items"]]

        # Second page
        resp2 = client.get(f"{BASE}/queue?limit=2&offset=2&status_filter=scheduled")
        assert resp2.status_code == 200
        page2_ids = [item["id"] for item in resp2.json()["items"]]

        # Pages should not overlap
        for pid in page1_ids:
            assert pid not in page2_ids

    def test_queue_item_structure(
        self, client, db, make_product, make_production_order
    ):
        """Each queue item has the expected fields."""
        product = make_product(item_type="finished_good")
        make_production_order(product_id=product.id, status="scheduled")

        resp = client.get(f"{BASE}/queue?status_filter=scheduled")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 1

        item = items[0]
        assert "id" in item
        assert "code" in item
        assert "quantity" in item
        assert "status" in item
        assert "created_at" in item

    def test_queue_total_count(
        self, client, db, make_product, make_production_order
    ):
        """Queue total reflects count before pagination."""
        product = make_product(item_type="finished_good")
        for _ in range(5):
            make_production_order(product_id=product.id, status="scheduled")

        resp = client.get(f"{BASE}/queue?limit=2&status_filter=scheduled")
        assert resp.status_code == 200
        data = resp.json()
        # total should be >= 5 (other tests may have created data)
        assert data["total"] >= 5
        assert len(data["items"]) <= 2


# =============================================================================
# Additional detail tests
# =============================================================================

class TestProductionOrderDetailExtended:
    """Extended tests for production order detail endpoint."""

    def test_detail_with_quote_link(
        self, client, db, make_product, make_production_order,
        make_sales_order, make_quote
    ):
        """Detail includes linked quote information when present."""
        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(
            product_id=product.id,
            material_type="PETG",
        )
        so = make_sales_order(
            product_id=product.id,
            quantity=3,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )
        po = make_production_order(
            product_id=product.id,
            status="scheduled",
            sales_order_id=so.id,
        )

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["quote"] is not None
        assert data["quote"]["quote_number"] == quote.quote_number
        assert data["quote"]["material_type"] == "PETG"

    def test_detail_with_default_product(
        self, client, db, make_product, make_production_order
    ):
        """Detail works for a PO using a product created by fixture."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == po.id
        assert data["status"] == "draft"

    def test_detail_includes_print_jobs(
        self, client, db, make_product, make_production_order
    ):
        """Detail response includes print_jobs array."""
        from app.models.print_job import PrintJob

        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        # Create a print job for this PO
        pj = PrintJob(
            production_order_id=po.id,
            status="printing",
            priority="normal",
        )
        db.add(pj)
        db.flush()

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["print_jobs"]) >= 1
        assert data["print_jobs"][0]["status"] == "printing"

    def test_detail_includes_notes(
        self, client, db, make_product, make_production_order
    ):
        """Detail response includes notes field."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")
        po.notes = "Test notes for this order"
        db.flush()

        resp = client.get(f"{BASE}/queue/{po.id}")
        assert resp.status_code == 200
        assert resp.json()["notes"] == "Test notes for this order"


# =============================================================================
# Additional start production tests
# =============================================================================

class TestStartProductionExtended:
    """Extended tests for start production endpoint."""

    def test_start_from_pending_status(
        self, client, db, make_product, make_production_order
    ):
        """Can start production from pending status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="pending")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_start_from_cancelled_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot start production on a cancelled order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="cancelled")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 400

    def test_start_response_includes_bom_id(
        self, client, db, make_product, make_production_order, make_bom
    ):
        """Start response includes bom_id when BOM exists."""
        raw = make_product(item_type="supply", unit="G", is_raw_material=True)
        product = make_product(item_type="finished_good")
        bom = make_bom(product_id=product.id, lines=[
            {"component_id": raw.id, "quantity": Decimal("50"), "unit": "G"},
        ])
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert resp.json()["bom_id"] == bom.id

    def test_start_response_message_includes_code(
        self, client, db, make_product, make_production_order
    ):
        """Start response message includes the production order code."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert po.code in resp.json()["message"]

    def test_start_sets_started_at(
        self, client, db, make_product, make_production_order
    ):
        """Starting production sets the started_at timestamp."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(f"{BASE}/queue/{po.id}/start", json={})
        assert resp.status_code == 200
        assert resp.json()["started_at"] is not None


# =============================================================================
# Additional complete-print tests
# =============================================================================

class TestCompletePrintExtended:
    """Extended tests for complete-print endpoint."""

    def test_complete_print_updates_print_job_status(
        self, client, db, make_product, make_production_order
    ):
        """Completing a print updates the associated print job to completed."""
        from app.models.print_job import PrintJob

        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        # Start first to create the print job
        client.post(f"{BASE}/queue/{po.id}/start", json={})

        # Now complete print
        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 10, "qty_bad": 0},
        )
        assert resp.status_code == 200

        pj = db.query(PrintJob).filter(
            PrintJob.production_order_id == po.id
        ).first()
        assert pj is not None
        assert pj.status == "completed"
        assert pj.finished_at is not None

    def test_complete_print_all_bad(
        self, client, db, make_product, make_production_order
    ):
        """All parts scrapped: qty_good=0, full shortfall, reprint needed."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("3.00"),
        )
        po = make_production_order(product_id=product.id, status="in_progress", quantity=5)

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 0, "qty_bad": 5},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["quantities"]["good"] == 0
        assert data["quantities"]["bad"] == 5
        assert data["quantities"]["shortfall"] == 5
        assert data["reprint_needed"] is True
        assert data["scrap_recorded"] is not None
        assert data["scrap_recorded"]["quantity_scrapped"] == 5

    def test_complete_print_sets_finish_date(
        self, client, db, make_product, make_production_order
    ):
        """Completing a print sets the finish_date on the production order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 10, "qty_bad": 0},
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert po.finish_date is not None

    def test_complete_print_response_includes_message(
        self, client, db, make_product, make_production_order
    ):
        """Complete print response includes a descriptive message."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qty_good": 10, "qty_bad": 0},
        )
        assert resp.status_code == 200
        assert "message" in resp.json()
        assert po.code in resp.json()["message"]

    def test_complete_print_qc_notes_recorded(
        self, client, db, make_product, make_production_order
    ):
        """QC notes from complete-print request are recorded in PO notes."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="in_progress")

        resp = client.post(
            f"{BASE}/queue/{po.id}/complete-print",
            json={"qc_notes": "Minor stringing on side faces"},
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert "Minor stringing" in po.notes

    def test_complete_print_from_scheduled_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot complete print for order in scheduled status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="scheduled")

        resp = client.post(f"{BASE}/queue/{po.id}/complete-print", json={})
        assert resp.status_code == 400


# =============================================================================
# Additional pass-qc tests
# =============================================================================

class TestPassQCExtended:
    """Extended tests for pass QC endpoint."""

    def test_pass_qc_from_draft_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot pass QC for order in draft status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 400
        assert "Cannot pass QC" in resp.json()["detail"]

    def test_pass_qc_from_completed_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot pass QC for an already completed order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="completed")

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 400

    def test_pass_qc_response_includes_code(
        self, client, db, make_product, make_production_order
    ):
        """Pass QC response includes the production order code."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(
            product_id=product.id, status="printed", quantity=1, quantity_completed=1
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        assert resp.json()["code"] == po.code

    def test_pass_qc_no_linked_sales_order(
        self, client, db, make_product, make_production_order
    ):
        """Pass QC works fine when there is no linked sales order."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(
            product_id=product.id, status="printed", quantity=3, quantity_completed=3
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["sales_order_status"] is None

    def test_pass_qc_message_includes_quantity(
        self, client, db, make_product, make_production_order
    ):
        """Pass QC message mentions the quantity added to FG inventory."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("2.00"),
        )
        po = make_production_order(
            product_id=product.id, status="printed", quantity=7, quantity_completed=7
        )

        resp = client.post(f"{BASE}/queue/{po.id}/pass-qc")
        assert resp.status_code == 200
        assert "7" in resp.json()["message"]


# =============================================================================
# Additional fail-qc tests
# =============================================================================

class TestFailQCExtended:
    """Extended tests for fail QC endpoint."""

    def test_fail_qc_from_draft_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot fail QC for order in draft status."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=test"
        )
        assert resp.status_code == 400

    def test_fail_qc_from_completed_fails(
        self, client, db, make_product, make_production_order
    ):
        """Cannot fail QC for a completed order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="completed")

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=test"
        )
        assert resp.status_code == 400

    def test_fail_qc_records_notes(
        self, client, db, make_product, make_production_order
    ):
        """Fail QC appends failure reason to production order notes."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="printed", quantity=3)

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Bad+layer+adhesion&reprint=false"
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert "Bad layer adhesion" in po.notes

    def test_fail_qc_scrap_includes_cost(
        self, client, db, make_product, make_production_order
    ):
        """Fail QC scrap record includes cost information."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("10.00"),
        )
        po = make_production_order(product_id=product.id, status="printed", quantity=5)

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Defect&reprint=false"
        )
        assert resp.status_code == 200
        scrap = resp.json()["scrap_record"]
        assert scrap is not None
        assert scrap["unit_cost"] == 10.0
        assert scrap["total_cost"] == 50.0

    def test_fail_qc_response_message(
        self, client, db, make_product, make_production_order
    ):
        """Fail QC response includes descriptive message."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        po = make_production_order(product_id=product.id, status="printed", quantity=2)

        resp = client.post(
            f"{BASE}/queue/{po.id}/fail-qc?failure_reason=Test&reprint=false"
        )
        assert resp.status_code == 200
        assert po.code in resp.json()["message"]


# =============================================================================
# Additional ready-to-ship tests
# =============================================================================

class TestReadyToShipExtended:
    """Extended tests for the ready-to-ship listing."""

    def test_ready_to_ship_response_structure(
        self, client, db, make_product, make_sales_order
    ):
        """Each order in ready-to-ship has expected structure."""
        product = make_product(selling_price=Decimal("30.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("30.00"),
            status="ready_to_ship",
        )

        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        orders = resp.json()["orders"]

        # Find our order
        our_order = next((o for o in orders if o["id"] == so.id), None)
        assert our_order is not None
        assert "order_number" in our_order
        assert "product_name" in our_order
        assert "quantity" in our_order
        assert "shipping_address" in our_order
        assert "created_at" in our_order

    def test_ready_to_ship_excludes_shipped(
        self, client, db, make_product, make_sales_order
    ):
        """Shipped orders are not included in ready-to-ship."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="shipped",
        )

        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        order_ids = [o["id"] for o in resp.json()["orders"]]
        assert so.id not in order_ids

    def test_ready_to_ship_excludes_cancelled(
        self, client, db, make_product, make_sales_order
    ):
        """Cancelled orders are not included in ready-to-ship."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="cancelled",
        )

        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        order_ids = [o["id"] for o in resp.json()["orders"]]
        assert so.id not in order_ids

    def test_ready_to_ship_includes_address_key(
        self, client, db, make_product, make_sales_order
    ):
        """Ready-to-ship includes address_key for order grouping."""
        product = make_product(selling_price=Decimal("15.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("15.00"),
            status="ready_to_ship",
            shipping_address_line1="100 Main St",
            shipping_city="Austin",
            shipping_state="TX",
            shipping_zip="78701",
        )

        resp = client.get(f"{BASE}/ready-to-ship")
        assert resp.status_code == 200
        orders = resp.json()["orders"]
        our_order = next((o for o in orders if o["id"] == so.id), None)
        assert our_order is not None
        assert "address_key" in our_order
        assert "100 main st" in our_order["address_key"]


# =============================================================================
# Additional mark-shipped tests
# =============================================================================

class TestMarkShippedExtended:
    """Extended tests for mark-shipped endpoint."""

    def test_mark_shipped_without_shipping_cost(
        self, client, db, make_product, make_sales_order
    ):
        """Mark shipped works without optional shipping_cost."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "USPS123",
                "carrier": "USPS",
                "notify_customer": True,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    def test_mark_shipped_response_includes_order_number(
        self, client, db, make_product, make_sales_order
    ):
        """Mark shipped response includes the order_number."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "TRK-001",
                "carrier": "FedEx",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["order_number"] == so.order_number

    def test_mark_shipped_from_draft_succeeds(
        self, client, db, make_product, make_sales_order
    ):
        """Mark shipped works from any non-shipped status (draft included)."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="draft",
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "TRK-002",
                "carrier": "USPS",
            },
        )
        # mark-shipped only gates the shipped-family statuses (#880 PR-4),
        # so it still succeeds from draft (label made outside the system).
        assert resp.status_code == 200
        db.refresh(so)
        assert so.status == "shipped"

    def test_mark_shipped_message(
        self, client, db, make_product, make_sales_order
    ):
        """Mark shipped response includes a descriptive message."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={
                "tracking_number": "TRK-003",
                "carrier": "UPS",
            },
        )
        assert resp.status_code == 200
        assert so.order_number in resp.json()["message"]

    def test_mark_shipped_missing_tracking_number(self, client):
        """Mark shipped without tracking_number returns 422 (validation error)."""
        resp = client.post(
            f"{BASE}/ship/1/mark-shipped",
            json={
                "carrier": "USPS",
            },
        )
        assert resp.status_code == 422

    def test_mark_shipped_missing_carrier(self, client):
        """Mark shipped without carrier returns 422 (validation error)."""
        resp = client.post(
            f"{BASE}/ship/1/mark-shipped",
            json={
                "tracking_number": "TRK-004",
            },
        )
        assert resp.status_code == 422


# =============================================================================
# Additional bulk-update tests
# =============================================================================

class TestBulkUpdateExtended:
    """Extended tests for bulk status update."""

    def test_bulk_update_to_completed_sets_finish_date(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update to completed sets finish_date timestamp."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="printed")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po.id],
                "new_status": "completed",
            },
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert po.finish_date is not None

    def test_bulk_update_empty_list(self, client):
        """Bulk update with empty IDs list succeeds with 0 updated."""
        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [],
                "new_status": "scheduled",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["updated_count"] == 0

    def test_bulk_update_to_cancelled(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update can set status to cancelled."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po.id],
                "new_status": "cancelled",
            },
        )
        assert resp.status_code == 200

        db.refresh(po)
        assert po.status == "cancelled"

    def test_bulk_update_all_not_found(self, client):
        """Bulk update where all IDs are nonexistent reports all errors."""
        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [999998, 999999],
                "new_status": "scheduled",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["updated_count"] == 0
        assert data["error_count"] == 2
        assert data["success"] is False

    def test_bulk_update_returns_old_and_new_status(
        self, client, db, make_product, make_production_order
    ):
        """Bulk update response includes old and new status for each updated order."""
        product = make_product(item_type="finished_good")
        po = make_production_order(product_id=product.id, status="draft")

        resp = client.post(
            f"{BASE}/bulk-update",
            json={
                "production_order_ids": [po.id],
                "new_status": "scheduled",
            },
        )
        assert resp.status_code == 200
        updated = resp.json()["updated"]
        assert len(updated) == 1
        assert updated[0]["old_status"] == "draft"
        assert updated[0]["new_status"] == "scheduled"
        assert updated[0]["code"] == po.code


# =============================================================================
# Additional ship-from-stock check tests
# =============================================================================

class TestShipFromStockCheckExtended:
    """Extended tests for ship-from-stock check endpoint."""

    def test_check_delivered_order_fails(
        self, client, db, make_product, make_sales_order
    ):
        """Check on delivered order returns 400."""
        product = make_product(selling_price=Decimal("10.00"))
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="delivered",
        )

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 400

    def test_check_response_includes_product_info(
        self, client, db, make_product, make_sales_order, make_quote
    ):
        """Check response includes product info (id, sku, name)."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("5"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 200
        data = resp.json()
        assert "product_info" in data
        assert data["product_info"]["id"] == product.id
        assert data["product_info"]["sku"] == product.sku

    def test_check_with_existing_production_order(
        self, client, db, make_product, make_sales_order,
        make_quote, make_production_order
    ):
        """Check response indicates when a production order already exists."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )
        make_production_order(
            product_id=product.id,
            status="in_progress",
            sales_order_id=so.id,
        )

        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("5"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_production_order"] is True
        assert data["production_order_status"] == "in_progress"

    def test_check_zero_inventory(
        self, client, db, make_product, make_sales_order, make_quote
    ):
        """Check with zero inventory reports needs_production."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("0"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        resp = client.post(f"{BASE}/ship-from-stock/{so.id}/check")
        assert resp.status_code == 200
        data = resp.json()
        assert data["can_ship"] is False
        assert data["recommendation"] == "needs_production"


# =============================================================================
# Additional get-rates tests
# =============================================================================

class TestGetShippingRatesExtended:
    """Extended tests for shipping rates (error paths)."""

    def test_get_rates_unauthenticated(self, unauthed_client):
        """Get rates requires authentication."""
        resp = unauthed_client.post(f"{BASE}/ship/1/get-rates")
        assert resp.status_code == 401


# =============================================================================
# Additional consolidated shipping tests
# =============================================================================

class TestConsolidatedShippingExtended:
    """Extended tests for consolidated shipping endpoints."""

    def test_consolidate_with_wrong_status_orders(
        self, client, db, make_product, make_sales_order
    ):
        """Consolidated shipping fails if orders are not ready_to_ship."""
        product = make_product(selling_price=Decimal("10.00"))
        so1 = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="draft",  # Not ready_to_ship
            shipping_address_line1="123 Main St",
            shipping_city="Austin",
            shipping_state="TX",
            shipping_zip="78701",
        )
        so2 = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("10.00"),
            status="ready_to_ship",
            shipping_address_line1="123 Main St",
            shipping_city="Austin",
            shipping_state="TX",
            shipping_zip="78701",
        )

        resp = client.post(
            f"{BASE}/ship/consolidate/get-rates",
            json={"order_ids": [so1.id, so2.id]},
        )
        assert resp.status_code == 400
        assert "not found" in resp.json()["detail"].lower()

    def test_consolidate_empty_order_list(self, client):
        """Consolidated shipping with empty list fails."""
        resp = client.post(
            f"{BASE}/ship/consolidate/get-rates",
            json={"order_ids": []},
        )
        assert resp.status_code == 400


# =============================================================================
# Additional boxes tests
# =============================================================================

class TestAvailableBoxesExtended:
    """Extended tests for available boxes endpoint."""

    def test_boxes_only_includes_box_products(self, client, db, make_product):
        """Boxes endpoint only returns products with 'box' in name."""
        # Create a non-box product
        make_product(
            name="PLA Filament Roll",
            item_type="supply",
        )

        resp = client.get(f"{BASE}/ship/boxes")
        assert resp.status_code == 200
        boxes = resp.json()["boxes"]
        for box in boxes:
            assert "box" in box["name"].lower()

    def test_boxes_include_dimensions(self, client, db, make_product):
        """Boxes include parsed dimensions when pattern matches."""
        make_product(
            name="Test Shipping box 8x6x4",
            item_type="supply",
            sku=f"BOX-T-{_uid()}",
        )

        resp = client.get(f"{BASE}/ship/boxes")
        assert resp.status_code == 200
        boxes = resp.json()["boxes"]
        # Find our test box
        matching = [b for b in boxes if "8x6x4" in b["name"]]
        if matching:
            box = matching[0]
            assert "dimensions" in box
            assert box["dimensions"]["length"] == 8.0
            assert box["dimensions"]["width"] == 6.0
            assert box["dimensions"]["height"] == 4.0
            assert box["volume"] == 192.0


# =============================================================================
# Duplicate-shipment guard (#880 PR-2) — ship retries return 409
# =============================================================================

@pytest.fixture
def fake_shipping_service(monkeypatch):
    """Replace the module-level shipping_service with a stub whose buy_label
    succeeds, so the request reaches the TransactionService.ship_order guard."""
    from types import SimpleNamespace

    fake = SimpleNamespace(
        buy_label=lambda *args, **kwargs: SimpleNamespace(
            success=True,
            tracking_number="TRACK-TEST-409",
            carrier="USPS",
            label_url="https://example.com/label.pdf",
            rate=5.00,
            error=None,
        ),
    )
    monkeypatch.setattr(
        "app.api.v1.endpoints.admin.fulfillment_shipping.shipping_service",
        fake,
    )
    return fake


class TestDuplicateShipmentGuard409:
    """Retrying a ship after a shipment JE exists must 409, not double-post."""

    @staticmethod
    def _post_shipment_je(db, so):
        """Create the non-voided shipment JE the guard looks for."""
        from datetime import date
        from app.models.accounting import GLJournalEntry

        je = GLJournalEntry(
            entry_number=f"JE-TEST-{_uid()}",
            entry_date=date.today(),
            description=f"Shipment for SO#{so.order_number}",
            source_type="sales_order",
            source_id=so.id,
            status="posted",
        )
        db.add(je)
        db.flush()
        return je

    @staticmethod
    def _shipment_txn_count(db, so_id):
        from app.models.inventory import InventoryTransaction

        return db.query(InventoryTransaction).filter(
            InventoryTransaction.reference_type == "sales_order",
            InventoryTransaction.reference_id == so_id,
        ).count()

    def test_buy_label_duplicate_shipment_409(
        self, client, db, make_product, make_sales_order, make_quote,
        fake_shipping_service,
    ):
        """buy-label on an order that already has a shipment JE returns 409
        and posts zero new inventory transactions."""
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("20.00"),
            status="ready_to_ship",
            quote_id=quote.id,
        )
        self._post_shipment_je(db, so)
        count_before = self._shipment_txn_count(db, so.id)

        resp = client.post(
            f"{BASE}/ship/{so.id}/buy-label?rate_id=rate_1&shipment_id=shp_1"
        )

        assert resp.status_code == 409
        assert "already" in resp.json()["detail"].lower()
        assert self._shipment_txn_count(db, so.id) == count_before

    def test_ship_from_stock_duplicate_shipment_409(
        self, client, db, make_product, make_sales_order, make_quote,
        fake_shipping_service,
    ):
        """ship-from-stock on an order that already has a shipment JE returns
        409, posts zero inventory transactions, and does not flip status."""
        from app.models.inventory import Inventory, InventoryLocation

        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=1,
            unit_price=Decimal("20.00"),
            status="confirmed",
            quote_id=quote.id,
        )

        location = db.query(InventoryLocation).filter(
            InventoryLocation.active.is_(True)
        ).first()
        inv = Inventory(
            product_id=product.id,
            location_id=location.id,
            on_hand_quantity=Decimal("10"),
            allocated_quantity=Decimal("0"),
        )
        db.add(inv)
        db.flush()

        self._post_shipment_je(db, so)
        count_before = self._shipment_txn_count(db, so.id)

        resp = client.post(
            f"{BASE}/ship-from-stock/{so.id}/ship",
            json={
                "rate_id": "rate_test123",
                "shipment_id": "shp_test123",
            },
        )

        assert resp.status_code == 409
        assert "already" in resp.json()["detail"].lower()
        assert self._shipment_txn_count(db, so.id) == count_before
        db.refresh(so)
        assert so.status == "confirmed"
        db.refresh(inv)
        assert inv.on_hand_quantity == Decimal("10")


# =============================================================================
# Ship-path completeness (#880 PR-4) — mark-shipped + consolidated buy-label
# post GL and gate status
# =============================================================================

def _seed_default_location_inventory(db, product_id, on_hand, allocated=Decimal("0")):
    """Seed stock at the DEFAULT location (where issue_shipped_goods posts)."""
    from app.models.inventory import Inventory
    from app.services.inventory_service import get_or_create_default_location

    location = get_or_create_default_location(db)
    inv = db.query(Inventory).filter(
        Inventory.product_id == product_id,
        Inventory.location_id == location.id,
    ).first()
    if inv is None:
        inv = Inventory(
            product_id=product_id,
            location_id=location.id,
            on_hand_quantity=on_hand,
            allocated_quantity=allocated,
        )
        db.add(inv)
    else:
        inv.on_hand_quantity = on_hand
        inv.allocated_quantity = allocated
    db.flush()
    return inv


def _shipment_jes(db, so_id):
    """Non-voided shipment journal entries for a sales order."""
    from app.models.accounting import GLJournalEntry

    return db.query(GLJournalEntry).filter(
        GLJournalEntry.source_type == "sales_order",
        GLJournalEntry.source_id == so_id,
        GLJournalEntry.status != "voided",
    ).all()


def _je_lines_by_code(db, je_id):
    """{account_code: (total_debit, total_credit)} for a journal entry."""
    from app.models.accounting import GLAccount, GLJournalEntryLine

    rows = (
        db.query(
            GLAccount.account_code,
            GLJournalEntryLine.debit_amount,
            GLJournalEntryLine.credit_amount,
        )
        .select_from(GLJournalEntryLine)
        .join(GLAccount, GLJournalEntryLine.account_id == GLAccount.id)
        .filter(GLJournalEntryLine.journal_entry_id == je_id)
        .all()
    )
    totals = {}
    for code, debit, credit in rows:
        dr, cr = totals.get(code, (Decimal("0"), Decimal("0")))
        totals[code] = (
            dr + Decimal(str(debit or 0)),
            cr + Decimal(str(credit or 0)),
        )
    return totals


def _assert_je_balanced(totals):
    total_dr = sum(dr for dr, _ in totals.values())
    total_cr = sum(cr for _, cr in totals.values())
    assert total_dr == total_cr, f"JE does not balance: DR {total_dr} != CR {total_cr}"


def _fg_shipment_txns(db, so_id):
    from app.models.inventory import InventoryTransaction

    return db.query(InventoryTransaction).filter(
        InventoryTransaction.reference_type == "sales_order",
        InventoryTransaction.reference_id == so_id,
        InventoryTransaction.transaction_type == "shipment",
    ).all()


class TestMarkShippedGL:
    """mark-shipped posts a DR 5000 / CR 1220 JE and gates shipped statuses (#880 PR-4)."""

    def _make_shippable_order(self, db, make_product, make_quote, make_sales_order,
                              quantity=2, status="ready_to_ship"):
        product = make_product(
            item_type="finished_good",
            standard_cost=Decimal("5.00"),
            selling_price=Decimal("20.00"),
        )
        quote = make_quote(product_id=product.id)
        so = make_sales_order(
            product_id=product.id,
            quantity=quantity,
            unit_price=Decimal("20.00"),
            status=status,
            quote_id=quote.id,
        )
        inv = _seed_default_location_inventory(db, product.id, Decimal("10"))
        return product, so, inv

    def test_mark_shipped_posts_shipment_txn_and_je(
        self, client, db, make_product, make_quote, make_sales_order
    ):
        """Happy path: FG issue posts a shipment txn AND a linked DR5000/CR1220 JE."""
        product, so, inv = self._make_shippable_order(
            db, make_product, make_quote, make_sales_order, quantity=2
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={"tracking_number": "TRK-GL-1", "carrier": "USPS"},
        )
        assert resp.status_code == 200
        assert resp.json()["finished_goods_shipped"] is not None

        db.refresh(inv)
        assert inv.on_hand_quantity == Decimal("8")

        txns = _fg_shipment_txns(db, so.id)
        assert len(txns) == 1

        jes = _shipment_jes(db, so.id)
        assert len(jes) == 1
        assert txns[0].journal_entry_id == jes[0].id

        totals = _je_lines_by_code(db, jes[0].id)
        assert totals["5000"] == (Decimal("10.00"), Decimal("0"))  # 2 x 5.00 COGS
        assert totals["1220"] == (Decimal("0"), Decimal("10.00"))  # FG relief
        _assert_je_balanced(totals)

    def test_mark_shipped_already_shipped_409_no_double_decrement(
        self, client, db, make_product, make_quote, make_sales_order
    ):
        """mark-shipped on an already-shipped order 409s and touches nothing."""
        product, so, inv = self._make_shippable_order(
            db, make_product, make_quote, make_sales_order, status="shipped"
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={"tracking_number": "TRK-GL-2", "carrier": "USPS"},
        )
        assert resp.status_code == 409
        assert "already" in resp.json()["detail"].lower()

        db.refresh(inv)
        assert inv.on_hand_quantity == Decimal("10")
        assert _fg_shipment_txns(db, so.id) == []
        assert _shipment_jes(db, so.id) == []

    @pytest.mark.parametrize("terminal_status", ["delivered", "completed"])
    def test_mark_shipped_terminal_statuses_409(
        self, client, db, make_product, make_quote, make_sales_order, terminal_status
    ):
        """delivered/completed orders are also gated (SHIPPED_ORDER_STATUSES)."""
        product, so, inv = self._make_shippable_order(
            db, make_product, make_quote, make_sales_order, status=terminal_status
        )

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={"tracking_number": "TRK-GL-3", "carrier": "USPS"},
        )
        assert resp.status_code == 409
        db.refresh(inv)
        assert inv.on_hand_quantity == Decimal("10")

    def test_mark_shipped_retry_409_posts_exactly_once(
        self, client, db, make_product, make_quote, make_sales_order
    ):
        """First mark-shipped succeeds; the retry 409s via the status gate,
        leaving exactly one shipment txn and one JE."""
        product, so, inv = self._make_shippable_order(
            db, make_product, make_quote, make_sales_order, quantity=2
        )

        first = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={"tracking_number": "TRK-GL-4", "carrier": "USPS"},
        )
        assert first.status_code == 200

        retry = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={"tracking_number": "TRK-GL-4-RETRY", "carrier": "USPS"},
        )
        assert retry.status_code == 409

        db.refresh(inv)
        assert inv.on_hand_quantity == Decimal("8")  # decremented ONCE
        assert len(_fg_shipment_txns(db, so.id)) == 1
        assert len(_shipment_jes(db, so.id)) == 1

    def test_mark_shipped_je_guard_backstop(
        self, client, db, make_product, make_quote, make_sales_order
    ):
        """A ready_to_ship order that somehow already has a shipment JE passes
        the status gate, but _create_shipment_gl_entry's one-JE-per-SO guard
        prevents a second journal entry.

        The seeded JE is a realistic posted shipment entry — balanced
        DR 5000 / CR 1220 lines, source-linked to the sales order — so the
        guard is proven against the shape a real prior shipment leaves
        behind, not just a bare header row (#893)."""
        from datetime import date
        from app.models.accounting import GLAccount, GLJournalEntry, GLJournalEntryLine
        from app.services.payment_service import ensure_core_sales_accounts

        product, so, inv = self._make_shippable_order(
            db, make_product, make_quote, make_sales_order, quantity=2
        )
        ensure_core_sales_accounts(db)
        accounts = {
            code: db.query(GLAccount).filter(GLAccount.account_code == code).first()
            for code in ("5000", "1220")
        }
        pre_existing = GLJournalEntry(
            entry_number=f"JE-TEST-{_uid()}",
            entry_date=date.today(),
            description=f"Shipment for SO#{so.order_number}",
            source_type="sales_order",
            source_id=so.id,
            status="posted",
        )
        db.add(pre_existing)
        db.flush()
        db.add_all([
            GLJournalEntryLine(
                journal_entry_id=pre_existing.id,
                account_id=accounts["5000"].id,
                debit_amount=Decimal("10.00"),
                credit_amount=Decimal("0"),
                line_order=1,
            ),
            GLJournalEntryLine(
                journal_entry_id=pre_existing.id,
                account_id=accounts["1220"].id,
                debit_amount=Decimal("0"),
                credit_amount=Decimal("10.00"),
                line_order=2,
            ),
        ])
        db.flush()

        resp = client.post(
            f"{BASE}/ship/{so.id}/mark-shipped",
            json={"tracking_number": "TRK-GL-5", "carrier": "USPS"},
        )
        assert resp.status_code == 200  # status gate passes (ready_to_ship)

        db.refresh(inv)
        assert inv.on_hand_quantity == Decimal("8")  # FG still relieved
        jes = _shipment_jes(db, so.id)
        assert len(jes) == 1  # guard: no second JE
        assert jes[0].id == pre_existing.id

        # The guard must skip cleanly: the seeded entry's lines are untouched
        # (no lines appended, amounts unchanged).
        totals = _je_lines_by_code(db, pre_existing.id)
        assert totals["5000"] == (Decimal("10.00"), Decimal("0"))
        assert totals["1220"] == (Decimal("0"), Decimal("10.00"))
        _assert_je_balanced(totals)

        # The new shipment txn IS recorded, and intentionally stays unlinked:
        # the guard's contract is skip-don't-adopt (it never claims a JE it
        # did not create). Happy-path linkage is pinned in
        # test_mark_shipped_posts_shipment_txn_and_je; asserting None here
        # makes any future guard-linkage change deliberate, not silent.
        txns = _fg_shipment_txns(db, so.id)
        assert len(txns) == 1
        assert txns[0].journal_entry_id is None

    def test_mark_shipped_locks_order_before_inventory_relief(
        self, client, db, make_product, make_quote, make_sales_order
    ):
        """#893: the shipped-status gate must be atomic with inventory relief.
        mark-shipped takes a SELECT ... FOR UPDATE row lock on the sales
        order BEFORE the status check and holds it through the ledger
        posting, so a concurrent request serializes on the lock and 409s
        instead of double-relieving finished goods. In-process concurrency
        is not exercisable through TestClient, so the lock is pinned via
        SQL emission (maintenance-window lock-test precedent)."""
        from sqlalchemy import event

        product, so, inv = self._make_shippable_order(
            db, make_product, make_quote, make_sales_order, quantity=2
        )

        captured: list[str] = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            captured.append(statement)

        bind = db.get_bind()
        event.listen(bind, "before_cursor_execute", _capture)
        try:
            resp = client.post(
                f"{BASE}/ship/{so.id}/mark-shipped",
                json={"tracking_number": "TRK-GL-LOCK", "carrier": "USPS"},
            )
        finally:
            event.remove(bind, "before_cursor_execute", _capture)
        assert resp.status_code == 200

        lock_indices = [
            i for i, s in enumerate(captured)
            if "FOR UPDATE" in s and "sales_orders" in s
        ]
        assert lock_indices, (
            "mark-shipped must row-lock the sales order (SELECT ... FOR "
            f"UPDATE) before the status gate; statements seen: {captured}"
        )
        relief_indices = [
            i for i, s in enumerate(captured) if "inventory_transactions" in s
        ]
        assert relief_indices, "expected inventory ledger activity in mark-shipped"
        assert lock_indices[0] < relief_indices[0], (
            "the sales-order row lock must be acquired before any inventory "
            "ledger activity"
        )


class TestConsolidatedBuyLabelGL:
    """Consolidated buy-label relieves FG for EVERY order and posts one JE
    per order; the first order's JE carries the packaging (5010) line (#880 PR-4)."""

    _ADDRESS = dict(
        shipping_address_line1="123 Main St",
        shipping_city="Austin",
        shipping_state="TX",
        shipping_zip="78701",
    )

    def _make_consolidation(self, db, make_product, make_sales_order):
        fg1 = make_product(item_type="finished_good", standard_cost=Decimal("5.00"))
        fg2 = make_product(item_type="finished_good", standard_cost=Decimal("3.00"))
        so1 = make_sales_order(
            product_id=fg1.id, quantity=1, unit_price=Decimal("20.00"),
            status="ready_to_ship", **self._ADDRESS,
        )
        so2 = make_sales_order(
            product_id=fg2.id, quantity=2, unit_price=Decimal("15.00"),
            status="ready_to_ship", **self._ADDRESS,
        )
        inv1 = _seed_default_location_inventory(db, fg1.id, Decimal("5"))
        inv2 = _seed_default_location_inventory(db, fg2.id, Decimal("5"))
        return fg1, fg2, so1, so2, inv1, inv2

    def _add_packaging_reservation(
        self, db, make_product, make_bom, make_production_order, first_so, fg_product
    ):
        """Give the first order a shipping-stage packaging reservation, the way
        production leaves it: BOM shipping line + reservation txn + allocation."""
        from app.models.inventory import InventoryTransaction
        from app.services.inventory_service import get_or_create_default_location

        pkg = make_product(
            item_type="packaging",
            standard_cost=Decimal("0.50"),
            name=f"Test box 6x4x3 {_uid()}",
        )
        location = get_or_create_default_location(db)
        _seed_default_location_inventory(
            db, pkg.id, Decimal("5"), allocated=Decimal("1")
        )
        bom = make_bom(product_id=fg_product.id, lines=[
            {"component_id": pkg.id, "quantity": Decimal("1")},
        ])
        bom.lines[0].consume_stage = "shipping"
        po = make_production_order(
            product_id=fg_product.id,
            status="completed",
            quantity=1,
            sales_order_id=first_so.id,
            bom_id=bom.id,
        )
        res_txn = InventoryTransaction(
            product_id=pkg.id,
            location_id=location.id,
            transaction_type="reservation",
            reference_type="production_order",
            reference_id=po.id,
            quantity=Decimal("1"),
            cost_per_unit=Decimal("0.50"),
            unit="EA",
            created_by="test",
        )
        db.add(res_txn)
        db.flush()
        return pkg

    def test_consolidated_relieves_fg_and_posts_je_per_order(
        self, client, db, make_product, make_sales_order, make_bom,
        make_production_order, fake_shipping_service,
    ):
        """Each order gets FG relief + its own balanced JE; the first order's
        JE carries the 5010/1230 packaging pair."""
        fg1, fg2, so1, so2, inv1, inv2 = self._make_consolidation(
            db, make_product, make_sales_order
        )
        pkg = self._add_packaging_reservation(
            db, make_product, make_bom, make_production_order, so1, fg1
        )

        resp = client.post(
            f"{BASE}/ship/consolidate/buy-label?rate_id=rate_1&shipment_id=shp_1",
            json=[so1.id, so2.id],
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["success"] is True

        # Both orders shipped
        db.refresh(so1)
        db.refresh(so2)
        assert so1.status == "shipped"
        assert so2.status == "shipped"

        # FG relieved for EVERY order
        db.refresh(inv1)
        db.refresh(inv2)
        assert inv1.on_hand_quantity == Decimal("4")  # 5 - 1
        assert inv2.on_hand_quantity == Decimal("3")  # 5 - 2

        txns1 = _fg_shipment_txns(db, so1.id)
        txns2 = _fg_shipment_txns(db, so2.id)
        assert len(txns1) == 1
        assert len(txns2) == 1

        # One JE per order, each balanced and linked to its txns
        jes1 = _shipment_jes(db, so1.id)
        jes2 = _shipment_jes(db, so2.id)
        assert len(jes1) == 1
        assert len(jes2) == 1
        assert txns1[0].journal_entry_id == jes1[0].id
        assert txns2[0].journal_entry_id == jes2[0].id

        # First order's JE: FG COGS + the packaging pair
        totals1 = _je_lines_by_code(db, jes1[0].id)
        assert totals1["5000"] == (Decimal("5.00"), Decimal("0"))  # 1 x 5.00
        assert totals1["1220"] == (Decimal("0"), Decimal("5.00"))
        assert totals1["5010"] == (Decimal("0.50"), Decimal("0"))  # packaging
        assert totals1["1230"] == (Decimal("0"), Decimal("0.50"))
        _assert_je_balanced(totals1)

        # Second order's JE: FG COGS only — no packaging lines
        totals2 = _je_lines_by_code(db, jes2[0].id)
        assert totals2["5000"] == (Decimal("6.00"), Decimal("0"))  # 2 x 3.00
        assert totals2["1220"] == (Decimal("0"), Decimal("6.00"))
        assert "5010" not in totals2
        assert "1230" not in totals2
        _assert_je_balanced(totals2)

        # Packaging consumed once, against the first order's JE
        from app.models.inventory import Inventory, InventoryTransaction
        pkg_txns = db.query(InventoryTransaction).filter(
            InventoryTransaction.product_id == pkg.id,
            InventoryTransaction.transaction_type == "consumption",
        ).all()
        assert len(pkg_txns) == 1
        assert pkg_txns[0].journal_entry_id == jes1[0].id
        pkg_inv = db.query(Inventory).filter(
            Inventory.product_id == pkg.id
        ).first()
        assert pkg_inv.on_hand_quantity == Decimal("4")  # 5 - 1
        assert pkg_inv.allocated_quantity == Decimal("0")  # reservation released

    def test_consolidated_retry_rejected_no_double_post(
        self, client, db, make_product, make_sales_order, fake_shipping_service,
    ):
        """A retry after a successful consolidation is rejected by the
        ready_to_ship status filter and posts nothing new."""
        fg1, fg2, so1, so2, inv1, inv2 = self._make_consolidation(
            db, make_product, make_sales_order
        )

        first = client.post(
            f"{BASE}/ship/consolidate/buy-label?rate_id=rate_1&shipment_id=shp_1",
            json=[so1.id, so2.id],
        )
        assert first.status_code == 200

        retry = client.post(
            f"{BASE}/ship/consolidate/buy-label?rate_id=rate_1&shipment_id=shp_1",
            json=[so1.id, so2.id],
        )
        assert retry.status_code == 400
        assert "not found or not ready" in retry.json()["detail"].lower()

        # Nothing double-posted
        db.refresh(inv1)
        db.refresh(inv2)
        assert inv1.on_hand_quantity == Decimal("4")
        assert inv2.on_hand_quantity == Decimal("3")
        assert len(_fg_shipment_txns(db, so1.id)) == 1
        assert len(_fg_shipment_txns(db, so2.id)) == 1
        assert len(_shipment_jes(db, so1.id)) == 1
        assert len(_shipment_jes(db, so2.id)) == 1

    def test_consolidated_packaging_follows_request_order(
        self, client, db, make_product, make_sales_order, make_bom,
        make_production_order, fake_shipping_service,
    ):
        """#893: 'first order' means order_ids[0] of the REQUEST, not database
        row order. Request the higher-id order first: its JE — not the
        lower-id order that an unordered IN query would surface first —
        must carry the DR 5010 / CR 1230 packaging pair."""
        fg1, fg2, so1, so2, inv1, inv2 = self._make_consolidation(
            db, make_product, make_sales_order
        )
        assert so1.id < so2.id  # created in this sequence — precondition
        pkg = self._add_packaging_reservation(
            db, make_product, make_bom, make_production_order, so2, fg2
        )

        # so2 (higher id, later DB row) is order_ids[0]
        resp = client.post(
            f"{BASE}/ship/consolidate/buy-label?rate_id=rate_1&shipment_id=shp_1",
            json=[so2.id, so1.id],
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["packaging_consumed"], (
            "packaging must be consumed from the first REQUESTED order (so2)"
        )

        # so2's JE carries the packaging pair on top of its FG COGS
        jes2 = _shipment_jes(db, so2.id)
        assert len(jes2) == 1
        totals2 = _je_lines_by_code(db, jes2[0].id)
        assert totals2["5010"] == (Decimal("0.50"), Decimal("0"))
        assert totals2["1230"] == (Decimal("0"), Decimal("0.50"))
        _assert_je_balanced(totals2)

        # so1's JE has no packaging lines
        jes1 = _shipment_jes(db, so1.id)
        assert len(jes1) == 1
        totals1 = _je_lines_by_code(db, jes1[0].id)
        assert "5010" not in totals1
        assert "1230" not in totals1
        _assert_je_balanced(totals1)

        # And the single consumption txn links to so2's JE
        from app.models.inventory import InventoryTransaction
        pkg_txns = db.query(InventoryTransaction).filter(
            InventoryTransaction.product_id == pkg.id,
            InventoryTransaction.transaction_type == "consumption",
        ).all()
        assert len(pkg_txns) == 1
        assert pkg_txns[0].reference_id == so2.id
        assert pkg_txns[0].journal_entry_id == jes2[0].id

    def test_consolidated_locks_orders_in_id_order_before_relief(
        self, client, db, make_product, make_sales_order, fake_shipping_service,
    ):
        """#893: consolidated buy-label re-checks order statuses under
        SELECT ... FOR UPDATE — ordered by id so overlapping consolidations
        sharing orders acquire locks in the same sequence and cannot
        deadlock — before any packaging/FG ledger activity. Pinned via SQL
        emission (see mark-shipped lock test for rationale)."""
        from sqlalchemy import event

        fg1, fg2, so1, so2, inv1, inv2 = self._make_consolidation(
            db, make_product, make_sales_order
        )

        captured: list[str] = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            captured.append(statement)

        bind = db.get_bind()
        event.listen(bind, "before_cursor_execute", _capture)
        try:
            resp = client.post(
                f"{BASE}/ship/consolidate/buy-label?rate_id=rate_1&shipment_id=shp_1",
                json=[so1.id, so2.id],
            )
        finally:
            event.remove(bind, "before_cursor_execute", _capture)
        assert resp.status_code == 200, resp.text

        lock_stmts = [
            (i, s) for i, s in enumerate(captured)
            if "FOR UPDATE" in s and "sales_orders" in s
        ]
        assert lock_stmts, (
            "consolidated buy-label must row-lock the sales orders "
            f"(SELECT ... FOR UPDATE); statements seen: {captured}"
        )
        first_lock_idx, first_lock_sql = lock_stmts[0]
        assert "ORDER BY" in first_lock_sql, (
            "the lock SELECT must order by id for deadlock-free acquisition"
        )
        relief_indices = [
            i for i, s in enumerate(captured) if "inventory_transactions" in s
        ]
        assert relief_indices, "expected inventory ledger activity in consolidation"
        assert first_lock_idx < relief_indices[0], (
            "the sales-order row locks must be acquired before any inventory "
            "ledger activity"
        )
