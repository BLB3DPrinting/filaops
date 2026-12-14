# One-click Core installer for non-developers: design note

Status: **DRAFT for owner sign-off.** No installer code is written until the
owner approves this note. The build is a separate, later step.

Date: 2026-12-14. Grounded in Core `main` at `d18a3f0`.

## Plain recap

Today a shop owner who wants FilaOps on a Windows PC has two choices, and both
assume a developer. `start-all.ps1` opens two console windows running the dev
servers. `docker-compose.yml` builds the images from source and falls back to
placeholder passwords.

This note designs a **Windows installer for v1** that:

- checks for Docker Desktop
- pulls pinned FilaOps images
- writes secrets that are unique to this PC
- runs the database migrations
- opens the browser on First-Run Setup

Running the same installer again is how the shop upgrades. Uninstalling keeps
the data unless the user explicitly asks to delete it.

Two owner decisions frame the note:

- **Docker Desktop first.** Docker Desktop is the v1 path, and nothing in v1 may block a later
  native distributable (v2). Section 6 sketches v2, including how PRO ships
  inside it.
- **Signed before public release.** The installer is code-signed before any public release. Section 7
  compares a standard OV certificate with Azure Artifact Signing, which was
  called Trusted Signing until 2026.

This note is also the outline for the "I'm not a dev" install video
(section 9).

Recommendations made in this note are **OWNER-UNCONFIRMED** until the owner
signs off. The open questions are in section 11.

---

## 1. What exists today (verified on `main` d18a3f0)

| Piece | What it does now | What matters for an installer |
| --- | --- | --- |
| `start-all.ps1` | Starts `start-backend.ps1` and `start-frontend.ps1` in two new PowerShell windows (uvicorn on :8000, Vite on :5173). | Dev only. It needs Python, Node and a local PostgreSQL. **Not a base for the installer.** |
| `docker-compose.yml` | Four services: `db` (postgres:16), `migrate`, `backend` and `frontend` (nginx on host port 80). | This is the base. The installer ships its own compose file derived from it (section 3.3). |
| `migrate` service | Runs `scripts/docker-migrate.sh`. That script runs Core `alembic upgrade head`, then PRO's migrations if `filaops_pro` is importable. It stops with a plain-language message when the database is newer than the code. | `backend` has `depends_on: migrate: service_completed_successfully`, so **migrations already run before the backend starts**. Keep this. |
| `backend` entrypoint | `scripts/docker-entrypoint.sh` downloads the PRO wheel and portal when `FILAOPS_LICENSE_KEY` is set, hands write directories to `appuser`, and runs `alembic upgrade head` again before uvicorn. | PRO is fetched at container start with the licence key. Nothing PRO-specific is in the image. |
| Secrets | `DB_PASSWORD` falls back to `changeme` and `SECRET_KEY` to `change-in-production`. `app/core/settings.py` refuses to start with these when `ENVIRONMENT=production`. In any other environment it swaps in a random key **for that process only**, so logins do not survive a restart. | The installer must write real secrets and set `ENVIRONMENT=production`. |
| Instance identity | `install_uuid` is kept in the `filaops_config` volume (`/var/lib/filaops/config`). It is the root of the key that encrypts stored secrets (`app/core/crypto.py`). | It is part of the data. The backup must include it, and uninstall must not delete it. |
| Uploads | Bind mount `./uploads`, relative to the compose folder. | The installer puts uploads in the data directory, not next to the program files. |
| Names | The `filaops-*` container names, the `filaops_pgdata` and `filaops_config` volumes and `filaops-network` are all fixed. | **ISSUE-012**: a second copy on the same PC silently takes over the first copy's database. The installer must detect an existing install (section 4). |
| Settings passthrough | `backend.environment` is a fixed list, so the MRP flags cannot be set from `.env`. | **ISSUE-009**. The installer's compose uses `env_file`. |
| Ports | `db` publishes `127.0.0.1:5432`, `backend` publishes `8000`, and `frontend` publishes `80`. | Port 80 is often taken on Windows (IIS, other tools), and 5432 by a local PostgreSQL. The installer must not need either (section 3.3). |
| Images | None are published. Compose uses `build:` from source. | **Prerequisite**: CI must publish versioned images (section 8, step 0). |
| Install method | `FILAOPS_INSTALL_METHOD` = `docker`, `tauri` or `manual` (`app/core/version.py`). It chooses the update instructions the UI shows. | A slot for a desktop shell already exists. The installer sets it (section 3.8). |
| First-Run Setup | With zero users, the SPA redirects to `/onboarding`, and `GET /api/v1/setup/status` returns `needs_setup: true` (`docs/FIRST-RUN-SETUP.md`). | The browser just opens the app root. The SPA does the redirect. |
| Update Now | On a stock Docker install, Update Now returns 503, and its dialog promises a backup the code never takes (a known issue found in a 7 Dec docs review). | The installer is the upgrade path, so the dialog should say so (section 3.8). |

