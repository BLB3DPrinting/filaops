"""ensure_config_dir names LICENSE_CONFIG_DIR when it cannot create it."""
from __future__ import annotations

import errno
from pathlib import Path

import pytest

from app.core import license_cache
from app.core.config import settings


def test_creates_missing_dir(monkeypatch, tmp_path):
    target = tmp_path / "nested" / "config"
    monkeypatch.setattr(settings, "LICENSE_CONFIG_DIR", str(target))

    assert license_cache.ensure_config_dir() == target
    assert target.is_dir()


def test_permission_error_names_the_setting(monkeypatch, tmp_path):
    target = tmp_path / "locked"
    monkeypatch.setattr(settings, "LICENSE_CONFIG_DIR", str(target))

    def deny(self, *args, **kwargs):
        raise PermissionError(errno.EACCES, "Permission denied", str(self))

    monkeypatch.setattr(Path, "mkdir", deny)

    with pytest.raises(license_cache.LicenseConfigDirError) as info:
        license_cache.ensure_config_dir()

    err = info.value
    assert isinstance(err, PermissionError)
    assert "LICENSE_CONFIG_DIR" in str(err)
    assert str(target) in str(err)
    assert err.errno == errno.EACCES
    assert isinstance(err.__cause__, PermissionError)
