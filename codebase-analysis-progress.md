# Codebase Analysis Progress

Project: FilaOps Core (`C:\repos\filaops`)
Started: 2026-06-17
Session: `codex-20260617-codebase-analysis`
Branch: `codex/codebase-analysis`

## Status

### Item #1 — useCRUD and Inventory Transactions pagination

- [x] [Status] Resolved on `fix/item1-inventory-pagination`. The owner’s example defines this item.
- [Verified Bugs] Overlapping reads could overwrite newer rows, errors or loading state. Refresh lost explicit filters. The table only displayed the first 100 transactions.
- [UI/Backend Contract Mismatches] The list endpoint accepts limit and offset and returns an array without a total. Equal timestamps lacked a stable order.
- [Recommended Fix] Implemented latest-request guards, filtered retries and 100-row pages with one extra row to detect Next. Transaction ID breaks timestamp ties.
- [Verification] All 52 Inventory API tests, 33 stories and 1,023 frontend unit tests passed. See `docs/reports/2026-12-19-item1.md` for full pytest results and environment-specific reruns.

### Item #2 — Customers status filters and refresh recovery

- [x] [Status] Resolved on `fix/item2-customer-list-recovery`. Next Customers finding from the frontend audit after Item #1.
- [Verified Bugs] Resetting to All left the previous subset visible. A failed list request after a successful save produced an unhandled rejection.
- [UI/Backend Contract Mismatches] Omitting status defaults to active customers. All Status requires `include_inactive=true`.
- [Recommended Fix] Implemented explicit status queries, clearable empty filters and read-only retry after save or import. Stale rows and totals stay hidden on failure.
- [Verification] 85 customer API tests, 33 Storybook tests and 1,026 frontend unit tests passed, including two new regression tests.

### Item #3 — Order line refresh recovery

- [x] [Status] Resolved on `fix/item3-order-line-recovery`. This follows the Customers finding in the frontend audit.
- [Verified Bugs] After an edit or removal succeeded, a failed order reload produced an unhandled rejection and left the page without a retry.
- [UI/Backend Contract Mismatches] PATCH or DELETE can succeed independently of the following GET. Loading unmounts the line editor.
- [Recommended Fix] Order Detail now confirms that the change was saved, shows the read error and offers a retry that only reloads the order.
- [Verification] The edit and removal cases failed before the fix. All 16 order line service tests, 33 Storybook tests and 1,031 frontend unit tests passed afterward, including navigation during a pending edit.

### Item #4 — Admin page recovery

- [x] [Status] Resolved on `fix/item4-admin-route-recovery`. This follows the order line recovery finding in the frontend audit.
- [Verified Bugs] A page render failure replaced admin navigation with the root fallback. Retry remounted the layout.
- [UI/Backend Contract Mismatches] No API change required. Suspense handles pending imports, but rejected imports need an error boundary.
- [Recommended Fix] Wrapped the admin outlet in the existing boundary. Navigation clears an existing failure while preserving healthy page state on query changes.
- [Verification] 14 SPA routing tests, 33 Storybook tests and 1,034 frontend unit tests passed, including three admin recovery tests.

### Item #5 — Sales order line validation

- [x] [Status] Resolved on `fix/item5-order-line-validation`. This is the sales order line case from the frontend validation audit.
- [Verified Bugs] Save accepted zero quantity. Failed edits lost field details and could produce duplicate global and local toasts.
- [UI/Backend Contract Mismatches] The line schema requires positive quantity and nonnegative unit price. Core returns field errors under `details.errors` and FastAPI uses `detail`.
- [Recommended Fix] Validate the draft before PATCH, send decimal strings, and show 400/422 errors at the edited row. Other requests retain global notifications.
- [Verification] 16 backend service tests, 33 Storybook tests and 1,045 frontend unit tests passed, including exact decimal range comparisons.

### Item #6 — Production Start feedback

- [x] [Status] Resolved on `fix/item6-production-start-errors`. This follows the sales order line validation finding in the frontend audit.
- [Verified Bugs] A blocked check or rejected Start left the operator without an explanation. A failed HTTP check could still trigger a Start POST.
- [UI/Backend Contract Mismatches] The availability response includes shortages and units. Start only read singular detail and missed Core field errors. The panel logged failures without displaying them.
- [Recommended Fix] Show the reason beside the affected operation. Require a positive check before POST, discard abandoned checks and recheck on the next attempt.
- [Verification] 9 backend operation API tests, 33 Storybook tests and 1,053 frontend unit tests passed, including 8 Start cases.

### Item #7 — Dashboard recovery

- [x] [Status] Resolved on `fix/item7-dashboard-recovery`. This follows Production Start in the frontend audit.
- [Verified Bugs] Analytics kept its error after a successful retry. One failed Command Center request hid healthy sections. Refresh finished before the reads settled.
- [UI/Backend Contract Mismatches] The three Command Center endpoints respond independently. A missing action list cannot establish that no work is pending.
- [Recommended Fix] Clear the Analytics error on retry. Give each Command Center section its own loading, error and retry state. Await all refresh requests and ignore stale responses.
- [Verification] 93 dashboard API tests, 33 Storybook tests and 1,065 frontend unit tests passed, including 12 recovery cases.

### Item #8 — Items on-hand editing performance

- [x] [Status] Resolved on `fix/item8-items-edit-performance`. First large-table case from the frontend audit.
- [Verified Bugs] One keystroke on a 50-row page triggered 100 currency formatting calls. The currency hook constructed a formatter for every value.
- [UI/Backend Contract Mismatches] None found. The existing adjustment endpoint, units and confirmation flow are unchanged.
- [Recommended Fix] Keep the draft in a ref and restore it when the input remounts. Reuse formatters for each precision within the current currency and locale.
- [Verification] Zero formatting calls while typing. Two formatters for 100 values at two precisions. 124 Items API tests, 33 Storybook tests and 1,070 frontend unit tests passed on the final runs.