Adjacent work that is **not** this installer: `filaops-deployments` has a
review-only Windows Docker Desktop package skeleton for the **local printer
bridge** (`scripts/local-windows-docker-package.ps1`). It is a different
component, but it has the same shape: a gated install preview, a placeholder
env file and a validator. The installer build should reuse its validator pattern rather than
invent a second one.

---

## 2. Owner decision: Docker Desktop for v1

Decided by the owner. Recorded here with the costs it brings.

**Why it fits v1.** It reuses the compose stack, the `migrate` service and the
entrypoint that already run in production on Linux. FilaOps doesn't own
PostgreSQL upgrades or a Python runtime on Windows.

**What it costs the user:**

- Docker Desktop must be installed. That needs administrator rights, WSL 2 and
  virtualization turned on in the BIOS, and usually one reboot.
- It is a roughly 500 MB download plus the images, and it uses RAM while
  running.

**Licence.** Docker Desktop is free for small businesses with "fewer than 250
employees AND less than $10 million in annual revenue" (Docker's licence page,
read 2026-12-14). Larger companies need a paid Docker subscription. The install
page and the installer's first screen say this in one line.

**Out of scope for v1:** macOS and Linux installers. Linux users keep the
compose path, and a Linux install from the website stays a separate item. The Windows installer reuses the same
images and installer compose file, so that path does not diverge.

---

## 3. v1 design

### 3.1 What the user downloads

A single signed **`FilaOps-Setup-<version>.exe`**.

The recommendation is an Inno Setup wrapper around PowerShell steps. Inno
Setup is free and gives us an Add/Remove Programs entry, an uninstaller, UAC
elevation and a progress UI. The PowerShell steps are signed scripts that the
installer runs.

Why not ship a `.ps1` alone:

- double-clicking a `.ps1` opens it in Notepad
- downloaded scripts carry Mark-of-the-Web and hit execution policy
- SmartScreen reputation attaches to a signed `.exe`

MSIX was considered and set aside for v1. It sandboxes file writes, and the
bootstrapper needs a machine-wide data directory, Docker CLI calls and
`RunOnce` after a reboot. MSIX remains an option for v2.

### 3.2 Layout on disk: the contract v2 keeps

