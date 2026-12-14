# Report: one-click Windows installer design note

Permission mode: auto (Claude Code cloud session). Branch
`claude/project-thread-5ucryh` from Core `main` at d18a3f0. Docs only: no
code, no migration, no dependency change.

Kickoff: `docs/kickoffs/2026-12-14-one-click-installer-design-note.md`.

## What changed

- Added `docs/plans/2026-12-14-one-click-installer-design.md`, the design note
  for owner sign-off.
- Added the kickoff and this report.

## What the note recommends (all OWNER-UNCONFIRMED until sign-off)

- **Installer.** A signed Inno Setup `.exe` that runs signed PowerShell
  steps. Data lives in `%ProgramData%\FilaOps`, and the database stays in
  Docker volumes.
- **Compose file.** The installer ships its own compose file with
  digest-pinned images, `env_file`, a fixed project name and one localhost
  HTTP port. It publishes no database or backend port.
- **Secrets.** Generated once and never regenerated. `ENVIRONMENT=production`.
- **Re-runs.** Idempotent. Each run is a new install, an upgrade (with a
  backup first) or a repair. A downgrade is refused.
- **Uninstall.** Offers a backup first. It never removes the data volumes
  unless the user types DELETE.
- **v2.** Keep the config format, data directory, backup format and one
  shared migration runner (`python -m app.migrate`) identical.
- **PRO in v2.** Still downloaded with the licence key. It is checked by a
  generic signature loader and shipped as compiled modules.
- **Code signing.** Azure Artifact Signing Basic, with an OV certificate as
  the fallback.

## Facts checked against the code

- `docker-compose.yml`: the `migrate` service gates the backend through
  `service_completed_successfully`.
- `docker-migrate.sh`: runs Core migrations, then PRO migrations, and stops
  when the database is newer than the code.
- `backend/app/core/settings.py`: refuses placeholder secrets in production
  and uses a temporary key elsewhere.
- `app/core/crypto.py` and `app/core/license_cache.py`: `install_uuid` lives
  in the config volume and is the root of the crypto key.
- `app/core/version.py`: `FILAOPS_INSTALL_METHOD` takes `docker`, `tauri` or
  `manual`.
- `KNOWN_ISSUES.md`: ISSUE-009 and ISSUE-012.
- No image publishing exists in `.circleci/config.yml` or the workflows.

## Not verified

- The desktop shell repository named in `AGENT_POLICY.md`. It is not
  reachable from this session.
- Whether Azure Artifact Signing signs `.ps1` files with our toolchain.
- Azure Artifact Signing's organisation-validation requirements.

## Status checks

First push (3df8d3f):

| Check | Result |
| --- | --- |
| core-pro-guard | success |
| core-guardrails | success |
| core-version-parity | success |
| core-diff | success |
| core-backend-static | success |
| core-dependency-audit | success |
| core-frontend-build | success |
| core-frontend-unit | success |
| codeql-python | success |
| codeql-javascript-typescript | success |
| codeql-upload | success |
| core-backend-tests | pending when last read |

CodeRabbit did not run, because it skips draft PRs.
