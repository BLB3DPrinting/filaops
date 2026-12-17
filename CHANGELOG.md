# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **A report of what the next upgrade will do to your units, before you run it.** `scripts/uom_preflight.py` is run with the new version's code against a database that has not been upgraded yet. It prints what the unit migrations will add, correct and leave for you to look at, reads the database inside a read-only transaction, and changes nothing. On a manual install, run `python scripts/uom_preflight.py` from the `backend` folder before `alembic upgrade head`. On a Docker install, after fetching the new version and before `docker compose up` (which upgrades the database as it starts), run `docker compose build migrate` and then `docker compose run --rm --no-deps migrate python scripts/uom_preflight.py`. The report reads the running database and does not start it: if FilaOps is stopped, run `docker compose up -d db` first and wait until `docker compose ps` shows it as healthy. The database has to be on 4.4.0 first; the report says so if it is older.
- **An item can have units of its own.** A screw stocked by the EA and bought by the BOX can say how many EA its BOX holds, and a filament stocked in G can say how many G its SPOOL is. `GET /api/v1/items/{id}/units` lists the units an item can be entered in with their size in the stock unit; `PUT` and `DELETE /api/v1/items/{id}/units/{code}` add, resize and remove one. A unit of its own is refused where the unit table already converts it (a KG on a gram-stocked item), and it cannot be removed while it is the purchase unit or a BOM, routing or open purchase order line uses it. Duplicates and variants carry the item's own units. `GET /api/v1/units` lists the unit table for any staff account; the admin unit screen still uses `/admin/uom`.
- **Material Types admin page.** Admins can add, edit, deactivate and reactivate material types from Admin > Material Types, instead of only through the materials CSV import. The page lists code, name, base material, density, price per kg (in the company currency), nozzle range and status, with inactive types behind a checkbox. A type's code is set when it is created and cannot be changed, because imports and variant data refer to types by code. Deleting deactivates: items, colors and inventory that use the type keep it. The API is `GET/POST /api/v1/admin/material-types` and `GET/PATCH/DELETE /api/v1/admin/material-types/{id}`, admin only. No database migration. Units of measure are not part of this page.

### Changed

- **Every install now has the same table of units, with exact factors.** Until now only the setup wizard's example data filled the unit table, with the pound as 0.453592 KG and the ounce as 0.0283495 KG, and an install set up without that data had an empty table. The upgrade:
  - adds the standard units an install lacks: weight, length, area and volume units, the each, hours and minutes, and the pack names BOX, PK, ROLL, SPOOL, SHEET, CASE and BAG;
  - makes a rounded pound or ounce exact (1 LB is 0.45359237 KG, 1 OZ is 0.028349523125 KG), so conversions between them and other weights change from the seventh digit;
  - switches a standard unit back on if it had been switched off, and says so;
  - where the same code exists in two spellings (`kg` beside `KG`), keeps the upper-case one and switches the other off, and says so;
  - keeps every unit you added yourself. A unit you filed differently from FilaOps (BOX as a counting unit of 12, for example), or a table measured from another base unit, is left exactly as it is and listed in the upgrade output, and goes on converting as you filed it;
  - adds no standard unit where its factor might not fit yours. That is a kind you measure from another base unit (a kilogram of 1000, a minute of 1), or a kind that holds only units of your own (a TONNE and nothing else under weight). The units left out are listed, to be added by hand with factors on your scale. The same goes for counting: if you have counting units of your own and no EA, EA is not added, because nothing says how many EA each of yours is. New items default to EA, so add it under Units and set each of your own units to how many EA it is.

  A unit of the pack kind has no size of its own, so the unit table never converts one pack to another or to EA. The unit lists on the item form and on BOM lines are longer as a result. On an install whose unit table was empty, a gram-stocked material bought by the LB or OZ can now be received, which was refused before. On such an install a material stocked by the KG, LB or OZ and bought by the G, LB or OZ is no longer refused either, and is still received wrongly in the way ISSUE-007 in `KNOWN_ISSUES.md` describes; that is corrected by a later part of this work, which ships in the same release.
- **Unit codes are tidied by the upgrade, and read the same way by the new conversion code.** `pcs`, `each` and `unit` mean EA, `pack` means PK, `grams` and `kilograms` mean G and KG, and a code typed in lower case or with spaces around it (`g`, or `kg` followed by a space) means G or KG. A unit you made under one of those names (your own PACK) keeps its meaning. Not every part of FilaOps reads these spellings yet: the older converters, cost conversion among them, still know only the codes themselves until they are moved onto the new code in a later part of this work, in the same release. The upgrade rewrites the codes on items, BOM lines, routing material lines, vendor items, open purchase order lines and production order material rows not yet consumed. A code that is not in the unit table is listed in the upgrade output with the rows that carry it, and left alone. An item with no unit is set to EA, which is what receiving already assumed, and an item with no purchase unit gets its stock unit. A line that was written as `pc` or `units` is now an EA line, so its requirement is rounded up to a whole number when a production order's quantity changes, as EA lines already were.
- **A BOM line or a routing material line accepts any unit in your unit table.** Both used to check the unit against a list of sixteen codes written into the code. A unit you added under Units was refused, and so were most of the units every install now has that were not on that list: MG, MIN, the area units, and SPOOL, SHEET, CASE and BAG. The unit is now checked against the unit table where the line is saved.
  - A unit the table does not know, or one that is switched off there, is refused with a message that names it. Through the API that answer is now status 400 with a plain sentence, where it was 422 with a validation list. The BOM and routing screens show the sentence. For the old answer they showed only that the save had failed.
  - A line with no unit gets the component's stock unit. A routing material line used to get EA, which cannot be converted to the grams a filament is stocked in. Choosing "Default" as a BOM line's unit now gives the stock unit too; it used to end in a server error. The line's quantity is not converted when its unit changes, here or anywhere else: 5 KG set to Default on a gram-stocked item becomes 5 G.
  - A routing material line moved to another component, with no unit given, takes that component's stock unit, as a BOM line already did. It used to keep its old unit.
  - Creating a BOM for an item that already has an active one adds the new lines to it. For a component already on that BOM, the quantity is now converted to the line's unit before it is added, and the line keeps its unit: 500 G plus 1 KG is 1500 G. It used to add the two numbers and take the new unit, which saved 501 KG. A quantity sent with no unit is in the component's stock unit, as on a new line: 200 added to a 2 KG line of a gram-stocked filament gives 2.2 KG, where it gave 202 KG. Where the unit table cannot convert the quantity's unit to the line's unit, the request is refused with a message that says what to do.
  - A line that already holds a unit the table does not know can still be opened and have its quantity changed, as long as it stays on the same component. Reading such a BOM, or a routing step's materials, back through the API used to fail.
  - Only the unit's existence is checked. Whether it can be converted to the component's stock unit is not checked yet; that comes with the part of this work that reworks lines and planning. Until then a routing material line's cost is still its quantity times the cost per stock unit, whatever unit the line is written in, as it was for the units accepted before. Code outside Core that writes BOM lines directly does not go through this check.
- **The upgrade settles the units on items and on lines.** It runs after the unit table is filled, and its lists are in the upgrade output and in the preflight report.
  - **Gram-stocked materials bought "by the EA of 1000".** The item form saved a new material as stock unit G, purchase unit EA, size 1000. Their purchase unit becomes KG. The size stays 1000, so no cost changes. 4.4.0 made this change only where the item had purchase order lines in KG and none in EA; the output marks the materials that rule left, which are changed now as well. Three things you may notice:
    - A purchase order that planning creates for such a material is written in KG where it was written in G: the same amount of filament, shown as kilograms at the price per kilogram (500 G becomes 0.5 KG).
    - A purchase order line created through the API with no unit gets KG where it got EA.
    - The BOM page showed a BOM line in EA on such a material as needing 1000 G for each EA. It now shows the number as grams, which is how cost and planning already took it.

    An open purchase order line in EA on a gram-stocked material is not changed and is listed: receiving refused it before and still does.
  - **Items get their purchase pack as a unit of their own.** An item bought in a unit the unit table cannot convert to its stock unit (a BOX of 12 on an item stocked by the each, an EA of 750 G on gram filament) gets that unit recorded with the size it already held. Nothing reads these yet; purchasing, lines and planning start using them in the later parts of this work. An item with no size, or with a size of 1, gets none and is listed: 1 is often a default nobody typed.
  - **An item whose size disagrees with the unit table is listed.** This can happen where you filed a pack as a unit with a fixed size (BOX as a counting unit of 12) and an item bought by the BOX says 10. Receiving uses the unit table and cost uses the item's size, so one of the two is wrong. Nothing is changed.
  - **A line in EA on a component that is not stocked by the each.** EA is what a line got when nobody picked a unit. The line's unit is rewritten to the component's stock unit, with the same quantity, where the component is a material stocked in G, or is not a material. This applies to BOM lines, routing material lines, and production order material rows not yet consumed. Cost and planning already took that number as the stock unit, and so did the fulfilment queue. On a production order no stock was reserved for such a line, and completing or shipping the order failed, because EA does not convert to G; after the upgrade both work. Two exceptions are left as written and listed:
    - A BOM line on a component that has a size for EA of its own, such as a spool of 750 G bought by the each. The BOM page already reads "1 EA" on that line as 750 G, so the line may mean a spool. A routing material line or a production order material row on the same filament is rewritten to grams, because nothing reads those by the spool's size; the output names each one, in case it did mean spools. On a component that is not a material and has EA of its own, every kind of line is left.
    - The component is stocked by a pack other than the BOX, such as a ROLL. A requirement in EA is rounded up to a whole number when a production order is sized, and one in ROLL is not, so the rewrite would change what orders ask for.

    For a routing material line or a production order material row that is rewritten to grams or metres, the requirement is no longer rounded up to a whole number when an order is sized. A production order material row that had failed for this reason is listed with its order and that order's status. It is still marked as failed, and the upgrade consumes nothing. FilaOps takes such a row up again when the production order is completed, or when the order ships for a packing or shipping material, and then it goes through: if its stock was already corrected by hand, undo that correction first, or the item is deducted twice. If that step is already done for the order, nothing takes the row up again, and the stock it used has to be corrected by hand.
  - **Every other line the unit table cannot convert is left as written and listed,** with what cost, planning and stock each make of it: an EA line on a material stocked by the KG, a BOX line on an item bought by the box. Rewriting those would change a number or lose what the line meant. To settle one, change its unit to the component's stock unit and enter its quantity in that unit. A line with no unit at all is listed too.
- **An item's stock unit is locked once the item has history.** Changing the unit of an item with stock on hand or allocated, inventory transactions, or units of its own is refused with a message that says why, through the item screen, the API, and both CSV imports. It used to rescale the stock on hand by the unit table and leave every transaction, cost and open line in the old unit. To stock it in another unit, create a new item. An item with no history can still change its unit, to a unit in the unit table. A change that only differs in spelling (`g` for `G`) is not a change. Stock is looked at location by location: an item with 5 on hand in one location and -5 in another is locked, though the two add up to nothing. An item bought in its stock unit is bought in the new one when the stock unit changes (EA to M gives a purchase unit of M, and a material stocked in G is bought by the KG).
- **An item's unit and purchase unit have to be in the unit table.** A unit the table does not know, or one switched off there, is refused when an item is created, when either unit is changed, in both CSV imports and on a vendor item's default purchase unit. An item that already holds an unknown code can still be saved with it unchanged. A refused row in an import is skipped and reported, and the rest of the file goes on.
- **A new item's purchase unit defaults to its stock unit, or KG for a material stocked in G.** It used to default to EA whatever the item was stocked in. The purchase factor is now always worked out from the two units and the item's own units, and is no longer taken from the request or the import file. A purchase unit that nothing gives a size for (a BOX on an item stocked by the each, with no size for BOX recorded on the item) is refused, with a message that says to add the unit to the item's own units with its size first; with a new item, send it in `units`. It used to be saved with no purchase factor, and the item's standard cost was then read per BOX as if it were per EA. In the item CSV import, a purchase unit that was guessed rather than given in the file falls back to the stock unit in that case, and a refused row is skipped and reported, changing nothing.
- **A blank Unit cell in a product CSV import means "not given".** It used to clear the item's unit. A new item with no unit given is stocked in EA.
- **The admin unit table has rules.** A standard unit keeps its factor and cannot be switched off; its name and symbol can still change. A new unit is a pack, which has no factor, or a weight, length, area, volume or time unit with its factor to KG, M, M2, L or HR, to at most 15 decimal places. A new counting unit is refused, because it would convert to EA at one factor for every item: add it as a pack and give each item its size. A unit used by an item, a BOM, routing or open purchase order line cannot be switched off. A switched-off unit can be found and switched back on. Through the API a refusal is status 400 with a plain sentence. The admin convert endpoint uses the exact factors.
- **Material type codes are stored in one standard form.** Upper case, with spaces, hyphens and dots turned into underscores, so `ABS GF`, `ABS-GF` and `abs_gf` are all `ABS_GF`. This applies to the Material Types page, its API and the materials CSV import. The import now finds an existing type under any of those spellings instead of adding a second one, which is how pairs such as "Abs Gf" and "Abs-Gf" appeared. Existing codes are not renamed and existing types are not merged. Admin > Material Types lists likely duplicates (`GET /api/v1/admin/material-types/duplicates`, admin only, read only).
- **New material items get SKUs with the process in them by default:** `MAT-{process}-{type}-{color}`, for example `MAT-FDM-PLA_MATTE-CHARCOAL`. It is only a default. The Create Material form has a SKU field that shows it and takes the shop's own SKU instead (`sku` on `POST /api/v1/items/material`); a SKU another item already uses is refused. Existing SKUs are never renamed: an item for the same type and colour is found by either SKU format or by its type and colour, and is updated, not duplicated. SKUs in a materials CSV import are used as written. An item is reused only if it is a material or supply item for that same type and colour, so a finished good linked to a type, or another material whose own SKU looks like the default, is left alone; the request gets a 409 asking for its own SKU instead. When the default would pass the 50 characters a SKU holds, the shorter `MAT-{type}-{color}` is used, and if that is too long too the form asks for the shop's own SKU. `GET /api/v1/materials/types` and the diameter `PATCH /api/v1/materials/types/{code}` now also return each type's `process_type`. Codes stored before this change (`ABS--GF`, `PA6.CF`) are matched in their standard form, and a CSV row whose material type has no letters or digits is reported instead of imported.

