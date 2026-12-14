# Installation & Setup

Get FilaOps running on your server or local machine. The recommended path is
**Docker Compose** — it handles the database, migrations, and both servers in
one command. A **manual (bare-metal)** path is also documented for developers
or environments where Docker is not available.

## Prerequisites

### Docker path (recommended)

| Software | Minimum version | Notes |
|---|---|---|
| **Docker** | 20.10 or newer | Desktop or Engine |
| **Docker Compose** | v2 (the `docker compose` plugin) | `docker-compose` v1 is not supported |
| **Git** | any | To clone the repository |

### Manual path

| Software | Minimum version | Purpose |
|---|---|---|
| **Python** | 3.11 or newer | Backend runtime |
| **Node.js** | 24 LTS (24.x) or newer | Frontend build |
| **PostgreSQL** | **16** or newer | Database (16+ required) |
| **Git** | any | Clone the repository |

!!! warning "PostgreSQL 16 required"
    FilaOps uses PostgreSQL-specific features (JSONB, array types) and its
    migration history targets PostgreSQL 16+. SQLite and MySQL will not work.
    The `.env.example` and `docker-compose.yml` both default to `postgres:16`.

**Download links:**

- Docker Desktop: [docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/)
- Python: [python.org/downloads](https://www.python.org/downloads/)
- Node.js: [nodejs.org](https://nodejs.org/)
- PostgreSQL: [postgresql.org/download](https://www.postgresql.org/download/)

---

## Option A — Docker Compose (recommended)

This is the fastest path and the one used in production. Docker handles
PostgreSQL, runs database migrations automatically before the backend starts,
and serves the React frontend on port 80.

### Step 1: Clone the repository

```bash
git clone https://github.com/BLB3DPrinting/filaops.git
cd filaops
```

### Step 2: Create your environment file

```bash
cp backend/.env.example .env
```

Then open `.env` and set **two required secrets**. With
`ENVIRONMENT=production` the application refuses to start if either is empty
or left at a placeholder value:

```bash
# Generate a secure random SECRET_KEY:
openssl rand -hex 32

# Generate a secure DB_PASSWORD:
openssl rand -hex 24
```

Paste the output into your `.env`:

```ini
SECRET_KEY=<paste output here>
DB_PASSWORD=<paste output here>
```

!!! tip "One-liner to append both secrets"
    ```bash
    echo "SECRET_KEY=$(openssl rand -hex 32)" >> .env
    echo "DB_PASSWORD=$(openssl rand -hex 24)" >> .env
    ```
    On Windows without OpenSSL, use Python:
    ```powershell
    python -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))" >> .env
    python -c "import secrets; print('DB_PASSWORD=' + secrets.token_hex(24))" >> .env
    ```

!!! warning "Do not skip `SECRET_KEY`"
    `SECRET_KEY` signs every login token, so keep it secret and never reuse a
    value from an example. `docker compose up` does not stop you if it is
    missing, but FilaOps never signs logins with an empty or placeholder key.
    Outside production it starts with a temporary random key instead and logs
    an error. That key changes on every restart, so every restart signs
    everyone out, and the [Security Audit](users-and-permissions.md#security-audit)
    reports a failed check until you set a real key. Setting or changing the key
    later signs everyone out once.

The full list of supported environment variables is in `backend/.env.example`
with inline comments. The most common ones to review before first boot:

| Variable | Default | When to change |
|---|---|---|
| `DB_NAME` | `filaops` | If you want a different database name |
| `ALLOWED_ORIGINS` | `http://localhost,http://localhost:5173` | Add your server's hostname for remote access |
| `FRONTEND_URL` | `http://localhost` | Set to your public URL |
| `ENVIRONMENT` | `development` | Set to `production` for live deployments |

### Step 3: Start FilaOps

```bash
docker compose up -d
```

Docker Compose starts four services in dependency order:

1. **`db`** — PostgreSQL 16, with a health check that gates the next step.
2. **`migrate`** — runs `alembic upgrade head` (Core migrations) and exits cleanly. The backend does not start until this completes successfully.
3. **`backend`** — FastAPI on port 8000, served via uvicorn with `--proxy-headers`.
4. **`frontend`** — pre-built React SPA served on port 80.

!!! note "First boot takes longer"
    Docker pulls images and builds the backend and frontend containers on first
    run. Subsequent starts are fast. Watch progress with:
    ```bash
    docker compose logs -f
    ```

### Step 4: Verify

Open **http://localhost** in your browser. On a fresh database FilaOps
redirects you to the **Onboarding Wizard** at `/onboarding`.

You can also check the backend health endpoint directly:

```
http://localhost:8000/health
```

A healthy response looks like:

```json
{
  "status": "healthy",
  "checks": { "database": "ok" },
  "version": "4.4.0"
}
```

![Docker Compose first boot — browser at http://localhost showing the Onboarding Wizard step 1](../assets/screenshots/setup/01-onboarding-wizard-step1.png)

---

## Option B — Manual (bare metal)

Use this path for local development or when you cannot run Docker.

### Step 1: Clone the repository

```bash
git clone https://github.com/BLB3DPrinting/filaops.git
cd filaops
```

### Step 2: Create the database

=== "psql (command line)"

    ```bash
    psql -U postgres -c "CREATE DATABASE filaops;"
    ```

=== "pgAdmin (GUI)"

    1. Open pgAdmin and connect to your server.
    2. Right-click **Databases** and choose **Create > Database**.
    3. Name it `filaops` and click **Save**.

### Step 3: Configure the backend

```bash
cd backend
cp .env.example .env
```

Edit `backend/.env`. At minimum set your database credentials and a secret key:

```ini
# Use individual variables (recommended):
DB_HOST=localhost
DB_PORT=5432
DB_NAME=filaops
DB_USER=postgres
DB_PASSWORD=your_actual_password

# OR a full connection URL (overrides the individual variables above):
# DATABASE_URL=postgresql+psycopg://postgres:your_actual_password@localhost:5432/filaops

# Required — generate with: openssl rand -hex 32
SECRET_KEY=<your-generated-key>

# Token lifetime (default: 30 minutes)
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Origins the browser is allowed to contact the API from
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
FRONTEND_URL=http://localhost:5173
```

!!! warning "Driver name in the connection URL"
    The connection URL must use the `postgresql+psycopg://` scheme (psycopg3),
    not `postgresql+psycopg2://`. The old driver name will cause an import error
    at startup.

### Step 4: Install backend dependencies

```bash
# From the backend/ directory:
python -m venv venv

# Activate the virtual environment
# Windows:
.\venv\Scripts\Activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### Step 5: Run database migrations

```bash
# Still in backend/ with the venv active:
alembic upgrade head
```

You should see a series of lines ending with the current head revision. The
final line looks like:

```
INFO  [alembic.runtime.migration] Running upgrade <prev> -> <head>, ...
```

!!! warning "If alembic reports a mismatch"
    `Can't locate revision` means the database was last upgraded by a newer
    version of FilaOps than the code you are running, or by a version whose
    migrations this one does not have. If the database holds data you need, do
    not drop it: check out the newer version again, or restore the backup you
    took before upgrading
    ([Rollback guide, section 3](../ROLLBACK.md#3-emergency-database-restore)).
    On a new install whose database you do not need, dropping and recreating
    it deletes everything in it; then re-run `alembic upgrade head`.

### Step 6: Start the backend

```bash
# backend/ directory, venv active:
uvicorn app.main:app --reload
```

Expected output:

```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Application startup complete.
```

### Step 7: Install frontend dependencies and start the dev server

Open a **second terminal**:

```bash
cd frontend
npm install
npm run dev
```

Expected output:

```
VITE v5.x.x  ready in xxx ms

  ➜  Local:   http://localhost:5173/
```

### Step 8: Verify

Open **http://localhost:5173** in your browser. On a fresh database FilaOps
redirects to the Onboarding Wizard.

**Checklist:**

- [ ] Backend responds at `http://127.0.0.1:8000/health` with `"status": "healthy"`
- [ ] Frontend loads at `http://localhost:5173`
- [ ] No database errors in the backend terminal
- [ ] The Onboarding Wizard appears at `/onboarding`

---

## The Onboarding Wizard

The first time FilaOps detects zero users in the database, every visit
redirects to `/onboarding`. The wizard walks you through nine steps — all
optional except Steps 1 and 2:

| Step | Title | Required? |
|---|---|---|
| 1 | Select Your Language | Yes |
| 2 | Create Admin Account | Yes |
| 3 | Load Example Data | Optional (recommended) |
| 4 | Import Products (CSV) | Optional |
| 5 | Import Customers (CSV) | Optional |
| 6 | Import Orders (CSV) | Optional |
| 7 | Import Inventory (CSV) | Optional |
| 8 | Connect Your First Printer | Optional |
| 9 | Complete | — |

### Step 1 — Select Your Language

Pick the interface language and click **Continue**. Only English ships today.
The choice is saved as the company locale with the next step and is editable
later in **Admin → Settings → Regional Settings**.

### Step 2 — Create Admin Account

Fill in the following fields:

- **Your Name** — first and last name; displayed in the UI
- **Email Address** — used to log in; must be a valid email format
- **Password** — must satisfy all four requirements shown on screen:
    - At least 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one number
    - At least one special character (e.g. `!@#$%^&*`)
- **Confirm Password**
- **Company Name** *(optional)* — saved to company settings immediately; editable later in **Admin → Settings**
- **Currency** — controls how amounts appear on invoices and reports (e.g. USD, EUR, GBP). Editable later in **Admin → Settings**
- **Locale** — controls date and number formatting (e.g. `en-US`, `en-GB`, `fr-FR`). Editable later in **Admin → Settings**

Click **Create Account & Continue**. FilaOps creates the admin user, saves your
currency and locale to company settings, and advances to Step 3. You are
logged in automatically.

![Onboarding wizard — Create Admin Account showing name, email, password, company name, currency, and locale fields](../assets/screenshots/setup/02-onboarding-step1-account.png)

!!! note "The wizard appears only once"
    Once the first admin account exists, `/api/v1/setup/status` returns
    `needs_setup: false` and the onboarding route redirects every visitor to
    `/admin/login`. There is no way to re-run the wizard without resetting the
    database.

### Step 3 — Load Example Data (recommended)

FilaOps can seed your database with a starter dataset built around BambuLab
materials:

- **18 material types** — PLA Basic, PLA Matte, PLA Silk, PETG, ABS, ASA, TPU, PA-CF, PC, and more
- **15 colors** — Black, White, Gray, Red, Blue, Green, Yellow, Orange, Purple, Pink, Brown, Gold, Silver, Clear
- **24 material + color SKUs** — pre-linked combinations, all starting at 0 on-hand; update quantities to start using them
- **Example catalog items** — covering packaging, hardware, and finished goods categories

Check **Yes, load example data (recommended)** and click **Load Example Data**,
or uncheck it and click **Skip This Step** to start with an empty catalog.

!!! tip "Skipping seed data"
    If you skip, you can still add materials manually. When creating a material,
    use the **"+ Create new color for this material"** link in the material form
    to add colors on demand.

### Steps 3–6 — CSV Imports (optional)

Each step accepts a CSV file. If you have no file ready, click
**Skip This Step** to continue. All of these imports are also available after
setup from the relevant admin pages.

| Step | Admin page | Required CSV columns |
|---|---|---|
| Products | Admin → Items | SKU, Name, Description, Item Type, Unit, Standard Cost, Selling Price |
| Customers | Admin → Customers | Email, First Name, Last Name, Company, Phone, Address fields |
| Orders | Admin → Orders | Order ID, Customer Email, Product SKU, Quantity |
| Inventory | Admin → Inventory | SKU, Location, Quantity |

For the Orders step, select your **Order Source** from the dropdown before
uploading: Manual / Generic, Squarespace, WooCommerce, Etsy, or TikTok Shop.

### Step 8 — Connect Your First Printer (optional)

Register a printer so FilaOps can track print jobs and material consumption.
On Community edition, **Bambu Lab** and **Generic / Other** brands are
available. Additional brands (Klipper, OctoPrint, Prusa, Creality) require a
PRO license and can be added later from **Operations > Printers**.

Fill in:

- **Printer Name** — a display label, e.g. "X1C Bay 1"
- **Brand** — Bambu Lab or Generic / Other
- **Model** — for Bambu Lab, choose from the dropdown (X1 Carbon, X1E, P1S, P1P, A1, A1 mini); for Generic, type the model name

Click **Add Printer**, or click **Skip** to add printers later.

![Onboarding wizard — Connect Your First Printer showing brand dropdown, model field, and printer name field](../assets/screenshots/setup/03-onboarding-step7-printer.png)

### Step 9 — Complete

Click **Go to Dashboard** to enter the Command Center. Setup is complete.

---

## Development vs. Production

This guide covers getting FilaOps running. For a hardened deployment with
HTTPS, a reverse proxy, and backups, see the [Deployment Guide](../deployment/index.md).

Key differences when setting `ENVIRONMENT=production` (any case; spaces around the value are ignored):

- The Swagger UI (`/docs`, `/redoc`, `/openapi.json`) is disabled to prevent API schema exposure.
- `Strict-Transport-Security` headers are added to every response (HSTS).
- `COOKIE_SECURE=true` must be set — auth cookies require HTTPS.
- Startup refuses to boot if `SECRET_KEY` is empty or a shipped placeholder (such as `change-in-production` or `your-secret-key-here`), or if `DB_PASSWORD` is empty or a placeholder (such as `changeme` or `postgres`). A well-known weak `SECRET_KEY` that is not a placeholder, such as `changeme` or `secret`, does not stop production: it starts and logs an error. In other environments a placeholder or well-known weak `SECRET_KEY` is replaced by a temporary random key (see the warning in Step 2), and a placeholder `DB_PASSWORD` only logs a warning.

---

## Troubleshooting

### "Cannot connect to server" in the wizard

The Onboarding Wizard displays this message if it cannot reach the backend at
`/api/v1/setup/status`. Check:

1. The backend container or uvicorn process is running.
2. `ALLOWED_ORIGINS` in `.env` includes the origin your browser is using.
3. No firewall rules block port 8000 (manual) or port 80 (Docker).

### Migration mismatch error on Docker

If the `migrate` container exits with a `DATABASE MIGRATION MISMATCH DETECTED`
banner, your database was last upgraded by a newer version of FilaOps than the
one you just started (or by a version whose migrations this one does not
have). The usual cause is going back to an older version after an upgrade
without restoring the backup you took first. Nothing was changed, and your
data is still in the database. The banner names the revision the database is
on; `docker compose logs migrate` shows it again.

Pick one:

1. **Go back to the newer version.** Check out the version you were running
   before (`git checkout <that version>`), then run
   `docker compose up --build -d`.
2. **Restore the backup you took before upgrading**, if you want to stay on
   the older version. Follow
   [section 3 of the Rollback guide](../ROLLBACK.md#3-emergency-database-restore).
   Anything entered after that backup was taken is not in it.

!!! danger "Do not remove the database volume to clear this error"
    Versions released before this was changed print a banner that tells you
    to run `docker volume rm filaops_pgdata`. Ignore that advice.
    Removing `filaops_pgdata` permanently deletes your whole database. Only do
    it for a database you do not need, such as a test install, and only after
    exporting anything you want to keep.

### "SECRET_KEY is not set" or "placeholder credential" errors, or everyone is signed out after a restart

`SECRET_KEY` must be a randomly generated value. If it is empty or a known
placeholder, production refuses to start ("Refusing to start in production:
placeholder credential(s) detected"). Any other environment starts, logs
"SECRET_KEY is not set ... using a temporary random key", and signs everyone
out on every restart. Fix it by setting a real key:

```bash
echo "SECRET_KEY=$(openssl rand -hex 32)" >> .env
docker compose up -d   # Docker: recreates the backend with the new value
# or add it to backend/.env and restart uvicorn for manual installs
```

`docker compose restart` does not pick up changes to `.env`; use
`docker compose up -d`.

### Frontend cannot reach the backend

For manual installs, the frontend reads the API URL from `VITE_API_URL` at
build time. The development server defaults to `http://localhost:8000`. If you
access FilaOps from another machine, set `VITE_API_URL` before starting the
dev server (or rebuilding for production):

```bash
VITE_API_URL="http://192.168.1.100:8000" npm run dev
```

Also ensure the frontend's origin is listed in `ALLOWED_ORIGINS` in
`backend/.env`.

### PostgreSQL port conflict (Docker)

If port 5432 is already used by a local PostgreSQL instance, either stop the
local service before running `docker compose up -d`, or remap the host port in
`docker-compose.yml`:

```yaml
ports:
  - "5433:5432"    # host port 5433 → container port 5432
```

---

## Quick Reference

| Task | Command / URL |
|---|---|
| Start (Docker) | `docker compose up -d` |
| Stop (Docker) | `docker compose down` |
| View logs (Docker) | `docker compose logs -f backend` |
| Start backend (manual) | `cd backend && uvicorn app.main:app --reload` |
| Start frontend (manual) | `cd frontend && npm run dev` |
| Run migrations (manual) | `cd backend && alembic upgrade head` |
| Health check | `http://localhost:8000/health` |
| Application (Docker) | `http://localhost` |
| Application (manual dev) | `http://localhost:5173` |
| Onboarding wizard | `/onboarding` (auto-redirect on fresh install) |
| Sign in (after setup) | `/admin/login` |
