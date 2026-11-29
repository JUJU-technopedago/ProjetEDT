from __future__ import annotations

from collections.abc import Iterator

import pytest

from pathlib import Path

from edt.config import get_settings
from tests.conftest import SERVER_ROOT


@pytest.fixture(autouse=True)
def _vider_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_environnement_par_defaut(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EDT_ENVIRONMENT", raising=False)

    assert get_settings().environment == "development"


def test_environnement_surcharge(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EDT_ENVIRONMENT", "production")

    assert get_settings().environment == "production"


def test_base_et_duree_de_session_par_defaut(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EDT_DATABASE_PATH", raising=False)
    monkeypatch.delenv("EDT_SESSION_TTL_HOURS", raising=False)

    settings = get_settings()

    assert settings.database_path == SERVER_ROOT / "data" / "edt.sqlite"
    assert settings.session_ttl_hours == 8


def test_base_et_duree_de_session_surchargees(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("EDT_DATABASE_PATH", str(tmp_path / "x.sqlite"))
    monkeypatch.setenv("EDT_SESSION_TTL_HOURS", "2")

    settings = get_settings()

    assert settings.database_path == tmp_path / "x.sqlite"
    assert settings.session_ttl_hours == 2


@pytest.mark.parametrize("valeur", ["0", "-1", "huit"])
def test_duree_de_session_invalide(monkeypatch: pytest.MonkeyPatch, valeur: str) -> None:
    monkeypatch.setenv("EDT_SESSION_TTL_HOURS", valeur)

    with pytest.raises(ValueError, match="EDT_SESSION_TTL_HOURS"):
        get_settings()
