# Stage 1 build plan: one source of units and factors

**Release decision changed (2026-12-14, owner's decision):** `uom-rebuild` goes to `main` when stage 1 is complete (pull requests 4, 5 and 6) with the two stopgaps section 8 names for releasing stage 1 on its own. Stage 2 follows as its own work. This replaces decision 6's "stages 1 and 2 together" for when the branch reaches `main`. Nothing else in this file was changed when it was committed on 2026-12-14.


**Status:** second version, for the owner's read, 2026-11-11. No code is written until this is read.
**Builds:** stage 1 of `docs/UOM_CONVERSION_PLAN.md`, approved 2026-11-11 with all seven recommendations. Section and rule numbers below (4.3, R5, case B) are that plan's.
**Code read:** Core `main` at a1267fba, plus #1077 (the item form loads the full item). Nothing was run.
**Reviewed once:** three reviewing agents read the first version and found 59 problems, 15 of them serious. This version is corrected for them. No reviewer has read this version. Section 8 says what I checked myself.
**Branch (added 2026-11-15):** by your decision of 2026-11-11 the rebuild is built on `uom-rebuild`, not `main`, until stages 1 and 2 are complete. Every pull request of both stages targets that branch, and one pull request brings it to `main` at the end of stage 2. Where this plan says `main` works after a pull request, read `uom-rebuild`. *(Superseded on 2026-12-14: the branch goes to `main` when stage 1 is complete, with the two stopgaps. See line 3.)*

---

## 0. The words

**Status:** second draft, 2026-11-15, for your read. You asked for it on 2026-11-11, when you said the terminology "is clearly not standardized". No screen changes until you have read it.
**Checked once:** two checkers read the first draft against the code and reported 54 problems, 19 of them serious. I re-read the serious ones in the code and they held. This draft is corrected for all 54. Nobody has re-read this draft.
**Decided 2026-11-16:** choice 1 is A. An item is a material by its item type. Choices 2 and 3 are open.

### 0.1 What the app says today

Five readers went through the screens, the API field names and the user guide. By their own tally they recorded 221 places where a unit, a kind of item, a cost or a quantity is named, and judged 117 of them wrong, misleading or missing a unit. The pattern:

- **"Unit" means four things.**
  - The unit an item is stocked in: "Unit" on the item form.
  - The unit a line is written in: "UOM" on a new purchase order, "PURCHASE UNIT" on its PDF, "Unit Override" on a BOM line. The purchase order detail does not show the unit at all.
  - One finished item: "Per Unit", "Qty/Unit", "Can produce: 12 units".
  - "For one of them" in a price: "Unit Cost", "Unit Price", "Cost per Unit".
- **"Material" means six things:** an item type; any item linked to a material type; anything a BOM or a routing step uses ("+ Add Material", "Material Cost"); the material type's name on a quote; the Spools page ("Material Spools"); and a stock adjustment reason ("Expired material").
- **At least eleven places in the code decide whether an item is a material, and they do not use the same test.** Five of them:

  | Where | The test it uses |
  |---|---|
  | Receiving, BOM cost, stock adjustment (server) | The item type is Material, or the item has a material type |
  | Items list (server) | The item has a material type. The item type is not asked |
  | Receive form, "Create Material Spools" | The SKU starts with `MAT-`, or the item's stock unit is exactly G or KG |
  | Creating spools while receiving (server) | The item type is Supply or Material, and the item has a material type |
  | Add Spool on the Spools page (server) | No test. Any item can be given a spool |

  The New Material form saves a filament as item type Material. The material CSV import saves the same filament as item type Supply. That is one way a filament ends up as a Supply that half the system still treats as a material.
- **The Items list is written to mark filament and never does.** Its table would show a "Filament" badge, grams and a cost "/KG" for an item with a material type. The list the server sends does not carry the material type, so none of that shows. Read in the code. It fits what the live Items page showed on 13 November: filament rows read "5,000 G" and a bare "$11.85".
- **One cost has five names.** The item form's "Standard Cost" is "Std Cost" on the Items list, "Cost" in Suggest Prices, "Unit Cost ($)" on the sales order wizard's sub-component form and "Cost per kg" on the New Material form. Today it is per purchase unit for an item you buy: per KG for filament, per BOX for a part bought by the box. The New Material form and the material import always write it per KG. Recost writes it per stock unit for an item you make. The item form's Standard Cost box does not say per what.
- **Stock on hand has three names:** "On Hand" on the Items list, "Stock:" in the purchase order's item picker, "System Qty" on the cycle count.
- **"Allocated" and "Available" are two different numbers.** One is the saved figure, raised when an order sets stock aside. The other is worked out fresh: what every open production order still needs by its BOM, drafts included. The item card's "Allocated" and the Items list's "Available" use the second, which can be more than is on hand. The Items list also has a "Reserved" column that stays empty on an ordinary row, because the list is not sent a figure for it.
- **The thing being bought has three names:** "Product" on a new purchase order, its PDF and the stock transactions list; "Item" on the purchase order detail and the Items page; "Component" on the Buy List.
- **Unit lists are written into the code in at least eight places.** Three are offered on a screen: `EA, G, KG, LB, OZ, PK, BOX, ROLL` on a purchase order line; `pcs, kg, g, m, ft, L, mL, roll, box, pack` in Quick Create Item; `EA, KG, G, LB, M, FT, HR` on the item form when the unit table cannot be read. A routing step has a free-text box. The rest are lists the server accepts or converts with. Pull requests 2, 3, 4 and 6 replace them with the one unit table. Two things stay for later: the free-text unit boxes in the sales order wizards, and one list that decides which units are rounded up to whole numbers (departure 6).
- **The user guide disagrees with the code and with itself.** Its glossary says costs are stored per purchase unit, which is true of standard cost only. Its inventory page says they are stored per inventory unit. Its first-day page says to set the item type to Raw Material, which is not a choice. The glossary's table of item types has no Material; the catalog page's table has it.

### 0.2 The fixed words

One meaning each, with the exceptions written down. Screens, messages, PDFs, the files FilaOps writes, the user guide and the changelog all use them. R1 to R10 are the rules of the plan you approved.

**Units**

| Word | Means | Replaces |
|---|---|---|
| **Unit** | A unit of measure, shown as its code in capitals: EA, G, KG, BOX. One exception: "Unit price" on quotes, orders and invoices means the price of one (choice 3) | "UOM", "Unit of Measure", lower-case codes |
| **Stock unit** | The one unit an item's stock and costs are kept in. Locked once the item has stock, any stock movement, or an extra unit of its own (R1, R9) | "Unit" on the item form; "storage unit" and "inventory unit" in the guide; "base unit" in the stock adjustment API text |
| **Purchase unit** | The unit the item is normally bought in. A new purchase order line should start in it. Today the screen starts the line in the stock unit, G for filament, and stage 1 leaves that alone (point 14 of 3.2). Changing it is proposed for stage 2 and is in no build plan yet. Until then, pick the unit before you type the quantity and the cost | `purchase_uom`. The item form has no field for it today |
| **Extra unit**, and its **size** | A unit one item can be entered in besides its stock unit. The size is typed the way you would say it: 1 BOX = 12 EA, 1 SHEET = 600 CM2, or 1 EA = 750 G for a spool stocked by the each (R4) | `purchase_factor`, "conversion factor", "pack size", "roll size" |
| **Line unit** | The unit a purchase order, BOM or routing line was typed in. The line keeps it (R7) | "UOM", "PURCHASE UNIT", "Unit Override" |
| **Standard units** | The units every install has. Weights, lengths, areas and volumes have exact factors (R3). Pack names such as BOX, ROLL and SPOOL have none; you set their size on each item | The lists written into the code |
| **Base unit** | Only the unit a kind is measured from in the unit table: KG for weight. Never a word for the stock unit | |

**Kinds of item**

| Word | Means | Replaces |
|---|---|---|
| **Item** | Anything with an SKU, on every staff screen. "Product" is kept for what a customer sees | "Product" on purchasing screens, the purchase order PDF and the stock transactions list; "Component" as the Buy List's column |
| **Item type** | Finished Good, Component, Material, Packaging, Supply or Service. It sorts items and decides which pickers offer them. It also picks the stock account in the books (Packaging, Finished Goods, or Raw Materials for everything else), whether a receipt makes a lot, and whether Suggest Prices offers the item. From stage 2 it decides no unit and no cost (R10); today item type Material sets the unit to G on the item form. The database takes any text here and the product CSV import saves the cell as typed, so other values can exist | "Type" |
| **Material** | An item whose item type is Material, and nothing else is asked (choice 1, decided 2026-11-16) | "Material (Filament)", "Filament (Legacy)", the "Filament" badge, and "raw material" where it means an item. "Raw Materials" stays as the name of stock account 1200, which also holds components and supplies |
| **Material type** | The family a material belongs to: PLA Basic, PETG | "Material" on a quote |
| **Spool** | One physical reel that FilaOps tracks by its own number and weight. Its weights are scale readings in grams, whatever the item's stock unit (your decision 5). SPOOL in capitals is something else: a unit you can buy in, like BOX, with a size you set on the item. Buying 3 SPOOL makes no spool records unless you tick the box at receipt | The same weight shown as "g" on the Spools page and "kg" on two production windows |

**Costs.** Every cost on a screen says per what. All three costs are stored per stock unit (standard cost from stage 4) and shown per purchase unit. So a filament stocked in G and bought by the KG reads "3,000 G on hand" and "$12.67 / KG" on the same row. That is your decision 4.

| Word | Means | Replaces |
|---|---|---|
| **Standard cost** | What you expect one to cost. BOM roll-ups use it first, then average cost, then last cost when it is empty. The Inventory Valuation report and Suggest Prices use it too. Recost overwrites it for an item you make. Today a receipt also overwrites it for a bought item; whether it should is a costing rule on the fault register, not settled here | "Std Cost", "Cost", "Unit Cost ($)", "Cost per kg" |
| **Average cost** | What the stock on hand of a bought item actually cost, averaged by quantity, with its share of shipping and tax. Only purchase receipts update it, so an item you make has none | |
| **Last cost** | What the most recent receipt cost, with its share of shipping and tax | |
| **Cost per unit**, on a purchase order line | What the supplier charges for one of the line's unit, shown as "$24.00 / BOX" | "Unit Cost" on purchase order screens |
| **Selling price** | What a customer pays for one. "Price" is never used for a cost | "Price" in the material CSV, where it is a cost |

"Unit Cost" is also a heading on a BOM line, on the cycle count and on Create Production Order. Each is a different figure. They are not fixed on this page.

**Quantities.** Every quantity on a screen shows its unit.

| Word | Means | Replaces |
|---|---|---|
| **On hand** | What the app's records say is in stock, in the stock unit. A count compares it with what is really on the shelf | "System Qty", "Stock:" |
| **Allocated** | Stock that an order has set aside. Never more than on hand. To reserve is the action; allocated is the amount it leaves | "Reserved" on the Items list |
| **Needed** | What open production orders still need of the item, set aside or not. It can be more than on hand | The figure the item card shows as "Allocated" today |
| **Available** | On hand minus allocated, on every screen | |
| **Reorder point** | The on hand figure at or below which the item shows as low stock. In the stock unit, with the unit shown (R1) | "Reorder Pt", "ROP" |
| **Entered quantity** | What was typed, in the unit it was typed in: the line unit on a line, or the unit picked on an adjustment or a count. Each stock movement keeps what was typed, the factor used and the result in the stock unit (R6) | |

On the two reconciliation reports the columns stay in pairs, because the pair is the point: the saved figure beside the figure added up from the ledger. The ledger's rows keep the names reservation and reservation release.

**Not fixed on this page:** lot, stocking policy ("Stocked", "On-Demand", "MRP"), procurement type, scrap factor, safety stock, minimum order quantity, and stock still to arrive ("Incoming" on the Buy List, "on order" on the item card).

### 0.3 Rules that follow

1. A number that is a quantity shows its unit. A number that is a cost shows per what.
2. Unit codes come from the unit table. No screen holds a list of its own.
3. "UOM" does not appear on a screen, on a PDF, or in a file or template FilaOps writes. The imports keep reading the old column names ("UOM", "Purchase UOM", "Price"), so a file that worked before still works.
4. API names keep their spelling for now, because code outside Core reads them: `unit`, `purchase_uom`, `uom_class`, the address `/api/v1/admin/uom`. On a purchase order line the field `purchase_unit` holds the line unit, not the item's purchase unit.
5. A screen, its messages, the user guide and the changelog use the same word.
6. No screen decides what kind of item it has by looking at the SKU or the unit.
7. Write "the item's stock unit", never "the item's unit".

### 0.4 Choices that are yours

**Choice 1. What makes an item a material.** This is the one that matters most, and it is a bigger job than a label. **Decided 2026-11-16: A.**

- **A, chosen: the item type.** An item is a material when its item type is Material, and nothing else is asked.
- **B: the link.** An item is a material when it is linked to a material type (PLA Basic, PETG), whatever its item type. Most of the server works close to this today. Item type Material then means nothing by itself, and an item can be a Supply and a material at once, as now.

I picked A because you choose the item type on the form and can see it on every list. The link is set by whichever form made the item. What A takes:

1. **One test for "is this a material".** Four other questions stay separate, each with one written rule: which items get a lot at receipt, which items Suggest Prices offers, which items the stock value report counts as raw materials, and which items can have spools.
2. **The upgrade changes item types, once.** It finds every item that is linked to a material type but is typed Supply or Component, and sets its item type to Material. This is the one time the link wins over the type you chose. The report you run before the upgrade lists each one. If one is a real supply, you set it back on the item form, and nothing treats it as a material after that. A Finished Good or Packaging item with such a link is listed and left alone, because its type also picks its stock account.
3. **The stock value report has to count Material first.** The Inventory Valuation report, and the stock-by-category figures of the accounting summary beside it, count four item types: Component, Packaging, Finished Good, and Supply only where the item's raw material tick is set. An item typed Material is in neither today, so filament made with the New Material form is missing from both. Without this fix, every filament the upgrade changes would leave them too. Two things the fix has to get right (found 2026-11-16):
   - Both reports multiply stock on hand by the standard cost as stored. For filament that is grams times a price per KG. Adding Material without the conversion would show it 1000 times too high. The same sum is already wrong for a component bought by the box and stocked by the each.
   - A Core-only install cannot open either report, so the test has to call the report's function, not the page.
4. **The item form gets a material type box and a colour box** for items typed Material. Today only the New Material form and the material import can set them, and a material needs both to have spools.
5. **The "Filament (Legacy)" filter goes,** the material CSV import saves Material, and the stored "raw material" tick is kept in step with the item type or removed.
6. **Stage 2's recount flags are worked out with the old test,** before any item type is changed. Otherwise a Supply filament stocked by the KG is missed.

How many of your items points 2 and 3 touch was counted on 2026-11-16, on the local copy of your data as it was on 11 November. The figures are in my message of that day. This file holds no figures from your system.

**Choice 2. The word for what a job uses up.** A BOM calls each line a "Component". A routing step uses three words for the same thing: the button says "+ Add Material", the box inside says "Component", and the title says "Add Material", "Add Component" or "Add Supply" depending on the step's name. Component and Material are item types as well.

- **A, my pick: "Component" for the line, in both places,** and nothing else changes. The routing step says "+ Add Component" throughout. "Component" keeps two meanings (anything on a line, and one item type) and so does "material" ("Material cost" means the cost of everything a job uses). The page says so.
- **B: a word that is not an item type** for the line, such as "Input", so both words keep one meaning. "Material cost" becomes "Input cost".
- **C: leave it.**

My first draft proposed showing the item type Component as "Part". That is wrong: the print batch and intake screens already call anything you print a part, finished goods included. This choice can wait for stage 5.

**Choice 3. Three small ones, each with my pick.**

- The item form's label: **"Stock unit"**, not "Unit".
- Stock set aside for orders: **"Allocated"**, not "Reserved". Which number each screen shows is settled in stage 3, with the reservations.
- One of what a job makes: **"piece"**, as the print batch screens already say. A routing step would read "Per piece made" or "Per order". Where the made item is not counted one by one, the screen shows that item's stock unit. The stored value stays `unit`. Quotes, orders and invoices keep "Unit price".

### 0.5 Where the words land

Choice 1 and the purchase order line's starting unit are not in the plan you approved. They go into stage 2's build plan, which you read before its code.

| When | What uses them |
|---|---|
| Pull request 3 | The messages of the stock unit lock and the extra unit rules |
| Pull request 6 | The labels on the forms it rebuilds: item form, the unit box of a purchase order line and its column heading, Quick Create Item, BOM line, routing step. Receive is not rebuilt here. If you decide choices 2 and 3 now, the routing step's words change here too, so that form is relabelled once. Proposed: an automatic test that fails if anyone adds the label "UOM" to a screen again |
| Stage 2 | Choice 1 in the code, with R10. The labels on purchase order, receive, adjust stock, cycle count, spools and the stock transactions list |
| Stage 3 | Allocated, Needed and Available on the screens that show them. Reorder point in the stock unit |
| Stage 4 | Cost labels, when standard cost moves to per stock unit |
| Stage 5 | Every screen not named above, the PDFs and the files FilaOps writes. This is more than the approved stage 5, which covered unit labels only. Its size is not known, because the screens listed in 0.6 have to be read first |
| The release of stages 1 and 2 | The user guide's glossary, rewritten, and every guide page that names a label this release changes: the catalog, inventory, purchasing and first-day pages |

### 0.6 Not checked

- **The counts 221 and 117 are the readers' own.** Their list is in a temporary file, not in the repository. I re-read five of their findings in the code and all five held.
- **Not every screen was read.** Not opened: the command center, the analytics, invoice and payment pages, most accounting tabs, the scheduler screens, and any PDF template other than the purchase order.
- **Two findings were run, the rest are from reading files.** On 2026-11-16, on a running 4.4.0 copy: the Items list was sent no material type for any of the 200 Material rows asked for, so the "Filament" badge and the "g" cannot show. And the Inventory Valuation report's function returned no Material item. That copy is Core only and cannot open the report's page, so the function was called directly.
- **One database was looked at,** a copy of yours, on 2026-11-16, and only for the counts that points 2 and 3 of choice 1 turn on. No other install's data was seen, so how common a material type on a Supply or Component item is elsewhere is not known.
- **Code outside Core** that reads the item type, the raw material tick or a routing material's stored unit was not read.
- **This second draft has had no reader.**

---

## 1. The short version

- **What it makes true.** One table of units with exact factors on every install (R3). Units that belong to an item, with their size (R4). One conversion module that every converter in the backend calls (R5). A stock unit that cannot be changed once an item has history (R9).
- **How it is built.** Six pull requests, in order, into the `uom-rebuild` branch. Each starts with its tests, and the branch works after each one. `main` is not touched until the end of stage 2. *(Superseded on 2026-12-14: the branch goes to `main` when stage 1 is complete, with the two stopgaps. See line 3.)*
- **What a user sees.** Units and pack sizes can be set on the item form. Unit pickers show the same list everywhere. Pound and ounce conversions change in the seventh digit. An install whose unit table was empty can receive a gram-stocked material bought by the LB or OZ. Receiving, stock and costs otherwise behave as they do today until stage 2.
- **Not released on its own.** Decision 6: stages 1 and 2 go out as one release. *(Superseded on 2026-12-14: the branch goes to `main` when stage 1 is complete, with the two stopgaps. See line 3.)*
- **What I need from you.** Section 3.1 lists eight places where this build plan departs from the plan you approved. Each is yours to overrule.

---

## 2. Before code starts

| What | Whose | Why |
|---|---|---|
| BLB3DPrinting/filaops#1078 merged, then 4.4.0 tagged | Done 2026-11-11 | 4.4.0 is tagged at `444411a6` and published |
| BLB3DPrinting/filaops#1077 | Merged 2026-11-11 | Pull request 6 builds on its "load the full item" change |
| The `uom-rebuild` branch | Created 2026-11-15 from `main` at `ce860059` | Pull request 1 (BLB3DPrinting/filaops#1079) was moved onto it the same day |
| A new branch for each pull request, targeting `uom-rebuild` | Mine | In order. The next one may be built on top of the one before it while that one waits for your review |

**Why the rebuild has its own branch.** Once the unit table is filled, an install whose table was empty can receive a material that is not stocked in grams and is bought in a different unit. Today that receipt is refused. It would add grams to an on-hand that is in another unit, which is the fault stage 2 removes. `main` reaches adopters directly: the README clones it and the upgrade guide supports `git pull`. So nothing of stage 1 goes to `main` until stage 2 is finished, and `main` can be tagged and released as usual in the meantime. Fixes that land on `main` are merged into `uom-rebuild` as they arrive, so the pull request that ends stage 2 has no surprises in it. *(Superseded on 2026-12-14: the branch goes to `main` when stage 1 is complete, with the two stopgaps. See line 3.)*

**What `uom-rebuild` does not have that `main` has** *(checked 2026-11-15)*:

- **No branch rules.** The two rulesets ("Protect default branch", "Protect main") cover `main` only. `uom-rebuild` can be deleted or force-pushed, and a pull request into it can be merged without a review and without passing checks. The rules still stand in front of `main` for the pull request that ends stage 2.
- **No automatic bot review.** The review bot reviews pull requests into the default branch only, unless `uom-rebuild` is added to its base branches. Pull request 1 had five rounds while it pointed at `main`. **You chose on 2026-11-15 to have each review asked for by a comment.** I post `@coderabbitai full review` when a pull request into `uom-rebuild` opens, and `@coderabbitai review` after each push that answers its findings. Tried on 2026-11-16 on pull request 2 (BLB3DPrinting/filaops#1082), whose base is a branch outside the bot's list: the bot answered "Full review triggered" and started its review. So the comment works, and the branch does not have to be added to that list.
- **CI is the same.** The three CI workflows run on every pull request whatever its base.

A development or rehearsal database that runs `main` part-way through this stage is thrown away afterwards. The migrations run once, and rows written before the later pull requests land are not looked at again.

---

## 3. What this build plan settles

### 3.1 Where it departs from the plan you approved. Each is yours to overrule

| # | Departure | Why |
|---|---|---|
| 1 | **Withdrawn 2026-11-11.** It said `main` is not tagged between this stage's first merge and the end of stage 2. You decided instead that the rebuild is built on its own branch, `uom-rebuild`, so `main` can be tagged at any time | Section 2, "Why the rebuild has its own branch" |
| 2 | A pack name an install filed under another kind (BOX as a counting unit of 12) is **not** moved to the `pack` kind in this stage. Stage 2's migration moves it. Here it is left and listed. When it is moved, every item with a line in that unit gets an item unit of that size, not only items bought in it | Receiving converts 5 BOX to 60 EA through that row today *(checked: `uom_service.py:229-246`, `purchase_order_service.py:772-803`)*. Stage 1's receiving cannot use an item unit, so moving the row now would make the same receipt add 5 |
| 3 | A line's unit is rewritten to the stock unit in one case only: the line is in **EA**, the component is not stocked by the each, and every reader already takes the number as the stock unit. That means a material stocked in G, or an item that is not a material and does not have EA as one of its own units. Every other line the unit table cannot convert is left as written and listed with what each reader makes of it today | The plan said cost and planning already read these numbers as the stock unit. That is true only in that one case. Cost reads any unconvertible line on a material as grams whatever its stock unit *(checked: `bom_management_service.py:86-100`)*, and multiplies a line in the item's purchase unit by its size *(checked: `bom_component_cost.py:134-138`)*. Planning takes the bare number. Rewriting anything else would change a cost or lose what the line meant. An EA line on a gram-stocked material is rewritten even when the item has EA as its own unit, because EA is what a line gets when nobody picks a unit. **Narrowed as built, 2026-11-16, by your decision:** on a BOM line that last case is left and listed, because the BOM page reads such a line as the item's EA size. On a routing material line and a production order row it is rewritten, as written here. See "Pull request 2 as built" |
| 4 | From this stage an item's unit and purchase unit must be codes in the unit table. The item form, the API and both imports refuse an unknown code and say which one. An item that already holds one can still be saved | The migration lists unknown codes and leaves them. If writers keep accepting new ones the list never empties. It changes things for anyone importing a CSV with home-made unit names. An install can add its own code under Units first |
| 5 | In this stage the unit pickers on purchase order, BOM and routing lines offer the stock unit and the table's units of the same kind. An item's own units are offered on purchase order lines from stage 2 and on BOM and routing lines from stage 3 | Until then the code that reads those lines cannot use them. A purchase order line of 5 BOX would be received as 5 *(checked: `purchase_order_service.py:793-803`)* |
| 6 | One hand-written unit list stays past this stage: `COUNTED_UNITS` in `production_order_quantity_change.py`, which decides which requirements are rounded up to a whole number | Replacing it with the unit table would start rounding PK and ROLL up as well. The plan's section 12 leaves whole-number units for later. It stays on guard 1's list with that reason |
| 7 | An item unit's size is stored the way it is typed: "1 BOX = 12 EA" or "1 EA = 750 G". The table gets two size columns and exactly one is filled | The plan has one column. A spool stocked by the each and weighed in grams would need 1 G = 1/750 EA, which has no exact decimal |
| 8 | `AGENT_POLICY.md` says costs are stored per kilogram, stock in grams, and that `core/uom_config.py` is the single source of conversions. Pull request 4 changes that paragraph to name `unit_conversion.py` | It is the shared policy file, so it needs your say. Left alone it tells every agent the opposite of guard 1 |

### 3.2 Details settled

| # | Point | What is settled |
|---|---|---|
| 1 | Where the exact factors live in code | One list, `STANDARD_UNITS`, in `unit_conversion.py`: Appendix B plus HR and MIN, 27 rows. Migration 106 keeps a frozen copy and a test fails if the two differ. The test database is built from the models, not by migrations *(checked: `tests/conftest.py:46-58`)*, so the tests fill the table from the same list |
| 2 | Which rows are "standard" | A row whose code and kind are in `STANDARD_UNITS`. No new column. A pack row stores a factor of 1 because the column cannot be empty; nothing reads it |
| 3 | Hours and minutes | Added when an install lacks them, MIN at 0.016666666666667. An existing HR or MIN row is never changed. HR is an allowed BOM line unit today *(checked: `schemas/bom.py:11`)*, so an install with an empty table needs the row |
| 4 | A standard code an install filed under another kind (OZ as a volume) | Left exactly as it is and listed. From pull request 4 it converts only as that install filed it; today the inline table also converts it as a weight |
| 5 | The same code in two spellings (`kg` and `KG`) | The upper-case row is kept. The other is switched off and listed |
| 6 | Spellings | One list, fixed in pull request 1 and frozen in migration 106: PCS, PC, EACH, UNIT and UNITS read as EA; PACK and PACKS as PK; GRAM(S), KILOGRAM(S) and MILLIGRAM(S) as G, KG and MG. The quick-create form sends `pack` today |
| 7 | A routing material saved with no unit | Gets the component's stock unit. Today the request schema fills in EA *(checked: `schemas/manufacturing.py:416`)*. BOM lines already get the component's unit *(checked: `bom_management_service.py:758`, `:827`, `:933`)* |
| 8 | A new item saved with no purchase unit | A material stocked in G gets KG. Anything else gets its stock unit. One helper, used by all four places that create an item. The size column is filled from the unit table (1000 for KG to G), so the existing check that a material has a size still passes *(checked: `core/uom_config.py:345`)*. Today the item form makes stock G, purchase EA, size 1000 because the request schema fills in EA *(checked: `schemas/item.py:124-125`, `item_service.py:781-787`)* |
| 9 | `purchase_factor` during stages 1 to 3 | Left alone by the migrations. One helper writes it whenever an item's purchase unit, or the item unit for it, changes: the table's factor for a unit of the same kind, the item unit's size otherwise. The cost code reads it until stage 4 |
| 10 | How the cost code reaches the unit table | `cost_basis.py` uses the database session of the item it is given. `get_effective_cost_per_inventory_unit(product)` keeps its signature. Twelve files call `cost_basis.py` directly and about ten more through two wrappers; one call runs inside a model property while a response is being built. The build reads each for an item that is not attached to a session |
| 11 | Where a line's unit is checked | The request schemas only tidy the code. One helper checks it against the unit table, called by every writer that takes a unit from a request: `add_bom_line`, `update_bom_line`, both branches of `create_bom`, the bulk add, `add_operation_material`, `update_operation_material`. Copy, duplicate and variant paths copy codes that were already checked. The response schemas stop checking: today they inherit the 16-code list *(checked: `schemas/bom.py:74`, `schemas/manufacturing.py:455`)* and would fail on a unit outside it |
| 12 | Endpoints beyond the plan's two | `PUT` and `DELETE /api/v1/items/{id}/units/{unit_code}`. `POST /api/v1/items` also takes the item's units, so a new item is saved in one request |
| 13 | The preflight | Run with the new version's code against the database before it is upgraded. A later migration's checks depend on what an earlier one will have done, so each migration is written as read, plan, project, apply, and the preflight passes the projected state down the chain (4.5) |
| 14 | Purchase order create screen | Changing a line's unit converts the quantity already typed, as now, with the factor from the server. Changing the item on a line resets its unit to the new item's stock unit and keeps the typed number; today it converts the number and keeps the old unit label |
| 15 | Open purchase order lines in EA on a gram-stocked material | Not changed, and listed. Receiving refuses them today and keeps refusing them *(checked: `purchase_order_service.py:776-792`)* |
| 16 | Which rows count as open | Purchase orders not received, closed or cancelled. Production order material rows not yet consumed (pending or allocated), and rows whose consumption failed, which are settled the same way and listed |
| 17 | Copies | Duplicating an item, or making a variant, copies its item units |
| 18 | The product CSV import | A blank Unit cell means "not given". Today it writes an empty unit |
| 19 | A vendor item's default purchase unit | Tidied by migration 106 and checked like an item's units |
| 20 | Going back | `downgrade()` undoes only the two schema changes. The data steps cannot be undone exactly. The way back is the backup taken before the upgrade, as `docs/ROLLBACK.md` describes, and it is rehearsed at the release |
| 21 | Files over the size limit | `AGENT_POLICY.md` says a file over 1,200 lines (backend) or 800 (frontend) takes no new responsibility. New logic goes in new modules. `item_service.py`, `bom_management_service.py` and `purchase_order_service.py` get call-site edits and deletions only, as #1069 to #1072 did. The three frontend files over the limit are split first, in a pull request of their own (pull request 5) |

**Two changes the second migration causes that you would notice.** A material stored as stock G, purchase unit EA, size 1000 becomes purchase unit KG, including the ones migration 105 left for you to set by hand; the report marks those. For those materials a purchase order released from MRP is written in KG where it was written in G, with the same amounts. And a purchase order line created through the API with no unit gets KG where it got EA *(checked: `purchase_order_service.py:171-175`)*; the EA line was refused at receipt, the KG line is received.

---

## 4. The pieces, with exact names

### 4.1 `backend/app/services/unit_conversion.py` (new)

Everything in the plan's 4.3, built in full in pull request 1 so the ten worked cases can be tested as conversions. Added for this stage:

```python
STANDARD_UNITS: tuple[StandardUnit, ...]            # 27 rows
UNIT_SPELLINGS: dict[str, str]                      # point 6
def ensure_standard_units(db) -> int                # adds missing rows; used by the tests and the example-data seed
def require_known_unit(db, code) -> str             # the tidied code, or UnitConversionError
def unit_kind(db, code) -> Optional[str]
def convert_or_keep(db, quantity, from_unit, to_unit) -> tuple[Decimal, bool]   # temporary, ends in stage 4

@dataclass(frozen=True)
class StockQuantity: quantity; unit; factor; entered_quantity; entered_unit
@dataclass(frozen=True)
class ItemUnit: unit_code; name; kind; stock_units_per_unit; source; is_purchase_unit   # source: "stock" | "table" | "item"
```

- `normalize_unit_code("")` returns `""`. It does not guess EA. `cost_basis.normalize_unit` keeps answering EA for a missing code until stage 4.
- A pack never converts through the table, to another pack or to EA.
- The unit table is read once per database session and kept on the session. The kept copy is dropped when a unit row is added or changed in that session.
- A factor is used at full precision. Only the stored quantity is rounded: half-up, 6 places.
- Case B's cost of 19.84160228 is money divided by stored quantity, which is stage 2's receipt. `unit_cost_to_stock` divides a unit cost by the factor and gives 19.84160360 for 9.00 per LB. Stage 1 tests case B's quantity and factor only.

### 4.2 `product_units` (new table, model `ProductUnit` in `backend/app/models/product_unit.py`)

| Column | Type |
|---|---|
| `id` | key |
| `product_id` | the item; rows go when the item is deleted |
| `unit_code` | `String(10)`, a code in the unit table |
| `stock_units_per_unit` | `Numeric(20, 10)`: "1 BOX = 12 EA" |
| `units_per_stock_unit` | `Numeric(20, 10)`: "1 EA = 750 G", stored on the G row |
| `created_at`, `updated_at` | |

One row per item and unit, enforced by the database. Exactly one size column is filled, and it is greater than zero. The plan's rules (only a unit the table cannot convert to the stock unit; one row per physical kind) are enforced where a row is written, in a new `backend/app/services/item_unit_service.py`.

### 4.3 Migration 106: the unit table

1. `units_of_measure.to_base_factor` widened to `Numeric(30, 15)`. `product_units` created.
2. Unit codes tidied with the spelling list on items, BOM lines, routing material lines, vendor items, and the open rows of point 16. A code the table will not know after step 4 is listed and left. Ledger rows are not touched.
3. Items with no unit set to EA and listed. Items with no purchase unit get their stock unit.
4. The unit table: missing standard rows added; rounded factors of weight, length, area and volume rows made exact; a standard row that was switched off is switched on and listed; points 3, 4 and 5 applied. No row is moved between kinds (departure 2).

### 4.4 Migration 107: items and lines

1. Materials stored as stock G, purchase unit EA, size 1000: purchase unit becomes KG. Listed, with the ones migration 105 left marked.
2. Item units worked out: an item whose purchase unit is known to the table, is not its stock unit and is not the same kind, with a size other than 1. No size, a size of 1, or an unknown code is listed and gets no row.
3. Lines settled by departure 3, on BOM lines, routing material lines and the open production order rows of point 16. Each line left as written is listed with its readings: what cost makes of it today, what planning makes of it, and what would make it convertible (an item unit of that kind).
4. The item units from step 2 written. An item that already has a row for the unit is skipped, and listed if the sizes differ.

### 4.5 The preflight, and how each migration is written

Each data migration has five functions: `read_state(bind)` reads the rows it needs; `plan(state)` decides every change and every list and touches nothing; `project(state, plan)` returns the state as it will be afterwards; `apply(bind, plan)` writes; `report_lines(plan)` prints. `upgrade()` runs read, plan, apply and logs the report.

`backend/scripts/uom_preflight.py` reads the database's revision, finds every newer migration that has these functions, reads the state once inside a read-only transaction, and for each migration in order prints its plan and projects the state for the next. It imports no models and holds no checks of its own.

### 4.6 Endpoints

| Endpoint | Who | What |
|---|---|---|
| `GET /api/v1/units` | Any signed-in staff account | The unit table, each row marked standard or not |
| `GET /api/v1/items/{id}/units` | Staff | The stock unit, the purchase unit, every unit the item can be entered in with its factor, and whether the stock unit is locked and why |
| `PUT /api/v1/items/{id}/units/{unit_code}` | Staff | Set or change a size |
| `DELETE /api/v1/items/{id}/units/{unit_code}` | Staff | Refused while a purchase order, BOM or routing line of the item uses the unit, or it is the item's purchase unit |
| `POST /api/v1/items` (exists) | Staff | Also takes the new item's units |
| `/api/v1/admin/uom` (exists) | Admin | A standard row cannot be edited or switched off. A new unit is a pack with no factor, or a unit of weight, length, area, volume or time with one, to at most 15 places. A new counting unit, a new kind and a code that already exists in any spelling are refused |

### 4.7 Screens

`UnitSelect` (`frontend/src/components/units/UnitSelect.jsx`), `useUnits` and `useItemUnits` (`frontend/src/hooks/`), and `frontend/src/lib/units.js`, the only frontend file allowed to multiply by a factor, and only by one the server sent. `UnitSelect` keeps a line's current unit visible when it is not in the list it offers. On line pickers it offers the stock unit and the table's units until the stage named in departure 5, though the endpoint already returns the item's own units. The plan's `formatQuantity` and `formatUnitCost` go into `lib/units.js` in the stage whose screens first need them.

---

## 5. The pull requests

Each one: tests first, then code, then the full backend and frontend suites, then about six reviewing agents with the number stated before they start, then the pull request. Each adds its line to `CHANGELOG.md`. You merge.

### Pull request 1. The unit table, the conversion module, the preflight

- **Branch:** `feat/uom-s1-unit-table`
- **First step:** confirm the newest migration on `main` is still 105 with one head, and how the migration tooling finds the revisions after it. Revision 103 belongs to an unmerged branch and shares a parent with 104.
- **New:** `services/unit_conversion.py`, `models/product_unit.py`, `migrations/versions/106_unit_table_and_item_units.py`, `scripts/uom_preflight.py`
- **Changed:** `models/uom.py` (column width), `models/__init__.py`, `tests/conftest.py` (widen the column on an existing local test database; fill the standard units once per run). `uom_service.get_conversion_factor` becomes a call to `physical_factor`, so the old converters, which stay until pull request 4, cannot convert BOX to PK at 1 now that both rows exist.
- **Tests written first**
  - `tests/services/test_unit_conversion.py`: the 27 standard rows equal Appendix B plus HR and MIN; the frozen copies of the rows and the spellings in migration 106 equal the module's; `physical_factor` gives 1000 for KG to G, 453.59237 for LB to G, 28.349523125 for OZ to G, 10000 for M2 to CM2; it refuses G to ML, an unknown code, BOX to PK and BOX to EA; the old `convert_quantity_safe` also answers "not converted" for BOX to PK; the lookup order of 4.3, one test per step, including a row of another kind reached through the table and a size stored each way round (3000 G into a spool stocked by the each at 750 G is exactly 4); cases A to G and J as quantities (3000, 2.267962, 60, 600, 600, 2000, 453.592370, 0.250000); case H refused with "Set how many EA are in one BOX"; case I refused; a negative quantity; `from_stock`; the unit costs of cases A, C, D, E and F (0.01267000, 2.00, 0.02, 0.02, 0.03); `units_for_item`; `convert_or_keep` hands back with `False`; 100 conversions read the unit table once
  - `tests/services/test_unit_table_migration.py`, loading the migration by path as the tests for 105 do: one test per step of 4.3; an install-added row is kept; an existing MIN at 0.01666667 is left; BOX filed as a counting unit of 12 is left and listed; run twice gives the same result; `project(state, plan)` equals the state read back after `apply`
  - `tests/services/test_uom_preflight.py`: the script prints the report; a write inside it fails
  - `test_bom_cost_units.py`: its BOX case sets up its own BOX row, because the seeded pack row would otherwise make it pass without testing anything
- **Done when:** those pass; every other test still passes or is changed with its reason in the commit.

### Pull request 2. Lines brought into line

- **Branch:** `feat/uom-s1-settle-lines`
- **New:** `migrations/versions/107_settle_item_and_line_units.py`
- **Changed:** `schemas/bom.py` and `schemas/manufacturing.py` (both 16-code lists go; requests tidy only; responses stop checking; a routing material's unit may be left out), `bom_management_service.py` and `routing_service.py` (calls to the one helper of point 11, and point 7)
- **Tests written first**
  - `tests/services/test_settle_units_migration.py`: a G / EA / 1000 material becomes KG with no item unit; G / EA / 750 gets the item unit EA = 750; a pack purchase unit with size 12 gets a row; size 1, no size or an unknown code is listed and gets no row; an EA line on gram filament becomes G with the same quantity, also when the item has EA as its own unit; an EA line on a KG-stocked material is left and listed with both readings; an EA line on a part stocked by the metre and bought by the EA of 10 is left and listed; a KG line on a material stocked by the each is left and listed; a BOX line on an item bought by the BOX of 12 is left and listed; a KG line on gram filament is left; consumed rows are left; run twice; `project` equals the state read back
  - A preflight test on a database shaped like 105 (lower-case codes, an empty unit table): its output equals the reports of 106 then 107 run for real
  - `tests/services/test_line_unit_check.py`: each writer of point 11 refuses an unknown code and accepts every code the 16-code list accepted; a routing material saved with no unit gets the stock unit; a BOM whose line holds a unit outside the old list can be read back
- **Done when:** those pass, and the preflight script run by hand against a copy of a 4.4.0 database with example data prints both migrations' lists.

### Pull request 3. The lock, the unit rules, the endpoints

- **Branch:** `feat/uom-s1-lock-and-unit-api`
- **New:** `services/item_unit_service.py` (the lock, item unit rules, the default purchase unit, the `purchase_factor` helper), `api/v1/endpoints/units.py`, `schemas/unit.py`
- **Changed:** `item_service.py` (calls the lock; the block that rescales on-hand at `:824-870` goes; the create defaults move to the helper), `product_service.py`, `item_import_service.py`, `data_import_service.py` (the lock, departure 4, points 8 and 18), `item_duplicate_service.py` (point 17), `api/v1/endpoints/items.py`, `api/v1/endpoints/admin/uom.py` (the rules of 4.6; its convert endpoint moves onto `physical_factor`), `api/v1/endpoints/vendor_items.py`, `schemas/item.py`, `schemas/uom.py`, `api/v1/__init__.py`, `docs/API-REFERENCE.md`
- **The lock:** a stock unit change is refused when the item has stock on hand or allocated, any ledger row, or a unit of its own. A change of spelling only is not a change. The two imports report the row and carry on with the rest.
- **Tests written first** (`tests/services/test_stock_unit_lock.py`, `test_item_unit_service.py`, `tests/api/test_units_api.py`): each of the four writers refuses, and allows the change on an item with no history; a second weight row on an item is refused; a row for a unit the table already converts is refused; delete refused while in use; `purchase_factor` follows a change of purchase unit and a change of its size; a duplicate and a variant carry the item units; a standard unit cannot be edited or switched off; a second counting unit and a factor of 16 places are refused; a new material stocked in G with no purchase unit is G / KG; a new material stocked by the each gets EA; an unknown code is refused on create, update and both imports; every unit option the quick-create form sends today is accepted; a blank Unit cell in the product import changes nothing; `GET /api/v1/units` works for a non-admin staff account.
- **Done when:** those pass. `TestUpdateItemUnitChange` is replaced by the lock's tests.

### Pull request 4. Every backend converter onto the module

- **Branch:** `refactor/uom-s1-one-converter`
- **Deleted:** the inline table and `_convert_uom_inline`, `convert_quantity_safe`, `get_conversion_factor`, `convert_quantity_with_factor` in `uom_service.py`; `UnitOfMeasure.convert_to`; `mrp.convert_uom`; `requirement_explosion._convert_uom`; the table and copy in `item_service.py`; the three tables in `inventory_helpers.py`; the local table in `inventory_transaction_service.py`; the unit lists in `seed_example_data.py` and `seed_dev_data.py`, which call `ensure_standard_units`
- **Moved onto `convert_or_keep`:** the callers that carry on with an unconverted number today, in `endpoints/inventory.py`, `bom_component_cost.py`, `bom_management_service.py`, `inventory_service.py` (the reservation spread), `operation_generation.py`, `purchase_order_service.py`, `mrp.py` and `requirement_explosion.py`
- **Moved onto `physical_factor`:** the callers that refuse today (`inventory_service.convert_and_generate_notes`, `inventory_transaction_service.convert_quantity_to_kg_for_cost`, `uom_service.convert_quantity`, which keeps its signature); the literal factors in `purchase_order_service.py` at `:815`, `:822`, `:841`, `:892-898`, `:913-925` and the spool weights at `:1104-1116`; `endpoints/inventory.py:371-377`; the millimetre to inch literal in `bom_service.py:155-157`; `cost_basis._class_conversion`; the sizes in `core/uom_config.py` and the five files that read them
- **Spellings:** `cost_basis.normalize_unit` and `inventory_transaction_service.normalize_unit` become calls to `normalize_unit_code` and keep what they answer for a missing code
- **Two results that change beyond the last digits, each with a test.** Planning and requirement explosion read only the inline table today, so a line in MG, an area unit or a unit an install added is not converted there, though receiving and consumption already convert it. From this pull request planning converts it too. And point 4 of 3.2.
- **Dead code removed, each after a search of Core and of the code outside Core that calls it:** `get_cost_reference_unit`, `convert_cost_for_unit`, `validate_units_compatible`, `is_hardware_sku`, `auto_configure_product_uoms`, `get_cost_display_info`, `get_transaction_unit`, `convert_to_transaction_unit`, `get_purchase_factor`, `calculate_inventory_value`, `get_uom_config_for_product`, `get_inventory_value_for_product`, `get_cost_per_storage_unit` with `get_inventory_value`; `services/production_execution.py`; `backend/fix_material_costs.py`; `backend/scripts/fix_bom_line_units.py`. Several have tests, which go with them. A name outside code imports stays as a one-line alias and is reported to you.
- **`AGENT_POLICY.md`:** departure 8.
- **Tests written first**
  - `tests/guards/test_unit_factor_guard.py` (guard 1) and `tests/guards/test_hand_back_guard.py` (guard 3), in a new `tests/guards/` package, each with its starting list of today's offenders and the stage that ends each one
  - `tests/services/test_uom_contract.py`: the signatures of `convert_quantity` and `get_product_consumption_uom`
  - A routing material response is built for an item whose cost needs a factor
- **Done when:** no factor table is left in the backend outside `unit_conversion.py` and the migrations; guard 1's list holds only `COUNTED_UNITS` and the `* 1000` sites that stages 2 and 4 remove; a receipt of 5 LB into a gram-stocked material is converted at 453.59237 G to the pound (2267.96185 before the columns round it) where it used 453.592 (2267.96).

### Pull request 5. Three screens split, nothing else

- **Branch:** `refactor/uom-s1-split-unit-screens`
- **Moved, unchanged:** the unit block of `ItemForm.jsx` (807 lines) into `components/items/ItemUnitsSection.jsx`; the unit cell of `POCreateModal.jsx` (858) and its two conversion call sites into `components/purchasing/POLineUnitCell.jsx`; the two gram functions of `ReceiveModal.jsx` (855) into `components/purchasing/spoolWeights.js`
- **Done when:** the existing frontend tests pass with no test changed.

### Pull request 6. The screens

- **Branch:** `feat/uom-s1-unit-screens`
- **New:** `UnitSelect.jsx`, `useUnits.js`, `useItemUnits.js`, `lib/units.js`
- **Changed:** `ItemUnitsSection.jsx` (stock unit, shown locked with the reason when it is; purchase unit; the item's own units, where a size can be typed either way round); `POLineUnitCell.jsx` (departure 5 and point 14); `QuickCreateItemModal.jsx`; `BOMAddLineForm.jsx`, `BOMLinesList.jsx` and `useBOMLines.js`, which reads an admin-only endpoint for its unit list today; `OperationMaterialModal.jsx`, which the routing editor and two intake screens open; `spoolWeights.js`
- **Deleted:** `frontend/src/lib/uom.js`. The old item wizard, which nothing opens: `ItemWizard.jsx`, `BasicInfoStep.jsx`, `BomBuilderStep.jsx`, `PricingStep.jsx` and its test, `MaterialWizardForm.jsx`, `SubComponentWizardForm.jsx`, `item-wizard/index.js` and their three lines in `items/index.js`. `item-wizard/constants.js` stays; the item form uses it.
- **Not changed here:** the free-text unit boxes in the sales order wizards. An unknown code typed there is refused by the server with a message. They move to `UnitSelect` with their screens.
- **Tests written first:** `UnitSelect.test.jsx`; `ItemUnitsSection.test.jsx` (add, change and remove a unit; a size typed each way; locked stock unit; a new item saved with its units in one request); a test per changed form that its options come from the server; `OperationMaterialModal` still hands back the chosen unit when it is opened without an operation; `backend/tests/guards/test_frontend_unit_guard.py` (guard 5: unit codes written as option values, unit factors written as numbers, and `* 1000` or `/ 1000` beside a unit, anywhere but `lib/units.js`) with its starting list
- **Checked in the running app, on a throwaway local stack with its own names:** set BOX = 12 on a screw; add a BOM line and a routing material and see only units that component converts; try to change the stock unit of an item with stock; quick-create an item with each unit option; change the item on a purchase order line; receive a spool. Screenshots go in the pull request. The two intake screens post to code outside Core and are not clicked through.
- **Done when:** the tests pass and the click-through has been done and shown.

### Found by entering two real supplier invoices on a live 4.4.0 system (2026-11-13)

Every one of these was seen on the screen, not only read in the code. They are the purchasing side of the unit and terminology problem, and belong to the stage that reworks purchase order lines.

- **A filament line starts in the stock unit.** Picking a material on a purchase order line sets the unit to G, quantity 1 and unit cost 0, although the item's purchase unit is KG (`POCreateModal.jsx` `handleProductSelect`).
- **Changing the line's unit rewrites the quantity and leaves the price.** G to KG turned 1 into 0.001. The unit has to be chosen before the quantity and the price are typed.
- **Three unit vocabularies on one flow.** The item form offers EA, KG, G, LB, M, FT, HR. The order line offers EA, G, KG, LB, OZ, PK, BOX, ROLL. Quick Create Item offers pcs, kg, g, m, ft, L, mL, roll, box, pack, in lower case, with no EA.
- **A saved order's lines cannot be changed.** The edit form holds the header only. The API has add, update and delete for lines; no screen calls them. A wrong price means deleting the draft and typing every line again.
- **The order form does not see items created after the page loaded.** An item added in another tab is "not found" until the page is reloaded, which discards the lines already typed.
- **The detail view shows no unit.** "2.00" stands alone, and the unit cost is rounded to cents (10.395 shows as $10.40).
- **The detail view shows the order date one day early** (entered the 12th, list shows the 12th, detail shows the 11th).
- **No field for a discount or store credit, and no way to mark a free line.** A free spool at 0.00 would set that item's average and standard cost to 0 at receiving.
- **The tax box fills itself at a rate** and offers "Reset to 7.000000000000001%".
- **The payment method typed on a new order was blank when the order was opened for editing.**
- **Delete and Cancel use the browser's own confirm box.**
- **Receive offers "Create Material Spools" on a line it will refuse.** The checkbox shows for any item stocked in G or KG, but the server refuses spools for an item with no material type, and one refused line fails the whole receipt.
- **Spool weights are typed in KG, shown in grams, and stored in grams in columns named `*_weight_kg`.**
- **Receiving did what the code said.** Quantity went in as grams (KG x 1000), tax was spread across lines by value, the average cost was weighted with stock on hand, and the standard cost followed it per KG. Eleven lines read back on the Items page matched the figures worked out beforehand.
- **The same filament exists as up to three items**, because the material types exist twice with different codes (for example `PLA_BASIC` and `PLA BASIC`). New Material can only pick an existing type and cannot add one.

### Carried forward from pull request 1's review

Found while building and reviewing pull request 1, and owed by a later one:

- **Pull request 2.** The BOM line pickers list every unit in the table, 27 now, while a BOM line still accepts only the old sixteen. Picking one of the others is refused with a message until this pull request replaces the list.
- **Pull request 3.** The admin unit endpoints cannot find a unit that is switched off, so it can be neither switched back on nor created again. Migration 106's report tells a person to switch such a unit on. This pull request has to make that possible.
- **Pull request 3.** The item form's unit list now offers pack, area, volume and time units as a stock unit. The rules for which units an item may have arrive here.
- **Pull request 3.** An install whose only counting units are its own (a DOZEN and no EA) gets no EA row from migration 106, because nothing says how many EA its units are. New items default to EA. When item writes start refusing an unknown unit, that install needs a clear message: add EA under Units, and set each of your own units to how many EA it is.
- **Pull request 3.** `physical_factor` returns 1 for a unit converted to itself without asking whether the unit is switched off. Decide here what switching off a unit that items still use should do.
- **Pull request 3.** Changing an item's Unit on the item form rewrites its stock. `update_item` in `item_service.py` converts the on-hand and allocated quantity of every stock row to the new unit, with no warning, no confirmation and no stock movement recorded. Stock is kept to two decimals (`inventory.on_hand_quantity` is `Numeric(10, 2)`), so a small quantity converted to a larger unit becomes 0.00, and changing the unit back leaves it at 0. Seen on a live system on 2026-11-11: 1 to 4 g became 0. Decide here what a unit change on an item that has stock should do: refuse and point to a stock count, or ask first and record it. *(Corrected 2026-11-15.)* This plan said the Items table prints `g` beside every material's quantity whatever its unit. That is what `formatQtyWithUnit` in `ItemsTable.jsx` is written to do, but the list it is sent does not carry the material type, so the table prints the item's stock unit and does show a changed unit.
- **Pull request 4.** A material with no unit is set to EA by migration 106. The transaction list read a missing unit as KG and now cannot convert EA to KG, so it shows no total for those rows. The item is listed by the migration; the conversion goes when `convert_quantity_to_kg_for_cost` does, in stage 2.
- **Pull request 6.** `SalesOrderWizard.jsx:771` gives a default quantity of 50 only when the unit is a lower-case `g`. Migration 106 rewrites `g` as G, so those items now default to 1. Compare without regard to case, and click it through.
- **Stage 2.** A size typed the other way round (1 EA = 750 G) becomes a long reciprocal as a factor. When a purchase order line saves its factor, save the direction with it, not a rounded reciprocal.

Settled differently from this plan's wording, in pull request 1:

- A unit the table holds under the typed code wins over a spelling. An install with its own PACK unit keeps it; `pack` means PK only where there is no such row.
- A standard factor is corrected only when it is a rounding of the exact one. A table measured from another base unit (grams as the base, a kilogram of 1000) is left and listed.
- Hours and minutes are never changed, not even switched back on.
- The preflight stops and says so when the database is older than the last release, instead of reporting on rows the older migrations will still change.

### Pull request 2 as built (2026-11-16)

Branch `feat/uom-s1-settle-lines`, on top of pull request 1. Five reviewers read it and reported 50 findings, with overlaps, a dozen of them marked serious. I read the code behind the serious ones before changing anything, and they held. None was a wrong row written by a rule as this plan words it; one was this plan's own rule being wrong. What is different from this plan's wording:

**One rule of departure 3 is narrowed, for BOM lines only. You decided this on 2026-11-16.**

- Departure 3 says an EA line on a gram-stocked material is rewritten "even when the item has EA as its own unit". As built, a **BOM line** in that case is left and listed. A spool of 750 G bought by the each is the example.
- Why: departure 3's own test is that every reader already takes the number as the stock unit. For a BOM line that is not true here. The BOM page's needed and shortage figures take 1 EA on that item as 750 G, while cost and planning take it as 1 G. Two reviewers found this independently.
- **Routing material lines and production order rows follow the plan as written.** No reader takes those by the spool's size, so they are rewritten to grams, and the report names each one in case it meant spools. I had first left those too, on the BOM page's evidence, which does not apply to them. You asked whether routings are the source of truth, I confirmed it, and you chose the plan's rule ("Yes, as the plan said").
- What it costs: a BOM line in that case stays as it is until someone settles it.

**A second case is left that the plan would rewrite.** An EA line on an item stocked by a pack other than the BOX, such as a ROLL. A requirement in EA is rounded up to a whole number when a production order is sized, and one in ROLL is not. The rewrite would change what orders ask for: 0.3 ROLL where they asked for 1.

**"Every reader already takes the number as the stock unit" was not exact,** also for the lines that are rewritten:

- Cost and planning take an EA line on gram filament as grams. So does the fulfilment queue, which reserves and consumes a BOM line's number without looking at its unit.
- A production order does not. No stock is reserved for the line, and completing or shipping the order fails, because EA does not convert to G. After the rewrite both work. That is what the rewrite is for, and it is a change.
- The BOM page showed an EA line on a "G / EA / 1000" material as needing 1000 G for each EA. After the purchase unit becomes KG it shows the number as grams.
- A routing material's requirement in EA is rounded up to a whole number when an order is sized. One rewritten to G or M is not.
- A production order material row that had failed is tried again when its order is next completed or shipped. After the rewrite it goes through. The report warns about a stock correction made by hand in the meantime.

**Found in the readers, and not changed here:**

- A routing material's cost never looks at its unit. It is the quantity times the cost per stock unit, whatever the line says. Stage 3.
- The fulfilment queue reserves and consumes a BOM line one for one, whatever its unit. This is the approved plan's case J. Stage 2.
- The cost roll-up of a component that has its own BOM ignores the line's unit. The item's standard cost does not. Stage 3 or 4.
- Code outside Core that writes BOM lines directly does not go through the new check.

**The review bot's first review (2026-11-16), five findings, asked for by comment:**

- **Fixed, and it was mine.** Moving a routing material line to another component left the stored routing total worked out from the old component's cost. My change to that function read the line's component before changing it, which the code had not done before. A test reproduced it: 6 where 15 was right.
- **Fixed here, though older than this pull request.** `create_bom`, when it adds to an existing BOM, added the new quantity to the line whatever the two units were, and took the new unit: 500 G plus 1 KG was saved as 501 KG. It now converts the quantity into the line's unit, or refuses when the unit table cannot. I had left this for stage 3; it is small, it writes a wrong number silently, and this pull request already changes that function.
- **Fixed.** An EA line was rewritten when the item's purchase size was too large to record as a unit of its own, although cost still read the line by that size. Such a line is now left and listed.
- **Report corrected, no recovery step added.** A failed production order row is taken up again when the order is completed or shipped, not when its operation is completed. If that is already done for the order, nothing takes it up again. The report now says both, and gives the order's status. The bot suggested resetting the row and consuming it from the migration; a migration that moves stock is not something I will write.
- **Declined, with the reason given.** A routing material's cost ignores the line's unit. That is so today for every unit the old list accepted, and it goes when lines are reworked in stage 3. Refusing units on routing lines in the meantime would turn away lines that planning and consuming handle correctly today.

**Added to the migration's report beyond the plan:**

- Items whose size disagrees with the unit table are listed, and nothing is changed. Example: BOX filed as a counting unit of 12, and an item that says 10. Receiving uses the table and cost uses the item's size.
- Lines with no unit at all are listed.
- Lines left for one item and unit share one report line, with what each reader makes of one of that unit. One report line per BOM line would bury the report on a large install.
- The 105 mark is worked out again, not read. Migration 105 kept no record of the materials it left, so 107 applies 105's own rule.
- A size too large to record is listed.
- A line in a unit code the table does not know is not looked at. Migration 106 already lists it.

**Settled in the line check beyond the plan's wording:**

- There is no bulk add. Point 11 lists it among the writers. The request shape exists, but no endpoint uses it.
- A line can send back the unit it already holds, while it stays on the same component. Departure 4 says the same for items; point 11 did not say it for lines.
- A routing material line moved to another component with no unit takes that component's stock unit, as a BOM line already did.
- Choosing "Default" as a BOM line's unit now gives the stock unit. It was a server error.
- Step 2 of 4.4 says "not the same kind". As built it is "the unit table cannot convert it", so an item stocked by the BOX and bought by the CASE gets its row.

**Owed by later pull requests because of this one:**

- Pull request 3: nothing reads `product_units` yet. Its endpoints are the first to.
- Pull request 6: the migration's report says "each needs how many EA are in one BOX" without naming a screen, because none exists yet. When the item's units screen exists, make the report name it.
- Stage 3: a routing material's cost has to read the line's unit.

### Closing the stage

A rehearsal on a throwaway copy with its own names: a 4.4.0 install with example data and a handful of hand-made problem rows; the preflight run with the new code before the upgrade; the upgrade; each migration's report compared with the preflight. No tag, and nothing goes to `main`: the branch reaches `main` in one pull request at the end of stage 2. *(Superseded on 2026-12-14: the branch goes to `main` when stage 1 is complete, with the two stopgaps. See line 3.)* Then stage 2's build plan.

---

## 6. Existing tests that change

Each is changed in the pull request that changes the behaviour, with the reason in the commit message.

| Test | Today it asserts | Becomes | PR |
|---|---|---|---|
| `test_bom_cost_units.py` BOX case | Adds BOX as a counting unit only if it is missing | Sets up its own row | 1 |
| `tests/schemas/test_schema_coverage.py`, three tests | "Invalid unit" from the 16-code list | The schema tidies; the service refuses | 2 |
| `tests/api/v1/test_routings.py` invalid unit | 422 from the schema | 400 from the service | 2 |
| `test_item_service_extra.py` `TestUpdateItemUnitChange` | G to KG rescales on-hand | The change is refused | 3 |
| `tests/endpoints/test_admin_endpoints.py` unit tests | New counting units and a second weight base can be created | The new rules | 3 |
| `test_uom_service.py` `TestConvertUomInline`, `TestConvertCostForUnit`, `TestGetCostReferenceUnit` | The inline table and two unused helpers | Deleted with them | 4 |
| `test_uom_service.py` `TestConvertQuantitySafe` | Falls back to the inline table | Rewritten against `convert_or_keep` | 4 |
| `test_cost_basis.py`, all five classes that reach a factor | Plain objects with no session; G / LB gives 453.592 | Real items; 453.59237 | 4 |
| `test_item_service.py` `TestConvertUomInline`; `test_mrp_service.py` `TestConvertUom`, both copies | LB to KG 0.453592; an unknown unit handed back | Deleted; the hand-back is tested once, on `convert_or_keep` | 4 |
| `test_mrp_planning.py` | Imports `convert_uom` | The import goes | 4 |
| `test_operation_services.py`, the `production_execution` tests; `test_small_services.py`, the tests of the unused helpers | Code nothing calls | Deleted with it | 4 |
| `test_inventory_extra.py` `TestConvertQuantityToKgForCost` | A local fallback table | The table lookup | 4 |
| `ItemForm.test.jsx`, `ItemForm.edit.test.jsx`, `BOMLinesList.test.jsx` | Mock the admin unit endpoint or pass a unit list in | The new endpoints | 6 |

Tests that receive a purchase order, cost a BOM or run MRP are expected to pass unchanged. Any that does not is a behaviour change to find and hold, not a test to edit.

---

## 7. What can go wrong, and the test that covers it

| Risk | Covered by |
|---|---|
| An install's own unit rows collide with standard codes, exist in two spellings, or hold a pack as a counting unit | Points 4 and 5 and departure 2, each with a migration test |
| The preflight says one thing and the upgrade does another | The `project` tests, and the preflight test on a database shaped like 105 |
| A pull request leaves `main` broken until the next | The order above: the lock before the converters go, the line check in the same pull request as the lists' removal, the response schemas before the migration that can write a unit outside the old list |
| An item reaches the cost code without a database session | The build reads every caller first; a response-building test |
| The conversion module slows a planning run | The one-read-per-session test, and the run timed on the rehearsal copy |
| Migration 107 is slow on a large install | It reads once and writes in batches; timed on the rehearsal copy |

---

## 8. What is and is not checked

- **The review.** Three agents, read-only: 15 serious findings, 36 lesser, 8 notes, with overlaps. I read the code behind the serious ones before changing anything: the two cost paths for a line's unit, the response schemas inheriting the unit list, the purchase order line default, the BOM line default, the unit written by quote conversion, the material size check, the imports that break when a function is deleted, the file sizes and the policy text. All held.
- **Taken from the reviewers without reading it myself:** the quick-create form's `pack` option and the purchase order screen's behaviour when the item changes (two reviewers each); the extra callers and tests listed in pull request 4 and section 6; that nothing opens the old item wizard; the paths that copy line units.
- **Read by me for the first version:** `uom_service.py` and `models/uom.py` in full; the receiving code at `purchase_order_service.py:756-940`; `cost_basis.py:1-110`; `inventory_helpers.py:40-128`; `inventory_transaction_service.py:30-118`; the four places an item's unit is written; where the test database is built; the shape of migration 105 and how its tests load it.
- **Not known yet, and the first step of the pull request that needs it:** what code outside Core imports from `uom_service.py` or reads `purchase_uom` and `purchase_factor`; whether the migration tooling keeps one revision for Core alone; whether anything retries a production order material row marked as failed; whether the product lists the purchase order screen loads carry the purchase unit.
- **Not run:** anything.
