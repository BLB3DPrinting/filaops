"""
MRP planned-order dates: planned orders take their due date from real
demand, and lead time comes from product -> preferred vendor -> 7 days.

Covered:
  (a) a shortage from an SO due in 30 days with lead time 10 starts at due - 10
  (b) no product lead time, preferred vendor lead time 12 -> 12, source vendor
  (e) no dated demand and nothing set -> output identical to the old rule

Run with:
    cd backend
    pytest tests/services/test_mrp_dates.py -v
"""
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.models.mrp import PlannedOrder
from app.models.production_order import ProductionOrder
from app.models.sales_order import SalesOrder
from app.services import mrp_dates
from app.services.mrp import MRPService


TODAY = date.today()


class _FixedDate(date):
    """date whose today() is TODAY, so a run across midnight can't split
    the test's clock from the service's."""

    @classmethod
    def today(cls):
        return TODAY


@pytest.fixture(autouse=True)
def _frozen_today():
    with patch("app.services.mrp.date", _FixedDate):
        yield


def _uid():
    return uuid.uuid4().hex[:8]


def _so(db, product, *, due=None, quantity=1):
    """Quote-based sales order; ``due`` is a date or None (undated)."""
    so = SalesOrder(
        order_number=f"SO-DD-{_uid()}",
        user_id=1,
        product_id=product.id,
        product_name=product.name,
        quantity=quantity,
        material_type="PLA",
        unit_price=Decimal("10.00"),
        total_price=Decimal("10.00") * quantity,
        grand_total=Decimal("10.00") * quantity,
        status="confirmed",
        order_type="quote_based",
        estimated_completion_date=(
            datetime.combine(due, time(12), tzinfo=timezone.utc) if due else None
        ),
    )
    db.add(so)
    db.flush()
    return so


def _wo(db, product, *, due=None, quantity=1):
    """Released production order; ``due`` is a date or None (undated)."""
    wo = ProductionOrder(
        code=f"WO-DD-{_uid()}",
        product_id=product.id,
        quantity_ordered=Decimal(str(quantity)),
        quantity_completed=Decimal("0"),
        quantity_scrapped=Decimal("0"),
        status="released",
        source="manual",
        due_date=due,
    )
    db.add(wo)
    db.flush()
    return wo


def _run(db, *, include_sales_orders):
    with patch("app.services.mrp.settings") as mock_settings:
        mock_settings.INCLUDE_SALES_ORDERS_IN_MRP = include_sales_orders
        mock_settings.MRP_ENABLE_SUB_ASSEMBLY_CASCADING = False
        result = MRPService(db).run_mrp(planning_horizon_days=60, user_id=1)
    assert result.errors == []
    return result


def _planned(db, result, product):
    orders = db.query(PlannedOrder).filter(
        PlannedOrder.mrp_run_id == result.run_id,
        PlannedOrder.product_id == product.id,
    ).all()
    assert len(orders) == 1
    return orders[0]


@pytest.fixture
def kit(make_product, make_bom):
    """A made finished good with one bought component (1 EA each)."""
    def _build(*, component_lead=None, vendor=None):
        fg = make_product(item_type="finished_good", procurement_type="make", has_bom=True)
        part = make_product(
            item_type="supply",
            lead_time_days=component_lead,
            preferred_vendor_id=vendor.id if vendor else None,
        )
        make_bom(product_id=fg.id, lines=[
            {"component_id": part.id, "quantity": Decimal("1"), "unit": "EA"},
        ])
        return fg, part
    return _build


# ---------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------

