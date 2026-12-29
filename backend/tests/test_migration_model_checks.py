"""Every CHECK the migrations put on a real install is on the models too.

The suite builds its tables from the models. A rule that exists only in a
migration is a failure shops hit and the suite can't see.
"""
import os
import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine, text

BACKEND = Path(__file__).resolve().parents[1]
CHECKS = text("""
    SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint
    WHERE contype = 'c' AND connamespace = 'public'::regnamespace
""")


def _checks(engine):
    with engine.connect() as conn:
        return {tuple(row) for row in conn.execute(CHECKS)}


def test_the_models_carry_every_check_the_migrations_make():
    import app.models  # noqa: F401  every table
    from app.db.base import Base
    from app.db.session import engine

    names = [f"filaops_checks_{kind}_{uuid.uuid4().hex[:8]}" for kind in ("models", "migrated")]
    admin = create_engine(engine.url, isolation_level="AUTOCOMMIT")
    engines = [create_engine(engine.url.set(database=name)) for name in names]
    try:
        with admin.connect() as conn:
            for name in names:
                conn.execute(text(f'CREATE DATABASE "{name}"'))
        Base.metadata.create_all(bind=engines[0])
        env = {**os.environ, "DB_NAME": names[1], "DATABASE_URL": engines[1].url.render_as_string(hide_password=False)}
        done = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env,
                              capture_output=True, text=True, timeout=600)
        assert done.returncode == 0, done.stderr[-4000:]
        models, migrated = (_checks(e) for e in engines)
        assert migrated, "the migrated database has no checks: the upgrade ran somewhere else"
        assert sorted(migrated - models) == [], "add these to the models"
        assert sorted(models - migrated) == [], "add a migration for these"
    finally:
        for e in engines:
            e.dispose()
        with admin.connect() as conn:
            for name in names:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
