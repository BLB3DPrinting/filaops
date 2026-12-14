# Kickoff: fork adoption, Wave A

On 2026-12-07 the owner said "lets start the next task". The open offer to him
was to start Wave A of the fork adoption plan, so the coordinator read it as a
go on Wave A. The plan (OWNER-UNCONFIRMED until he reviews it) is in the
coordination project's file `reviews/2026-12-07-opcerp-fork-adoption-plan.md`.

The ideas come from a public fork of Core. None of its code is copied: the
fork carries no licence grant back. Each item is written fresh here. No AI
provider changes.

## PR 1 (A1 to A3, no migration)

- A1: `migrations/env.py` passes the database URL to Alembic's config parser,
  which treats `%` as interpolation. A password with a percent-encoded
  character (for example `%40`) breaks migrations. Escape `%` as `%%`.
- A2: when `LICENSE_CONFIG_DIR` cannot be created, raise an error that names
  the setting and the path, instead of a bare `PermissionError`.
- A3: the purchase order detail shows date-only fields a day early for users
  west of UTC (`new Date("YYYY-MM-DD")` parses as UTC midnight). The Buy List
  dates have the same fault. The Buy List formats money in hardcoded USD
  instead of the company currency.

## PR 2 (A4)

A material types admin editor: create, edit and deactivate material types
from the admin UI. No Units tab (the unit table belongs to the unit rebuild).
No migration unless the editor needs one; if it does, numbers 107 and 108
and anything else uom-rebuild adds before merging belong to uom-rebuild.

## Done looks like

Two draft pull requests onto `main`, each with tests for its change, a report
in `docs/reports/`, and CI results quoted. The owner merges.