| Path | Contents | Kept on uninstall |
| --- | --- | --- |
| `%ProgramFiles%\FilaOps\` | Installer scripts, `compose\filaops.compose.yml`, `VERSION`, `uninstall.exe` | No (replaced on every run) |
| `%ProgramData%\FilaOps\config\filaops.env` | All settings as `KEY=VALUE`, including generated secrets | **Yes** |
| `%ProgramData%\FilaOps\config\install.json` | `schema` (1), `install_id`, `installed_version`, `image_digests` (backend, frontend), `pro_version` (when PRO is loaded), `install_method`, `http_port`, `created_at`, `last_upgrade_at`, `last_backup` | **Yes** |
| `%ProgramData%\FilaOps\uploads\` | Bind-mounted to `/app/uploads` | **Yes** |
| `%ProgramData%\FilaOps\backups\` | Backup sets (section 3.6) | **Yes** |
| `%ProgramData%\FilaOps\logs\` | Installer logs, and the last `migrate` output kept per run | **Yes** |
| Docker volume `filaops_pgdata` | PostgreSQL data | **Yes** |
| Docker volume `filaops_config` | `install_uuid` and the licence cache | **Yes** |

The ACL on `config\` and on `backups\` allows Administrators, SYSTEM and the
installing user only. Inheritance from `%ProgramData%` is turned off on both,
so every file and folder created under them, including each new backup set,
gets that same restricted ACL. A backup set holds copies of the secrets.

The database stays in a Docker volume in v1. A Windows bind mount through
WSL 2 is slow for PostgreSQL and has ownership problems. v2 keeps its database
under `%ProgramData%\FilaOps\pgdata\`. A shop moves from v1 to v2 through the
backup format (section 6.4), which is also the supported path between
versions.

### 3.3 The installer's compose file

The installer ships `install/windows/compose/filaops.compose.yml`. It is
generated from `docker-compose.yml` by a script and checked in CI, so the two
files cannot drift. The differences:

- **`image:` pinned by digest** in place of `build:`, for both backend and
  frontend (for example `…/filaops-backend:4.5.0@sha256:…`).
- **Project name `filaops`**, set inside the file (`name: filaops`), so it
  never depends on the folder name. This closes the Windows half of ISSUE-012
  together with the check in section 4.
- **Settings come from `filaops.env` in two ways.**
  - The installer always runs Compose with `--env-file
    %ProgramData%\FilaOps\config\filaops.env`, so the file supplies
    `${...}` interpolation. A service `env_file` alone does not do that.
  - The secret entries use the required form, with no fallback:
    `${DB_PASSWORD:?}` and `${SECRET_KEY:?}` in `db`, `migrate`, `backend`
    and `DATABASE_URL`. A missing value then stops Compose instead of
    falling back to `changeme`.
  - `env_file:` on `migrate` and `backend` passes every other key, so new
    settings need no compose change. This closes ISSUE-009 for installer
    users.
  - The `environment:` block keeps only the keys that must be fixed for this
    stack, such as `DB_HOST: db`. An `environment:` entry overrides
    `env_file`, so the installer keeps that list short. A CI check of the
    generated file fails if a secret key has a `:-` fallback.
- **No published DB port.** Backups run through `docker exec`.
- **No published backend port.** nginx in `frontend` already proxies `/api`
  to it.
- **One HTTP port**, `127.0.0.1:${HTTP_PORT}:8080` by default. `HTTP_PORT`
  defaults to `8080`. The installer probes it and picks the next free port in
  `8080–8099`. It asks before binding to all interfaces for access from other
  PCs on the LAN. The prompt says plainly that v1 serves plain HTTP: with LAN
  access on, passwords and login cookies cross the network unencrypted, so
  only a trusted network should use it. It adds a Windows Firewall rule only
  if the user says yes. Whether v1 must include HTTPS before LAN access is
  offered at all is an owner decision (section 11, question 6).
- `uploads` bind-mounted from `%ProgramData%\FilaOps\uploads`.
- `FILAOPS_INSTALL_METHOD=docker` for now (see section 3.8).

Core's own `docker-compose.yml` stays as it is for developers and Linux
self-hosters.

### 3.4 First-run secrets

These are generated on the user's PC, once, and never shipped:

| Setting | How it is generated | Notes |
| --- | --- | --- |
| `SECRET_KEY` | 64 hex characters from `System.Security.Cryptography.RandomNumberGenerator` | Above the 32-character minimum in `settings.py`. |
| `DB_PASSWORD` | 32 characters from the same source, URL-safe alphabet | PostgreSQL stores it when the volume is **first** initialised. Changing it later locks the app out, so a re-run never regenerates it. |
| `DB_USER` / `DB_NAME` | `filaops` / `filaops` | Not secret. |
| `ENVIRONMENT` | `production` | Makes `settings.py` refuse a placeholder secret, so a broken env file fails loudly instead of giving logins that vanish on restart. |
| `COOKIE_SECURE` | `false` while serving plain HTTP | Browsers accept a Secure cookie on `http://localhost` but not on a LAN IP. HTTPS for LAN access is a later item, not v1. |
| `ALLOWED_ORIGINS` / `FRONTEND_URL` | `http://localhost:${HTTP_PORT}`, plus the LAN address if the user enabled it | |

The rules:

1. If `filaops.env` exists, the installer **reads it and keeps every value**.
   It only adds keys that a newer version introduces, with their defaults.
2. If `filaops.env` is missing but the `filaops_pgdata` volume exists, the
   install was half-removed. The installer does **not** generate a new
   password, which would lock out the existing database. It stops, explains
   the situation, and offers to restore `config\` from the newest backup set.
3. Secrets are never written to logs, `install.json`, command lines (they are
   passed through the env file) or the support bundle.
4. `install_uuid` is created by the backend itself in `filaops_config`, as it
   is today. The installer only makes sure the volume is backed up and
   preserved.

### 3.5 Install and upgrade flow (one script, idempotent)

Every step checks the current state first, so a re-run does only what is
missing. This is how upgrade, repair and resume after reboot all work.

```text
0. Lock            one run at a time (mutex in %ProgramData%\FilaOps\install.lock)
1. Preflight       Windows 10 22H2+/11 x64; virtualization on; free disk >= 10 GB;
                   read install.json if present -> mode = new | upgrade | repair | downgrade
2. Docker          docker CLI present? Desktop running? engine answers `docker info`?
                     missing  -> explain, open Docker's installer (or winget
                                 Docker.DockerDesktop), set RunOnce to resume this
                                 installer after the reboot, exit
                     stopped  -> start Docker Desktop, wait up to 3 min for the engine
3. Existing data   look for the filaops_pgdata volume and any filaops-* containers
                   not started by this install (ISSUE-012) -> stop and explain
4. Config          create %ProgramData%\FilaOps\...; write or merge filaops.env (3.4)
5. Images          docker compose pull (digest-pinned); show progress. The previous
                   version's images are kept until this run succeeds.