### Fixed

- **Filament on order is counted in grams when planning what to buy.** A purchase order line keeps its quantity in the unit it was ordered in, so 5 KG of filament on order was counted as 5 G against stock and demand in grams. The buy list then asked for filament already on order, and planning, the item demand view and the shortage checks on sales and production orders were short by the same amount. Each of them now converts what is still to arrive into the item's stock unit by the unit table: 5 KG on order is 5000 G. A line in a unit the table cannot convert to the stock unit (a BOX on an item stocked by the each) is counted as written, which is how receiving books it today.
- **The Material Types editor's field labels are readable.** The dialog used the dark style while its fields used the light one, so labels were grey on dark grey. It now uses the light style. Fields that needed explaining have a help line: strength (1 weakest to 10 strongest), density, max flow and display order. The price multiplier field is no longer shown, because nothing computes a price with it yet; a stored value is kept unchanged. The process list also offers any process already used by a material type. After a deactivate, reactivate or save, the list shows the change at once from the server's reply instead of waiting for a reload of the list, which on some installs only showed after leaving the page. The Create Material form no longer keeps a SKU typed for the previous item.
- **A Docker install on a port other than 80 no longer sends its lists to port 80.** The frontend container passed the backend the host name without the port, and the backend builds its redirects from that. A list whose address is called without its trailing slash (Team Members, Customers, Purchase Orders, Quotes and others) is answered with a redirect, and the redirect pointed at `http://localhost/...`. On an install published on port 8080, say, the list failed to load, or the browser asked whatever else answers on port 80 and sent it the sign-in cookie. The redirect now keeps the host name and port the browser used. Installs on port 80, and installs behind a proxy on the standard HTTPS port, behave as before.
- **The Docker web app calls its own address on `localhost` too.** Opened on `localhost` or `127.0.0.1`, the app ignored the `/api` proxy in its own container and called `http://localhost:8000` directly. That worked only while the backend was published on port 8000, and with two copies on one computer the page from one copy talked to whichever backend held port 8000. The frontend container now tells the app it sits behind the proxy, and the app calls the address the page was opened on, whatever the host name or port. `VITE_API_URL`, set on the frontend container or at build time, still takes precedence, and `npm run dev` still calls `http://localhost:8000`. `docker-compose.yml` publishes the same ports as before.
- **A changed `VITE_API_URL` takes effect on the next page load.** The frontend container rewrites `config.js` each time it starts, but served it with a one-year cache, so a browser that had opened the app once kept the old address until a hard refresh. The browser now checks `config.js` with the server on every page load. A browser that still holds a copy from 4.4.0 or earlier picks up the new one on a normal reload, because the page now asks for it as `/config.js?v=2`. Files under `/assets/` keep their one-year cache: their names change whenever their contents do.
- **After an update, the app no longer stops with "Failed to fetch dynamically imported module".** The frontend container served the app's entry page without a cache header, so a browser could keep using the old page after an update. That page names the old build's script files, which the update removed, and the first screen opened afterwards failed with this error until a hard refresh. The entry page is now served with `Cache-Control: no-cache`, so the browser checks it with the server on every load. A tab that was already open during the update still runs the old build, so when a screen's file is missing the app now reloads itself once onto the new build. It reloads at most once per build: if the file is still missing after that reload (a broken deploy, the server down), the normal error screen shows, so it cannot loop. Files under `/assets/` keep their one-year cache.
- **The sign-in page's "Connection Issue" message names the address it tried.** When the app calls its own address the message read "Cannot connect to API at ." and, on any host other than `localhost`, told the reader to set `VITE_API_URL` and rebuild the frontend, which a Docker install never needs. It now names the address, and gives the `VITE_API_URL` advice only for a build that is not served by the frontend container.
- **Purchase order dates no longer show a day early west of UTC.** The purchase order detail read its order, expected, shipped and received dates (date-only values such as `2026-01-15`) with `new Date(...)`, which treats them as midnight UTC, so a user in the Americas saw the day before. The Buy List's need-by and incoming-PO dates had the same fault. Both now read date-only values as local calendar dates, through a new `formatDateOnly` helper in `utils/formatting.js`. The purchase order list already did this.
- **The Buy List shows money in the company currency.** Its estimated buy values were formatted as US dollars whatever the company's currency. They now use the company currency and locale from Settings, like the rest of purchasing.
- **Migrations run when the database password contains `%`.** Alembic's config parser treats `%` as interpolation, so a `DATABASE_URL` with a percent-encoded password (`p%40ss` for `p@ss`) stopped `alembic upgrade` with an interpolation error. `migrations/env.py` now escapes `%` before handing the URL to Alembic; the engine still connects with the original URL.
- **A clear error when the license config directory cannot be created.** When the process may not create `LICENSE_CONFIG_DIR` (often a volume or bind mount owned by another user), the error now names the setting and the path, instead of a bare `PermissionError`. It is still a `PermissionError`, so existing handlers behave as before.

### Security

