# Report: three documentation gaps found by the docs Q&A test

Permission mode: auto (Claude desktop session, linked to the owner's PC).
Kickoff: `docs/kickoffs/2026-12-13-docs-qa-gaps.md`. Branch
`docs/fix-three-doc-gaps` from `origin/main` at 84773eb7, worktree
`C:\repos\filaops-docs-fixes`. Not committed; the owner starts `/ship`.

## What changed

| Gap | Files | Change |
| --- | --- | --- |
| 4.2.0 backup command | `docs/UPGRADE-4.2.0.md` | Step 1 now writes the dump inside the database container (`pg_dump -f /tmp/...`) and copies it out (`docker cp`), the same form as `UPGRADE.md`. It works in every shell, so the "bash-style shell only" caveat is gone; the PowerShell 5.1 `>` warning and the Git Bash `/tmp` note are kept. |
| Only admin locked out | `docs/user-guide/troubleshooting.md` | The "Wrong password" row points the only administrator to the lockout section. That section now gives both ways back in: by email (the approval link works without logging in) and in the database (links to the exact `psql` steps in `FIRST-RUN-SETUP.md`). |
| Customer menu path | `docs/user-guide/orders.md` (3 places), `docs/user-guide/glossary.md` (1) | "Admin > Customers" becomes "Sales > Customers", matching the sidebar. |

## Facts checked against the code

- Customers sit in the **SALES** group: `frontend/src/components/nav/navConfig.js` line 62-65. The page's buttons are **Import CSV** and **+ Add Customer**: `frontend/src/pages/admin/AdminCustomers.jsx` lines 164-178.
- The approve endpoint takes the approval token and no login: `backend/app/api/v1/endpoints/auth.py` line 816 (`approve_password_reset` has no current-user dependency).
- The approval page is a public route beside the login and reset pages: `frontend/src/App.jsx` lines 155-166.
- The approval email goes to `ADMIN_APPROVAL_EMAIL`, and its button reads **Approve Reset**: `backend/app/services/email_service.py` lines 98-152.
- With email off, a reset request stays pending and sends nothing, and a request made while email was off does not block a later one: `auth.py` lines 729-782.

## Checks run locally

- `mkdocs build --strict` (the command `.github/workflows/docs.yml` runs): passed, no warnings.
- The three anchors the new links use exist in the built site: `FIRST-RUN-SETUP/#option-2-reset-via-psql-when-locked-out`, `user-guide/troubleshooting/#locked-out-of-the-admin-account`, `UPGRADE/#1-back-up`.
- The backup commands were not run against a database in this session; they are the `UPGRADE.md` commands with the file name changed.

## How the gaps were found

The Spooly docs Q&A test (30 questions over the user guide, neural-net-playground) failed the same questions with two different models: the only-admin lockout (both answered "ask an admin"), the database backup (retrieval surfaced the `>` form first), and customer import (one model sent users to a menu that does not exist, and the docs disagreed with each other).

## Review

CodeRabbit (triggered by the owner on the draft): ran, 2 findings, both minor. Counted from the review body and the inline comments; the body lists no findings outside the diff. Both were checked against the code and fixed in the second commit.

Draft replies for the owner to post:

1. Customers is admin-only (`orders.md` line 23): "Fixed: confirmed `adminOnly: true` on the Customers item in `navConfig.js`. The guide now says only administrators see Customers and sends others to an administrator; both quick-reference rows are marked admin only."
2. Manual-install restart (`troubleshooting.md` line 137): "Fixed: the step now gives Docker (`.env` in the project root, `docker compose up -d`) and manual installs (`backend/.env`, restart the backend) separately, matching `FIRST-RUN-SETUP.md`."

## Pending for the board

The board's address is not available to this session.

1. Row update, front "docs": state `waiting-owner`; where it stands: three user-guide fixes ready on `docs/fix-three-doc-gaps` (report `docs/reports/2026-12-13-docs-qa-gaps.md`); next step: owner runs `/ship`; waiting on: owner.

## Status checks

No checks ran: nothing has been pushed. The pull request's closing message lists each required check by name and result.