6. Database        the filaops_pgdata volume exists -> `docker compose up -d db`
                   (database only, no migrate) and wait for its healthcheck
                   (pg_isready), up to 2 min. Still unhealthy in upgrade or
                   repair mode -> stop the database and abort. Nothing is
                   migrated without a backup.
7. Backup          the database exists (upgrade, repair or adoption) ->
                   full backup set (3.6) from the database step 6 proved
                   healthy. Every run that starts `migrate` against existing
                   data backs up first, because a repair can still apply
                   pending PRO migrations. The condition is "the database
                   answers", not "a container exists": after an uninstall the
                   container is gone but the volume and data remain.
                   Backup fails -> abort; nothing has been migrated yet
8. Migrate + run   docker compose up -d
                   compose runs migrate (must exit 0) -> backend -> frontend
                   migrate exit != 0 -> save its log to logs\, show the message
                   docker-migrate.sh prints, leave the backend stopped, and
                   offer "Restore the previous version" (3.6a)
9. Health          poll http://localhost:PORT/api/v1/system/health for up to 3 min
10. Shortcuts      Start Menu: "FilaOps" (opens the browser), "FilaOps - Back up now",
                   "FilaOps - Stop", "FilaOps - Start"
11. Record         update install.json (installed_version, image_digests,
                   pro_version, last_upgrade_at). This is written on every
                   successful run, so it survives an uninstall that removes the
                   containers and images.
12. Browser        open http://localhost:PORT/ ; the SPA redirects to /onboarding
                   when GET /api/v1/setup/status says needs_setup