class TestPlannedOrderDates:
    def test_no_demand_date_is_today_plus_14(self):
        start, due = mrp_dates.planned_order_dates(None, 7, TODAY)
        assert due == TODAY + timedelta(days=14)
        assert start == TODAY + timedelta(days=7)

    def test_demand_date_back_schedules_by_lead_time(self):
        start, due = mrp_dates.planned_order_dates(TODAY + timedelta(days=30), 10, TODAY)
        assert due == TODAY + timedelta(days=30)
        assert start == TODAY + timedelta(days=20)

    def test_demand_inside_lead_time_clamps_start_and_keeps_lead_time(self):
        start, due = mrp_dates.planned_order_dates(TODAY + timedelta(days=3), 10, TODAY)
        assert start == TODAY
        assert due == TODAY + timedelta(days=10)

    def test_overdue_demand_clamps_to_today(self):
        start, due = mrp_dates.planned_order_dates(TODAY - timedelta(days=5), 4, TODAY)
        assert start == TODAY
        assert due == TODAY + timedelta(days=4)


class TestResolveLeadTime:
    @staticmethod
    def _p(lead=None, vendor_id=None):
        return SimpleNamespace(lead_time_days=lead, preferred_vendor_id=vendor_id)

    def test_product_wins(self):
        assert mrp_dates.resolve_lead_time(
            self._p(5, 1), is_made=False, vendor_lead_times={1: 12}
        ) == (5, "product")

    def test_vendor_for_bought_item(self):
        assert mrp_dates.resolve_lead_time(
            self._p(None, 1), is_made=False, vendor_lead_times={1: 12}
        ) == (12, "vendor")

    def test_vendor_ignored_for_made_item(self):
        assert mrp_dates.resolve_lead_time(
            self._p(None, 1), is_made=True, vendor_lead_times={1: 12}
        ) == (7, "default")

    @pytest.mark.parametrize("product_lead,vendor_lead", [(None, None), (0, 0), (0, None)])
    def test_unset_or_zero_falls_back_to_7(self, product_lead, vendor_lead):
        assert mrp_dates.resolve_lead_time(
            self._p(product_lead, 1), is_made=False, vendor_lead_times={1: vendor_lead}
        ) == (7, "default")


# ---------------------------------------------------------------------------
# Through run_mrp
# ---------------------------------------------------------------------------

class TestDueDateFromDemand:
    def test_a_sales_order_due_in_30_days_lead_10(self, db, kit):
        """(a) start = due - 10, not today + 4."""
        fg, part = kit(component_lead=10)
        _so(db, fg, due=TODAY + timedelta(days=30))

        order = _planned(db, _run(db, include_sales_orders=True), part)

        assert order.due_date == TODAY + timedelta(days=30)
        assert order.start_date == TODAY + timedelta(days=20)

    def test_production_order_due_date_is_used(self, db, kit):
        fg, part = kit()
        _wo(db, fg, due=TODAY + timedelta(days=25))

        order = _planned(db, _run(db, include_sales_orders=False), part)

        assert order.due_date == TODAY + timedelta(days=25)
        assert order.start_date == TODAY + timedelta(days=18)

    def test_earliest_of_several_dated_demands_wins(self, db, kit):
        fg, part = kit()
        _wo(db, fg, due=TODAY + timedelta(days=40))
        _wo(db, fg, due=TODAY + timedelta(days=21))
        _so(db, fg, due=TODAY + timedelta(days=35))

        order = _planned(db, _run(db, include_sales_orders=True), part)

        assert order.due_date == TODAY + timedelta(days=21)
        assert order.quantity == Decimal("3")

    def test_undated_demand_does_not_pull_the_date_in(self, db, kit):
        """An undated WO is exploded with 'today', but that is not a real date."""
        fg, part = kit()
        _wo(db, fg, due=None)
        _wo(db, fg, due=TODAY + timedelta(days=30))

        order = _planned(db, _run(db, include_sales_orders=False), part)

        assert order.due_date == TODAY + timedelta(days=30)

    def test_finished_in_progress_order_does_not_pull_the_date_in(self, db, kit):
        """An in-progress WO with nothing left to make adds no dated demand."""
        fg, part = kit()
        done = _wo(db, fg, due=TODAY + timedelta(days=10))
        done.status = "in_progress"
        done.quantity_completed = done.quantity_ordered
        _wo(db, fg, due=TODAY + timedelta(days=30))
        db.flush()

        order = _planned(db, _run(db, include_sales_orders=False), part)

        assert order.due_date == TODAY + timedelta(days=30)
        assert order.quantity == Decimal("1")

    def test_demand_inside_lead_time_keeps_existing_clamp(self, db, kit):
        fg, part = kit(component_lead=10)
        _wo(db, fg, due=TODAY + timedelta(days=4))

        order = _planned(db, _run(db, include_sales_orders=False), part)

        assert order.start_date == TODAY
        assert order.due_date == TODAY + timedelta(days=10)


