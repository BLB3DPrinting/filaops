# Kickoff: translation foundation (CR-1a)

Date: 2026-12-14. Owner request in the coordination project (16:41Z): "here
is where we are on usage, i want it done lets use what we need to do it". The
coordinator passed on the item from the merged response plan (project file
`reviews/2026-12-14-merged-opcerp-response-plan.md`, item CR-1a), with plan
v4-CR's CR-1 section as the spec.

Owner decision D1 (2026-12-14): react-i18next, and build the First-Run Setup
language step now. Implemented from plan v4-CR spec only; no third-party fork
code referenced. Clean-room rule: no session reads the fork's code, branches,
commits or website.

## Scope

1. Add react-i18next and a `t()` layer to the Core frontend.
2. Ship `en` only. Add an `en-XA` pseudo-locale for development and test,
   never offered in a production build.
3. Convert the app shell (sidebar, top bar, breadcrumbs, sign-in pages) and
   the Settings page.
4. First-Run Setup gets a "Select your language" step. It writes Core's
   existing company setting (`company_settings.locale`); no migration.
5. An ESLint no-literal-string rule as a ratchet: error in converted paths,
   listed in one config file.
6. English strings stay byte-identical, so Playwright stays green.

## Out of scope

- The per-user language stored on the server (D2, CR-1b). It needs a `users`
  column and a migration; `uom-rebuild` owns 107 and 108, so it waits.
- Converting other pages (CR-1c), translating backend error messages, and any
  language besides English.

## Done means

- The app renders identically in `en`.
- In `en-XA`, the shell and Settings show pseudo-text with no English left;
  a Vitest test proves it.
- The lint rule errors on a new literal in a converted path.
- Existing unit tests and Playwright smoke tests pass.
- A draft pull request; the owner merges.
