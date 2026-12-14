# Kickoff: CR-2a, MRP planned-order dates from real demand

## What the owner asked for

From the OPCERP response plan (project file
`reviews/2026-12-14-merged-opcerp-response-plan.md`), the owner said
"yes to all" on 2026-12-14, which includes "start the work that can begin
now: the provenance CI gate, CR-2a and the assistant's test set".

CR-2a is the no-migration half of plan v4-CR's CR-2:

- A planned order carries the earliest real demand due date behind its
  shortage (sales order `estimated_completion_date`, production order
  `due_date`) instead of always `today + 14`.
- Lead time comes from `product.lead_time_days`, then the preferred vendor's
  `lead_time_days` (bought items), then today's 7.
- The 14-day fallback and the 1-day cascade buffer stay as constants.

Not in scope (CR-2b, waits for `uom-rebuild` on main because it needs a
migration): company settings for default lead time, buffer and fallback;
`lead_time_source` and `is_late` on planned orders; the late badge and
source column in the MRP list.

Clean-room rule: requirements come from FilaOps's own code and plan v4-CR.
No fork code, branches, commits or website were read.

## What done looks like

- v4-CR acceptance tests (a), (b) and (e) pass, Decimal-only pytest.
- (e): with no dated demand and nothing set, planned orders are identical to
  before (regression test against the old rule, verbatim).
- The MRP and buy-list suites pass.
- `mrp.py` (1,192 lines) does not grow past the 1,200-line limit: the new
  logic lives in a new module.
- Draft PR; the owner merges.