class TestLeadTimeChain:
    def test_b_vendor_lead_time_used_when_product_has_none(self, db, kit, make_vendor):
        """(b) product has no lead time, preferred vendor has 12."""
        vendor = make_vendor(lead_time_days=12)
        fg, part = kit(vendor=vendor)
        _wo(db, fg, due=TODAY + timedelta(days=30))

        net = MRPService(db).calculate_net_requirements(
            MRPService(db).explode_bom(product_id=fg.id, quantity=Decimal("1"))
        )
        assert [n.lead_time_days for n in net if n.product_id == part.id] == [12]
        days, source = mrp_dates.resolve_lead_time(
            part, is_made=False, vendor_lead_times={vendor.id: 12}
        )
        assert (days, source) == (12, "vendor")

        order = _planned(db, _run(db, include_sales_orders=False), part)
        assert order.start_date == TODAY + timedelta(days=18)

    def test_product_lead_time_beats_vendor(self, db, kit, make_vendor):
        vendor = make_vendor(lead_time_days=12)
        fg, part = kit(component_lead=5, vendor=vendor)
        _wo(db, fg, due=TODAY + timedelta(days=30))

        order = _planned(db, _run(db, include_sales_orders=False), part)
        assert order.start_date == TODAY + timedelta(days=25)


# ---------------------------------------------------------------------------
# (e) Regression: no dated demand and nothing set -> identical output
# ---------------------------------------------------------------------------

def _old_rule_dates(lead_time_days):
    """The date rule in mrp.generate_planned_orders before demand dates were used, verbatim."""
    due_date = TODAY + timedelta(days=14)  # Default 2 weeks
    lead_time = lead_time_days or 7
    start_date = due_date - timedelta(days=lead_time)
    today = TODAY
    if start_date < today:
        start_date = today
        if due_date < start_date + timedelta(days=lead_time):
            due_date = start_date + timedelta(days=lead_time)
    return start_date, due_date


class TestRegressionNoDatedDemand:
    def test_e_undated_demand_nothing_set_matches_old_rule(self, db, kit, make_vendor):
        vendor_without_lead = make_vendor()  # lead_time_days None
        fg, part = kit(vendor=vendor_without_lead)
        _wo(db, fg, due=None, quantity=2)
        _so(db, fg, due=None, quantity=3)

        result = _run(db, include_sales_orders=True)
        order = _planned(db, result, part)

        expected_start, expected_due = _old_rule_dates(None)
        snapshot = (order.order_type, order.quantity, order.start_date, order.due_date)
        assert snapshot == ("purchase", Decimal("5"), expected_start, expected_due)
        assert (expected_start, expected_due) == (
            TODAY + timedelta(days=7), TODAY + timedelta(days=14)
        )

        net = {r.product_id: r for r in result.requirements}
        assert net[part.id].lead_time_days == 7
        assert net[part.id].demand_due_date is None

    @pytest.mark.parametrize("lead", [None, 0, 3, 7, 14, 20])
    def test_e_date_rule_matches_old_rule_for_any_lead_time(self, lead):
        lead_time = lead or mrp_dates.DEFAULT_LEAD_TIME_DAYS
        assert mrp_dates.planned_order_dates(None, lead_time, TODAY) == _old_rule_dates(lead)