```

**Modes:**

- **upgrade**: the installed version is older than the installer. Steps 5 to
  8 do the upgrade.
- **repair**: the same version. Step 7 still backs up, because step 8 can
  apply pending PRO migrations. Step 8 recreates the containers.
- **downgrade**: the installed version is newer. The installer refuses and
  links to `docs/ROLLBACK.md`. A downgrade would hit the "migration mismatch"
  stop in `docker-migrate.sh` anyway.

**Migrations before the backend starts.** This is already guaranteed by
compose (`service_completed_successfully`). The installer adds two things:

- the backup in step 7, before any migration
- keeping the `migrate` output in `logs\`

That output is also a cheap first step towards a persistent migration
report.

**A gap for PRO installs, true of today's compose too.** `migrate` and
`backend` each download PRO separately at container start. If the download
fails in `migrate`, its entrypoint logs it and carries on in Community mode,
so `docker-migrate.sh` skips PRO's migrations and still exits 0. The backend
may then download and load PRO against tables PRO's migrations never created.
The compose gate alone does not prove PRO's migrations ran.

The fix belongs with the shared migration runner (section 6.2, item 3) and
keeps Community-mode startup:

- The runner writes a marker to the config volume after PRO's migrations
  succeed. The marker records the PRO package version and its alembic head.
- The backend entrypoint loads PRO only when that marker matches the PRO
  version it has. Otherwise it starts in Community mode and logs that PRO's
  migrations are pending.
- The installer's health step (9) reads the licence tier from the running
  app. If a key is set but PRO is not loaded, it tells the user and offers a
  re-run, which repeats the migration with PRO.

**The browser.** The installer does not decide what the user sees. It opens
the root, and Core's existing First-Run Setup takes over. The language step
planned for First-Run Setup lands there too, with no installer change.

### 3.6 Backup set (and 3.6a restore)

One script, `filaops-backup.ps1`, is used by upgrade, uninstall and the
"Back up now" shortcut. Its output is
`%ProgramData%\FilaOps\backups\<yyyyMMdd-HHmmss>\`, containing:

- `db.dump`: `pg_dump -Fc` run inside `filaops-db` and copied out, the same
  form as `docs/BACKUP-AND-RECOVERY.md`
- `config-volume.tar`: the `filaops_config` volume (`install_uuid` and the
  licence cache)
- `uploads.zip`
- `filaops.env` and `install.json`
- `manifest.json`: version, the backend and frontend **image digests of the
  installed version**, read from `install.json`, not from running containers, alembic revision(s) (`alembic current`, Core and PRO), file
  sizes and SHA-256 of each file

It keeps the newest 10 sets and asks before deleting older ones. This is also
the backup script, covering the real mounts, that the planned nightly backups
need.

Because the backup contains the secrets and `install_uuid`, the installer
says once, in plain words, to treat it like a password.

**3.6a Restoring the previous version.** Installer users have no Git checkout,
so the source-rebuild steps in `docs/ROLLBACK.md` do not apply to them.
`filaops-restore.ps1` is offered after a failed migration, and from the Start
Menu as "FilaOps - Restore a backup". It:

1. lists the backup sets, newest first, with the version each was taken from
2. checks the chosen set's SHA-256 values against its `manifest.json`
3. stops the stack with `docker compose down`, never `-v`
4. moves the current `filaops_pgdata` aside, as a renamed volume copy, rather
   than deleting it
5. restores `db.dump` into a fresh database container, then
   `config-volume.tar`, `uploads.zip`, `filaops.env` and `install.json`
6. starts the stack on the **image digests recorded in the manifest**. The
   previous images were kept in step 5 of the flow, and can be pulled again
   by digest if they are gone.
7. waits for health and opens the browser

**PRO after a restore.** PRO is not in the images. It is downloaded at start
from the licence server, which today serves only the current PRO wheel. So
the restore cannot promise the PRO version recorded in the backup. Two
outcomes are possible:

- The served PRO version matches the restored migration marker, and PRO loads.
- It is newer. The backend starts in Community mode under the marker rule
  (3.5). The restore's last screen says so: "PRO features are off until you
  run the installer again", and the re-run migrates PRO forward.

Pinning PRO by version needs the licence server to serve a requested version.
That is a later item, listed in section 8.

The moved-aside volume is removed only when the user confirms the restored
version works.

### 3.7 Uninstall: clean, keeps data

Uninstall runs from Add/Remove Programs or the Start Menu:

1. Prompt: **"Back up FilaOps before removing it?"** Yes is the default, and
   it runs `filaops-backup.ps1`.
2. `docker compose -p filaops down`. This is **never** run with `-v`.
3. Remove the FilaOps images (`docker image rm`). This is safe because they
   are re-pulled on reinstall.
4. Remove `%ProgramFiles%\FilaOps`, the shortcuts, the firewall rule (if one
   was added) and the Add/Remove entry.
5. **Kept:** `%ProgramData%\FilaOps\` (config, uploads, backups, logs) and the
   `filaops_pgdata` and `filaops_config` volumes. The last screen says where
   the data is, and that reinstalling picks it up again.
6. A separate, explicit option, **"Also delete all FilaOps data"**, is off by
   default and makes the user type `DELETE`. Only this option removes the
   volumes and `%ProgramData%\FilaOps`, after a final backup is offered.

Docker Desktop itself is never uninstalled. Other software may use it.

Reinstall finds `filaops.env` and the volumes and runs in **repair** or
**upgrade** mode, so the shop's data and logins come back.

### 3.8 Small Core changes the installer needs (part of the installer build)

- **Install method.** The installer sets `FILAOPS_INSTALL_METHOD=docker`
  today. The proposal is a new value, `windows-installer`, whose update
  instructions say "download the new installer and run it". Update Now would
  then be hidden for this method, which removes the 503 and the backup
  promise. **OWNER-UNCONFIRMED**: this is a small Core change.
- **Health endpoint.** The installer polls `/api/v1/system/health` through
  nginx. The installer build checks that this works unauthenticated through the proxy
  before relying on it, and otherwise uses `/api/v1/system/version`.
- No schema change and no migration.

### 3.9 PRO in v1

Nothing new. The shop enters the licence key in **Settings > License**, or
the installer's optional "I have a PRO key" field writes
`FILAOPS_LICENSE_KEY` to `filaops.env`. The backend entrypoint downloads the
PRO wheel at start, as it does on Linux today. The `migrate` service runs
PRO's migrations after Core's.

The installer contains no PRO code, so it can be public.

---

## 4. Existing installs and the ISSUE-012 guard

Before touching anything, step 3 of the flow checks two things:

- Does a `filaops_pgdata` volume exist that this install did not create
  (`install.json` is missing or its `install_id` differs)?
- Are `filaops-*` containers present whose compose project is not `filaops`?

If either is true, the installer stops and offers two choices. It changes
nothing until the user picks one:

- **adopt** the existing install. The user points the installer at that
  install's folder. The installer then:
  1. **Stops the old stack.** It runs `docker compose down` in that folder,
     under that folder's own project name, **without `-v`**, and checks that
     no `filaops-*` container remains. The fixed container names are then
     free, and nothing can write new uploads while the copy runs. The old
     app stays stopped through cutover.
  2. **Works out the database credentials.**
     - `DB_PASSWORD` is decided on its own. If the old `.env` sets it to a
       real value, that value is used. If it is missing or a placeholder
       (`changeme`), the old install ran on the compose default, and that is
       used.
     - The installer starts only the database and confirms it can sign in
       with that password.
     - If the password was a placeholder, the installer sets a newly
       generated one **inside the database** (`ALTER USER ... PASSWORD`).
     - The password that works is written to `filaops.env`.
     - `SECRET_KEY` is handled separately. A real value is kept. A missing or
       placeholder value is replaced with a generated one, and the only cost
       is that open sessions must log in again.
     - Other real settings in the old `.env` are copied across.
     - Neither works: the installer stops and changes nothing.
  3. Copies its `uploads\` folder into `%ProgramData%\FilaOps\uploads\`.
  4. Checks the copy file by file (count, size and SHA-256 against the
     source) before the new mount is used.
  5. Takes a full backup set (3.6) of the adopted database, config volume
     and copied uploads, **before any migration runs**.
  6. Starts the installer stack. Its `migrate` may move the schema forward.

  If any step fails, the installer stops. If migrations already ran, it
  restores the step 5 backup, so the schema matches the old version again.
  If it changed the database password, it puts the old one back. It then
  restarts the old stack, so the shop is no worse off. The old folder is left in place, and the user removes it
  later. Without the uploads, database records would point at files the new
  mount cannot see.
- **cancel.**

It never creates a second database alongside the first in v1. Running two
FilaOps instances on one PC is not a v1 goal.

---

## 5. Failure handling a non-developer can act on

| Failure | What the user sees |
| --- | --- |
| Virtualization off | "Turn on virtualization in your PC's BIOS. Here is how" (link), then exit. Nothing changed. |
| Docker Desktop not installed | Plain explanation of what it is and its licence line, an **Install Docker Desktop** button, and "this installer will continue after the restart". |
| Engine does not start in 3 min | "Open Docker Desktop and wait for 'Engine running', then click Retry." |
| Port in use | Picks the next free port automatically and says which. |
| Image pull fails | Retry with backoff, then "Check your internet connection". Nothing else changed. |
| Migration fails | The text from `docker-migrate.sh`, the path to the backup just taken, and the path to `logs\`. The backend stays stopped. |
| Health check times out | "FilaOps did not start." A **Save support bundle** button zips `logs\`, `docker compose ps` and the last 500 lines of each container log, with `filaops.env` **excluded**. |

---

## 6. v2 sketch: a distributable not tied to Docker Desktop (not built now)

### 6.1 Shape

- **Runtime:** a relocatable CPython (python-build-standalone), with Core's
  backend and its locked dependencies installed into it at build time.
- **Frontend:** the built SPA served as static files by the backend, or by a
  small bundled reverse proxy. The choice is left to the v2 design. Either way
  there is no nginx container.
- **Database:** bundled PostgreSQL binaries for Windows x64, running as a
  Windows service `FilaOpsDB` on a loopback port. The data lives in
  `%ProgramData%\FilaOps\pgdata\`.
- **Launcher:** a tray app with Open, Back up now, Check for updates and
  Quit. Core already knows a desktop install method: `tauri` in
  `app/core/version.py`, documented in `docs/user-guide/system-settings.md`.
  So a Tauri shell is the likely launcher. The agent policy lists a
  `filaops-relay` repo as the "desktop relay/installer/runtime shell". **Its
  state is UNVERIFIED, because this session could not read that repo.** The
  v2 design starts by reading it.
- **Packaging:** a signed MSI or MSIX with the same Add/Remove behaviour as
  v1.
- **What we take on:**
  - PostgreSQL minor updates shipped with each release
  - **major upgrades through `pg_upgrade`** run by the installer, with a backup
    first
  - Windows service management
  - a bigger support surface

  This is the cost the Docker-first decision deferred.

### 6.2 What v1 must keep identical so v2 is not blocked

1. **Config format.** `filaops.env` (`KEY=VALUE`, the same keys) plus
   `install.json` with a `schema` number. v2 reads the same files from the
   same place. Nothing in v1 may put settings anywhere else, such as compose
   overrides or the Windows registry.
2. **Data directory.** `%ProgramData%\FilaOps\{config,uploads,backups,logs}`
   as in section 3.2. v2 adds `pgdata\` and `plugins\`.
3. **Migration runner.** In the installer build, the logic of `docker-migrate.sh` moves into
   one Python entry point, `python -m app.migrate`:
   - the newer-database check and its message
   - Core `alembic upgrade head`
   - PRO migrations when the plugin is importable
   - writing the per-run report to the log directory

   `docker-migrate.sh` becomes a one-line wrapper around it. v1's `migrate`
   container and v2's launcher then call the same code. This is the one v1
   change that matters most for v2.
4. **Backup set format.** The section 3.6 layout and `manifest.json`, so a v1
   backup restores into v2.
5. **Install method value.** Each shape stamps `FILAOPS_INSTALL_METHOD`, so
   Core shows the right update instructions.

### 6.3 How PRO ships inside v2

Core stays public under its licence whatever the packaging. A distributable
protects nothing in Core. Protection applies to PRO only.

- **Delivery.** Keep today's model: no PRO code in the installer. The licence
  key downloads the PRO wheel from the licence server into
  `%ProgramData%\FilaOps\plugins\`, and Core loads it through the existing
  generic `FILAOPS_PRO_MODULE` hook. One public installer then serves both
  tiers, and PRO updates do not need a new installer. An offline bundle (the
  wheel shipped next to the installer for air-gapped shops) is an option, not
  the default.
- **Integrity.** The PRO wheel is signed at build time. The generic plugin
  loader verifies a detached signature against a public key the installer
  ships, before import. This is generic plugin-signature checking in Core,
  with no PRO-specific code, so it respects the rule that Core never depends
  on PRO.
- **Protection of PRO's code.** Build the PRO wheel as compiled extension
  modules (Cython or Nuitka) rather than `.py` files, per platform. Today it
  is `py3-none-any`. This raises the cost of copying. It does not make it
  impossible, which the licence terms cover.
- **Licence check.** Unchanged: the server check plus the local licence cache
  in the config directory, with the existing grace period.

### 6.4 Moving from v1 to v2

The v2 installer detects a v1 install (`install.json` with
`install_method: windows-installer` or `docker`). It then:

1. takes a v1 backup set through Docker
2. restores `db.dump` into the bundled PostgreSQL
3. extracts `config-volume.tar` into `config\`
4. runs the shared migration runner
5. offers to remove the v1 containers and volumes, after the user confirms the
   v2 app opened with their data

---

## 7. Owner decision: code signing

What gets signed:

- the installer `.exe`, the uninstaller and every `.ps1` the installer runs
  (all with a timestamp)
- later, every v2 binary and the PRO wheel signature key

Optionally later, the images too (cosign). That is not required for v1.

| | Standard OV certificate | Azure Artifact Signing (was Trusted Signing) |
| --- | --- | --- |
| Cost | About $130–$400 a year from the major CAs, some plus a hardware token (about $380 at one CA). Budget CAs are lower. | Basic tier about **$9.99 a month** (about $120 a year), 5,000 signatures a month. A Premium tier has 100,000. Microsoft's price page showed no figures when read, so the price is from Microsoft Learn and third parties. |
| Who can get it | Any organisation that passes CA validation | Organisations in the US, Canada, EU and UK. Individuals in the US and Canada only. A US company qualifies by country. |
| Key storage | Must be on a hardware token or HSM since June 2023 (CA/B Forum). Signing from CI then needs a cloud HSM or the CA's cloud signing service. | Microsoft holds the keys. CI signs through an Azure identity with no token. |
| Certificate life | 460 days at most for certificates issued from March 2026, then reissue | Short-lived certificates renewed by Microsoft. The publisher identity stays the same. |
| SmartScreen | Reputation builds over downloads. No instant trust. | The same: reputation builds over time, and Microsoft says initial warnings are expected. |
| EV? | EV lost its instant SmartScreen bypass in 2024, so it is not worth the premium for us | n/a |
| Setup effort | CA validation takes several business days, plus token shipping or cloud-signing setup | Azure subscription and identity validation. One developer's write-up (Nov 2026) reports 12+ hours, a D-U-N-S number, and strict matching of legal name and address. |
| Signs `.ps1` too | Yes (`Set-AuthenticodeSignature` with the certificate) | UNVERIFIED for our exact toolchain. Check before relying on it. If it can't, sign only the `.exe` and embed the scripts in it. |

**Recommendation (OWNER-UNCONFIRMED): Azure Artifact Signing, Basic tier, in
the company's name.**

- It is cheaper.
- It needs no hardware token, so it can sign from CI (CircleCI) without a
  token on someone's desk.
- SmartScreen behaviour is the same as OV.

**Fallback:** an OV certificate from a CA that offers cloud signing, if
identity validation stalls. Two things to check with Microsoft before paying:

- the organisation validation requirements (business age, D-U-N-S)
- `.ps1` support

Either way, **no public installer ships unsigned**. Internal test builds
may be unsigned and are labelled as such.

SmartScreen will warn on the first releases with either option. The install
page and the video show the "More info → Run anyway" screen once, honestly,
until reputation builds.

---

## 8. Installer build plan (after sign-off)

Each step is a separate PR. The sizes are estimates.

| # | PR | Repo | Size | Notes |
| --- | --- | --- | --- | --- |
| 0 | Publish versioned backend and frontend images (tag plus digest) to a registry on release | Core CI (CircleCI; GitHub Actions is billing-locked) | M | Prerequisite. Registry choice: GHCR is the default, owner to confirm. |
| 1 | Shared migration runner `python -m app.migrate`; `docker-migrate.sh` becomes a wrapper; per-run report file | Core | S–M | Same behaviour and same messages. Tests cover the newer-DB message. |
| 2 | `FILAOPS_INSTALL_METHOD=windows-installer` and its update instructions; hide Update Now for it | Core | S | |
| 3 | `install/windows/`: compose generator and its CI drift check, the backup script, the install/upgrade/uninstall scripts | Core | L | Scripts testable with Pester. Paths under `install/` are covered by the provenance CI check. |
| 4 | Inno Setup project, signing step in CI, support bundle | Core | M | Needs the signing account from section 7. |
| 5 | Install page and the video script | Core docs | S | |
| 6 | Licence server serves a requested PRO version, so a restore can pin PRO (3.6a) | PRO | S | Optional; until then a restore may start in Community mode. |

Where the Windows installer lives: the **Core repo, `install/windows/`**, because it contains no PRO
code. Release assets go on the Core GitHub release next to the source.
OWNER-UNCONFIRMED.

**Acceptance for the installer build**, run on clean Windows 10 and Windows 11 VMs:

1. A fresh PC with no Docker gets the Docker prompt, survives the reboot,
   resumes, and opens First-Run Setup with no command typed.
2. `filaops.env` has unique secrets and `ENVIRONMENT=production`. A restart
   keeps the user logged in.
3. A re-run on the same version changes nothing in the data. The containers
   are recreated and the secrets are unchanged.
4. A re-run with a newer version takes a backup, migrates, and the backend
   starts only after `migrate` exits 0. Forcing a failing migration leaves the
   backend stopped and shows the message.
5. Uninstall with default options leaves the volumes and
   `%ProgramData%\FilaOps`. Reinstall comes back with the same data and
   logins.
6. Uninstall with "delete all data" removes everything only after `DELETE` is
   typed.
7. A second checkout's compose already running on the PC is detected, and
   nothing is touched (ISSUE-012).
8. Port 8080 taken: the installer picks 8081 and says so.
9. The signed `.exe` shows the company as publisher in the UAC prompt.
10. After a forced migration failure, "Restore the previous version" brings
    back the prior version's data and images, and the app opens.
11. Uninstall with default options, then install a newer version: the
    database starts before the backup, and the backup completes.
12. With a licence key set and PRO's download blocked during `migrate` only,
    the backend starts in Community mode and the installer reports that
    PRO's migrations are pending.
13. A fresh install's `db`, `migrate` and `backend` containers run with the
    generated secrets (checked with `docker inspect`), never `changeme`.

---

## 9. "I'm not a dev" video outline

1. "You need a Windows 10 or 11 PC. Docker Desktop is free for shops under
   250 people and $10M revenue."
2. Download `FilaOps-Setup.exe` from the site. Show the SmartScreen screen if
   it appears.
3. Run it. It installs Docker Desktop for you. Restart when asked, and it
   picks up where it left off.
4. Wait for "FilaOps is ready". The browser opens by itself.
5. First-Run Setup: create the admin account and optionally load example
   data.
6. "Where is my data?" Show `ProgramData\FilaOps` and the **Back up now**
   shortcut.
7. "How do I update?" Download the new installer and run it. It backs up
   first.
8. "How do I remove it?" Add/Remove Programs keeps your data unless you tick
   delete.

---

## 10. Out of scope

Out of scope for this note and for the installer build:

- macOS and Linux installers
- HTTPS on the LAN
- multiple instances on one PC
- automatic background updates (v2's tray app)
- the printer bridge package (`filaops-deployments`)
- any production server change

---

## 11. Open questions for the owner

Each question has a recommended answer.

1. **Signing:** Azure Artifact Signing Basic in the company's name, with OV as the
   fallback? *Recommended: yes.*
2. **Registry for images:** GHCR (public images)? *Recommended: yes.*
3. **Default HTTP port** `8080`, localhost only unless the user opts into LAN
   access? *Recommended: yes.*
4. **New install method value** `windows-installer`, a small Core change?
   *Recommended: yes.*
5. **Installer home:** the Core repo, `install/windows/`, with assets on the
   Core release? *Recommended: yes.*
6. **LAN access in v1:** offer it over plain HTTP with the warning in section
   3.3, or hold LAN access until HTTPS is added? *Recommended: offer it, off by
   default, with the warning.*

## Sources (read 2026-12-14)

- Microsoft Learn, *Code signing options for Windows app developers*
  (updated 2026-11-10): learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options
- Azure Artifact Signing pricing page (tier quotas; prices not rendered):
  azure.microsoft.com/en-us/pricing/details/artifact-signing/
- W. J. Bowman, *So you want to sign up for Azure Artifact Signing*
  (2026-11-19): williamjbowman.com/blog/2026/11/19/so-you-want-to-sign-up-for-azure-artifact-signing-formerly-trusted-signing/
- My-SSL, *Code signing certificate price* (vendor page; 460-day cap from
  2026-03-01, HSM rule from 2023-06-01): my-ssl.com/learn/code-signing-certificate-price
- Docker, *Docker Desktop license agreement*: docs.docker.com/subscription/desktop-license/
