# Report: CR-5 one-click installer design note

Permission mode: auto (Claude Code cloud session, project thread). Branch
`claude/project-thread-5ucryh` from Core `main` at d18a3f0. Docs only: no
code, no migration, no dependency change.

Kickoff: `docs/kickoffs/2026-12-14-cr5-installer-design-note.md`.

## What changed

- Added `docs/plans/2026-12-14-one-click-installer-design.md`, the design note
  for owner sign-off.
- Added the kickoff and this report.

## What the note recommends (all OWNER-UNCONFIRMED until sign-off)

- A signed Inno Setup `.exe` that runs signed PowerShell steps. Data lives in
  `%ProgramData%\FilaOps`, and the database stays in Docker volumes.
- An installer compose file with digest-pinned images, `env_file`, a fixed
  project name and one localhost HTTP port. It has no published DB or backend
  port.
- Secrets are generated once and never regenerated. `ENVIRONMENT=production`.
- Re-runs are idempotent: new, upgrade (backup first), repair, or refused
  downgrade.
- Uninstall offers a backup and never removes volumes unless the user types
  DELETE.
- For v2, keep these identical: the config format, the data directory, the
  backup format and one shared migration runner (`python -m app.migrate`).
- PRO in v2: still downloaded with the licence key, signature-checked by a
  generic loader, and compiled.
- D7: Azure Artifact Signing Basic in the LLC's name, with OV as the fallback.

## Facts checked against the code

- The `migrate` service gates the backend through
  `service_completed_successfully`: `docker-compose.yml`.
- `docker-migrate.sh` runs Core migrations, then PRO migrations, and stops on
  a newer database.
- The placeholder-secret refusal in production, and the temporary key
  elsewhere: `backend/app/core/settings.py`.
- `install_uuid` is in the config volume and is the root of the crypto key:
  `app/core/crypto.py` and `app/core/license_cache.py`.
- `FILAOPS_INSTALL_METHOD` takes `docker`, `tauri` or `manual`:
  `app/core/version.py`.
- ISSUE-009 and ISSUE-012: `KNOWN_ISSUES.md`.
- No image publishing exists in `.circleci/config.yml` or the workflows.

## Not verified

- The `filaops-relay` repo, which the agent policy lists as the desktop shell.
  It is not reachable from this session.
- Whether Azure Artifact Signing signs `.ps1` with our toolchain, and its
  organisation-validation requirements.
- The uncommitted `windows-install` worktree on the owner's PC (kickoff
  10 Dec). It is not readable from the cloud. It overlaps this note, and
  reconciling the two is open question 6.

## Status checks

Recorded at the time of writing, before push: no checks had run. The results
after push are given in the thread reply and the PR.
