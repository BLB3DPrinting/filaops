# FilaOps unit conversion: one standard, one path

**Release decision changed (2026-12-14, owner's decision):** `uom-rebuild` goes to `main` when stage 1 is complete (pull requests 4, 5 and 6) with the two stopgaps section 8 names for releasing stage 1 on its own. Stage 2 follows as its own work. This replaces decision 6's "stages 1 and 2 together" for when the branch reaches `main`. Nothing else in this file was changed when it was committed on 2026-12-14.


**Status:** draft for the owner's review, 2026-11-10. No code is written until this is approved.
**Code read:** Core `main` at a1267fba (4.4.0 as merged).
**Replaces:** the three earlier unit documents (the November audit, the draft design and the stage 0 plan). What still holds from them is restated here, so this is the only one to read.

---

## 1. The short version

- **The fault.** FilaOps does not have one way to convert a unit. Stock coming in is handled one way, stock going out another, costs a third, and the conversion numbers themselves exist in many copies that do not agree. Section 2 shows it.
- **The standard.** Your five steps, written as rules the whole app follows: the item has a stock unit; an entry has its own unit; one service takes the entry unit and the stock unit; it uses a set factor; what is stored is the converted quantity. Section 3.
- **How it is built.** One table of units with exact factors. An item's own units (its pack sizes) kept on the item. One conversion function. One door for stock that only accepts a quantity which has been through that function, so nothing can reach stock without saying what unit it was typed in. Section 4.
- **The order.** Five stages, built one at a time. Each makes one rule true everywhere in the app and says plainly what is still wrong until the next. Today some wrong numbers cancel each other out, so stage 2 is the one that takes care: it has to remove both halves of each pair together. I recommend releasing stages 1 and 2 as one release. Section 8. *(Decided otherwise on 2026-12-14: stage 1 is released on its own, with the two stopgaps of section 8.)*
- **Existing data.** Items stocked in grams or by the each keep their numbers. Two groups need a recount, because their on-hand today can be a mix of two units: materials not stocked in grams, and items that were received in a pack the app could not convert. A read-only report tells every install what it has before it upgrades. Section 7.
- **Keeping it fixed.** Tests that fail the build when someone writes a conversion anywhere but the one path. Section 9.
- **What I need from you.** Seven decisions, each with my recommendation. Section 11.

**How much of this is checked.** Thirteen reading agents went through the app area by area and recorded 787 places in about 205 files where the code holds a factor, converts, assumes a unit, writes stock, compares quantities, or reads or writes a unit cost. Four reviewing agents checked a first draft against the code and found 57 problems. Two more checked the corrected draft and found 30, nine of them serious. This version is corrected for both rounds; where a point is left for a stage's build plan to settle, it says so. No reviewer has read this version. I read the places the plan leans on myself; they are marked *(checked)*. Nothing was run. Each stage's build plan re-reads its own files before any code.

**Words used here**

- **Stock unit:** the one unit an item is kept and counted in.
- **Item unit:** a unit that belongs to one item, with its size in stock units: a BOX of 12, a SHEET of 600 CM2.
- **The door:** the one module that is allowed to change stock (`inventory_ledger.py`).
- **Guard:** an automatic test that fails the build when a rule in this plan is broken.
- **Preflight:** a read-only report an install runs before upgrading.
- **Recost:** the existing action that works out a made item's cost from its BOM and routing.

---

## 2. What is wrong today

**2.1 Stock comes in in one unit and goes out in another.**

- *In, materials.* Receiving a purchase order turns a material stocked by weight into grams and labels the row G, whatever the item's stock unit is: `purchase_order_service.py:888-938` and `:980` *(checked)*. The stock adjustment, when it is sent an input unit, and a spool weight edit post grams into any material, with no unit on the row: `api/v1/endpoints/inventory.py:339-396`, `api/v1/endpoints/spools.py:245-292` *(checked)*. The Items list sends the input unit G for every material (`AdminItems.jsx:382` *(checked)*). The material CSV import writes grams straight into on-hand with no ledger row at all: `material_service.py:984-1000` *(checked)*.
- *In, everything else.* A line in a unit the app cannot convert is received as the bare number. Five BOX of an item stocked by the each adds 5, and the row is labelled BOX: `purchase_order_service.py:793-803` *(checked)*. Receiving never reads a pack size.
- *Out.* One production path converts each line to the item's stock unit before it consumes (`inventory_service.py:1278-1319`), and planning nets in the stock unit. The fulfilment queue does not: it reserves, and later consumes, the BOM line's number exactly as written (`fulfillment_queue.py:586-621` *(checked)*). Packaging at shipping does the same.
- With a stock unit of G all of this agrees, which is why gram-stocked filament works. For a material stocked any other way, on-hand becomes a mix of grams in and stock units out. This is KNOWN_ISSUES ISSUE-007, and no single figure can be patched to fix it.

**2.2 The factors exist in many copies, at several precisions.**

- The pound is 0.453592 KG in `uom_service.py:27` *(checked)*, in the example-data seed *(checked)*, in an unused copy in `item_service.py:31-51`, in migration 105 and in two scripts. It is 453.592 G in `purchase_order_service.py:896` and `:919` *(checked)*, `inventory.py:377`, `inventory_helpers.py:80-101` and `frontend/src/lib/uom.js`. It is 453.59237 G in `purchase_order_service.py:1110-1112` and `ReceiveModal.jsx:113-131`. One receipt uses two of them. The ounce appears as 0.0283495, 28.3495 and 28.34952; the exact value is nowhere in Core.
- Migration 039 wrote the rounded values into item rows as well: it filled `purchase_factor` with 1000, 453.592 or 28.3495, and with 1 wherever it did not know *(checked)*.
- The reading agents recorded 38 factor tables and unit lists. The same small converter exists four times. Three (`mrp.convert_uom`, `requirement_explosion._convert_uom`, `item_service.convert_uom_inline`) hand the quantity back unchanged when they do not know a unit. The fourth (`uom_service._convert_uom_inline`) hands it back with a failure flag that only some callers look at.
- The unit lists disagree: 16 codes allowed on a BOM line (two identical copies, `schemas/bom.py` and `schemas/manufacturing.py`), 15 in the inline table, 12 in the seeded table (no L, ML, PK, BOX or ROLL), 8 on the purchase order screen, and 10 on the quick-create item form, stored as typed, two of which (`pcs`, `pack`) no backend converter knows.
- The database unit table is filled only by the setup wizard's example data. Quantity conversion uses the inline table whenever the database table lacks either unit; cost conversion at receipt reads the database table only (`uom_service.py:206-246`, `purchase_order_service.py:813-838` *(checked)*). The same receipt can convert the quantity and refuse the cost.

**2.3 The ledger does not know its own unit.**

- `inventory_ledger.post` is meant to be the one function that changes on-hand. It stores whatever unit label it is handed and checks nothing *(checked)*. `inventory_service.create_inventory_transaction` hands it none (`:465-481` *(checked)*), so consumption, receipt and shipment rows have no unit. `TransactionService._post_inventory` defaults to EA (`transaction_service.py:231` *(checked)*), so a cycle count of gram-stocked filament is recorded as EA.
- On-hand is held to 2 decimal places and the ledger to 4 (`models/inventory.py:44-47`, `:110` *(checked)*). A material stocked by the KG can only be held to the nearest 10 G.
- Three writers change on-hand without going through that function: the unit change in `item_service.py:852-867`, the material import above, and `data_import_service.py:150-205`. Approving a held row changes it through a second function in the same module. Allocated quantity has no single writer at all: at least eight places write it, some in floating-point arithmetic. Eight files besides the door build ledger rows themselves *(checked)*.

**2.4 Lines are compared with stock without converting.**

- What is still to arrive on a purchase order, in the purchase unit, is added to on-hand, in the stock unit, in four places: `mrp._get_incoming_supply`, `supply_netting`, `item_demand.get_incoming_supply` and the demand timeline.
- The blocking checks, the dashboard shortage count and the fulfilment reservation use a BOM line's quantity as it is written, whatever its unit.
- A material's reorder point is multiplied by 1000 by the Items list (`item_service.py:569-571` *(checked)*) and compared with stock as it is by the low-stock query (`item_service.py:1038` *(checked)*). Two readers, two units.

**2.5 A cost is "per" something different depending on who reads it.**

- Five readers take the same three cost columns four different ways: `cost_basis` (standard per purchase unit, average and last per stock unit), `uom_config.get_inventory_value_for_product` (all three per purchase unit), `inventory_service.get_effective_cost` (no conversion), `product_uom_service.get_cost_display_info` (all per purchase unit), `bom_component_cost` (per KG for a material).
- Standard cost is written per KG by the material form and the material import, whatever the purchase unit (`material_service.py:975-976` *(checked)*); per purchase unit by the receipt; and per stock unit by Recost for a made item. One column, three meanings.
- The cost of a BOM line is worked out in six near-copies inside `bom_management_service.py`, and stock is valued two ways on two screens.

**2.6 An item's unit can change and nothing follows it.**

- The item edit converts on-hand and allocated and nothing else: not costs, reorder point, ledger rows, reservations or lines. Three other writers of the unit (`PUT /products`, the item CSV import, the data import) convert nothing.
- A material made on the item form is stored as stock G, purchase unit EA, pack size 1000. No screen and no API field sets a pack size.

**2.7 The tests hold the faults in place.** Sixty tests in 27 files assert today's behaviour, including the hand-back-unchanged fallback in seven places and the rounded pound. No test receives a purchase order and then consumes the stock through the real services.

---

## 3. The standard

These are the rules. Every stage in section 8 exists to make one or more of them true everywhere.

| # | Rule | In practice |
|---|---|---|
| R1 | **An item has one stock unit.** Everything stored about how much of it there is, is in that unit. | On-hand, allocated, every ledger row, reservations, the material rows of a production order, lots, reorder point, safety stock, minimum order quantity. |
| R2 | **Every stored unit cost is per stock unit**, to 8 decimal places. | Standard, average and last cost on the item, and the cost on every ledger row. |
| R3 | **There is one table of units, with exact factors.** Every install has it filled. | 1 LB = 453.59237 G. 1 OZ = 28.349523125 G. No other copy of these numbers exists in the code. |
| R4 | **An item can have units of its own**, each with its size in stock units. | A pack: "1 BOX = 12 EA". A unit of another kind: "1 SHEET = 600 CM2", or a spool counted as "1 EA = 750 G". |
| R5 | **There is one conversion function.** It is given the item, a quantity and the unit that quantity was entered in. It returns the quantity in the item's stock unit and the factor it used. | If it cannot convert, it refuses and says what to set. It never hands the number back unchanged. |
| R6 | **Every stock movement goes through one door**, and the door only accepts a quantity that has been through R5. | Receiving, adjusting, counting, spools, imports, production, scrap, shipping. The ledger row records what was typed, the factor, and the result. |
| R7 | **A line keeps the unit it was written in**, and that unit must be one the item can convert. | Purchase order, BOM and routing lines. Anything that compares a line with stock, reserves it, consumes it or costs it asks R5. |
| R8 | **Conversion happens at the edges only.** On the way in, to the stock unit. On the way out to a screen or a report, to the unit a person reads. | Nothing in between multiplies or divides by a unit factor. Screens hold no factors of their own. |
| R9 | **The stock unit is locked once the item has history.** | A plain edit or an import cannot change it. |
| R10 | **No kind of item is special.** | "Material" stops meaning "grams". No unit or cost decision in the code asks what type an item is. Filament still defaults to a stock unit of G, as a default on the form. |

**How this lines up with the PeopleSoft pages you sent**

| PeopleSoft | Here |
|---|---|
| One standard unit per item; quantity and cost held in it; its rate is 1 | R1, R2 |
| It cannot change once the item has transactions | R9 |
| Other units are rows attached to the item, each with a rate to the standard unit | R4. Units of the same kind (KG and G) need no row; the unit table already knows them |
| A unit in use cannot be deleted | An item unit cannot be deleted while any purchase order, BOM or routing line of that item uses it. Its size can be changed: saved purchase order lines keep the size they were saved with |
| Several stocking units allowed, but advised against | Not allowed here |
| Quantity precision and rounding per item unit | Quantities are stored to 6 decimal places for every unit. Whole-number-only units are left for later (section 12) |

---

## 4. The pieces

Names are exact, so the build plan for each stage can use them as written.

### 4.1 The unit table (`units_of_measure`, exists today)

- Filled by a migration on every install. Today no migration fills it.
- `to_base_factor` widens from `Numeric(18, 8)` to `Numeric(30, 15)`. The exact ounce is 0.028349523125 KG, which is 12 decimal places and does not fit in 8.
- The table's kinds today are `quantity`, `weight`, `length` and `time` *(checked)*. They keep those names. Three are added: `area`, `volume`, and `pack` for unit names that have no fixed size (BOX, PK, ROLL, SPOOL, SHEET, CASE, BAG).
- A pack has no factor of its own. It converts only through an item unit. If an install filed BOX or another known pack name under a different kind, the migration moves it to `pack` and lists it. Where the install had given that row a real size, an item unit of that size is first made for each item bought in it.
- The rows and their exact factors are in Appendix B. The migration adds missing rows and corrects rounded factors. It never deletes a row an install added.
- The admin unit API changes with it. Today it can edit a standard row's factor and switch a standard row off (`admin/uom.py:276-283` *(checked)*); either would break conversion for everyone. A standard row can no longer be edited or switched off. A unit an install adds is either a pack, with no factor, or a unit of an existing physical kind with its factor. A second counting unit beside EA is refused: it would convert to EA at 1 for every item.

### 4.2 An item's own units (new table `product_units`)

| Column | Meaning |
|---|---|
| `product_id` | The item |
| `unit_code` | The unit, for example BOX |
| `stock_units_per_unit` | How many stock units are in one of it, for example 12 |

- A row is allowed only for a unit the unit table cannot convert to the item's stock unit: a pack name, or a unit of another kind. Nobody can record "1 KG = 900 G".
- At most one row per physical kind. If a spool is stocked by the EA and has a row for G, a line in KG or LB is reached through the unit table and then that row. A second weight row is refused, so two rows can never disagree.
- `products.purchase_uom` stays, and is the only place the default purchase unit is held.
- `products.purchase_factor` holds a mix today: real pack sizes, weight factors written by migration 039, and 1 where 039 did not know. The migration makes a row only where the purchase unit is not the stock unit and not the same kind. A factor of 1 there is treated as not known and listed. Weight factors are dropped; the unit table has the exact ones. The column is kept in step until stage 4 so code outside Core that reads it keeps working, then removed.
- One case is settled differently. A material stored as stock G, purchase unit EA, size 1000 is what the item form makes by default; nobody chose EA. Its purchase unit becomes KG and no row is made. No number changes: a cost per 1000 G is a cost per KG.

### 4.3 The conversion function (new module `backend/app/services/unit_conversion.py`)

```python
def physical_factor(db, from_unit, to_unit) -> Decimal                # no item: the unit table only
def stock_units_per(db, product, unit, *, line_factor=None) -> Decimal
def to_stock(db, product, quantity, unit, *, line_factor=None) -> StockQuantity
def from_stock(db, product, stock_quantity, unit, *, line_factor=None) -> Decimal
def unit_cost_to_stock(db, product, cost_per_unit, unit, *, line_factor=None) -> Decimal
def unit_cost_from_stock(db, product, cost_per_stock_unit, unit, *, line_factor=None) -> Decimal
def units_for_item(db, product) -> list[ItemUnit]   # what a unit picker may offer for this item
def normalize_unit_code(code) -> str                # trims, upper-cases, reads PCS / PC / EACH / UNIT as EA
class UnitConversionError(UOMConversionError)       # names the item, both units, and what to set
```

A `StockQuantity` carries five things: the quantity in the stock unit, the stock unit, the factor, and the quantity and unit as entered. `to_stock` is the only thing that can make one. It takes a negative quantity for a movement out.

`stock_units_per` is where a factor is looked up for an item. Its order:

1. The unit is the item's stock unit: 1.
2. Both units are of the same physical kind in the unit table (KG and G, M2 and CM2): the physical factor. This step never applies to a pack.
3. The caller passed a `line_factor`: that. It is the factor the item had when a purchase order line was saved, copied from steps 2 or 4 at that moment. It is never typed on a line.
4. The item has a `product_units` row for the unit, or for another unit of the same physical kind: that row, with the physical factor applied first where needed.
5. Otherwise it raises `UnitConversionError`.

`physical_factor` is steps 2 and 5 alone, for code that has two unit names and no item. Both functions read the same table, and there is no third lookup. Quantities are rounded half-up to 6 decimal places when stored. A cost per stock unit is the money divided by the stored quantity, to 8 places.

One temporary function, `convert_or_keep`, exists from stage 1 to stage 4. It wraps `physical_factor` and hands the number back unchanged, with a flag, when that fails: exactly what today's converters do. Today's hand-back callers are moved onto it so that they are all in one named place and a guard can count them down to none (section 8.6).

### 4.4 The one door for stock (`inventory_ledger.py`, exists today)

The module exists and is meant to be the only place stock changes. Today it takes a finished number and an optional unit label and trusts both, and section 2.3 lists what goes round it. It becomes these functions, and nothing else in the app writes stock or builds a ledger row:

```python
def post(db, *, product_id, location_id, transaction_type,
         quantity: StockQuantity,                         # signed; a bare number is refused
         total_cost: Optional[Decimal] = None,            # the money for the whole movement, when known
         cost_per_stock_unit: Optional[Decimal] = None,   # otherwise
         ...)                                             # reference, lot, notes and approval arguments as today
def set_on_hand(db, *, product_id, location_id, counted: StockQuantity, recount=False, ...)
def record(db, *, product_id, transaction_type, quantity, unit, ...)   # a ledger row that does not move stock
def reserve(db, *, product_id, location_id, quantity: StockQuantity, ...)
def release(db, *, product_id, location_id, quantity: StockQuantity, ...)
def approve_held(db, transaction, ...)                    # today's apply_held_transaction
def reject_held(db, transaction, ...)                     # today's reject_held_transaction
```

- A caller converts once with `to_stock`, does its own checks with the result, and hands the result to the door. Because only `to_stock` can make a `StockQuantity`, no caller can leave the unit out, and a unit the item cannot convert is refused before anything is stored.
- A count is a total, not a movement. `set_on_hand` takes the counted total, works out the difference while it holds the row, and returns the ledger row with that difference. The cycle count and the reconciliation count build their accounting entry from what it returns. Today they build it from a number read before the row is held.
- `record` is for the rows that are written on purpose without moving stock: scrap of work in progress, a spool with no location, and machine time, which is in hours and is not a stock quantity at all. The unit is required there too.
- `reserve` and `release` become the only writers of allocated quantity.
- The door refuses every movement on a stock row that is flagged for recount, except the recount itself (section 7).

### 4.5 Columns

| Table | Change | Why |
|---|---|---|
| `inventory` | `on_hand_quantity`, `allocated_quantity` and `baseline_on_hand` to `Numeric(18, 6)`. `available_quantity` is worked out by the database from the first two, so the migration drops it, widens them, and makes it again at 6 places. The table is locked for a moment while it does | At 2 decimal places a material stocked by the KG can only be held to the nearest 10 G |
| `inventory` | new `recount_needed` | Section 7 |
| `inventory_transactions` | `quantity` to `Numeric(18, 6)`; `cost_per_unit` to `Numeric(18, 8)`; `unit` always filled; new `entered_quantity`, `entered_unit`, `conversion_factor`. `total_cost` is money and stays at 4 places | The row says what was typed, what factor was applied and what was stored |
| `products` | `standard_cost`, `average_cost`, `last_cost` to `Numeric(18, 8)`; `reorder_point`, `safety_stock`, `min_order_qty` to `Numeric(18, 6)` | R1, R2; and a cost per gram needs more than 4 places |
| `purchase_order_lines` | new `stock_units_per_unit` | The factor is fixed when the line is saved, so changing an item unit later does not change an open order |
| `material_lots` | quantities to `Numeric(18, 6)`, in the item's stock unit; `unit_cost` to `Numeric(18, 8)` | R1, R2. Today the unit is only a comment |
| `material_spools`, `production_order_spools` | `*_weight_kg` and `weight_consumed_kg` renamed to `*_g` | The columns hold grams today under a kg name *(checked)*. A spool weight stays a scale reading in grams, and is converted when it moves stock. The API accepts and returns both the old and the new field names for one release. The empty-spool test, which still reads the value as kilograms, is corrected |
| `sales_order_lines` | `allocated_quantity` to `Numeric(18, 6)` | R1 |
| `units_of_measure` | `to_base_factor` to `Numeric(30, 15)` | 4.1 |

A table that holds a quantity and has no unit column (planned orders, scrap records, lots) holds it in the item's stock unit. The material rows of a production order (`production_order_operation_materials`) do have a unit column *(checked)*; from stage 3 it always equals the component's stock unit.

### 4.6 For the screens

- `GET /api/v1/units`: the unit table, readable by any signed-in staff account. Today the unit endpoints are admin-only.
- `GET /api/v1/items/{id}/units`: the units this item can be entered in, each with its factor to the stock unit. This is what a unit picker shows and what a preview ("5 BOX = 60 EA") multiplies by.
- One picker component, `UnitSelect`, and one pair of formatters, `formatQuantity` and `formatUnitCost`. `frontend/src/lib/uom.js` and every hand-written `/ 1000` and `* 1000` go.

---

## 5. Worked examples

These are the acceptance cases. Each becomes a test that drives the real services, and section 9 says which stage each one must pass from.

| # | Item | Entered | Stored | Cost per stock unit |
|---|---|---|---|---|
| A | Filament, stock unit G | PO line: 3 KG at 12.67 per KG, 38.01 | +3000 G. Ledger row: entered 3 KG, factor 1000 | 38.01 / 3000 = 0.01267000 per G. Screens show 12.67 per KG. Using 250 G costs 3.17 |
| B | Filament, stock unit KG | PO line: 5 LB at 9.00 per LB, 45.00 | +2.267962 KG (5 x 0.45359237, rounded) | 45.00 / 2.267962 = 19.84160228 per KG |
| C | Screws, stock unit EA, item unit BOX = 12 | PO line: 5 BOX at 24.00 per BOX, 120.00 | +60 EA | 2.00 per EA |
| D | Rubber sheet, stock unit CM2, item unit SHEET = 600 (issue #1068) | PO line: 1 SHEET at 12.00 | +600 CM2. A BOM line of 20 CM2 uses 20 and leaves 580 | 0.02 per CM2. The BOM line costs 0.40 |
| E | The same sheet bought by area | PO line: 0.06 M2 at 200.00 per M2, 12.00 | +600 CM2 (1 M2 = 10000 CM2) | 0.02 per CM2 |
| F | Resin, stock unit ML | PO line: 2 L at 30.00 per L, 60.00 | +2000 ML | 0.03 per ML |
| G | Filament, stock unit G, none in stock | Stock count: 16 OZ | On-hand 453.592370 G (16 x 28.349523125) | |
| H | Screws with no BOX unit | PO line in BOX | Refused when the line is saved: "Set how many EA are in one BOX for this item" | |
| I | Filament, stock unit G | BOM line in ML | Refused when the line is saved: ML is not a unit this item converts | |
| J | Filament stocked in KG, BOM line of 250 G, made through the fulfilment queue | Production of one piece | 0.25 KG reserved, then 0.25 KG used | |

Case B is the one that is wrong today. Read from the receiving code, not run: on an install whose unit table has LB and G, the same receipt puts 2267.96 into an on-hand that is labelled KG. On an install without them the receipt is refused with "Cannot convert cost from LB to G". Case J is the pair that cancels today: the fulfilment queue takes 250 off an on-hand that receiving filled in grams.

---

## 6. Where today's code departs from the standard

What the reading agents recorded, in Core, leaving out tests. Some places were recorded by two agents, so the site counts are upper bounds. The files are listed in Appendix A: 206 entries (133 backend, 73 frontend), one of which stands for the whole folder of migrations.

| Kind of place | Recorded | Made right in |
|---|---|---|
| Factor tables and unit lists | 38 | Stage 1 |
| Conversion functions and unit checks | 94 | Stage 1 moves them onto the one module; stages 2 to 4 end the hand-backs (8.6) |
| Places an item's units are set or changed | 38 | Stage 1 |
| Stock quantity writes | 89 | Stages 2 and 3 |
| Places that assume a unit without checking | 64 | Stages 2 and 3 |
| Quantities compared across units | 96 | Stage 3 |
| Unit costs written (31) or read (80) | 111 | Stages 2 and 4 |
| Screens where a unit, or a quantity with a unit, is entered | 78 | With the stage that owns the number |
| Unit labels on screens | 98 | With their screen; what is left, stage 5 |
| Contracts with outside code (31) and others (50) | 81 | Section 10 |

---

## 7. Existing data

**A report first.** A read-only script, `backend/scripts/uom_preflight.py`, is the first thing built. Run against a live database it changes nothing and prints, for each row of the table below that belongs to the release about to be installed, how many items are affected and which. It holds no checks of its own: it loads them from that release's migration files, so the report and the migration cannot drift apart. I have not guessed what it will print for any install, including yours.

Nothing in the table waits for an answer from you. Where a row says "listed", the migration has done what the row says and the list is there so you can change any item or line that was meant differently.

Migrations follow the pattern of 104 and 105: their own frozen constants, safe to run twice, a logged report. The next revision number is 106. Revision 103 belongs to the unmerged backups branch and shares a parent with 104; that branch has to renumber it to follow whatever is newest when it merges. That is not this plan's work, but stage 1 checks for it.

History is not rewritten. Ledger rows and journal entries already posted stay as they were recorded, so a cost report over a period before a flagged item's recount shows what was recorded then.

| What an install has | What happens | Stage |
|---|---|---|
| Unit codes typed differently (`pcs`, lower-case `g`) | Rewritten to the table's code. A code the table does not know is listed and left alone | 1 |
| Items with no unit at all | Set to EA, which is what receiving already assumes, and listed | 1 |
| Unit table rows with rounded factors; pack names filed under another kind | Corrected to exact; moved to `pack` (4.1). Rows the install added are kept | 1 |
| Materials stored as stock G, purchase unit EA, size 1000 | Purchase unit becomes KG. No number changes. Listed | 1 |
| Other items whose purchase unit is a pack or another kind, with a size | An item unit is made from it | 1 |
| The same, with no size or a size of 1 | Listed. From stage 2 a purchase order line in that unit is refused until the size is set | 1 |
| BOM lines, routing lines and material rows of open production orders in a unit the unit table cannot convert to the component's stock unit. Most often EA, left as the default, on a gram-stocked filament | Cost and planning already read that number as the stock unit *(checked for cost: `bom_management_service.py:86-100`)*. The unit is rewritten to the stock unit and the quantity is left alone. Listed. Consumption, which fails on these lines today, starts to work | 1 |
| The same, where the unit is one of the item's own units (a BOM line in BOX for an item bought by the BOX) | Left as written and listed with both readings: today cost reads a BOX as its size and planning reads it as 1. From stage 3 it is read as its size everywhere | 1 |
| Items where stock in and stock out already agree (stock unit G; or not a material and never received in a unit the app could not convert) | Nothing changes. Same on-hand, same ledger numbers | 2 |
| **Recount group 1.** Every material not stocked in G that has stock or history, chosen by the same test the old code used. Receiving, the adjustment, the spool edit, the import and the new-material form all wrote grams into materials whatever their unit, and the import left no trace | Flagged `recount_needed` on each stock row, and listed with on-hand, last receipt and last use | 2 |
| **Recount group 2.** Any item with a purchase order receipt row whose unit is filled in and is not its stock unit: a pack or other unit that was received as the bare number | Flagged and listed the same way | 2 |
| Items whose stock unit was edited after they had stock | They cannot be found from the item alone. The preflight compares on-hand with the ledger rows that move stock, since the reconciliation baseline, and lists what does not match as candidates | 2 |
| Average and last cost of group 1 items stocked by weight (per gram today, at 4 places) | Worked out again from the receipt rows in the ledger where they exist; otherwise converted from the stored figure. Listed either way | 2 |
| Lots of group 1 items stocked by weight | Each lot's received quantity and unit cost are converted from grams to the stock unit. What was used from a lot is already in the stock unit | 2 |
| Open lots of any other flagged item | Listed. The recount takes a quantity for each open lot, so traceability is kept | 2 |
| Spools | Same numbers. Spool rows with a weight under 10 are listed, in case an old row holds kilograms | 2 |
| Ledger rows with no unit, or EA on an item not stocked by the each | Filled from the item's stock unit where in and out agree. Rows of the recount groups are left as they are | 2 |
| Ledger rows waiting for approval | Listed. For a flagged item they must be approved or voided before its recount. Older held rows with a positive quantity, which approval skips today, are listed to be voided or entered again | 2 |
| Open purchase order lines | `stock_units_per_unit` filled from the item. A line with no unit is in the stock unit, as receiving treats it today. A line whose unit the item cannot convert is listed and refused at receipt; when the item unit is set, its size is stamped onto that item's open lines. What was already received on a part-received line stays as recorded | 2 |
| Reorder points of materials (shown times 1000 by the Items list, compared as they are by low stock and planning) | The stored number is kept and read as the stock unit everywhere. Listed beside the figure the Items list has been showing, so any that were typed in KG can be corrected on the item | 2 |
| Costs at 4 decimal places | Widened. No value changes | 2 |
| Material rows on open production orders in a convertible unit other than the stock unit (KG on a gram-stocked item) | Required, allocated and consumed converted together. Rows of closed orders are left | 3 |
| Standard cost | Bought items: divided by stock units per purchase unit. Made items (an active BOM or routing, the test migration 105 used): left, Recost already writes them per stock unit. Listed and left alone for you to re-enter: items migration 105 reported without repairing; items whose standard cost equals their average cost; items with no factor; and materials whose purchase unit is a weight other than KG, because the material form and import wrote their cost per KG | 4 |

**The recount.** A flagged stock row holds a number nobody can trust, and every movement on top of it makes it worse. So from stage 2:

| On a flagged stock row | What the app does |
|---|---|
| Receive, adjust, count, transfer, ship, use in production | Refused by the door, with a message naming the item and the recount |
| Completing a production operation that needs it | Blocked with that message. Today a failed consumption lets the operation complete with nothing recorded (`operation_status.py:272-296` *(checked)*); the block must not show up that way |
| New reservations | Refused |
| Reservations it already has | Released at the recount and made again through the converting path |
| MRP, low stock and stock value | The row is shown as "not counted" and left out of the totals |
| The recount | `set_on_hand(..., recount=True)`. You enter the true quantity in the stock unit. One ledger row of type `reconciliation` is written with no cost, the reconciliation baseline is stamped, the flag is cleared. No journal entry is posted |

The order on upgrade day: run the preflight beforehand so the list is known, upgrade, count the flagged items, then receive whatever is waiting.

The recount posts no journal entry, so the stock account in the general ledger is not touched; if its balance needs correcting afterwards, that is a journal entry for you to decide. Neither of the ordinary counts may be used in its place. Both book the difference between the count and the stored number as a loss at the item's cost, which for a mixed number would be a false write-off of thousands: the reconciliation count at `reconciliation_service.py:388-403` *(checked)*, and the cycle count in `transaction_service.cycle_count_adjustment`.

---

## 8. The order of work

The stages are built and reviewed one at a time, in this order. How they are released is decision 6; my recommendation is stages 1 and 2 as one release, then 3, 4 and 5 each on its own.

### Stage 1. One source of units and factors (R3, R4, R5, R9)

- **Data.** Migration 106: the unit table widened, filled and corrected; the `pack` kind; line units settled, then item units made, in that order, as in section 7; unit codes rewritten.
- **Code.** The new `unit_conversion.py`. Every existing converter either calls it or is deleted: the inline table and its helpers in `uom_service.py`; `mrp.convert_uom`; `requirement_explosion._convert_uom`; the copy in `item_service.py`; the tables in `inventory_helpers.py` and `inventory_transaction_service.py`; the literal factors in `purchase_order_service.py` and `endpoints/inventory.py`; both `VALID_UOM_CODES` lists; `frontend/src/lib/uom.js`; the gram functions in `ReceiveModal.jsx`; the unit lists in `POCreateModal.jsx` and `QuickCreateItemModal.jsx`. `cost_basis.py` reads its factors from the module.
- **Behaviour is held still.** Today's converters have two unit names and no item, so they move onto `convert_or_keep` and `physical_factor`, which never read an item's own units. Nothing they return changes except the last digits of a pound or ounce conversion.
- **The lock.** All four writers of an item's stock unit refuse a change once the item has stock, a ledger row or a unit of its own. It comes here, not later, because an item's own units would be left wrong by a unit change.
- **The admin unit API** follows 4.1.
- **Dead code goes.** Thirteen conversion and cost helpers have no caller, as do `ProductionExecutionService`, the old `ItemWizard` screens and two one-off repair scripts. This is the reading agents' finding and has not been checked a second time. They are removed here, after a check that nothing inside or outside Core calls them.
- **Screens.** The item form gains the purchase unit and the item's own units, with the rule that a unit in use cannot be deleted. `UnitSelect` replaces the hand-written lists on the purchase order, quick-create item, BOM line and routing material forms.
- **What changes for a user.** Pound and ounce conversions change in the seventh digit. Units and pack sizes can be set on the item. A line the migration rewrote reads the same on every screen, and production can consume it. An install whose unit table was empty can receive a gram-stocked material bought by the LB or OZ, which was refused before.
- **Still wrong after this stage.** Everything in section 2 except the factor copies: materials are still received in grams, a pack line is still received as the bare number, lines are still compared unconverted, costs are untouched. ISSUE-007 still stands.
- **If this stage were released on its own** (the alternative in decision 6), it would carry two stopgaps. Filling the unit table would let through a receipt that an empty table refuses today: a material not stocked in G, bought in a different unit. That receipt adds grams to the mix, so it would stay refused until stage 2. And a pack size set on the item would show nowhere on the purchase order screens, because receiving does not apply it yet. *(2026-12-14: these two stopgaps are now required, since stage 1 is released on its own. Each is specified, with its test, in the pull request that adds it, before the branch goes to `main`.)*
- **Done when.** No factor table and no unit list is left outside the module and the migrations; the conversions behind all ten cases pass as tests of the function; the preflight runs on a rehearsal copy.

### Stage 2. Every stock movement through the door, in the stock unit (R1 for on-hand, R6, R10)

- **The door.** `post`, `set_on_hand`, `approve_held` and `reject_held` as in 4.4. The two wrappers (`inventory_service.create_inventory_transaction`, `TransactionService._post_inventory`) take a `StockQuantity`; the EA default goes.
- **Purchase order lines.** A line is saved with its factor, or refused if the item cannot convert its unit (case H).
- **Receiving.** The "is this a material" branch is removed. A receipt converts the line's quantity with the line's factor. The money handed to the door includes the line's share of freight and tax. Average and last cost are updated by purchase receipts only, as today, from the money and the stored quantity. Lots are written in the stock unit. One thing is left for this stage's build plan to settle: when a purchase order's lines have no value, freight is shared by quantity today, which adds up quantities in different units.
- **Everything else that moves on-hand** goes through the door: adjustment, cycle count, reconciliation, spool weight, the opening quantity on a new material, shipping, and both imports. The three writers that go round the door today are closed.
- **The pairs that cancel today.** The fulfilment queue and the packaging step at shipping reserve and use a BOM line's number as written. Both convert it with `to_stock` when they reserve, in this stage, so that case J holds once stock is in the stock unit.
- **No item type decides a unit (R10), all of it in this stage.** Leaving any "material means grams" branch behind would make a material stocked another way wrong in a new way. The ones found: the 18 call sites of `is_material` that pick a unit or a factor; `bom_component_cost._material_cost_per_kg` and `bom_management_service.calculate_material_line_cost`; `inventory_transaction_service.convert_quantity_to_kg_for_cost`; the times-1000 on the reorder point in `item_service.list_items`; the times-1000 in `create_material_item`; `uom_service.get_product_consumption_uom`, which answers KG for a raw material stocked by the each (`uom_service.py:496-499` *(checked)*), and its caller in `bom_service.py`; and on the screens, `ItemsTable.jsx`, which shows every material's stock as whole grams (`:44-53` *(checked)*), and `AdminItems.jsx:382`, which sends G for every material. The build plan starts by searching the whole backend and frontend again for `is_material`, `material_type_id` and `is_raw_material`.
- **Columns.** The `inventory`, `inventory_transactions`, `products`, `purchase_order_lines`, `material_lots` and spool rows of 4.5: quantities to 6 places, costs to 8, the ledger's three new columns, the recount flag, the line factor, the spool rename.
- **Data.** The stage 2 rows of section 7, and the recount with everything in its table.
- **Screens.** Purchase order create and receive, adjust stock, cycle count, spools, the recount, the flag wherever on-hand is shown, and the inventory transactions list, which shows what was entered beside what was stored. No screen does gram arithmetic.
- **Still wrong after this stage.** Lines other than those two paths are still compared with stock unconverted, and allocated quantity still has many writers (section 2.4; stage 3). Standard cost is still per purchase unit, and an item with a pack purchase unit and no size still has its standard cost used unconverted (stage 4).
- **Done when.** Nothing but `inventory_ledger.py` writes on-hand; cases A to G pass from entry to stock, with their average cost; case H is refused; case J passes; the recount of a flagged item posts no journal entry, and an operation that needs a flagged item is blocked, not completed; ISSUE-007 is closed.

### Stage 3. Lines, reservations and planning (R7, the rest of R1)

- **Lines checked when saved.** A BOM or routing line in a unit the item cannot convert is refused (case I).
- **Material rows of a production order** are written in the component's stock unit when the order is released. If a line cannot be converted the release is refused, naming the line. That replaces three different behaviours today: skip the component, assume one to one, or mark the row as an error.
- **Reservations and ledger rows.** `reserve` and `release` become the only writers of allocated quantity, in decimal arithmetic, and `record` the only maker of rows that do not move stock. This takes in `inventory_service.py` (reservations), `production_order_quantity_change.py`, `reservation_reconciliation_service.py`, `fulfillment_queue.py`, `fulfillment_shipping.py`, `transaction_service.py` and `spools.py`. `sales_order_lines.allocated_quantity` is widened here.
- **One answer to "this line, in stock units".** MRP, requirement explosion, supply netting, item demand, the blocking checks, the dashboard shortage count, low stock, cost estimates and scrap all use it. What is still to arrive on a purchase order is converted with the line's own factor. Low stock is decided one way; today there are four.
- **Shortage to purchase order.** Both paths (MRP release, and the buy list and low-stock screens) write the line in the item's purchase unit.
- **Item quantities.** Safety stock and minimum order quantity are read in the stock unit everywhere.
- **Data.** The stage 3 row of section 7.
- **Still wrong after this stage.** Standard cost, as after stage 2.
- **Done when.** Case D's BOM use and its planning pass; case I is refused; a test nets an open purchase order in KG against stock in G; nothing but `inventory_ledger.py` writes allocated quantity or builds a ledger row.

### Stage 4. Cost per stock unit (R2, R8)

- **Data.** Standard cost converted as in section 7; `purchase_factor` removed.
- **One cost reader.** `cost_basis.cost_per_stock_unit`. The older readers call it or go: `inventory_service.get_effective_cost`, `bom_management_service.get_effective_cost`, `uom_config.get_inventory_value_for_product`, the direct reads of `standard_cost` in fulfilment and shipping, and the reads of a `cost` field that does not exist. `get_effective_cost_per_inventory_unit` keeps its name for outside callers.
- **One BOM line cost.** The six copies in `bom_management_service.py` become one function. Stock is valued one way.
- **Writers.** The material form, the item form, the imports and Recost all write per stock unit. A form takes a cost per purchase unit, as now, and converts it on entry.
- **The last hand-back goes.** `convert_or_keep` is deleted. An item with a pack purchase unit and no size is refused where its cost is needed; the preflight has listed those items since stage 1.
- **Screens.** `formatUnitCost` everywhere. The "/KG" guesses in the Items table go.
- **Not changed.** Which cost a roll-up prefers (standard first, or the item's cost method) is a costing rule, not a unit, and stays as it is.
- **Done when.** The cost column of cases A to F passes, with case A shown as 12.67 per KG and case D's BOM line at 0.40; guards 1 and 3 have nothing left on their lists.

### Stage 5. Finish the screens; prove the reporter's example

- What is left of the hand-written unit labels and lists; an admin page for the unit table.
- All ten cases by hand in the app on a clean install. A pre-release goes to the reporter of issue #1068, with the items of section 12 that touch sheet goods as its known-issues list.
- **Done when.** Every guard list is empty and the reporter's own example passes: a 30 x 20 cm sheet at 12.00 is 600 CM2, a BOM line of 20 CM2 costs 0.40, and 580 CM2 are left.

### 8.6 The hand-backs, and the stage that ends each

Today these places carry on with an unconverted number. Each is moved onto `convert_or_keep` in stage 1 and ended in the stage shown. The line numbers are the agents', not checked by me, unless marked.

| Where | Today, when it cannot convert | Ended in | After that |
|---|---|---|---|
| Receiving, a line that is not a material (`purchase_order_service.py:793-803` *(checked)*) | Receives the bare number and labels the row with the purchase unit | Stage 2 | The line cannot be saved without a factor |
| Stock adjustment (`endpoints/inventory.py:339-396`) | Uses the typed number and logs a warning | Stage 2 | Refused |
| BOM line cost (`bom_management_service.py:86-110` *(checked)*) | A material line is assumed to be grams; any other line is costed on the unconverted number | Stage 2 for the grams assumption, stage 3 for the rest | The line cannot be saved in a unit the item cannot convert |
| MRP and requirement explosion (`mrp.py:57-73`, `requirement_explosion.py:256,323`) | Use the line's number as it is | Stage 3 | Converted by the one function. A line that still cannot be converted is left out and named in the run's result; the run continues |
| Order release (`operation_generation.py:159-171`) | Keeps the routing unit on the row | Stage 3 | Release refused, naming the line |
| Reservation (`inventory_service.py:948-962`) | Assumes one to one | Stage 3 | Cannot arise: the rows are already in the stock unit |
| Standard cost of an item with a pack purchase unit and no size (`cost_basis.py:157-168` *(checked)*) | Uses the cost unconverted and logs a warning | Stage 4 | Refused; set the size on the item |

---

## 9. Keeping it fixed

The earlier rounds of fixes did not hold because nothing stopped the next change from adding another conversion. These guards run in the normal test suite. Each starts with a list of today's offenders and may only shrink.

| # | Guard | Fails the build when | On from | List empty by |
|---|---|---|---|---|
| 1 | Factors | A unit factor written as a number, or a hand-written list of unit codes, is outside `unit_conversion.py`. Migrations are left out: each keeps a frozen copy on purpose | Stage 1 | Stage 1 for tables and lists; stage 4 for the last stray `* 1000` |
| 2 | Stock writes | On-hand is written outside `inventory_ledger.py` | Stage 2 | Stage 2 |
| | | Allocated quantity is written, or a ledger row is built, outside it | Stage 3 | Stage 3 |
| 3 | Hand-backs | Anything calls `convert_or_keep` | Stage 1 | Stage 4, when the function is deleted |
| 4 | Worked examples | A case in section 5 fails, driven through the real services on a real database | See below | |
| 5 | Screens | The frontend does unit arithmetic, or shows a unit list that does not come from `UnitSelect` | Stage 1 | Stage 5 |

Guard 4, case by case: the conversions behind all ten from stage 1. A to G from entry to stock, with average cost; H refused; and J, from stage 2. D's BOM use and planning, and I refused, from stage 3. Every cost column from stage 4. All ten by hand on a clean install at stage 5.

The tests that assert today's behaviour (section 2.7) are changed in the same pull request as the behaviour, each with the reason in its commit message.

---

## 10. What has to move with Core

Code outside Core calls these functions and reads these columns. The names are Core's own; a test in Core will pin them so a change cannot go unnoticed.

| Stage | What outside code must know |
|---|---|
| 1 | `uom_service.convert_quantity(db, quantity, from_unit, to_unit)` and `get_product_consumption_uom(db, product_id, default_unit)` keep their signatures. `convert_quantity` has no item, so it converts by the unit table only and never by an item's own units. Outside code that keeps its own factor table should use Core's |
| 2 | The quantity handed to `inventory_service.create_inventory_transaction` becomes a `StockQuantity` made by `to_stock`; outside callers change in the same release. `convert_and_generate_notes` keeps its signature and stays unit-table only. `get_effective_cost_per_inventory_unit` and `get_or_create_default_location` keep their signatures. `get_product_consumption_uom` answers the item's stock unit; it no longer answers KG for a raw material stocked by the each. On-hand of a material not stocked in G is in its stock unit: code that assumed grams must stop, and code that already assumed the stock unit becomes right. The spool fields named `_kg` gain `_g` names, with both accepted and returned for one release. `POST /spools/{spool_id}/consume` still takes grams |
| 3 | Allocated quantity is written only by Core's reservation functions. `reserve_production_materials` and `release_production_reservations` keep their signatures |
| 4 | `standard_cost` is per stock unit. `purchase_factor` is gone; sizes are read from the item's units. `calculate_item_cost(item, db)` and `recalculate_bom_cost(bom, db, only_component_ids=None)` keep their signatures |

Stages 2 and 4 are the ones outside code cannot ignore: stage 2 changes how stock is posted, and stage 4 changes what standard cost means.

---

## 11. Decisions I need from you

| # | Decision | My recommendation | The alternative, and what it changes |
|---|---|---|---|
| 1 | An item can have several units of its own | Yes. It is the PeopleSoft shape. A screw can be bought by the BOX of 100 and by the CASE of 1000 | One purchase unit and one size per item. Sections 4.2 and 4.3 get simpler; an item bought two ways needs two items |
| 2 | The stock unit is locked once an item has history, with no "convert this item" action in this plan | Lock | Build a guided conversion now. It has to rescale stock, costs, lines, open orders and reservations together, and it is a project of its own |
| 3 | The two recount groups are flagged at stage 2, cannot move until counted, and are settled by a recount that posts no journal entry | Yes. Their on-hand can be a mix of two units, and only a count can settle it. It means counting those items on upgrade day before work that needs them can go on | Assume the number is grams and convert it: wrong for any item that has been used in production. Or leave them usable while flagged: the mix grows, and stock value and planning are wrong until the count |
| 4 | Standard cost is stored per stock unit; screens keep showing it per purchase unit | Yes. Agreed in principle on 2026-11-09; I am confirming because it changes what outside code reads | Leave standard cost per purchase unit for good. Then one column keeps a different basis from the other two, which is where the 1000x errors came from. Stage 4 shrinks to the readers |
| 5 | Spool weights stay in grams, with the misnamed columns renamed | Yes. A spool weight is a scale reading | Hold spool weights in the item's stock unit. The spool screens and API change more |
| 6 | How the stages are released | Stages 1 and 2 together, then 3, 4 and 5 each on its own. Stage 1 alone fixes nothing a user can see and needs two stopgaps to be safe on a live install. Together they close ISSUE-007 in the first release | Five separate releases: smaller steps, with the stage 1 stopgaps. Or all five at once: your install never runs an in-between state, but the first fix arrives last and the one upgrade is much larger |
| 7 | Keeping a running money value for each item's stock, agreed on 2026-11-09, waits until after stage 4 | Wait. It would make a spool bought for 38.01 consume to exactly 38.01. At 8 decimal places the difference is far below a cent a movement, and conversion is right without it | Build it inside stage 4. It is not the same thing as stage 4's "stock is valued one way", which only makes two screens use the same quantity times cost |

**One open pull request.** BLB3DPrinting/filaops#1077 (the item form no longer clears weight and dimensions) also stops the form saving back the reorder point the Items list had multiplied by 1000. I have read its description and tests, not its code. It adds no conversion, so I do not read it as one of the patches you ruled out; stage 2 then removes the multiplication itself. Whether to merge it is yours.

---

## 12. Not in this plan

Written down so they are not lost, and so they do not creep in:

- **Changing an item's stock unit after it has history.** Locked here (R9, decision 2). That includes a flagged material you would rather stock in G: it is recounted in its own unit, and the way to G is a new item.
- **Whole-number-only units**, and the places that cut a finished-goods quantity down to a whole number on completion, split and quality check.
- **A sales unit different from the stock unit.** A sales line is in the item's stock unit.
- **The older `material_inventory` table** (kilograms and cost per kilogram in its column names). It is a separate store that never moves item stock.
- **A running money value for stock** (decision 7).
- **A company preference for how costs are displayed** (per KG or per G). Until then a cost is shown per the item's purchase unit, as now.
- **Which cost a roll-up prefers**, and the BOM and routing totals that disagree for a product with both.
- **Sheet dimensions, offcuts and nesting** (issue #1068, phase 2).
- **The BOM as a generated report** of the routing; **deleting unused items**; **lists and pickers that stop at a row limit**; **decimal commas in CSV imports**. Real, recorded elsewhere, and not unit conversion.

**What this plan cancels:** the stage list in the earlier design; the pack-size-on-the-purchase-order-line change as it was planned for stage 0 (it is part of stages 1 and 2 here); and any separate fix to one unit or cost figure.

---

## 13. How the work is run

- Each stage starts with its own build plan: the files, the tests written first, and the data migration, for you to read before code starts.
- I write the code myself. Agents only review: about six per pull request, the number stated before they start, never above twenty.
- Each release is rehearsed on a throwaway copy with its own names before you tag it: upgrade, the preflight report, the worked examples by hand in the app, and the way back.
- You merge, tag and deploy. Nothing here changes that.

---

## Appendix A. Files with unit, quantity or cost sites today

Grouped by the area that recorded most of each file's sites, with the number of sites in brackets. Paths under `backend/app/` are shown without that prefix; `ui/` stands for `frontend/src/`.

**Unit definitions and conversion helpers** (16 files)

`services/uom_service.py` (14), `services/cost_basis.py` (12), `core/uom_config.py` (9), `services/bom_component_cost.py` (8), `services/inventory_helpers.py` (6), `services/product_uom_service.py` (6), `backend/scripts/seed_dev_data.py` (6), `ui/lib/uom.js` (5), `api/v1/endpoints/admin/uom.py` (4), `models/uom.py` (4), `backend/scripts/seed_example_data.py` (3), `backend/migrations/archive/sqlserver-retired/005_units_of_measure.py` (2), `ui/pages/admin/intake/AssemblyIntakePanel.jsx` (2), `schemas/uom.py` (1), `services/seed_service.py` (1), `ui/lib/number.js` (1)

**Purchasing and receiving** (12 files)

`services/purchase_order_service.py` (25), `ui/components/purchasing/POCreateModal.jsx` (11), `ui/components/purchasing/ReceiveModal.jsx` (8), `ui/pages/admin/AdminPurchasing.jsx` (7), `api/v1/endpoints/purchase_orders.py` (4), `ui/components/purchasing/QuickCreateItemModal.jsx` (4), `schemas/purchasing.py` (3), `api/v1/endpoints/vendor_items.py` (2), `ui/components/purchasing/ProductSearchSelect.jsx` (2), `models/purchase_order.py` (1), `services/open_supply.py` (1), `ui/components/purchasing/PODetailModal.jsx` (1)

**Adjustments, counts, the ledger, spools and lots** (21 files)

`api/v1/endpoints/spools.py` (19), `services/inventory_transaction_service.py` (13), `services/transaction_service.py` (12), `api/v1/endpoints/inventory.py` (11), `api/v1/endpoints/materials.py` (7), `services/reconciliation_service.py` (5), `services/scrap_service.py` (5), `services/traceability_service.py` (5), `ui/pages/admin/AdminInventoryTransactions.jsx` (5), `services/reservation_reconciliation_service.py` (4), `ui/pages/admin/AdminCycleCount.jsx` (4), `services/inventory_ledger.py` (3), `ui/pages/admin/AdminSpools.jsx` (3), `api/v1/endpoints/admin/inventory_transactions.py` (2), `models/traceability.py` (2), `schemas/spool.py` (2), `services/transaction_audit_service.py` (2), `ui/components/inventory/ItemCard.jsx` (2), `api/v1/endpoints/admin/reconciliation.py` (1), `ui/components/ScrapOrderModal.jsx` (1), `ui/pages/admin/ReservationReconciliationReport.jsx` (1)

**Production consumption and reservation** (10 files)

`services/inventory_service.py` (24), `services/blocking_issues.py` (8), `services/operation_blocking.py` (4), `services/operation_status.py` (3), `services/production_gl_service.py` (2), `api/v1/endpoints/operation_status.py` (1), `schemas/blocking_issues.py` (1), `schemas/operation_blocking.py` (1), `schemas/operation_status.py` (1), `services/operation_generation.py` (1)

**Production orders and their screens** (20 files)

`services/production_order_service.py` (13), `schemas/production_order.py` (10), `models/material_spool.py` (7), `services/production_order_quantity_change.py` (7), `ui/components/CompleteOrderModal.jsx` (7), `models/production_order.py` (6), `services/production_execution.py` (5), `ui/components/production/ProductionOrderModal.jsx` (5), `api/v1/endpoints/production_orders.py` (3), `services/production_order_execution_service.py` (3), `services/production_order_release_service.py` (3), `ui/pages/admin/PrintBatchComposer.jsx` (3), `ui/components/production/OperationCard.jsx` (2), `ui/components/production/OperationCompletionModal.jsx` (2), `ui/components/production/ScrapEntryModal.jsx` (2), `ui/components/production/ShortageModal.jsx` (2), `ui/pages/admin/AdminProduction.jsx` (2), `models/print_job.py` (1), `ui/components/SplitOrderModal.jsx` (1), `ui/components/production/OperationRow.jsx` (1)

**Planning: MRP, netting, buy list, low stock** (17 files)

`services/mrp.py` (13), `services/buy_list_service.py` (6), `services/item_demand.py` (5), `services/requirement_explosion.py` (5), `ui/components/purchasing/BuyListTab.jsx` (5), `api/v1/endpoints/mrp.py` (3), `services/supply_netting.py` (3), `ui/components/purchasing/LowStockTab.jsx` (3), `services/cost_estimation_service.py` (2), `services/mrp_release.py` (2), `ui/components/bom/PurchaseRequestModal.jsx` (2), `ui/components/bom/WorkOrderRequestModal.jsx` (2), `ui/components/orders/MaterialRequirementsSection.jsx` (2), `models/mrp.py` (1), `schemas/buy_list.py` (1), `schemas/item_demand.py` (1), `schemas/mrp.py` (1)

**Item master** (28 files)

`services/item_service.py` (24), `services/material_service.py` (12), `ui/components/ItemForm.jsx` (8), `api/v1/endpoints/items.py` (7), `ui/components/items/ItemsTable.jsx` (7), `models/product.py` (6), `services/item_import_service.py` (6), `schemas/item.py` (5), `ui/components/ItemWizard.jsx` (5), `services/variant_service.py` (4), `models/material.py` (3), `services/data_import_service.py` (3), `services/item_duplicate_service.py` (3), `ui/pages/admin/AdminItems.jsx` (3), `api/v1/endpoints/products.py` (2), `services/product_service.py` (2), `ui/components/items/BomBuilderStep.jsx` (2), `api/v1/endpoints/admin/data_import.py` (1), `api/v1/endpoints/setup.py` (1), `ui/components/MaterialForm.jsx` (1), `ui/components/item-wizard/MaterialWizardForm.jsx` (1), `ui/components/item-wizard/SubComponentWizardForm.jsx` (1), `ui/components/items/BasicInfoStep.jsx` (1), `ui/components/items/DuplicateItemModal.jsx` (1), `ui/components/items/PricingStep.jsx` (1), `ui/components/items/SuggestPricesModal.jsx` (1), `ui/components/items/VariantMatrixModal.jsx` (1), `ui/pages/admin/AdminMaterialImport.jsx` (1)

**BOM, routing and cost roll-up** (20 files)

`services/bom_management_service.py` (19), `models/manufacturing.py` (8), `services/item_cost_service.py` (7), `schemas/bom.py` (5), `schemas/manufacturing.py` (5), `services/bom_service.py` (5), `ui/components/OperationMaterialModal.jsx` (4), `ui/components/bom/useBOMLines.js` (4), `services/routing_service.py` (3), `ui/components/bom/BOMAddLineForm.jsx` (3), `api/v1/endpoints/routings.py` (2), `models/bom.py` (2), `ui/components/bom/BOMLinesList.jsx` (2), `ui/components/bom/CreateProductionOrderModal.jsx` (2), `ui/components/routing/RoutingEditorContent.jsx` (2), `ui/components/bom/BOMDetailView.jsx` (1), `ui/components/bom/ExplodedBOMView.jsx` (1), `ui/components/routing/OperationRow.jsx` (1), `ui/pages/admin/AdminBOM.jsx` (1), `ui/pages/admin/AdminManufacturing.jsx` (1)

**Sales, fulfilment, shipping and accounting** (30 files)

`api/v1/endpoints/admin/fulfillment_queue.py` (17), `api/v1/endpoints/admin/fulfillment_shipping.py` (15), `services/sales_order_fulfillment_service.py` (7), `api/v1/endpoints/admin/dashboard.py` (6), `services/sales_order_service.py` (6), `ui/components/SalesOrderWizard.jsx` (6), `api/v1/endpoints/admin/accounting.py` (5), `ui/pages/admin/OrderDetail.jsx` (5), `api/v1/endpoints/quotes.py` (4), `ui/components/sales-order/ItemCreationWizard.jsx` (4), `api/v1/endpoints/sales_orders.py` (3), `services/analytics_service.py` (3), `services/sales_order_requirements_service.py` (3), `services/accounting_service.py` (2), `services/export_service.py` (2), `services/invoice_service.py` (2), `services/sales_order_production_service.py` (2), `ui/components/sales-order/ProductSelectionStep.jsx` (2), `api/v1/endpoints/admin/export.py` (1), `services/cogs_report_service.py` (1), `services/order_import_service.py` (1), `services/quote_conversion_service.py` (1), `ui/components/accounting/GLReportsTab.jsx` (1), `ui/components/orders/BlockingIssuesPanel.jsx` (1), `ui/components/orders/FulfillmentProgress.jsx` (1), `ui/components/orders/OrderLineItemsTable.jsx` (1), `ui/components/sales-order/MaterialWizardInline.jsx` (1), `ui/components/sales-order/SubComponentWizardInline.jsx` (1), `ui/pages/admin/AdminAnalytics.jsx` (1), `ui/pages/admin/AdminShipping.jsx` (1)

**Models and migrations** (15 files)

`backend/migrations/versions/105_repair_flipped_standard_cost.py` (6), `backend/migrations/versions/035_add_purchase_uom_to_products.py` (2), `backend/migrations/versions/b1815de543ea_001_initial_postgres_schema.py` (2), `models/inventory.py` (1), `backend/migrations/versions (all files)` (1), `backend/migrations/versions/017_add_material_spool_tracking.py` (1), `backend/migrations/versions/019_add_purchase_unit_to_po_lines.py` (1), `backend/migrations/versions/023_sprint3_cleanup_product.py` (1), `backend/migrations/versions/033_add_operation_materials.py` (1), `backend/migrations/versions/039_uom_cost_normalization.py` (1), `backend/migrations/versions/040_update_material_item_types.py` (1), `backend/migrations/versions/056_migrate_bom_to_operations.py` (1), `backend/migrations/versions/065_increase_cost_column_precision.py` (1), `backend/migrations/versions/087_add_inventory_baseline_on_hand.py` (1), `backend/migrations/versions/104_company_serial_number_prefix.py` (1)

**Everything else: scripts, dashboards, intake pages** (17 files)

`ui/pages/admin/AdminIntakeStudio.jsx` (2), `backend/add_test_material.py` (1), `core/settings.py` (1), `models/purchase_order_document.py` (1), `models/quality_plan.py` (1), `services/quality_service.py` (1), `backend/fix_material_costs.py` (1), `backend/scripts/check_product_cost.py` (1), `backend/scripts/database_integrity_check.py` (1), `backend/scripts/fix_bom_line_units.py` (1), `backend/scripts/import_bambu_materials.py` (1), `backend/scripts/seed_production_test_data.py` (1), `ui/components/QCInspectionModal.jsx` (1), `ui/components/QualityPlanEditor.jsx` (1), `ui/pages/admin/AdminIntakeBatch.jsx` (1), `ui/pages/admin/intake/plateCompositionPlan.js` (1), `ui/pages/admin/quality/MaterialTraceability.jsx` (1)

---

## Appendix B. Units and exact factors

The factor is how many of the kind's base unit are in one of the unit. The kind names are the ones the table uses.

| Kind | Base | Unit | Factor |
|---|---|---|---|
| weight | KG | KG | 1 |
| | | G | 0.001 |
| | | MG | 0.000001 |
| | | LB | 0.45359237 |
| | | OZ | 0.028349523125 |
| length | M | M | 1 |
| | | CM | 0.01 |
| | | MM | 0.001 |
| | | IN | 0.0254 |
| | | FT | 0.3048 |
| area (new) | M2 | M2 | 1 |
| | | CM2 | 0.0001 |
| | | MM2 | 0.000001 |
| | | IN2 | 0.00064516 |
| | | FT2 | 0.09290304 |
| volume (new) | L | L | 1 |
| | | ML | 0.001 |
| quantity | EA | EA | 1 |
| pack (new) | none | BOX, PK, ROLL, SPOOL, SHEET, CASE, BAG | set per item |

These are the international definitions and are exact, not rounded. PCS, PC, EACH and UNIT are read as EA when typed. The time units already in the table (HR, MIN) are not stock units and are left as they are. Other units (US gallons and fluid ounces, yards) are one row each to add when someone needs them.
