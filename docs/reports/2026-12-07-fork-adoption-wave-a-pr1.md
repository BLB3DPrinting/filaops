# Report: fork adoption Wave A, PR 1 (A1 to A3)

Permission mode: auto (cloud session, Claude Code, coordination project
thread). Kickoff: `docs/kickoffs/2026-12-07-fork-adoption-wave-a.md`.

## What changed

| Item | Files | Change |
| --- | --- | --- |
| A1 | `backend/migrations/env.py`, `backend/app/db/alembic_url.py` (new) | `%` in `DATABASE_URL` is escaped as `%%` before `config.set_main_option`; Alembic's `ConfigParser` undoes it on read. |
| A2 | `backend/app/core/license_cache.py` | `ensure_config_dir` turns `PermissionError` into `LicenseConfigDirError` (a `PermissionError` subclass, same errno) whose message names `LICENSE_CONFIG_DIR` and the path. |
| A3 dates | `frontend/src/utils/formatting.js`, `PODetailModal.jsx`, `BuyListTab.jsx` | New `parseDateOnly` / `formatDateOnly` read `YYYY-MM-DD` as a local date. PO detail (order, expected, shipped, received) and Buy List (need-by, incoming PO due) use it. |
| A3 money | `BuyListTab.jsx` | Its local USD formatter is replaced by `useFormatCurrency` (company currency and locale). |

`CHANGELOG.md` gains four Fixed entries under Unreleased. No migration, no
new dependency, no schema change. The fork's code was not copied; each change
is written from the idea.

## Checked in this session

- A1 end to end on PostgreSQL 16: a role with password `p@ss%word`,
  `DATABASE_URL=...pcttest:p%40ss%25word@...`. With the fix, `alembic upgrade
  head` ran every migration to `106 (head)`. With `env.py` reverted,
  `alembic current` failed: `ValueError: invalid interpolation syntax ... at
  position 30`.
- Backend: `tests/core/test_alembic_url.py` (new, 5),
  `tests/core/test_license_config_dir.py` (new, 2), plus
  `test_install_uuid_race.py`, `test_crypto.py`, `endpoints/test_system_license.py`,
  `endpoints/test_pro_install.py`, `test_docker_migrate.py`: 111 passed.
- Frontend: new `utils/__tests__/formatDateOnly.test.js`,
  `purchasing/__tests__/BuyListTab.test.jsx`, two new cases in
  `PODetailModal.test.jsx`. Run with `TZ=America/Chicago` and `TZ=UTC`: 34
  passed in both. With the two component changes reverted and
  `TZ=America/Chicago`, 3 of the new tests fail (order date, Buy List
  currency, Buy List date), so they catch the faults.
- Full frontend unit suite (`vitest.unit.config.js`): 104 files, 951 tests
  passed.
- ESLint on the changed files: 0 errors, 2 warnings, both pre-existing in
  `BuyListTab.jsx` (`set-state-in-effect`, `exhaustive-deps` on the fetch
  effect), not touched here.

## Not verified

- The CI runner's timezone is not known; if it is UTC the date tests pass
  with or without the fix. The `TZ=America/Chicago` run above is the
  evidence for the date fault.
- The app was not opened in a browser.
- The full backend suite was not run here; CI is the authority.

## Review-thread replies (drafts for the owner)

None yet. Drafts go here as findings arrive.

## Status checks

Not yet reported when this file was committed. The pull request's closing
message lists each one by name and result.
