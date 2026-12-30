# Report: packaging per order (#1154)

**Permission mode:** auto (claude.ai cloud session). Branch `claude/boxes-per-order`, from `origin/main` @ `9e1b1d4`.
**Kickoff:** `docs/kickoffs/2026-12-29-boxes-per-order.md`.
Aeonyx session, recall and file-claim steps were not run: the tool isn't available in this session.

## What changed

- `shipping_materials_service.consume_for_shipment` works out each shipping-stage component once per sales order: shares added over every line,
  rounded up once, less what the order already used. The sale's production-order rows give the share when there are any, else the active routing.
  A BOM shipping line counts for a component the routing doesn't have.
- Completing a PACK, SHIP or LABEL step consumes nothing. `consume_production_materials` already left these materials for shipping; completing the step
  went around that.
- A production order with no sales order releases its packaging reservation when it completes. Nothing released it before.
- A share within 0.25% of 1/n is read as 1/n, for shipping and for what a production order requires.

## Correction to #1154

The issue says stock sales use no boxes. That holds when the production order was closed without completing its pack step. When the step was completed, it
used the boxes then, rounded up per production order.

## Evidence

`tests/services/test_shipping_materials_per_order.py`, 56 tests through `create_production_order`, `complete_operation` and `ship_order`.
On `main`, 32 of the first 39 fail. No existing test was changed.

## After review

Codex (3) and CodeRabbit (10) reported eleven different problems. All are fixed except one rare case, listed under Limits:

- An order keeps the packaging it was created with. An edit to the routing applies to later orders. Splitting an order or changing its quantity still replans it from the current routing, as before.
- Production orders on different routing versions each count for their own units. Cancelled and scrapped ones count for nothing.
- Measured materials are used exactly as typed. Only counted ones are read as 1/n.
- A unit that can't be converted no longer stops the shipment, and its row is marked as an error. Steps that are turned off are ignored.
- `release_production_reservations` releases only what is still held, so a repeat call leaves other orders' reservations alone.
- What is needed is compared with what was recorded at the same four decimal places, so a repeat call posts no sliver of a measured material.

## Limits

- **One-time effect on update:** units still in stock whose pack step was completed before the update had their boxes deducted then. Shipping them deducts
  boxes again, because nothing records which units those were. If the units aren't boxed yet, one count after updating settles it. If they are, the count has
  to wait until they have shipped. The changelog says so.
- The person packing can't correct the box count on the Shipping screen. #1154 suggested it. It is a feature and isn't in this fix.
- Buy label, consolidated label, ship from stock and mark as shipped are separate endpoints with their own packaging rules. The web app doesn't call
  them, and they are not changed.
- If a routing is edited after made-to-order products that share a part-filled box were planned, each order uses its own saved whole number of boxes. That
  can be one box too many per production order. Keeping the fraction would need a new column.
- A share that isn't close to 1/n, such as 0.17, is used as typed.

## Pending for the board

The board's address isn't available in this session.

1. Row, inventory and shipping front: pull request open for #1154, state `waiting-owner`. Waits on review, and on confirming that packing materials are used
   at shipping only.
2. Note to the front that owns #1150 (shipped quantity on every ship path): both change shipping, in different functions.

## Local run

`python -m pytest -q`, Python 3.12, Postgres 16: 8256 passed, 7 skipped, merged with `main` @ `61e02fa3`. `main` @ `9e1b1d4` on the same machine: 8182 passed, 7 skipped.

Status checks on the final commit are in a comment on the pull request.
