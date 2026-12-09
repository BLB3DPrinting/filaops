# Report: Material Types editor follow-up

Permission mode: auto (cloud session, Claude Code, coordination project
thread). Kickoff: `docs/kickoffs/2026-12-09-material-types-follow-up.md`.
Branch `claude/project-thread-oel9wc` from `main` at 84773eb7.

## What changed

| Area | Change |
| --- | --- |
| Dialog style | `AdminMaterialTypes.jsx`: the editor uses `Modal variant="workbench"`. The shared `Input`/`Select` labels are `text-ink-2`, styled for the light shell; on the default dark shell they were grey on dark grey. |
| Help text | Density, max flow, strength, display order; the Code field shows the stored form as you type ("Saved as ABS_GF"). |
| Process list | Standard FDM/Resin/SLS plus any `process_type` already on a material type. |
| Codes | `normalize_code` and `find_by_code` in `material_type_admin_service.py`. Used by the admin create (schema validator and service), the duplicate check (matches stored codes with hyphens or spaces) and the materials CSV import (`material_service.import_materials_from_csv`), which now reuses an existing type under any spelling. |
| Duplicates | `GET /api/v1/admin/material-types/duplicates`, admin only, read only; the page shows a notice listing them. Nothing is merged. |
| SKUs | `material_sku` gives `MAT-{process}-{type}-{color}`; `find_material_product` matches that or the older `MAT-{type}-{color}`, preferring the new one. Used by `create_material_product`, `get_material_product` and `POST /api/v1/items/material`. |

## Owner follow-ups during review (2026-12-09)

| Item | What changed |
| --- | --- |
| List refresh | Owner report: Deactivate saved, but the row changed only after leaving the page. Not reproduced: in a real browser (Playwright, vite dev, local backend) and in jsdom the follow-up GET ran and the row updated. The page now writes the server's reply (DELETE/PATCH/POST return the saved type) into the list at once, then refreshes, so the row no longer depends on the refetch. Root cause on the owner's Docker install is UNVERIFIED. |
| Own SKUs | Owner concern: shops with their own SKU format. `MaterialItemCreate.sku` (optional); `create_material_product(sku=...)`; a SKU used by another item is refused (400). `find_material_product` also matches an item by `material_type_id` and `color_id`, so an item with a shop SKU is updated, not duplicated. `MaterialForm.jsx` has a SKU field with the default as placeholder. `GET /materials/types` returns `process_type`. |

## Price multiplier (owner question, 2026-12-09)

Traced in Core main and ecosystem main 0cb5673. Nothing computes a price with
`material_types.price_multiplier`: Core returns it from the materials API
(`materials.py` 235, 272, 492); `get_material_price_multiplier`
(`material_service.py` 422) is called only by a test; PRO and the quoter do
not read it (only the contract snapshot lists it); Cortex's quoting agent has
its own hard-coded table. Owner decision 2026-12-09 15:41Z (project chat:
"yes, because that is just a question waiting to happen that i cant answer or
dead code"): the field is hidden in the editor. The column and API field stay;
an edit sends the stored value back unchanged.

## Resin and the process-selector form (owner questions, 2026-12-09)

Resin is sold by volume. Core main models every material type as filament:
`material_types` has `base_price_per_kg`, `filament_diameter` and nozzle and
bed temperatures, and `create_material_product` stocks every material item in
grams and buys it in kg (`DEFAULT_MATERIAL_UOM`). `uom_config.RESIN_UOM`
(stock mL, buy L, cost per L) exists but is marked a placeholder and nothing
uses it. So a resin type today is stocked and priced as if it were filament.

uom-rebuild (0ba7bfd, not on main) adds a unit table with mL and L, area
units and SHEET (migration 107). Volume, area and sheet units arrive with
the unit rebuild, as vinyl does.

Owner design (2026-12-09): Add Material Type opens one form with a process
selector (FDM, resin, laser cutting, vinyl/sticker cutting), and only the
fields for that process show. Owner: in a later PR, not 1118.

Staged plan (OWNER-UNCONFIRMED beyond "later PR"):

1. PR 1118 (this): no process-specific fields. Hiding FDM fields for resin
   now would look fixed while resin is still stocked in grams and priced per
   kg.
2. After uom-rebuild reaches main: a process list (code, name, which fields
   apply, default stock and purchase unit: FDM g/kg, resin mL/L, vinyl sheet
   or area, laser sheet). The editor shows a process selector first and only
   that process's fields. Price per purchase unit replaces price per kg
   (migration numbered after 108). New material items take the process's
   units. Existing FDM types unchanged.
3. Later: the same process list on work centers and printers, so routings
   and printer matching use it (today work centers have no process field and
   printers keep capabilities in JSON).

## Checked in this session

- Backend: `tests/endpoints/test_admin_material_types.py`,
  `tests/services/test_traceability_material_services.py` and
  `tests/endpoints/test_items*.py`: 164 passed. Wider run (`-k "material or item or
  import or sku or uom"`): 1296 passed.
- Frontend: full unit suite 106 files, 983 tests passed; ESLint no errors on
  the changed files (2 warnings in `MaterialForm.jsx` predate this PR).
- Backend after the SKU and refresh changes (`-k "material or item or import
  or sku or uom or bom"`): 1619 passed.
- Deactivate in a real browser (Playwright against vite dev and a local
  backend on a migrated database): the row left the list after the DELETE.

## Not verified

- Not checked in a browser; the dialog style is asserted by class in tests.
- Codes already stored with hyphens or spaces stay as they are. Rows in the
  owner's data were not inspected.

## Decisions (OWNER-UNCONFIRMED unless noted)

- SKU format `MAT-{process}-{type}-{color}`: OWNER-CONFIRMED on the decision
  card, 2026-12-09.
- Help lines instead of hover tooltips (they work on touch screens).
- Dots also become underscores in codes (`PA6.CF` -> `PA6_CF`).

## Status checks

Not yet reported when this file was committed. The pull request's closing
message lists each one by name and result.
