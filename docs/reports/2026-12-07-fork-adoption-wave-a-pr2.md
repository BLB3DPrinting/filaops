# Report: fork adoption Wave A, PR 2 (A4 material types admin)

Permission mode: auto (cloud session, Claude Code, coordination project
thread). Kickoff: `docs/kickoffs/2026-12-07-fork-adoption-wave-a.md` (lands
with PR 1; this branch starts from `main` at 023c23f).

## What changed

| Area | Files |
| --- | --- |
| Service | `backend/app/services/material_type_admin_service.py` (new): list, get, create, update, deactivate. `code` is immutable; nothing is hard-deleted; min/max temperature ranges checked against stored values; NOT NULL columns cannot be cleared. |
| API | `backend/app/api/v1/endpoints/admin/material_types.py` (new), registered in `admin/__init__.py`. `GET/POST /api/v1/admin/material-types`, `GET/PATCH/DELETE /api/v1/admin/material-types/{id}`. Router-level `get_current_admin_user`. `PATCH` forbids unknown fields (so `code` is refused with 422). `DELETE` deactivates. |
| UI | `frontend/src/pages/admin/AdminMaterialTypes.jsx` (new, 329 lines), `materialTypeForm.js` (new), route in `App.jsx`, nav entry (admin only) after Scrap Reasons, breadcrumb label. |
| Tests | `backend/tests/endpoints/test_admin_material_types.py` (new), `frontend/src/pages/admin/__tests__/AdminMaterialTypes.test.jsx` (new), `Breadcrumbs.test.jsx` lists the new path. |
| Docs | `CHANGELOG.md`: Added entry under Unreleased. |

No migration: every field already exists on `material_types`. Migration
numbers 107 and 108 (uom-rebuild) are untouched. No Units tab, no change to
`admin/uom.py`. The fork's code was not copied.

## Decisions made in this session (OWNER-UNCONFIRMED)

1. **Core, not PRO.** `AGENT_POLICY.md` rule 5 keeps 3D-printing records
   Core already has (materials) and says new work does not add more of them.
   This PR adds no new 3D-printing fields or rules: it is an admin editor
   for a table and columns Core already has, with generic validation only.
   If the owner reads rule 5 as covering editors too, this PR should close.
2. **Admin only**, including the list. The existing `PATCH
   /materials/types/{code}` (filament diameter) is admin only; operators
   keep the read endpoints under `/api/v1/materials`.
3. **Code cannot change** after creation, and **delete deactivates**
   (colour links cascade on hard delete; products and inventory keep FKs).
4. **Nav placement:** Admin group, after Scrap Reasons. The fork's idea of a
   combined "System Parameters" page and moving Item Categories out of the
   Items sidebar was not taken.

## Checked in this session

- Backend: `test_admin_material_types.py`, `test_route_authz_allowlist.py`,
  `test_customer_route_sweep.py`: 31 passed (PostgreSQL 16, local).
- Frontend: full unit suite (`vitest.unit.config.js`) 948 passed before the
  helper split; after it, the page's 9 tests pass. ESLint on the new and
  changed files: 0 errors, 0 warnings. `npm run build`: built.

## Not verified

- The page was not opened in a browser against a running backend.
- `docs/` API and schema reference files were not regenerated.
- The full backend suite was not run here; CI is the authority.

## Review follow-up (2026-12-09)

CodeRabbit review on head d234fa6: 6 findings (1 major, 5 minor), all inline,
none outside the diff. All six were checked against the code and fixed in
one commit:

| # | Finding | Fix |
| --- | --- | --- |
| 1 | Major: PATCH `price_multiplier: null` stores NULL and `/api/v1/materials/types` then fails with `float(None)` | The service refuses explicit null for `price_multiplier`, `requires_enclosure`, `is_customer_visible`, `display_order`, `active` (400, names the field). Temperature bounds and other optional fields can still be cleared. Tests: one per field, plus the materials reader still answers 200 after an attempted clear. |
| 2 | Minor: concurrent edits can store an inverted temperature range | `update_material_type` locks the row (`SELECT ... FOR UPDATE`) before reading the values it validates. |
| 3 | Minor: a 422 shows only "HTTP 422" | `apiFieldErrors` maps FastAPI's `detail` list to the form's inputs; other errors still toast. |
| 4 | Minor: a pending save can close a replacement editor | The editor cannot be dismissed while saving (Cancel disabled, Escape and backdrop blocked). |
| 5 | Minor: a failed refresh hides the table | Rows stay visible under an error banner with Retry; Retry also covers a failed first load. |
| 6 | Minor: dialog lacks focus trap, Escape, focus restore | The editor uses the shared `components/Modal.jsx`. |
| 7 | Minor (re-review of 425b865): two concurrent creates with the same code return 500 | `create_material_type` catches the unique-index `IntegrityError`, rolls back, and returns the same duplicate-code 400. Test forces the race by skipping the pre-check; it fails (500) without the fix. |
| 8 | Minor (re-review of 425b865): the disabled Code input in edit mode breaks the modal's Tab wrap | Code is `readOnly` (with `aria-readonly`) in edit mode instead of `disabled`, so the shared Modal can focus it; create mode is unchanged. The shared Modal is not modified. |

Checked: backend `test_admin_material_types.py` 26 passed; frontend full unit
suite 103 files, 953 tests passed; page tests 14 passed; ESLint clean;
`npm run build` built.

## Review-thread replies (drafts for the owner)

1. Null values (`material_types.py` line 57): "Fixed: the service refuses
   explicit null for price_multiplier, requires_enclosure,
   is_customer_visible, display_order and active with a 400 naming the
   field; temperature bounds stay clearable. Tests cover each field and
   that /materials/types still answers 200."
2. Concurrent range edits (`material_type_admin_service.py` line 119):
   "Fixed: the update locks the row with SELECT ... FOR UPDATE before the
   merged range check."
3. Field-validation details (`AdminMaterialTypes.jsx` line 61): "Fixed: 422
   detail entries are mapped to the matching inputs; other errors still
   show as a toast."
4. Earlier save closing a replacement editor (line 72): "Fixed: the editor
   cannot be dismissed while a save is pending (Cancel disabled, Escape and
   backdrop blocked), so the save always closes its own editor."
5. Recovery after refresh failure (line 91): "Fixed: cached rows stay
   visible under an error banner with a Retry button, which also covers a
   failed first load."
6. Modal focus handling (lines 255 to 256): "Fixed: the editor now uses
   components/Modal.jsx (focus trap, Escape, focus restore)."

7. Concurrent duplicate code (`material_type_admin_service.py` line 112):
   "Fixed: the create catches the unique-index IntegrityError, rolls back
   and returns the same duplicate-code 400. A test forces the race."
8. Disabled Code input and focus (`AdminMaterialTypes.jsx` line 272):
   "Fixed: Code is read-only rather than disabled in edit mode, so the
   modal's initial focus and Tab wrap reach it. Create mode is unchanged."

Second follow-up checked: backend `test_admin_material_types.py` 27 passed;
page tests 14 passed; ESLint clean.

## Status checks

Not yet reported when this file was committed. The pull request's closing
message lists each one by name and result.
