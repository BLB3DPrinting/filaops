"""A database URL with ``%`` survives the trip through Alembic's config."""
from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config

from app.db.alembic_url import escape_for_alembic_config

URLS = [
    "postgresql+psycopg://filaops:p%40ss%25word@db:5432/filaops",
    "postgresql+psycopg://filaops:plain@db:5432/filaops",
    "postgresql+psycopg://u:%%already@db/filaops",
]


@pytest.mark.parametrize("url", URLS)
def test_round_trip_through_alembic_config(url):
    cfg = Config()
    cfg.set_main_option("sqlalchemy.url", escape_for_alembic_config(url))

    assert cfg.get_main_option("sqlalchemy.url") == url
    assert cfg.get_section(cfg.config_ini_section, {})["sqlalchemy.url"] == url


def test_unescaped_percent_url_breaks_alembic_config():
    """The fault being fixed: without the escape, Alembic rejects the URL."""
    cfg = Config()
    with pytest.raises(ValueError):
        cfg.set_main_option("sqlalchemy.url", URLS[0])


def test_env_py_escapes_the_url():
    env_py = Path(__file__).resolve().parents[2] / "migrations" / "env.py"
    source = env_py.read_text(encoding="utf-8")
    assert "escape_for_alembic_config(settings.database_url)" in source
