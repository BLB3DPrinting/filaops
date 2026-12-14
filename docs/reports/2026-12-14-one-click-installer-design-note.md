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
  `service_completed_successfully`. That gate covers Core's migrations
  only. If the PRO download fails in `migrate`, PRO's migrations are
  skipped, but the backend can still load PRO later. The note (section 3.5)
  adds a marker so the backend loads PRO only after its migrations ran.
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

CodeRabbit did not run on the draft. The owner marked the PR ready and
triggered a review on f009491: 7 findings (5 major, 2 minor), all in the
inline comments, none outside the diff. All 7 are applied in the next commit.

## Drafted replies for the review threads (the owner posts them)

1. Compose interpolation (plan, around line 151): Applied. The installer
   always passes `--env-file` for interpolation. Secret entries use `${VAR:?}`
   with no fallback. `env_file` carries the rest, and a CI check rejects `:-`
   fallbacks on secrets. Acceptance test 13 covers it.
2. LAN-access disclosure (plan, around line 157): Applied. The prompt now
   says passwords and cookies cross the LAN unencrypted, and HTTPS-before-LAN
   is open question 6 for the owner.
3. Database must run before the upgrade backup (plan, around line 211):
   Applied. The new order is pull images, start only `db` and wait for
   pg_isready, then back up if the database answers. Acceptance test 11
   covers it.
4. Rollback for installer users (plan, around line 215): Applied. Section
   3.6a is an installer restore that uses the image digests recorded in the
   backup manifest, with no Git checkout. Acceptance test 10 covers it.
5. Backup ACL (plan, around line 253): Applied. `backups\` gets the same
   restricted ACL as `config\`, with inheritance off.
6. Uploads on adoption (plan, around line 329): Applied. Adoption copies the
   old `uploads\` folder and verifies it file by file before the new mount is
   used.
7. PRO migration guarantee (report, around line 39): Applied. Section 3.5 now
   states the gap, which also exists in today's compose, and adds a
   migration marker so the backend loads PRO only after its migrations ran.
   Community-mode startup is kept. Acceptance test 12 covers it.

### Second review (on c405949): 6 findings (5 major, 1 minor), all applied

8. Database health before an upgrade (plan, around line 234): Applied. If
   the database is still unhealthy after step 6 in upgrade or repair mode,
   the run aborts. (Round 3 extended the backup to repair mode and adoption,
   so every run that migrates existing data backs up first.)
9. Image digests after uninstall (plan, around line 306): Applied. Each
   successful run records the digests and the PRO version in `install.json`.
   The backup manifest reads them from there, not from running containers.
10. PRO version on restore (plan, around line 329): Applied as a stated
    limit. The licence server serves only the current PRO, so after a
    restore the app may start in Community mode until a re-run. The restore
    says so on screen. Pinning PRO by version is a new optional build item 6.
11. Old containers during adoption (plan, around line 395): Applied. Adoption
    first runs `docker compose down` (no `-v`) for the old folder's project,
    and checks that no `filaops-*` container remains.
12. Uploads written during the copy (plan, around line 398): Applied. The
    old stack is stopped before the copy and stays stopped through
    verification and cutover.
13. Adoption without a usable `.env` (plan, line 397): Applied. If the old
    install ran on placeholder defaults, the installer signs in with them and
    sets a new generated password inside the database. It generates a new
    SECRET_KEY, and puts the old password back if a later step fails.

### Third review (on 2d29cbd): 3 findings (2 major, 1 minor), all applied

14. Repair mode could migrate without a backup (report, around line 111):
    Applied. Step 7 now backs up whenever the database exists, in upgrade,
    repair or adoption. Reply 8 is corrected to match.
15. Adoption backup before migration (plan, line 435): Applied. Adoption
    takes a full backup set before starting the installer stack. On failure
    it restores that backup before restarting the old stack.
16. `DB_PASSWORD` judged with the whole `.env` (plan, around line 423):
    Applied. `DB_PASSWORD` and `SECRET_KEY` are now each decided on their
    own.