- **React Router 7.18.4 → 7.18.7.** `react-router` and `react-router-dom` ship in the web app. The update clears two high-severity advisories: denial of service through route-manifest path expansion during server-side rendering ([GHSA-2rq8-3rm6-2w8f](https://github.com/advisories/GHSA-2rq8-3rm6-2w8f)) and prototype pollution in the bundled turbo-stream deserializer ([GHSA-qhgm-jj2j-75wj](https://github.com/advisories/GHSA-qhgm-jj2j-75wj)). FilaOps renders in the browser only and does not use server-side rendering. Lockfile-only change within the version range `package.json` already allowed.
- **Frontend dev dependency cross-spawn 7.0.6 → 7.1.2.** Clears a critical advisory, command injection on Windows when spawning batch files ([GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)). It is a development-only dependency of the build and test tools and is not part of the production build. The same lockfile update moves the `typescript-eslint` packages 8.67.0 → 8.74.0 and their `minimatch` to 11.0.10, which clears a moderate advisory ([GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249)) in the lint toolchain.
- **Frontend dev dependency ws 8.21.3 → 8.23.1.** Clears a high-severity advisory, memory exhaustion through unbounded automatic pong replies ([GHSA-37g9-w4hg-h9qr](https://github.com/advisories/GHSA-37g9-w4hg-h9qr)). It is a development-only dependency of Storybook and the browser test runner and is not part of the production build. Lockfile-only change.
- **Backend dependency semver 3.1.0 → 3.1.3.** Clears a high-severity advisory, slow regular-expression matching on crafted version strings ([GHSA-3qgw-g8j9-rcg4](https://github.com/advisories/GHSA-3qgw-g8j9-rcg4)). FilaOps uses the package only to compare its own version with the latest release tag when checking for updates.

## [4.4.0] - 2026-11-11

### Added

- **Deactivate and reactivate an item, and an Active / Inactive / All filter on the Items list.** The item edit form has a Deactivate button (with a confirmation) that retires the item through the existing soft delete; the server still refuses an item with stock on hand or active BOMs, and the reason is shown on the form. An inactive item shows an "Inactive" banner with a Reactivate button. The Items list replaces its "Active only" checkbox with a Status filter (Active by default) kept in the URL as `?active=inactive` or `?active=all`. `GET /api/v1/items` takes a new optional `active` parameter (`true` or `false`) for an exact match; without it, `active_only` behaves as before.
- **Plan routing-only parts as production (flagged, off by default).** MRP decided make-vs-buy by `has_bom` alone, so a part whose materials live on its routing steps and that has no BOM was planned as a purchase. With `MRP_ROUTING_MAKE_BUY=true` a product is made in-house when it has a BOM **or** an active routing with real (non-cost-only) materials; `procurement_type=buy` always wins, and `make` on its own is not a trigger because the item form defaults every new item to it. The same test gates requirement-explosion recursion and sub-assembly due-date cascading. Before turning it on, audit `procurement_type` and read `GET /api/v1/mrp/planned-orders/dry-run-diff`. It lists each product that has an open planned order and whose make-or-buy answer would change under the new rule, with the reason. It compares the product's rules, not the type saved on each order, and it writes nothing. Turning the flag on does not edit existing planned orders. At the next MRP run that regenerates planned orders (the default), unfirmed ones are deleted and planned again under the new rule. Firmed ones keep their saved type and release as that type. So before that run, note which firmed orders the dry run lists and cancel them (`DELETE /api/v1/mrp/planned-orders/{id}`). MRP plans a replacement only where the run still finds a shortage inside its planning horizon, and a replacement starts unfirmed. After the run, check that each order you still need was planned again, and firm it. Off, nothing changes.
- **Releasing a planned order creates a full production order (flagged, off by default).** Releasing a production planned order from MRP made a bare order with `bom_id` only: no routing, no operations, no material reservation. A routing-only part released that way had no PRINT operation to schedule, and nothing reserved its filament. With `MRP_RELEASE_COPIES_ROUTING=true`, release goes through the same service the UI uses, so the order gets its routing, routing operations and operation materials, and its materials are reserved. That moves the reservation, and the drop in available-to-promise it causes, to the moment of release, and a BOM-only product now reserves its BOM lines at release as well; check stock levels before turning it on. Off, nothing changes.
- **Release part of a planned order.** `POST /api/v1/mrp/planned-orders/{id}/release` takes an optional `quantity`. Releasing 8 of a 9-piece plan creates an 8-piece order and leaves the planned order open (status unchanged) with the remaining 1. Zero, a negative, or more than the planned quantity is rejected with 422. The response now also reports `released_quantity` and `remaining_quantity`. Works for purchase and production planned orders and is not behind a flag; omit `quantity` and release behaves as before.
- **Count open production orders as incoming supply (flagged, off by default).** MRP netted purchase-order lines only, so a shortage that a production order was already making was planned again on every run, and `regenerate` removes only unfirmed planned orders, so the duplicates were real. With `MRP_OPEN_PO_SUPPLY=true`, MRP, supply netting (shortage checks, buy list, blocking issues) and the item demand summary all add what draft, released, scheduled and in-progress production orders still have to make (quantity ordered, minus completed, minus scrapped), dated by the order's scheduled end, else its due date, else today. Complete, short, cancelled, scrapped, on-hold and QC-hold orders count for nothing, and so do orders made for a specific sales order: their output is committed to that sale, and MRP already leaves the sale out of demand. The three places used to be separate queries; they now share one status set and date rule. In the item demand summary the production orders appear in the incoming list next to the purchase orders. Off, nothing changes. After turning it on, run MRP again: shortages that open orders already cover drop out of the planned orders.
- **Book several operations as one block.** The scheduling engine can book several operations together as one block (`schedule_operations_together`); `find_conflicts` accepts `exclude_operation_ids`. Existing callers are unchanged. It is groundwork for running one plate that serves several production orders.
- **Intake page: screens for a multi-plate mode.** The Intake page gains the screens for a third mode, for a sliced multi-plate `.gcode.3mf`: a card per plate, and a parts table where each kind of object becomes a new part or is linked to a part you already have. The Intake page needs server features that are not part of Core, so on a Core-only install it still shows its notice and nothing changes.
- **Print Batches page.** Operations → Print Batches (`/admin/print-batches`) is added: the screens for putting several production orders' print steps on one plate and booking them on one printer as one block. Like the Intake page, it needs server features that are not part of Core; on a Core-only install it shows a notice and calls nothing. The scheduling support it uses (booking several operations as one block, above) is part of Core.

### Changed

- **The scheduler board draws operations booked together as one block.** Operations booked into the same window on the same machine (for example, several orders' print steps on one plate run) used to show as stacked blocks, one per operation. Each block in `GET /api/v1/scheduling/board` now also carries a `group_key` (machine, start, end); blocks that share it are one run. The board draws them as a single block labelled with the first order and the number of others (`PO-… +2`), and its tooltip lists every member's order, product and quantity. Clicking a block with several members opens a member list; choosing a member opens the usual scheduler modal for it. A block with one operation behaves as before. Moving a whole group from the board is not part of this change. No fields were removed from the board response.
- The Intake page's mode chooser moved to its own component (no behaviour change).
- **Dependencies.** Backend: fastapi 0.142.2 to 0.162.0, sqlalchemy 2.1.3 to 2.1.6, pydantic 2.13.5 to 2.14.1, pydantic-settings 2.15.0 to 2.16.1, alembic 1.20.0 to 1.20.1, reportlab 5.0.1 to 5.1.0, cryptography 50.0.2 or newer. Frontend: react and react-dom 19.3.1, lucide-react 1.61.0.

### Fixed

- **The Docker `migrate` step no longer tells you to delete your database when the database is ahead of the code.** If you go back to an older version after upgrading without restoring your backup, the database holds a migration revision the older code does not know, and the `migrate` container stops with a `DATABASE MIGRATION MISMATCH DETECTED` banner. The banner used to say "remove the database volume and start fresh", which deletes every record. It now says what happened, prints the revision the database is on, and gives the safe options first: check out the newer version again, or restore the backup you took before upgrading (section 3 of the Rollback guide). Removing the volume is left as a last resort for a database you do not need, such as a test install, with a note that it deletes all data. The step still stops with a non-zero exit and still changes nothing by itself. The installation guide, the troubleshooting page and the README had the same advice and are corrected. **This only protects versions that contain this change.** An older version you go back to runs its own script and still prints the old banner. If you see "remove the database volume", do not do it unless the database is a test install: restore your backup instead.
- **Receiving a purchase order, and Recost, no longer rewrite a filament's standard cost per gram.** Standard cost is per purchase unit ($/KG). After a receipt, the standard cost of a purchased item is synced from its new average cost, which is per stock unit ($/G), and the per-gram figure was copied straight across: a $20.00 standard cost became $0.0200 on the first receipt. BOM cost rollups and the Items list's Std Cost column then read 1000x low for that item. The sync now scales the average back to the purchase unit, from the unrounded average so $12.67/KG does not come back as $12.70. Recost and Recost All had the same fault for a purchased item with no standard cost: they filled it in from the per-gram average or last cost unscaled. They now scale it too; an item that already has a standard cost is recosted as before. **Migration 105 (data only) repairs items already affected:** where an item's standard cost exactly equals its average cost (the value the old sync and Recost wrote; for an item with no average cost, its last cost), its purchase unit holds at least 10 stock units, and it has no active BOM or routing of its own, the standard cost is multiplied back up (0.0200 becomes 20.00; the repaired value is built from the stored 4-decimal average, so it can differ from the original by rounding). A standard cost that is only close to the average is never changed. Anything else that looks wrong is listed in the upgrade log with its SKU and the reason, and left alone for a manual check; that includes an equal standard and average cost on an item bought by a pack with no pack size recorded, which cannot be scaled. An item bought by a pack with no pack size whose two costs differ is not listed, because there is nothing to compare them by; check those items yourself. For such an item nothing changes in this release: a receipt or Recost still saves its cost per stock unit as the standard cost, and the shared cost rule reads it back unscaled (with a warning in the log), so stock is costed consistently but the standard cost is not per pack. That stays so, including for an item you have checked, until a pack size can be recorded on the item. The same migration looks at materials saved as stock G / purchase EA / factor 1000, which is what the item form creates but can also be a shop that buys 1000 g spools by the each. It changes the purchase unit to KG only where the item's own purchase orders are in KG and none are in EA, which changes no quantity or cost; the rest are listed in the upgrade log and left as they are. If a listed material is in fact bought by the KG, its purchase unit should be KG: a purchase-order line in EA cannot be received for a material stocked in grams. The item form has no purchase-unit field yet, so change it through the API (`PATCH /api/v1/items/{id}` with `purchase_uom`). After upgrading, run **Recost All** so manufactured items whose cost was rolled up from an affected material are refreshed. Recost All covers the category and item type chosen on the Items page (the search box and the status filter do not limit it), so first click All Items and set the type dropdown to All Types. It also only covers active items: an inactive manufactured item keeps its old cost until it is reactivated and Recost All is run again. One run is enough: Recost All now costs sub-assemblies before the items built from them (next entry). Average and last cost, on-hand quantities and ledger postings are not touched. **Not fixed: a material stocked by the KG, LB or OZ.** This fix covers materials stocked by the gram, which is how the material form creates them. For a material whose stock unit is KG, LB or OZ, receiving still records its costs per gram and then writes that per-gram figure as its standard cost ($20.00 a KG becomes $0.0200), and migration 105 neither repairs nor lists it when its stock and purchase unit are the same. Check the standard cost of such a material after each receipt (see KNOWN_ISSUES.md, ISSUE-007).

- **BOM costs are worked out in the right unit.** An item's standard cost is per purchase unit ($/KG, $/BOX) and its average and last cost are per stock unit ($/G, $/EA). The BOM code took whichever it found first and read it as $/KG for a material and as per stock unit for everything else, so: a BOM line of 50 G of filament that had only an average or last cost came to $0.001 instead of $1.00 (the same for a filament stocked in KG, whose average cost is also held per gram); 3 EA of a part bought by the box of 12 at $24.00 came to $72.00 instead of $6.00; and 50 G of a gram-stocked filament whose item type is not `material` came to $1,000.00 instead of $1.00. The BOM still takes standard cost first, then average, then last, whatever the item's cost method; only the units are fixed. A line written in the component's purchase unit (1 BOX) uses the item's pack size and keeps its value, and its shortage is now reported in stock units. A made component (one with its own active BOM or routing) keeps its standard cost as stored, because Recost writes that cost per unit made whatever purchase unit the item carries. **What changes on screen:** the BOM page's line table, the exploded view, the cost roll-up card and `POST /api/v1/admin/bom/{id}/recalculate` show the corrected unit and line costs straight away; in the BOM API, `component_cost`, `unit_cost`, `line_cost` and the totals change for those components, `component_cost_unit` now always names the unit the cost is in (the line table shows that unit; it used to guess `/KG` from the size of the number), and each exploded row gains `unit` and `unit_cost_unit`. Figures that are stored change only when they are next recalculated: a BOM's stored total (BOM list, BOM header, the production-order form) and a made item's standard cost. **After upgrading, run Recost All** (category filter cleared, item type All) to refresh them. Not changed: a component whose standard cost was already in the unit the BOM assumed (parts bought and stocked by the each, filament with a standard cost per KG); a part bought by a pack with no pack size recorded, which is still costed at its standard cost unconverted, with a warning in the log; a material's standard cost, which is still read as $/KG whatever its purchase unit, so a material bought by the LB or OZ is not converted; and a material stocked by the each that has a standard cost. A material stocked by the each that has only an average or last cost now gets the right line cost, but its unit cost is shown 1000 times too high, labelled /KG.

- **Recost All costs sub-assemblies before the items built from them.** It costed items in whatever order the database returned them, and an assembly is priced from the stored standard cost of its direct components, so an assembly costed before its sub-assembly kept the sub-assembly's old cost until a second run (a third for three levels). Recost All now works out which items are built from which, from the same rows costing reads (the lines of the item's BOM, and the per-unit materials on the active operations of its routing where the routing prices the material at its standard cost; a BOM line whose component the routing prices at an average or last cost is left out, because costing takes that line back out), and costs components first, so one run settles every level. Items built from themselves, directly or through other items, cannot be put in order: each is still costed once, they are named in a warning in the server log, and the `POST /api/v1/items/recost-all` response lists them in a new `circular_skus` field. Where an item has more than one active BOM or routing, Recost and Recost All now always cost the one with the highest version, then the newest; it used to be whichever the database returned first for a BOM or for routings with the same version. Not changed: a sub-assembly that is inactive, or outside the category or item type the Items list is filtered to, is not recosted, so its parent is costed from the sub-assembly's stored cost; and a routing prices a component by its cost method, so there a sub-assembly that has an average or last cost is priced at that cost, not at its recosted standard cost.

- **Filament costs are read one way everywhere (several were 1000x off).** A filament's standard cost is per purchase unit ($/KG) and its average and last cost are per stock unit ($/G), but several places read those columns directly and got the unit wrong. Which were wrong depended on whether the item had been received yet. Never received (standard cost only): a cycle count or reconciliation count posted a 100 g shortage of $20/KG filament as $2,000 instead of $2.00, the cycle-count screen previewed the same figure, and `GET /api/v1/admin/accounting/inventory-by-account` valued 5,000 g at $100,000 instead of $100 (and valued items with only an average cost at $0). Received (average cost per gram): routing material cost and the fulfillment queue's material consumption divided the per-gram cost by 1000 again, so 50 g cost $0.001 instead of $1.00. Releasing a planned purchase from MRP wrote the gram quantity on the PO line at the per-KG price (5,000 g became a $100,000 line); it now writes the line in the purchase unit (5 KG at $20) and records that unit. An item bought by the pack (a box of 12) is still ordered in its stock unit, at the per-stock-unit cost, because receiving does not apply pack sizes yet. All of these, plus the MRP and buy-list cost estimates and the packaging and finished-good cost at shipment (which read a `Product.cost` attribute that does not exist), now use one rule in the new `app/services/cost_basis.py`; `get_effective_cost_per_inventory_unit` delegates to it. Same-class units always use the physical conversion (1 KG = 1000 G) even when `purchase_factor` says otherwise, pack purchases (BOX of 12) use `purchase_factor`, and `pcs` is treated as `EA`. **Behaviour change:** a count variance is now valued by the item's cost method (average cost for average-cost items), the same cost consumption and shipment use; it used to take standard cost first. This fix changes no data, and postings already in the ledger are not touched.

- **Deleting a BOM (or any 204 response) no longer shows a false error.** The frontend API client called `res.json()` on any response with a JSON content-type, which throws on an empty body. `DELETE /api/v1/admin/bom/{id}` answers `204 No Content`, so the BOM was deleted but the page showed "Failed to delete BOM: Unexpected end of JSON input" and did not refresh. The client now returns `null` for 204/205 and for any empty successful body, in both `lib/apiClient.js` and `api/axios.js`. Non-empty responses behave as before; an error response with an empty body now reports `HTTP <status>` instead of a stream-already-read TypeError.

- **A machine lane's utilisation counts overlapping bookings once.** The scheduler board added up each operation's booked hours, so three operations sharing one 60-minute window made the lane read 180 minutes busy and could push it past 100%. Utilisation is now the time actually covered, with overlaps counted once and clipped to the window: those three operations are 60 minutes. Lanes whose bookings never overlap read the same as before.
- **Splitting a production order no longer over-consumes material.** Splitting an order (say 10 units into 8 + 2) moved 2 units to the child but left the parent's operations planned for all 10: the same minutes, the same filament, and the same reservations. Completing the parent then consumed material for 10 units on top of the child's 2. The parent's operations that have not started are now recomputed for the remaining quantity (planned run minutes and each material's required quantity, by the same rule used when the order was created) and the excess reservation is released to the ledger. Operations already queued or running keep their numbers.
- **A failed plate now posts its scrap.** Completing an operation with more scrapped than good units, such as 0 good and 8 scrapped after a whole plate failed, recorded the counts on the order but posted no scrap records and no scrap journal entry (DR 5020 Scrap / CR 1210 WIP). The scrap limit was worked out after the operation had already been marked complete, so it was capped at the number of good units, and the error that followed was logged and dropped. Scrap is now posted before the operation is completed. If it cannot be posted, for example because the scrap reason is unknown or inactive, the completion is refused with the reason and nothing is changed, instead of completing without the scrap. Completions with more good units than scrapped (6 good, 2 scrapped) post exactly what they did before.
- **Close an order that made nothing as scrapped.** A production order whose only operation produced nothing ends up short with zero completed. Accept-short refuses an order with nothing to receive, so the only way to clear it was to cancel and remake it. `POST /api/v1/production-orders/{id}/close-scrapped` now closes it as `scrapped`: the order keeps its sales-order link, no finished goods are received, what it still reserves is released, and the filament it consumed is posted so work in progress (1210) ends at zero, with any difference going to 5200 as it does for a completed order. It applies only to a short order with nothing completed and some scrap recorded; an order with good units is still accepted short, and one with nothing scrapped is cancelled. `scrapped` now also appears in `GET /api/v1/production-orders/status-transitions` (short can move to it; it is final), scrapped orders no longer count as active, due today or overdue in the production queue and the schedule summary, and a sales order whose production order was scrapped can be closed short (a scrapped order no longer holds it open). There is no button for it in the app yet, so for now it is an API call.
- **Fractional production-order quantities are sized exactly.** A production order's quantity can have decimals (the field holds four places and the API accepts them), but its materials were sized from the quantity cut down to a whole number: a 1.5-piece order planned and reserved filament for 1 piece, and splitting a 3.5-piece order by 1 left the parent with 2 pieces instead of 2.5. Material requirements and reservations are now sized from the exact quantity when an order is created (from the API or from a sales order) and when it is split, for both the parent and the new order. Sizing also now uses exact decimal arithmetic instead of floating point, which could round a counted unit up by one: 5 EA per piece for 10 pieces at 10% scrap is exactly 55 EA, and was reserved as 56. **This changes the material requirement and reservation of production orders created or split from now on, with or without any flag.** Whole quantities come out the same except where floating point had overshot a counted unit, and fractional quantities now need more material than before. Existing orders keep the requirements they were created with. A production-order quantity, or a split quantity, with more than four decimal places is now refused with a 400 instead of being stored rounded (0.00001 became 0 while its materials were still sized for 0.00001).
- **Editing one operation of a co-booked block no longer sees its block-mates as conflicts.** Operations booked together as one plate run (`schedule_operations_together`) share one machine and one window. Re-saving one of them, in the scheduler modal or through `POST /api/v1/production-orders/{id}/operations/{op_id}/reschedule`, reported the others as conflicts. The server now works out the block itself from the operation's stored window (operations on the same machine with the same start and end that are not complete, skipped or cancelled); no list of ids is ever taken from the request. Saving the block's own window succeeds and changes nothing. Moving one member to another window or machine moves only that member: the others stay where they are and it leaves the block. A window that overlaps the block only partly is still a conflict with the others, and an unrelated operation always is. The modal works in whole minutes, so a request counts as the block's own window when the machine matches and the start and end are each within a minute of it, and the block's exact times are kept. `GET /api/v1/scheduling/resource-conflicts` takes an optional `operation_id` (the operation being edited) so the modal's live check agrees with the save. Two related fixes for every scheduled operation, not just blocks: that live check no longer reports the operation being edited as conflicting with its own current slot, and the modal no longer replaces a scheduled operation's saved end time with its start plus the operation's own planned minutes. Nothing in Core books a block yet, so ordinary single operations otherwise behave as before.
- **The Items list stays on the page you move to.** Clicking Next on the Items table loaded page 2 and then, about a third of a second later, jumped back to page 1, so with more than 50 items (one page at the default size) nothing past the first page could be read. Next and Previous now stay on the page you chose. Search now waits for a pause in typing before it asks the server, and goes back to page 1 when the term changes; it used to ask on every keystroke and then ask again. Changing the category, item type, status, Show variants or the page size still goes back to page 1, and the first load no longer asks for the page twice. Not changed here: Cards view has no page controls, and the Needs Reorder card only looks at the rows on the current page.
- **Saving an item no longer clears its weight and dimensions.** The item edit form was built from the Items list, and the list does not carry weight, length, width or height. The form showed those four fields empty and sent them as blank on every save, so editing anything on an item (its cost, say) erased the weight and dimensions stored on it. A packaging item, which requires all four, had to have them typed in again on every edit. The form now loads the full item when it opens and shows "Loading item…" until it arrives; if the item cannot be loaded it says so and offers Try again, and there is nothing to save until it loads. Opening an item and saving it without touching those fields leaves them as they were, and clearing one on purpose still clears it. The same form also showed a stocked material's reorder point in grams (the list reports it as 1000 times the stored kilograms) and saved that figure back, so each save multiplied it by 1000; it now shows and saves the stored value. **Nothing is restored for you:** weight and dimensions already erased this way stay empty until you enter them again (or restore them from a backup), and a stocked material whose reorder point has been saved through the form may need its reorder point checked. This affects every released version that has the item edit form, 4.3.2 included.

### Security

- **Frontend dev dependencies undici 8.11.2 → 8.12.3 and zod 4.3.6 → 4.6.7.** Clears two high-severity advisories in the test toolchain: undici's EventSource parser memory exhaustion ([GHSA-4qv8-2p9j-2685](https://github.com/advisories/GHSA-4qv8-2p9j-2685)) and Subresource Integrity bypass ([GHSA-f72v-6w45-q472](https://github.com/advisories/GHSA-f72v-6w45-q472)), and zod's memory exhaustion on oversized collections ([GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5)). Both are development-only (undici via jsdom, zod via the dev toolchain); lockfile-only change, nothing ships in the production build.
- **Storybook packages 10.6.1 → 10.6.3.** `storybook` and the `@storybook/*` packages it ships with move together to 10.6.3 to pick up the fix for missing origin validation in the Storybook preview ([GHSA-f2ph-cmg5-wxc8](https://github.com/advisories/GHSA-f2ph-cmg5-wxc8)). They are development dependencies for the component workbench and are not part of the production build.

### Upgrade notes

- **Back up first,** just before you upgrade and while nobody is using FilaOps. This release has a database migration that changes cost data and has no downgrade. Follow [step 1 of Upgrading FilaOps](docs/UPGRADE.md#1-back-up): the dump is written inside the database container and copied out, so the file does not depend on your shell (PowerShell, Command Prompt, or a Linux or macOS shell; not Git Bash on Windows). Do not send `pg_dump` output to a file with `>` in Windows PowerShell: version 5.1 writes a file that cannot be restored. Before you upgrade, check that the last few lines of the file include `PostgreSQL database dump complete`.
- **Docker, coming from 4.3.1 or older: copy your product images onto the uploads volume before upgrading,** or they are lost. See [Upgrading FilaOps](docs/UPGRADE.md#2-docker-copy-product-images-onto-the-volume).
- **One database migration (105, data only).** It does two things. First, it repairs standard costs that a purchase-order receipt or Recost had written per gram instead of per purchase unit: a standard cost is multiplied back up (0.0200 becomes 20.00) only when it exactly equals the item's average cost (or its last cost, for an item with no average cost), the purchase unit holds at least 10 stock units, and the item has no active BOM or routing. Second, for a material saved as stock G / purchase EA / factor 1000, it changes the purchase unit to KG where that item's own purchase orders are in KG and none are in EA; no quantity or cost changes. Anything else that looks wrong is left alone and listed. Straight after upgrading, read its report: the lines containing `105:` in `docker compose logs migrate` (manual install: in the output of `alembic upgrade head`). Lines marked `WARNI` are items left for you to check. Average and last cost, on-hand quantities and ledger postings are not touched. `alembic downgrade` does not undo this migration; to go back, restore the backup.
- **Then run Recost All.** Correct any item the migration listed first. For a listed item that has an active BOM or routing, correct what it is costed from (its components' costs and quantities, and its routing's times and rates), not its own standard cost: Recost All replaces that with the cost worked out from its BOM and routing (an item whose cost works out to zero is skipped and keeps its old figure). Then, on the Items page, click All Items in the category list, set the type dropdown to All Types, click Recost All and confirm. The search box and the status filter do not limit what it covers. A made item's standard cost and the stored total of the BOM it is costed from only change when they are recalculated, so until you do this they show the old figures. One run settles every level of sub-assembly. Inactive items are skipped, and items built from themselves are named in the server log. If you correct a component's cost later, run it again.
- **Count variances are valued differently.** A cycle-count or reconciliation variance is now valued by the item's cost method (average cost for average-cost items), the same cost consumption and shipment use. It used to take standard cost first.
- **BOM figures can change.** The BOM page, the exploded view and the cost roll-up now show corrected unit and line costs for filament that has only an average or last cost (up 1000x) and, where the component has a standard cost, for parts bought by a pack with a pack size recorded (down by the pack size) and gram-stocked items bought by the KG that are not materials (down 1000x). A filament whose standard cost the migration repairs also reads 1000x higher there.
- **Production orders behave differently in three ways, with no setting.** An order quantity with more than four decimals is refused. Completing an operation is refused, with nothing changed, if its scrap cannot be posted, for example when the scrap reason is unknown or inactive. Materials are sized from the exact order quantity, so orders created or split from now on can require and reserve slightly more or less than before.
- **The new MRP behaviours are off by default.** `MRP_ROUTING_MAKE_BUY`, `MRP_OPEN_PO_SUPPLY` and `MRP_RELEASE_COPIES_ROUTING` change planning only when you turn them on. Manual install: set them in `backend/.env` and restart the backend. Docker: `docker-compose.yml` passes a fixed list of settings to the backend, so add them under the backend service's `environment` in a `docker-compose.override.yml` (for example `MRP_OPEN_PO_SUPPLY: "true"`) and run `docker compose up -d`.
- **Upgrading:** check out `v4.4.0` and rebuild (`docker compose up -d --build`).
- **Coming from 4.1.x or older?** Read [Upgrading FilaOps](docs/UPGRADE.md) first: it starts with the settings 4.2.0 needs, then upgrades straight to 4.4.0.

## [4.3.2] - 2026-10-19

### Fixed

- **Product images survive upgrades.** Uploaded product images were saved inside the backend container (`/app/static/uploads/products`) instead of on the uploads volume, so recreating the container (every Docker upgrade) deleted them. They are now saved to `/app/uploads/products` on the volume. Image links don't change, and images saved before this fix still show for as long as their files exist. In Docker, images uploaded before the last container recreate are already gone and need uploading again.
- **License page with an active license.** It now says the license is active instead of asking for a key and linking to the license site, drops a "Restart Core" banner that never went away, and shows an unknown activation date as "—" instead of Dec 31, 1969. A license cache written without an activation time (as license validation writes it) made the API report 1 January 1970.

### Upgrade notes

- **Docker: copy product images onto the volume before upgrading.** While the old version is still running: `docker compose exec backend sh -c 'set -eu; src=/app/static/uploads/products; dst=/app/uploads/products; mkdir -p "$dst"; if [ -d "$src" ]; then cp -a "$src/." "$dst/"; fi; ls "$dst" | wc -l'`. It prints how many images are now on the volume, including any already there; if it prints an error, don't upgrade until it succeeds. See [Upgrading FilaOps](docs/UPGRADE.md#2-docker-copy-product-images-onto-the-volume).
- **No database migrations.** From 4.3.1, check out `v4.3.2` and rebuild (`docker compose up -d --build`).
- **Coming from 4.1.x or older?** Read [Upgrading FilaOps](docs/UPGRADE.md) first: it starts with the settings 4.2.0 needs, then upgrades straight to 4.3.2.

## [4.3.1] - 2026-10-14

### Changed

- **No staff account limit.** Installs without a licence can add and reactivate as many staff (admin and operator) accounts as they need. 4.2.0 and 4.3.0 allowed one: the Team Members page showed a seat banner, disabled **Add User**, and the API refused a second staff account with 403. Customer accounts were never counted.

### Upgrade notes

- **No database migrations.** From 4.3.0, check out `v4.3.1` and rebuild (`docker compose up -d --build`).
- **Coming from 4.1.x or older?** Read [Upgrading FilaOps](docs/UPGRADE.md) first: it starts with the settings 4.2.0 needs, then upgrades straight to 4.3.1.

## [4.3.0] - 2026-10-14

### Added

- **Serial number prefix setting.** Admins can set the prefix for new serial numbers in **Admin > Settings > Serial Numbers** (letters, digits and dashes; a trailing dash is added). New installs use `SN-`, giving serials like `SN-20261013-0001`. Before, every serial started with `BLB-`.
- **Onboarding asks for a customer contact email.** Step 1 of the setup wizard has a new optional field, "Customer Contact Email": the address customers are told to contact in emails. Left blank, the new admin's email is used. It is saved to Company Settings.

### Changed

- **Customer emails use the business name and email from Company Settings.** Password reset emails (approved, denied, changed) now take the shop name and contact address from **Admin > Settings > Company Information**. They fall back to `BUSINESS_NAME`, `BUSINESS_EMAIL` and `SMTP_FROM_NAME` in `.env`, then to "FilaOps" and "contact your administrator". Before, they used the `.env` values or their shipped placeholders (`Your Company Name`, `info@yourcompany.com`), and three of them ended with a hard-coded "BLB3D Printing" footer.
- **The shop's own logo in the sidebar and on the login page.** An uploaded company logo now replaces the FilaOps wordmark at the top of the sidebar, with a small "Powered by FilaOps" line at the bottom. The login page shows the shop's logo above the FilaOps logo. With no logo uploaded, FilaOps shows as before. Before, the login page always showed the BLB3D logo, and an uploaded logo was squeezed to zero width in the sidebar.
- **AI settings: the Claude model list comes from Anthropic.** The model dropdown now lists the models your saved API key can use (Anthropic's Models API, cached for 10 minutes; admins only) instead of three hard-coded models. If Anthropic can't be reached, a short built-in list of current models is shown with the reason. The per-document cost estimates are gone; the page links to Anthropic's pricing instead.
- **AI settings: Test Connection checks the selected model.** It now sends a one-token request to Anthropic with the model picked on the page, so a rejected key or a retired or mistyped model ID is reported at setup time. Before, it only checked that the key started with `sk-`.
- **New default Claude model: `claude-sonnet-5-5`.** The settings page and the API now use the same default. The page's built-in default and its "Haiku 3.5" option used `claude-haiku-3-5-20241022`, which was never a valid model ID; the API defaulted to `claude-sonnet-4-20250514`, which Anthropic has deprecated.

### Upgrade notes

- **Upgrading from 4.1.x or older?** Read [docs/UPGRADE-4.2.0.md](docs/UPGRADE-4.2.0.md) first. 4.3.0 includes 4.2.0's security fixes and its required configuration changes.
- **Check Company Settings before customers get email.** The shop name and email in **Admin > Settings > Company Information** now win over `BUSINESS_NAME`, `BUSINESS_EMAIL` and `SMTP_FROM_NAME` in `.env`. If they are filled in, customer emails will use them.
- **Serial numbering carries on unchanged.** The upgrade runs database migration 104. An install that already has serials starting with `BLB-` keeps `BLB-` as its prefix, so the next serial follows on from the last one; every other install gets `SN-`. Existing serial numbers are never renamed. Changing the prefix later affects new serials only.
- **Saved Claude models are not changed.** Check the model in **Admin > Integrations > AI Assistant** after upgrading. If someone picked "Haiku 3.5", the install has `claude-haiku-3-5-20241022` stored, which Anthropic does not recognise; installs that never picked a model have `claude-sonnet-4-20250514`, which is deprecated. A saved model Anthropic no longer lists stays selected and is marked "not listed by Anthropic (may be retired)"; pick a listed model, use Test Connection and save.
- **Docker: re-enter the AI API key once if it shows as not set after upgrading.** The backend's instance ID (`install_uuid`, under `/var/lib/filaops/config`) now lives in a named volume, `filaops_config`. Before this release it was lost whenever the backend container was recreated, including by `docker compose up -d --build`, and stored secrets encrypted with it could no longer be read. The upgrade cannot bring back an ID that is already gone: the container keeps whatever ID it has when the volume is first attached. If **Admin > Integrations > AI Assistant** shows no key afterwards, enter it again; from then on it survives upgrades. If you already mount your own volume or directory at `/var/lib/filaops/config` in an override file, yours still takes precedence (`docker compose config` shows the result).
- **Back up the `filaops_config` volume with the database.** A database restored without it cannot decrypt stored secrets. `docker compose down -v` now deletes this volume as well as the database volume.
- **Docker: the backend now runs as `appuser`, not root.** The image always meant to, but the entrypoint never switched user. At startup it gives `appuser` the files in `/app/uploads` (on a Linux host, the owner of files in `./uploads` changes to uid 100) and the config directory. If one of them cannot be made writable, it logs a warning and keeps running as root. `docker compose exec` still opens a root shell; `docker compose run backend <command>` now runs as `appuser`.

### Fixed

- **Docker: stored secrets survive recreating the backend container.** `docker-compose.yml` mounts the `filaops_config` volume at `/var/lib/filaops/config`, and a test checks that every shipped compose file that runs the backend persists that directory.
- **Docker: the backend no longer runs as root.** The entrypoint installs plugins as root, then runs migrations and the API server as `appuser`. A test checks that every command the entrypoint runs goes through that switch.
- **Onboarding saves the company name again.** Since #513 the setup wizard silently failed to save the company name (a broken import inside a `try`), so every fresh install started with an empty Company Settings name.
- **Mobile navigation button no longer covers the open menu.** The floating "Open navigation menu" button is hidden while the mobile drawer is open; the drawer has its own close button.

## [4.2.0] - 2026-10-12

### Upgrade notes

This is a security release; every install should upgrade. **Read [docs/UPGRADE-4.2.0.md](docs/UPGRADE-4.2.0.md) before upgrading.** In short:

- **Set a real `SECRET_KEY`.** Production refuses to start with an empty, placeholder or published example key. Other environments start with a temporary random key that signs everyone out on every restart. Setting or changing the key signs everyone out once.
- **Customer self-registration and public quote intake are off by default.** `ENABLE_PUBLIC_QUOTER=true` turns them on; set it only if you need them. Before 4.2.0 self-registration was always on.
- **Customer accounts can only use their own quotes and account.** Scripts or integrations that sign in as a customer account need a staff account.
- **Set `ADMIN_APPROVAL_EMAIL` to a real address if you send email.** Email counts as off until it is set. Docker installs now pass the SMTP settings through to the backend.
- **Password reset always waits for an administrator.** Reset links issued earlier without an administrator's approval no longer work.
- **Scrap reasons and AI (Ollama) settings are admin-only.**
- **The database is published on `127.0.0.1` only (Docker).** Other machines can no longer reach port 5432. If your install still uses the default `DB_PASSWORD`, set a real one; the guide explains how to change it on an existing install and what to do if another machine needs the database.
- **Without a licence, FilaOps allows one staff account.** Existing installs keep all their current users but can't add or reactivate staff. Customer accounts don't count.
- **Order, shipping and invoice steps are enforced by the server.** An order is marked shipped only by the Ship action, once it is ready to ship; it is cancelled only by the Cancel action; and its production is released only after billing has started (a payment recorded or an invoice sent). An invoice's status can only go from draft to sent directly; voiding uses the new Void action. Scripts that set these statuses directly now get an error.
- **A manual inventory adjustment adds or removes the quantity you enter** (`+5` adds five, `-5` removes five) instead of setting the on-hand quantity. Use Reconciliation to set an exact count.
- **Accounting figures may change.** Reports count posted journal entries only, COGS comes from the general ledger, and completing production now posts to the ledger. Production completed before 4.2.0 has no ledger entries; `backend/scripts/backfill_production_completion_gl.py` can add them (dry run by default; read its `--help` first).
- **Manual (non-Docker) installs need Node.js 24 or newer** to build the frontend.
- **This release runs database migrations (093 to 102).** Back up first; rolling back means restoring that backup. The upgrade stops if two sales orders share the same imported order ID; the guide shows how to check for that before you start.

### Added

- **Item Quality Plans (#784).** New per-product inspection plans: `quality_plans` + `quality_plan_characteristics` (migration 097) with CRUD at `/api/v1/quality-plans` (list / create / get / patch / deactivate). A plan defines which characteristics to measure (nominal + LSL/USL + unit + minor/major/critical severity), each optionally pinned to a routing operation; a plan with no `product_id` is a reusable template. Each characteristic also carries an optional stable `code` (migration 098), unique within a plan — the rename-/edit-proof key that future SPC series will key on. A later PR seeds the QC measurement form from a product's active plan.
- **Quality Plans UI (#784).** New **Admin → Quality → Quality Plans** page lists plans and opens an editor to create/edit a plan: scope (product vs reusable template, with a server-backed product typeahead), header fields (code/name/version/revision/effective date/notes/active), and a characteristic grid (code, characteristic, nominal, LSL/USL, unit, severity). Characteristic `code` is auto-derived from the name (rename-proof) and overridable; lower>upper and duplicate-code are caught client-side before submit. A banner notes that plans drive the inspection form only in **Full** quality mode.
- **Attribute (Pass/Fail) characteristics (#784).** Quality-plan characteristics now have a `characteristic_type` (`variable` | `attribute`, migration 099, default `variable`). **Variable** characteristics are measured against nominal + spec limits (today's behavior, unchanged); **attribute** characteristics are Go/No-Go with no limits and an optional `acceptance_criteria` describing what counts as a pass. The plan editor adds a per-row **Type** selector that swaps the numeric spec-limit cells for an acceptance-criteria field; the API rejects spec limits on attribute characteristics.
- **Configurable QC inspection gate (#784).** A new `quality_gate_action` setting (`off` | `warn` | `block`, default `warn`) governs what happens when a **pass** is recorded in **Full** mode against an incomplete or out-of-spec inspection: `off` records as-is, `warn` records and returns a non-blocking warning, `block` rejects the pass (the inspector must complete it or record fail/conditional). Conformance is derived **server-side** — variable characteristics from `measured_value` vs spec limits, attribute from the recorded pass/fail — so a client can't claim a pass it didn't earn; completeness = every active-plan characteristic measured. Exposed via the policy read-model (`GET /quality/policy` now returns `gate_action`); the legacy boolean `quality_gate_close` is honored as a back-compat fallback (`true` → `block`). Basic/Off mode never gates. No migration — the gate is a `system_settings` value.
- **Inspection gate UI (#784).** **Settings → Quality (QC)** replaces the old boolean "Block close" toggle with a 3-level **Inspection Gate** radio selector (`Off` / `Warn` / `Block`), reading the resolved `gate_action` from the policy endpoint and writing `quality_gate_action`. The selector is disabled when the mode is not Full. The QC Inspection modal now surfaces server-side gate warnings (from `warn` mode) as toast notifications after a successful inspection.
- **Plan-driven QC inspection (#784).** In **Full** quality mode, the QC Inspection modal now seeds its measurement grid from the product's active quality plan (`GET /quality-plans/active`): each variable characteristic becomes a locked-spec row (nominal/LSL/USL/unit read-only from the plan; the inspector enters only the measured value), and each **attribute** characteristic becomes a **Pass/Fail** toggle with its acceptance criteria. Recorded measurements carry the `quality_plan_characteristic_id` link, the stable code, and (for attribute rows) `conforms`. Basic/Off mode is unchanged — the grid stays empty and fully manual. Closes the loop from plan authoring to inspection.
- **QC measurement ↔ plan-characteristic link (#784).** `qc_inspection_measurements` gains `quality_plan_characteristic_id` (FK → `quality_plan_characteristics`, **ON DELETE SET NULL**, migration 100), a denormalized `characteristic_code` (so `(product_id, code)` SPC series survive a plan edit/delete), and `conforms` (per-row pass/fail for attribute characteristics; `NULL` for variable rows, whose conformance is computed from value vs limits). The QC inspection API accepts and round-trips all three. New `GET /api/v1/quality-plans/active?product_id=` returns a product's single active plan (or `null`) — the seed source for the plan-driven inspection form (see above).
- **Selectable QC rigor — the quality "dial" (#784).** A new company-wide `quality_mode` system setting (`off` | `basic` | `full`, default `basic`) plus `quality_gate_action` (`off` | `warn` | `block`), exposed via `GET /api/v1/quality/policy`. The endpoint returns the resolved policy (the raw `mode` plus the derived `surfaces_enabled` / `plan_driven` / `gates_close` the UI keys off) so shops that don't do formal QC see nothing, while regulated shops can opt into plan-driven inspection. Default `basic` keeps existing behavior byte-for-byte; later PRs layer plan-driven inspection and gating behind `full`. A missing or corrupt setting falls back to `basic` — the dial fails safe. The dial is configurable from **Settings → Quality (QC)** (mode selector + a 3-level inspection gate selector).
- **QC inspection capture UI (#784).** The QC Inspection modal now records the full inspection in one step: result (pass / fail / **waive** / conditional), partial pass/fail quantities, a **defect-reason** picker (shown for non-pass results), the **operation** inspected, and an **SPC measurement grid** (characteristic / nominal / LSL / USL / measured / unit) with a live in/out-of-spec indicator — surfacing the measurements, defect-taxonomy, waive, and operation-target backends behind one form.
- **QC inspection photo UI (#784).** After recording an inspection, the modal offers an optional **photo step**: upload, thumbnail grid, and delete for that inspection (`QCInspectionPhotos`), wired to the photo endpoints. Thumbnails are fetched with credentials so the auth-gated images render in dev and behind the prod proxy alike.
- **QC grouping keys (#784).** Each `qc_inspections` row now denormalizes `printer_id` / `work_center_id` / `operator_id` (migration 096), copied from the inspected operation at record time. Upcoming grouped metrics (by printer / work-center / operator) read these directly, so order-level inspections with no operation group as "unassigned" instead of being silently dropped from the aggregate.
- **Operation-targeted QC inspections (#784).** `POST /api/v1/production-orders/{id}/qc` now accepts an optional `operation_id` to record the inspection against a specific routing operation (validated to belong to the order) — supporting routings with more than one inspection step. Without it, the inspection still attributes to the first QC-coded operation (`ilike '%QC%'`) as before. The inspection history already surfaces `production_operation_id`.
- **QC inspection photos (#784).** Attach defect/evidence images to a QC inspection: `POST`/`GET /api/v1/production-orders/qc-inspections/{inspection_id}/photos`, `GET .../{photo_id}/download`, `PATCH .../{photo_id}` (caption), and `DELETE .../{photo_id}`. Images only (jpg/jpeg/png/webp/gif/heic/heif), 25 MB cap, stored in a dedicated `uploads/qc_photos` directory (override `UPLOAD_QC_PHOTOS_DIR`). The surface respects the QC dial — every route 403s when `quality_mode=off`.
- **QC inspection measurements (#784).** `POST /api/v1/production-orders/{id}/qc` accepts a `measurements` list (characteristic, nominal, lower/upper limit, measured value, unit) stored as exact `Numeric` (SPC-ready). The inspection history returns each measurement with a computed `is_within_spec` (true/false vs the limits, or null when no value or no limits are defined).
- **QC defect taxonomy + waive attribution (#784).** New configurable defect reasons (`GET/POST /api/v1/production-orders/defect-reasons`, `/all`, `PATCH /{id}`) with free-form category and a `minor|major|critical` severity. Recording a QC inspection (`POST /production-orders/{id}/qc`) now accepts a `defect_reason_id` and, on a `waived` result, attributes the waive to the operator (`waiver_user_id`); the inspection history exposes the defect reason and waiver.
- **Invoice void (#894).** `POST /api/v1/invoices/{invoice_id}/void` with a required reason voids an invoice and posts a reversing journal entry that mirrors the original one. An invoice with payments must have them voided or refunded first. The void is recorded on the invoice (who, when, why; migration 102). (#912, #919)
- **Operation types (#876).** Routing operations now carry a type from a catalog (print, assembly, quality control, pack and ship, and others; migration 101), and material consumption follows the type instead of the free-text operation code. The routing editor asks for the type first and shows it as a badge on every operation. Admins can review existing operations with `GET /api/v1/admin/operation-types/audit` and type them with a classifier that previews first; nothing is reclassified automatically. (#898, #900, #901, #905, #906)
- **Ledger health and backfill (#880).** A GL-health count shows completed production with no ledger entry, and `backend/scripts/backfill_production_completion_gl.py` posts the missing entries: dry run by default, `--apply` only with a recent backup, and `--rollback` to undo. (#892)
- **Command Center next actions (#808).** Command Center shows each order's next actions in lanes, and the sales and purchase order lists return the `can_*` / `is_*` flags the screens use. (#810, #811, #812, #813, #814)
- **Operation-level scrap.** The Scrap button on an operation and its preview of what the scrap affects now work; both routes were missing. (#868)
- **Printer catalog refresh.** 28 printer models with checked bed size, enclosure, chamber and nozzle details; discontinued models are marked as such. (#908)
- **Workbench look.** New design tokens and a petrol accent colour; the Production, Shipping and order detail screens use them. (#847, #854, #870, #991, #992, #1007)

### Changed

- **Quality metrics — true first-pass yield (#784).** `GET /api/v1/quality/metrics` now derives `first_pass_yield`, `passed`, `failed`, and `total_inspections` from each order's **first `qc_inspections` row** instead of the `ProductionOrder.qc_status` cache. The cache is last-write-wins, so an order that failed initial inspection and was later re-inspected or waived to "passed" previously counted as a first-pass success and inflated the yield. **Expect FPY to move** (typically downward) where re-inspections occur — this is the corrected value, not a regression. Orders inspected before inspection rows were recorded are not counted in the metric.
- **Role refusals use the shared checks.** Most routes that checked the admin or staff role inside the handler now use the shared dependencies. A refused caller gets 403 `Admin access required` or `Staff access required`, and gets it before the request body is validated (some routes answered 422 first). Operators keep the access they had, except for scrap-reason changes (see **Upgrade notes**). On the sales-order routes that still means only the orders an operator owns; admins reach every order, as before.
- **Customer quote acceptance refuses amounts a quote cannot store.** `POST /api/v1/quotes/portal/{quote_id}/accept` answers 422 when `shipping_cost` or `adjusted_unit_price` is finer than a cent or above 99,999,999.99, and when subtotal + tax + shipping would be above 99,999,999.99. These requests used to fail with a 500.
- **Approving a quote clears its review reason.** Setting a quote to `approved` (`PATCH /api/v1/quotes/{quote_id}/status`) now clears `requires_review_reason` (for example customer notes or a colour choice that needs review), because the approval is the review. The cleared reason is written to the log. Other status changes keep it.
- **Putting a quote back to pending holds it for staff.** Setting a quote to `pending` now also marks it as manually approved (`approval_method` becomes `manual`), so a customer accepting it again doesn't re-approve it on their own; it stays pending until staff approve it.
- **A status change adds its note instead of replacing the admin notes.** An `admin_notes` value sent with `PATCH /api/v1/quotes/{quote_id}/status` is added on a new line after the existing notes, so it can't erase what is already there. If the notes would go over 1,000 characters, the request is refused with 400 and nothing changes. Editing a quote still replaces its notes.
- **`ENVIRONMENT` is read the same way everywhere.** Every production check now ignores case and surrounding spaces. `ENVIRONMENT=Production` or `production ` already refused a placeholder `SECRET_KEY`; it now also turns off the API docs (`/docs`, `/redoc`, `/openapi.json`), sends the HSTS header and keeps the test endpoints off, as `ENVIRONMENT=production` does.
- **Shipping goes through the Ship action.** A general status change can no longer set an order to `shipped`; `POST /api/v1/sales-orders/{order_id}/ship` is the only way, so stock and COGS are always recorded. Only orders that are ready to ship can ship; the ship step checks stock before changing anything, records the shipped quantity on each line, and refuses a second, concurrent ship. Marking an order shipped with an outside label, and consolidated shipments, now relieve stock and post to the ledger for every order. (#838, #840, #841, #843, #893)
- **Cancelling goes through the Cancel action.** A status change to `cancelled` is refused; the Cancel action records when and why and releases linked production orders and reservations. (#874)
- **Production release needs billing.** Releasing production for an order answers 400 until a payment is recorded or an invoice is sent. Net-terms customers don't have to pay first. (#853)
- **Invoice status.** `PATCH /api/v1/invoices/{invoice_id}` changes the status only from `draft` to `sent`; other status values are refused. Use the Void action to void an invoice. (#912)
- **Manual inventory adjustments are signed.** The quantity is added (`+`) or removed (`-`) and can't take stock below zero; receipts, issues, consumption, scrap and transfers refuse zero or negative quantities. The adjustment reason is now saved. (#851)
- **Accounting reports.** The trial balance and account ledger count posted entries only (`include_unposted=true` gives the old totals); COGS on the dashboard, profit summary and COGS report comes from the general ledger; and completing production posts to the ledger. (#890, #891, #892, #897)
- **Fiscal periods.** Closing a period marks it closed for reporting; it does not lock entries. The screens and API docs now say so. (#987)
- **Imported orders.** A sales order's imported order ID (`source_order_id`) must be unique (migration 094), so importing the same file twice can't create the same order twice. (#785, #803)
- **Node.js 24.** The frontend build, CI and the Docker builder use Node.js 24 LTS. (#934)

### Fixed

- **Quality.** The Quality module's crashes, queue and metrics (#791); scrapping a completed or QC-held order writes off the finished goods and posts to the ledger, and the Scrap button is reachable (#780, #781, #794, #799); purchase orders show as ready for QC when they are complete (#809).
- **Production.** Completing fewer units than ordered recorded the full quantity, and closing short was impossible; splitting an order failed (#867). The scrap and the QC-and-completion flows work end to end (#856, #860).
- **Inventory and costing.** Products built from a routing consume their materials and get COGS at completion, and packaging on a routing is consumed at shipping (#875). Completion and operation consumption post to the right inventory account for each item type (#914).
- **Payments and invoices.** Voiding or refunding a payment updates the linked invoice, and a refund larger than what was collected is refused (#852).
- **Accounting.** Delivered orders no longer drop out of the sales journal and Tax Center (#913). Journal entries keep their entry date, shipping can't post twice, and purchase receipts post by item type (#891).
- **Orders.** CSV order import numbers orders correctly, uses the chosen source, and no longer creates duplicates (#803, #805). New orders can be cancelled (#874). Products built from a routing can be sold, and raw materials no longer appear in the customer order picker (#887, #888).
- **Scheduling.** Operations scheduled on a printer show their machine, and the capacity view and auto-schedule use real bookings (#863, #864).
- **Routings.** Copying a routing to a product or its variants no longer duplicates operations when the request is repeated (#907).
- **Other.** The analytics dashboard no longer fails with a 500 (#768); production order pages such as scrap reasons are no longer hidden behind the order detail route (#818); the login connection banner is readable again (#993); a `backend/.dockerignore` keeps local files out of the backend image (#921).

### Security

This release fixes five security problems. Details are in the linked advisories.

- **Access control on the Core API.** Customer accounts could use API routes meant for shop staff, including quotes, payments and purchase orders, and a few routes answered without a login. Every Core route now requires a staff or admin account unless it is on a short, reviewed list of public and customer routes, and a test fails if a new route is added without a check. ([GHSA-jgwx-xrmr-26fv](https://github.com/BLB3DPrinting/filaops/security/advisories/GHSA-jgwx-xrmr-26fv), [GHSA-f9mr-93x7-cq5q](https://github.com/BLB3DPrinting/filaops/security/advisories/GHSA-f9mr-93x7-cq5q), [GHSA-vrr8-gpvm-732v](https://github.com/BLB3DPrinting/filaops/security/advisories/GHSA-vrr8-gpvm-732v))
- **Login signing key.** FilaOps no longer signs logins with a placeholder or published example `SECRET_KEY`. ([GHSA-r4j7-j592-gchw](https://github.com/BLB3DPrinting/filaops/security/advisories/GHSA-r4j7-j592-gchw))
- **Password reset.** Reset requests always need an administrator's approval, and the reset response never contains a reset link. ([GHSA-f9mr-93x7-cq5q](https://github.com/BLB3DPrinting/filaops/security/advisories/GHSA-f9mr-93x7-cq5q))
- **Outbound requests from AI settings.** The Ollama URL is validated when saved and again before every request, and some special-purpose addresses are refused. Local and LAN addresses still work. ([GHSA-vmrm-qwq2-8xj3](https://github.com/BLB3DPrinting/filaops/security/advisories/GHSA-vmrm-qwq2-8xj3))
- **Customer quote acceptance.** The server now works out the price and total when a customer accepts a quote, and ignores pricing sent by the browser.
- **Database port.** The stock `docker-compose.yml` now publishes the database on the local machine only, instead of on every network interface, and a test fails if a compose file the repo ships publishes it more widely. FilaOps itself still reaches the database over Docker's internal network.
- **Other hardening.** Staff-only fields are hidden from customer accounts, stored printer connection secrets are masked in responses, a very long field name in printer settings no longer ties up the server, QC photo uploads are kept inside their folder (#972), and this release ships access fixes merged after 4.1.0 (#859, #872, #973).
- **Dependencies.** Unused `python-jose` and its `ecdsa` dependency are removed, and other Python and JavaScript dependencies are updated to clear published advisories (#948, #956, #957, #997, #1008, #1012).

Thanks to the people who reported these problems; see [SECURITY.md](SECURITY.md).

## [4.1.0] - 2026-06-20

### Added

- **Production Scheduler (Gantt) & Dispatch** — new scheduling suite: a suggest-and-confirm dispatch engine (#718), machine-lane × time-axis Gantt view (#727), reschedule/unschedule operations with modal edit mode (#722), dispatch chips with an `auto_dispatch` setting (#723), a guided initial-schedule wizard on production release (#724), one-click earliest-valid-start for predecessor conflicts (#721), and first-class maintenance-window scheduler blocks (SCHED-7, #733).
- **Intake Studio** — PRO-gated operator UI for parts intake (#759).
- **Inventory reconciliation** — reconciliation report (HARD-4b, #694), count-entry tool with explicit fallback (HARD-4c, #695), and a canonical inventory-posting function routing all on-hand writers through one ledger (HARD-4a, #690).
- **Consolidated buy list** — Layer 1 live view (HARD-7, #705).
- **Landed cost capitalization** — landed cost capitalized into item cost and inventory GL (HARD-8, #701).
- **Cycle count variance review** — review variance before posting (HARD-16, #706).
- **Onboarding & navigation** — onboarding printer + currency/locale steps (PR-18, #710), nav regroup with a MONEY group and flow-ordered SALES plus a CommandCenter landing page (PR-13, #711), and `EmptyState` CTAs across list pages (PR-10, #712).
- **Order workflow guidance** — guided order-workflow actions (#667) with the invoice workflow kept on orders (#660).
- Quotes and quote-based orders retain Core-owned pricing, component, packaging, shipping, artifact, and slicer diagnostic snapshots for durable public-quoter handoff (#629).
- Manual quotes support Core-owned file attachments with staff upload, download, list, and delete actions (#618), plus an authenticated download endpoint (#616).
- Item create/edit exposes optional weight and dimensions for shipping; a new packaging item type requires physical metadata (#624, #625).
- Public quoter endpoints are explicitly gated by `ENABLE_PUBLIC_QUOTER`, leaving Core manual quote creation independent of PRO (#614); portal quote creation passes selected component add-on ids through to the optional automation provider (#626).
- Quotes expose a Core-owned read-only archive response, and staff can create a Core item/product from an approved quote through a deliberate action.
- PRO Bambuddy connector UI (#621) and locally served PRO surfaces (#632).

### Changed

- **DEBT-1 god-file decomposition** — `customer_service`, `item_service`, `sales_order_service`, and `production_order_service` were split into focused modules; `OrderDetail` and `OperationScheduler` UI were decomposed into components (closes #428). `AGENT_POLICY` now documents file-size limits to prevent regrowth.

### Fixed

- **Inventory/MRP hardening (HARD series)** — auth-gated `/mrp` and admin/material/system endpoints (#683, #687, #698); honest MRP triggers (#688); PO receiving routed exclusively through the receive workflow (#689); reservation reconciliation and stranded-allocation release (#696, #716); routing-aware material reservation with release-time self-heal (#728); consumption idempotency (#704); net on-order supply folded into shortage calculations (#703); regex+numeric-cast PO/MRP sequence generation (#685).
- **Order workflow** — PR-8 consolidated action surface with backend-aligned gating and closed_short reconcile (#713), restored Delete Order trigger and hidden Close Short when already closed (#714) (closes #680); separated order confirmation from production release (#666); brownfield order data health — legacy WO linkage, fulfillment evidence, guided resolution (LEGACY-1, #725).
- **Invoicing & accounting** — sales accounting entries posted (#669); invoice payments recorded in the ledger (#648); invoice/order line totals, service-line descriptions, and discount handling preserved (#645, #646, #647); invoices linked to customer orders (#644); customer paid/outstanding totals shown (#643); Indiana seller-billed shipping taxed correctly (#650) and shipping excluded from dashboard revenue (#649).
- **Auth/session** — dead sessions bounce to login instead of a 401-riddled admin shell (#730); root route defaults to the login screen (#729); license cache reader tolerates a missing `activated_at` (#754).
- Scheduler datetime-local inputs render local wall time and parse Numeric-as-string durations (#731, #720).
- Quote file downloads reject unsafe stored filenames; portal quote uploads retain `.obj`/`.step`/`.stp` for manual review; portal quote creation falls back to a pending manual-review quote when the optional PRO automation provider fails; multi-color selections are snapshotted to `QuoteMaterial` rows.

### Security

- `@babel/core` dev/build dependency bumped `7.29.0` → `7.29.7` to resolve CVE-2026-49356 / GHSA-4x5r-pxfx-6jf8 (arbitrary file read via `sourceMappingURL` comment; low severity, dev-only, transitive in `frontend/`).
- Dev seed data and the walkthrough E2E suite no longer hardcode an admin password. Credentials are read from `SEED_ADMIN_PASSWORD` / `WALKTHROUGH_PASSWORD`; when unset, the seed script generates a random password and prints it once. The `walkthrough` Playwright project is also excluded from CI runs (#748).
- E2E flow specs now reference the shared `E2E_CONFIG` credential instead of inline literals, and the intentional `admin@filaops.test` test-fixture password is allowlisted in `.gitguardian.yaml` so GitGuardian no longer flags it as a leak (#750).

## [4.0.0] - 2026-04-14

### Added

- **Quality Dashboard** — inspection queue, pass/fail metrics by product/inspector, scrap analysis, and trend charts for QC managers (#525)
- **Print Cost Estimation Engine** — auto-estimates material and labor cost on PO creation using work center rates (machine + labor + overhead); estimated/actual breakdown visible in the PO modal (#521, #539)
- **Material-Printer Compatibility Validation** — validates filament material type and diameter against printer nozzle and platform specs before scheduling; suggests compatible alternatives on mismatch (#522)
- **Scheduling Sequence Enforcement** — operations must be scheduled in sequence order; out-of-order attempts return a validation error with the next-available slot suggestion (#526)
- **Purchase Order PDF** — printable PO document with vendor info, line items, and totals; matches invoice/quote visual style (#523)
- **Breadcrumb Navigation** — contextual breadcrumb trail across all admin pages with clickable path segments (#524)
- **FilaFarm Admin Page** — PRO-gated admin panel for FilaFarm printer farm management and automation settings (#518, #520)
- **Silent Token Refresh** — 401 responses trigger background token refresh without interrupting in-progress form work (#517)

### Fixed

- Production order modal rendered its content block twice due to rebase conflict residue — removed duplicate 119-line section (#539)
- Cost estimation silently skipped on new POs — `db.flush()` now called before relationship access so operations are populated at estimation time (#539)
- `ProductionOrderListResponse` did not include cost fields — modal received a lean list object with no cost data; fields added to list schema and `build_list_response` (#539)
- FilaFarm API response shape — extract printers/jobs arrays from nested response object (#520)

### Documentation

- Regenerated API-REFERENCE.md (444 endpoints across 49 files), SCHEMA-REFERENCE.md (65 models), MIGRATIONS-LOG.md (62 migrations)
- Updated FEATURE-CATALOG.md: 51 → 60 features

## [3.7.1] - 2026-04-07

### Fixed

- **Self-hosted deployment** — proxy headers (`--proxy-headers --forwarded-allow-ips`) added to uvicorn so mixed-content redirects no longer error behind nginx/Traefik (#510)
- **Onboarding company name** — company name now saved to CompanySettings during initial setup so sidebar header is populated after onboarding (#510)
- **GL entries for SO shipment** — shipping an order now creates a balanced journal entry (DR COGS 5000 / CR FG Inventory 1220); entries were previously missing (#468)
- **Price Levels on Core** — price level CRUD moved to Core API (`/api/v1/price-levels`); was previously only accessible with PRO installed (#476)
- **PO receiving for non-material items** — maintenance/supply items purchased in a different unit class (e.g. PTFE tubing in metres, product unit EA) can now be received without a 400 error (#514)

## [3.7.0] - 2026-04-06

### Added

- **Close-short workflow** — accept partial fulfillment when full quantity cannot be produced or shipped; close-short preview shows per-line achievable quantities before executing (#495, #501)
- **PO accept-short** — complete a production order with less than the ordered quantity; BOM-aware guard prevents breaking assembly dependencies (#499)
- **SO line editing** — edit quantities on confirmed/in-production/on-hold/pending orders with reason tracking (#495)
- **SO line removal** — remove a line from an editable order; guarded by shipped quantity, active PO check, and minimum one-line requirement (#505, #506)
- **PO refresh-routing** — re-snapshot a product's current active routing onto an existing production order; solves POs created before routing existed (#505)
- **Quote PDF redesign** — professional B2B layout with brand colors, two-column header, itemized lines, and terms (#497)
- **Invoice PDF redesign** — professional layout with full customer info, payment terms, calculated due date, and packing slip match (#504)
- **Packing slip redesign** — matches invoice/quote style with brand header, dark table header, and alternating row stripes (#504)
- **Admin messaging** — admin-initiated direct messaging (PRO-gated; professional/enterprise tier only) (#493)

### Fixed

- Pending orders now included in editable statuses — line edits and removal were hidden on `pending` orders (#506)
- Quote-converted orders used `source='portal'` incorrectly — now `source='quote'`; PRO portal passes `source='portal'` explicitly (#505)
- `sales_orders.unit_price` was NOT NULL — caused conversion failures for multi-line quotes where header price is null by design (migration 077, #505)
- Packing slip header collision — "PACKING SLIP" title overlapped SO number; fixed with adequate `spaceAfter` spacing (#505)
- Close-short UI clarity — Short Closed state and multi-line Order Summary display (#502)

### Documentation

- Regenerated API-REFERENCE.md (438 endpoints), SCHEMA-REFERENCE.md (64 models), MIGRATIONS-LOG.md (60 migrations)
- Added close-short, line editing, and line removal workflows to orders user guide
- Added accept-short and refresh-routing sections to production user guide
- Added production shortfall path to quote-to-cash workflow
- Updated FEATURE-CATALOG.md: 41 → 50 features
- Removed stale planning document (496-architecture-review.md)

## [3.6.0] - 2026-03-30

### Added
- **Invoice engine** — PDF invoice templates, payment recording, and invoice line items (#466, PR #471)
- **Customer payment terms** — COD, net-15, net-30 with credit limits and aging (#465, PR #469)
- **Sales order price level auto-apply** — automatic tier-based pricing on order creation (#464, PR #470)
- **Variant matrix** — bulk create color/material variants from template products with BOM material swaps (#458)
- **External order ingestion** — portal order import with operator notification inbox (#475)
- **Suggest Prices tool** — margin-based bulk pricing suggestions for items (#440)
- **Multi-line item quotes** — quote line items with per-line discount and customer discount support (#488)

### Fixed
- Routing cost calculation — setup time, materials, deduplication (#441)
- Routing material unit_cost double-division by purchase_factor (#459), then reverted to correct division (#460)
- Product image upload — nginx limit, URL handling, schema (#444)
- Bulk update status not applying — field name mismatch (#446)
- Routing cost review followup — Decimal consistency, N+1, currency precision (#448)
- Prevent duplicate materials on BOM lines and routing operations (#442, PR #455)
- Price level assignment shows current tier, supports reassignment (#461)
- Allow routing-only items in sales orders (#462) and quotes (#478)
- Items list endpoint missing has_bom/has_routing fields (#481)
- Quote product picker filtered to finished goods only (#480)
- Don't expose exception details in variant sync API response (#477)
- Merge Alembic heads 069 and 070 (#472)

### Security
- Pin flatted to 3.4.2 — prototype pollution (CVE-2026-33228) (#453)
- Bump requests 2.32.5 → 2.33.1 — insecure temp file reuse (#474, #490)
- Bump picomatch 4.0.3 → 4.0.4 — method injection in POSIX character classes (#473)

### Documentation
- Full regeneration of API, schema, and migration reference docs (#447)

### Dependencies
- codecov/codecov-action 5 → 6, actions/deploy-pages 4 → 5
- fastapi 0.135.1 → 0.135.2, uvicorn 0.41.0 → 0.42.0
- react-router 7.13.1 → 7.13.2, vitest 4.1.0 → 4.1.2
- storybook ecosystem 10.3.1 → 10.3.3
- lucide-react 0.577.0 → 1.7.0

## [3.5.0] - 2026-03-20

### Added
- **Duplicate item with BOM component swap** — clone items with inline material substitution (#415, PR #425)
- Portal Admin button in admin header (PRO-gated) (#424)

### Fixed
- Copy routing and operation materials when duplicating an item (#426)
- PO modal product dropdown empty on first open (#417)
- Consistent PRO upgrade card on Access Requests page (#412)

### Documentation
- MkDocs site synced with v3.5.0 features (#435)
- README and docs accuracy pass (#433)

### Dependencies
- jsdom 25.0.1 → 29.0.0
- pyjwt updated in pip-minor-patch group
- npm-minor-patch group (7 updates)

## [3.4.0] - 2026-03-12

### Added
- Raw material/filament as sales order line items — fractional quantities, material cost tracking (#362)
- Nepal locale (ne-NP), NPR currency, Asia/Kathmandu timezone (#387)
- B2B Portal admin pages — Access Requests, Catalogs, Price Levels (PRO-gated)
- Portal nginx proxy with priority prefix matching and bare-path redirect
- T-REX pre-commit hook for branch governance (.githooks/pre-commit)
- Docker entrypoint: atomic portal extract with staging dir, error handling

### Fixed
- Walk-in customer orders — customer_id no longer required (#361)
- PRO feature 403s show "PRO Feature" upgrade cards instead of error toasts (#367)
- Docker security audit "Fix It For Me" handles missing .env (#366)
- Password reset UX for single-admin deployments (#360)
- Await async fetchRequests in access request action handlers
- Re-resolve stale assigningLevel after price level refresh
- Check DELETE response before updating UI state (CustomerDetailsModal)
- Clear setup link banner when switching access request filters
- LICENSE_URL scoping bug in docker-entrypoint.sh

### Dependencies
- sqlalchemy 2.0.46 → 2.0.48, postcss 8.5.6 → 8.5.8
- react-router 7.13.0 → 7.13.1, lucide-react 0.575.0 → 0.577.0
- storybook ecosystem 10.2.11 → 10.2.16
- types-python-dateutil 2.9.0.20260124 → 2.9.0.20260305

## [3.3.0] - 2026-03-01

### Added
- **Internationalization (i18n) foundation** — `LocaleContext` provider fetches company locale/currency at mount and exposes `useFormatCurrency()` and `useFormatNumber()` hooks to the entire component tree. Defaults to USD/en-US. 21 ISO 4217 currencies and 20 BCP-47 locales supported.
- **Regional Settings UI** — New section in Admin Settings with currency and locale dropdowns, wired directly into company settings. Live preview shows how numbers and currency will render.
- **Multi-tax rate system** — New `tax_rates` table with full CRUD API (`/api/v1/tax-rates`). Supports named rates (e.g. "GST 10%", "VAT 20%"), default rate selection, and soft-delete. Tax resolution hierarchy: specific rate > default rate > legacy CompanySettings fallback.
- **Multi-tax frontend** — QuoteFormModal shows legacy checkbox for 0–1 rates, switches to dropdown selector for 2+ rates. Admin Settings gets a Tax Rates management section with inline add, set-default, and remove.
- **PRO extension points** — `plugin_registry.py` module + `/api/v1/system/info` endpoint expose tier/features at runtime. `load_plugin()` in main.py supports environment-variable-driven plugin loading via `register(app)` pattern. Frontend `useApp()` hook fetches tier info at startup.
- **98 new frontend unit tests** — i18n hooks, locale context, currency formatting, number formatting. New `vitest.unit.config.js` isolates unit tests from Storybook. Frontend unit tests now run in CI.
- **Component-level currency integration tests** for all 7 remaining currency-bearing components.

### Fixed
- Replaced 48 hardcoded dollar signs across 10 components with `useFormatCurrency()` hook — all currency displays now respect company locale and currency code
- Upload directory resolution: replaced hardcoded `/app/uploads/...` paths with `Path(__file__)`-based resolution that works in Docker, CI, and local dev (#365)
- `FileStorageService` startup: `mkdir` wrapped in `try/except` so non-writable paths log an error instead of crashing the app at import time (#365)
- Module-level locale defaults synced so non-hook code (PDFs, modals) picks up company currency
- SQLAlchemy boolean filters changed from `== True` to `.is_(True)` for ruff E712 compliance
- Migration 058 seed INSERT made explicit for columns without defaults (PostgreSQL compatibility)

### Refactored
- Replaced 13+ local `formatCurrency` definitions across 15 files with centralized `useFormatCurrency()` hook, `useLocale()` for chart axes, and `formatCurrency` from `lib/number.js` for module-level code
- Currency-aware PDF generation: `quote_service.py _fmt()` helper replaces hardcoded `$` with proper currency symbol from 21-currency symbol map

## [3.2.0] - 2026-02-25

### Refactored
- **Consolidated BOM/routing editors** — Replaced 5 duplicate components (`BOMEditor`, `ManufacturingBOMEditor`, `BOMRoutingSection`, `useRoutingManager`, `AddOperationMaterialForm`) with a single `RoutingEditorContent`. Net -2,852 lines. (#358)

### Fixed
- Material cost UOM conversion: `unit_cost` now divides by `purchase_factor` (e.g. $20/KG ÷ 1000 = $0.02/G) — previously ~1000x too high for filament (#358)
- Same UOM bug in fulfillment queue material consumption (#358)
- Timezone naive/aware datetime mismatches across 9 locations in 7 files: `Quote.is_expired`, quote schemas, quote stats, auth token purge, password reset, command center, operation completion, maintenance, inventory, accounting (#358)
- Work center rate field mismatch: frontend referenced nonexistent `labor_rate`/`machine_rate` instead of `total_rate_per_hour` — unsaved operations showed $0.00 (#358)
- Operation/material cost display: OperationRow now uses backend-computed `calculated_cost` and shows material `extended_cost` (#358)
- CodeRabbit review fixes: stale closure, material fetch fan-out, embedded save button, stale materials on delete (#358)
- BOM page material save restored after OperationMaterialModal refactor (#357)

### Performance
- Fixed N+1 query patterns in items list and dashboard endpoints (#356)

### Added
- Dev seed script for local development (`backend/scripts/seed_dev_data.py`) (#355)
- Walkthrough screenshot Playwright tests (#355)

### Dependencies
- 12 dependency upgrades (Dependabot consolidation) (#354)

## [3.1.1] - 2026-02-23

### Fixed
- Product `customer_id` foreign key now correctly references `customers` table (#338)
- Stack trace exposure prevented in API error responses (#335)
- PostgreSQL session timezone forced to UTC; naive DB datetimes handled correctly (#336)
- Import reordering in `fulfillment_queue.py` for E402 compliance (#337)
- Datetime deprecation warnings, auth cleanup, and frontend fixes (Session 13 code review)
- Pre-push hook scoped to only block pushes to public repo

### Security
- Resolved 6 CodeQL security alerts and dismissed 5 false positives (#339)

### Changed
- Configurable database connection pool size (#338)
- PRO code isolation safeguards added (#301)
- Documentation site branded with BLB3D identity
- User manual replaced developer reference documentation
- README updated for v3.1.0 release (#300)

### Dependencies
- sqlalchemy 2.0.36 → 2.0.46 (#327)
- pydantic-settings 2.12.0 → 2.13.0 (#325)
- email-validator 2.2.0 → 2.3.0 (#318)
- alembic 1.18.3 → 1.18.4 (#329)
- reportlab 4.4.9 → 4.4.10 (#328)
- types-python-dateutil updated (#322)
- lucide-react 0.562.0 → 0.564.0 (#334)
- eslint-plugin-react-refresh updated (#330)
- @types/react 19.2.13 → 19.2.14 (#326)
- actions/checkout 4 → 6 (#317)
- actions/setup-python 5 → 6 (#319)
- actions/upload-pages-artifact 3 → 4 (#320)
- github/codeql-action 3 → 4 (#316)

## [3.1.0] - 2026-02-12

### Added
- Frontend unit testing with Vitest + React Testing Library (56 component tests)
- CI security audits: pip-audit and npm audit run on every push
- Rate limiting on bulk import/export endpoints (30/minute)
- Runtime API URL config for Docker via `window.__FILAOPS_CONFIG__`
- Barrel exports (`index.js`) for 15 frontend component directories
- Shared status color system (`statusColors.js`) for consistent badges
- Comprehensive user guide covering all FilaOps modules
- Deployment docs: Docker quickstart, prerequisites, troubleshooting
- Backup and recovery documentation
- API conventions documentation with response_model patterns

### Changed
- SQLAlchemy 2.0: replaced 33 deprecated `Query.get()` calls with `Session.get()`
- CSS theming: auth pages and forms migrated to CSS custom properties
- Form accessibility: proper labels, ARIA attributes, error announcements
- Docker: non-root container user, correlation IDs in logs
- Removed deprecated `Machine` model alias; use `Resource` from `manufacturing.py` directly
- Expanded `.env.example` to cover all settings groups
- Frontend: all 70+ components migrated from manual `Authorization` header to `credentials: "include"`

### Fixed
- Accounting rounding errors and BOM cost calculation bugs (#209, #211, #212)
- Unicode checkmark crash in migration 039 on Windows (cp1252 encoding)
- UI bugs and performance issues from walkthrough (#216)
- Removed 10 debug console.log statements from production frontend code
- Version sync between backend VERSION file and settings

### Security
- **Auth tokens migrated from localStorage to httpOnly cookies** — prevents XSS token theft
  - All browser-based auth now uses httpOnly cookies with `SameSite=Lax`
  - `AUTH_MODE` env var (`cookie`/`header`) for rollback safety
  - `COOKIE_SECURE` env var — set `true` in production (requires HTTPS)
  - Programmatic API access via `Authorization: Bearer` header still supported
  - Tokens are **no longer returned** in login/register response bodies (cookie mode)
- Password reset approve/deny changed from GET to POST — prevents CSRF and browser prefetch side effects
- Rate limiting added to token refresh endpoint (`10/minute`)
- Rate limiting added to password reset approve/deny endpoints (`10/minute`)
- Server-side refresh token revocation on logout

## [3.0.1] - 2026-02-06

### Added
- Backend test coverage pushed from 65% to 80% (PR #218)
- Review Council CI integration for automated code review
- CSV formula injection prevention in export endpoints
- Health check endpoint with database connectivity verification
- Structured JSON logging with audit trail
- Security headers middleware (X-Frame-Options, X-Content-Type-Options, CSP)
- Rate limiting on authentication endpoints
- Shared Modal component with ARIA accessibility

### Fixed
- Export service: wrong attribute name `p.inventory` → `p.inventory_items` (PR #219)
- Export service: string-to-datetime comparison in date filtering (PR #219)
- Fulfillment reprint: used read-only `quantity` property instead of `quantity_ordered` (PR #219)
- Traceability service: `po.completed_date` → `po.completed_at` (2 occurrences) (PR #219)
- Command center: `so.order_date` → `so.created_at` (PR #219)
- N+1 query in dashboard and BOM endpoints (PR #185)
- MRP test isolation issues (PR #184)
- Alembic migration chain after PRO migration removal

### Changed
- **ARCHITECT-003**: Extracted service layer across all endpoint files (PRs #206-#214)
  - Batch 1: locations, vendors, products, work centers
  - Batch 2: routings, purchase orders, materials, items, sales orders, production orders
  - Batch 3: BOM, quotes, accounting
  - Batch 4: customers, traceability, analytics
  - Batch 5: inventory transactions, orders, imports, exports
- **ARCHITECT-002**: Split 15 frontend god files into focused sub-components (PRs #191-#205)
- Frontend switched to production nginx build (PR #187)

### Security
- Sanitized domain input to prevent command injection (GUARDIAN-001)
- Moved Sentry DSN to environment variable (GUARDIAN-002)
- Used settings.SECRET_KEY instead of direct os.environ (GUARDIAN-004)
- Medium-priority security fixes: GUARDIAN-007/008/009/010 (PR #190)

## [3.0.0] - 2026-01-01

### Added
- Initial open-source Community Edition release
- 37 core features across 8 modules:
  - Sales (quotes, orders, fulfillment, blocking issues)
  - Inventory (multi-location, transactions, cycle counting, spool tracking)
  - Manufacturing (production orders, BOMs, routings, work centers, scrap)
  - Purchasing (purchase orders, receiving, vendor management)
  - MRP (demand calculation, supply netting, planned orders)
  - Accounting (chart of accounts, journal entries, GL reporting)
  - Traceability (lots, serials, material consumption history)
  - Printing (MQTT monitoring, print jobs, resource scheduling)

### Removed
- B2B Portal features (moved to PRO edition)
- Price levels / customer tiers (PRO)
- Shopify and Amazon integrations (PRO)
- AI Invoice Parser (PRO)
- License management (PRO)

[Unreleased]: https://github.com/BLB3DPrinting/filaops/compare/v3.7.1...HEAD
[3.7.1]: https://github.com/BLB3DPrinting/filaops/compare/v3.7.0...v3.7.1
[3.7.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.6.0...v3.7.0
[3.6.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.4.0...v3.5.0
[3.4.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.1.1...v3.2.0
[3.1.1]: https://github.com/BLB3DPrinting/filaops/compare/v3.1.0...v3.1.1
[3.1.0]: https://github.com/BLB3DPrinting/filaops/compare/v3.0.1...v3.1.0
[3.0.1]: https://github.com/BLB3DPrinting/filaops/compare/v3.0.0...v3.0.1
[3.0.0]: https://github.com/BLB3DPrinting/filaops/releases/tag/v3.0.0
