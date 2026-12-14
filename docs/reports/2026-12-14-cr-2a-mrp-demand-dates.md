# Report: CR-2a, MRP planned-order dates from real demand

Permission mode: auto (Claude Code cloud session, project thread "Fix MRP
planned-order due dates"). Kickoff:
`docs/kickoffs/2026-12-14-cr-2a-mrp-demand-dates.md`. Branch
`claude/project-thread-j8wuis` from `main` at `d18a3f0`. No migration.

## In plain words

MRP used to give every planned order a due date of "two weeks from today",
whatever the order behind it said, and a lead time of 7 days unless the item
itself had one. Now a planned order is due when the earliest dated sales
order or production order behind it is due, and a bought item with no lead
time of its own uses its preferred vendor's lead time. When nothing has a
date and nothing has a lead time, MRP plans exactly as before.

## What changed

| File | Change |
| --- | --- |
| `backend/app/services/mrp_dates.py` (new) | Lead-time chain (`resolve_lead_time`, `preferred_vendor_lead_times`), earliest-dated-demand merge (`merge_requirements`), and the planned-order date rule (`planned_order_dates`). Constants `DEFAULT_LEAD_TIME_DAYS = 7`, `DEFAULT_DUE_OFFSET_DAYS = 14`. |
| `backend/app/services/mrp.py` | `ComponentRequirement` and `NetRequirement` gain `demand_due_date` (default None). `run_mrp`'s four copies of the aggregate-by-product loop call `merge_requirements`, passing the real demand date (WO `due_date`, SO `estimated_completion_date`, or None). Shipping-material requirements carry their SO's date. `calculate_net_requirements` uses the lead-time chain (one extra query for the preferred vendors of the batch). The non-cascaded branch of `generate_planned_orders` calls `planned_order_dates`. The file goes from 1,192 to 1,180 lines. |
| `backend/tests/services/test_mrp_dates.py` (new) | 24 tests: acceptance (a), (b), (e) and the cases below. |
| `backend/tests/services/test_make_buy.py` | One assertion changed: the test's demand is a production order due today + 20, and the old assertion pinned today + 14. It now expects today + 20; the test is renamed `..._on_the_demand_date`. |

## Behaviour, precisely

- "Dated demand" means a production order with `due_date` set or a sales
  order with `estimated_completion_date` set. MRP still explodes undated
  demand with `today` (or the horizon, for shipping materials), but that
  stand-in date does not count. A shortage with both kinds takes the dated
  one.
- Several dated demands for the same item: the earliest wins.
- Start date = due date − lead time. If that is before today, start is today
  and the due date moves out to keep the full lead time (the existing clamp,
  unchanged). CR-2b adds the `is_late` flag for this case.
- Lead time: product `lead_time_days` → preferred vendor `lead_time_days`
  (bought items only; a made item never uses a vendor) → 7. Zero or empty
  counts as not set, matching the old `or 7`.
- The vendor lead time also shows in the MRP requirements endpoint and the
  item list's MRP shortage, since both call `calculate_net_requirements`.
- Unchanged: the sub-assembly cascade branch (`MRP_ENABLE_SUB_ASSEMBLY_CASCADING`,
  default off) and its 1-day buffer; the buy list (it does not use planned
  orders or the net-requirement lead time); firming and release.

## Acceptance (v4-CR CR-2)

- (a) SO due in 30 days, lead 10: start today + 20, due today + 30.
  `test_a_sales_order_due_in_30_days_lead_10`.
- (b) No product lead time, vendor 12: lead 12, source `vendor`.
  `test_b_vendor_lead_time_used_when_product_has_none`. The source is
  computed but not stored; storing it is CR-2b.
- (e) No dated demand, nothing set: identical to before.
  `test_e_undated_demand_nothing_set_matches_pre_cr2a` runs MRP on undated
  demand and compares with the old date rule copied verbatim into the test;
  `test_e_date_rule_matches_pre_cr2a_for_any_lead_time` checks the rule for
  lead times None, 0, 3, 7, 14 and 20.
- (c) and (d) need the company setting and `is_late`: CR-2b.
- The eight run_mrp tests in the new file fail on `main`'s `mrp.py` (checked
  by stashing the change).

## Known limits (for CR-4, not fixed here)

- A component gets the due date of the finished-good demand, not that
  date minus the parent's own production time. Back-scheduling through the
  levels is CR-4 (SCHED-8).
- The pre-existing cascade gap noted in `test_make_buy.py` (explosion tags
  every requirement with the top-level product as parent) is untouched.

## Checks run locally

Postgres 16, Python 3.13, `DB_NAME=filaops_test`.

- MRP, buy-list and neighbouring suites (`test_mrp_dates`,
  `test_mrp_service`, `test_mrp_planning`, `unit/test_mrp_service`,
  `test_buy_list_service`, `test_make_buy`, `test_mrp_release_routing`,
  `test_mrp_trigger_service`, `test_requirement_explosion`,
  `test_open_supply`, `endpoints/test_mrp_auth`, `test_item_service`,
  `test_item_service_extra`): 445 passed.
- Full backend suite: 8,136 passed, 7 skipped.
- pyflakes on the changed files: clean.

## Review

Plan v4-CR asks for an independent reader before merge, because MRP
quantities flow to purchasing. Not done in this session.

## Status checks

Filled in after CI runs on the pushed branch.
