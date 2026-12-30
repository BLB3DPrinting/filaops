# Packaging per order (#1154)

The owner asked: "we really need to get these things ironed out and dont stop until they are fixed." On the box itself: "box of bees can have up to
6/box. id put 0.1667 boxes each", "it is on the shipping step in the routing".

Done means the acceptance checks in #1154 pass through the real pack step and the real ship endpoint's service:

- 12 from stock, box on the routing: 2 boxes. 6 + 6 of two products: 2. 3 + 3: 1. 6 at a sixth each: 1.
- Shipping twice, or shipping units partly from stock and partly made for the order, charges once.
- Routing and BOM lines stay as people entered them. No migration.

## Decision taken, for the owner to confirm in review

#1154 left open what happens to existing box lines. They stay, and now mean "the share of a box one unit uses". Packing materials are used at shipping
only, so completing a pack step no longer uses them.

## Plan (more than five files)

1. `counted_units.py` (new): counted units, whole pieces, and reading 0.1667 as one sixth.
2. `shipping_materials_service.py` (new): the per-order rule. `inventory_service.py` is over the size limit, so its old body is replaced by a call.
3. `operation_status.py`: a shipping step consumes nothing. `production_order_quantity_change.py`: use the shared rounding.
4. End-to-end tests, changelog, report.