### Item #9 — BOM component draft performance

- [x] [Status] Resolved on `fix/item9-bom-draft-performance`.
- [Verified Bugs] Editing a component quantity in BOMDetailView triggered 240 currency formatting calls for 120 unchanged lines because the parent owned the draft.
- [UI/Backend Contract Mismatches] None found. The add-line POST payload is unchanged.
- [Recommended Fix] Keep the draft in BOMAddLineForm and submit its current values to useBOMLines. Preserve edits on cancel or failure and reset after success.
- [Verification] Zero currency formatting calls and zero routing editor renders during a quantity edit. 75 BOM API tests, 33 Storybook tests and 1,072 frontend unit tests passed.

### Item #10 — Sales order line editing performance

- [x] [Status] Resolved on `fix/item10-order-line-edit`.
- [Verified Bugs] Editing the draft accessed all 100 line labels on a 100-line order. The table owned draft state and placed the required reason after the final line.
- [UI/Backend Contract Mismatches] The UI separated the required reason from Save. The existing PATCH accepts the draft values without changes.
- [Recommended Fix] Keep quantity, unit price, reason and validation in an editor immediately below the selected line. Keep pending writes and order refresh in the table.
- [Verification] Zero saved line labels read while editing the three fields. Switching lines clears the draft. 16 backend line edit tests, 33 Storybook tests and 1,074 frontend unit tests passed.

### Item #11 — Invoice search and paging

- [x] [Status] Resolved on `fix/item11-invoice-search`.
- [Verified Bugs] AdminInvoices filtered only the first 200 invoices locally and reformatted amounts on each keystroke. The list endpoint queried each linked order separately.
- [UI/Backend Contract Mismatches] The UI offered order number search while the service searched only invoice and customer fields.
- [Recommended Fix] Debounce the search draft, apply all filters before paging, and load linked order numbers in the invoice query. Request one extra row for Next while keeping the array response.
- [Verification] Zero formatting calls during two rapid edits before one search. Stable paging, literal order matching, stale responses and retry covered. 48 backend invoice tests, 33 Storybook tests and 1,077 frontend unit tests passed.

### Analysis phases

- [x] Phase 1: Discovery & Architecture
- [x] Phase 2: Component Analysis
- [x] Phase 3: Documentation & Recommendations

## Working Notes

### Phase 1: Discovery & Architecture

Status: Complete

- Read `AGENT_POLICY.md`.
- Confirmed repository role: FilaOps Core, open-source standalone ERP.
- Confirmed branch workflow: analysis work is on `codex/codebase-analysis`.
- Initial top-level structure observed: `backend`, `frontend`, `docs`, `scripts`, CI/config files, root Playwright package.
- Mapped backend stack: FastAPI, SQLAlchemy, PostgreSQL, Alembic, Pydantic settings, pytest/Ruff/mypy.
- Mapped frontend stack: React 19, Vite, React Router, Tailwind, Vitest, Storybook, Playwright.
- Counted size signals: 264 backend app Python files, 149 backend test files, 338 frontend source files, 51 frontend tests, 75 migrations, 55 docs markdown files.
- Reviewed app composition, API router registry, settings, DB session setup, auth dependencies, UOM config, frontend routing, API clients, tests, CI, and docs layout.

### Phase 2: Component Analysis

Status: Complete

- Analyzed backend composition/plugin boundary in `backend/app/main.py`.
- Analyzed API routing in `backend/app/api/v1/__init__.py`.
- Analyzed auth/session dependencies in `backend/app/api/v1/deps.py`.
- Sampled key domain services:
  - sales/order-to-cash: `sales_order_service.py`, `quote_service.py`
  - inventory/UOM/material flow: `inventory_service.py`, `uom_config.py`
  - manufacturing/scheduling: `production_order_service.py`, dispatch/scheduling services
  - MRP/procurement: `mrp.py`, `purchase_order_service.py`, buy list/supply netting
- Analyzed frontend routing/admin shell/API access patterns in `App.jsx`, `AdminLayout.jsx`, `apiClient.js`, `useApi.js`, and `api/axios.js`.
- Recorded pre-existing observations in Aeonyx:
  - Oversized backend/frontend modules that exceed repo file-size policy thresholds.
  - Mixed frontend API access patterns (`useApi`, legacy `api/axios`, and direct `fetch`).

### Phase 3: Documentation & Recommendations

Status: Complete

- Created comprehensive analysis at `docs/codebase-analysis.md`.
- Recommendations focus on:
  - behavior-preserving decomposition of oversized modules
  - frontend API client standardization
  - UOM/inventory invariant protection
  - Core/PRO boundary preservation
  - separating PDF/document rendering from lifecycle services
  - restoring small smoke E2E coverage
  - standardizing backend dependency imports
  - keeping generated references current after endpoint/model/migration changes

## Next Session Handoff

- Primary output: `docs/codebase-analysis.md`.
- Progress tracker: `codebase-analysis-progress.md`.
- Branch: `codex/codebase-analysis`.
- Current git status before final checks included pre-existing untracked `.claire/`; leave it untouched.
- This session intentionally did not change application code.
- If continuing into implementation, pick one recommendation and claim only the files involved before editing.

## 2026-12-22 | Core release review

- [Status] Candidate on hold. See [verification report](docs/reports/2026-12-22-release-450.md).
- [Verified Bugs] Completion received a kit with four pending issues. A prepaid shipment lacked an invoice and revenue entry.
- [UI/Backend Contract Mismatches] Paid and shipped status alone does not establish ledger revenue.
- [Recommended Fix] Confirm stock location and invoice policies before changing either workflow.
