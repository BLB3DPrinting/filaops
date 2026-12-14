# Kickoff: three documentation gaps found by the docs Q&A test

## What the owner asked for

From the Spooly docs Q&A work (2026-12-13): fix the documentation problems
that the 30-question docs test exposed, before the retrieval upgrade. The
owner's go-ahead: "sounds like a plan" to "fix the three docs bugs (fast,
helps users now)".

## The three gaps

1. **Backup command in the 4.2.0 upgrade guide.** `UPGRADE-4.2.0.md` step 1
   leads with `pg_dump ... > file.sql`. In Windows PowerShell 5.1 that writes
   a dump that cannot be restored. The page warns and links to `UPGRADE.md`,
   but the unsafe command is the one a reader (or a retrieval model) sees
   first. `UPGRADE.md` already uses the shell-independent form.
2. **Only admin locked out.** `troubleshooting.md` answers "can't log in"
   with "Forgot Password, or ask an admin". For the only admin that is
   circular. The recovery steps exist in `FIRST-RUN-SETUP.md`, but the
   troubleshooting section is a bare link, and the email route (the approval
   link works without logging in) is not mentioned anywhere.
3. **Customer import location.** `orders.md` and `glossary.md` say
   **Admin > Customers**; the sidebar puts Customers under **SALES**
   (`frontend/src/components/nav/navConfig.js`). `first-day.md` is right.

## What done looks like

- `UPGRADE-4.2.0.md` step 1 uses `pg_dump -f` inside the container plus
  `docker cp`, the same as `UPGRADE.md`; the bash-only caveat goes.
- `troubleshooting.md` names the only-admin case in the "Wrong password" row
  and gives both recovery routes in its own section, linking to
  `FIRST-RUN-SETUP.md` for the full database commands.
- Every "Admin > Customers" becomes "Sales > Customers".
- Docs only: no code, no behaviour change. Facts checked against the code:
  `backend/app/api/v1/endpoints/auth.py` (approve endpoint takes a token, no
  login), `frontend/src/App.jsx` (approval page is a public route).