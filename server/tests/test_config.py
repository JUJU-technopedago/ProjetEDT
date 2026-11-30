from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from edt.config import get_settings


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


def test_base_et_duree_de_session_par_defaut(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("EDT_DATABASE_PATH", raising=False)
    monkeypatch.delenv("EDT_SESSION_TTL_HOURS", raising=False)
    monkeypatch.delenv("EDT_SPA_DIR", raising=False)
    monkeypatch.chdir(tmp_path)

    settings = get_settings()

    assert settings.database_path == tmp_path.resolve() / "data" / "edt.sqlite"
    assert settings.session_ttl_hours == 8
    assert settings.spa_dir is None


def test_base_relative_resolue_en_absolu_au_premier_appel(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("EDT_DATABASE_PATH", "data/x.sqlite")
    monkeypatch.chdir(tmp_path)

    settings = get_settings()
    autre = tmp_path / "ailleurs"
    autre.mkdir()
    monkeypatch.chdir(autre)

    assert settings.database_path.is_absolute()
    assert settings.database_path == tmp_path.resolve() / "data" / "x.sqlite"
    assert get_settings().database_path == settings.database_path


def test_dossier_de_la_spa(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("EDT_SPA_DIR", "spa")
    monkeypatch.chdir(tmp_path)

    assert get_settings().spa_dir == tmp_path.resolve() / "spa"


def test_base_et_duree_de_session_surchargees(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("EDT_DATABASE_PATH", str(tmp_path / "x.sqlite"))
    monkeypatch.setenv("EDT_SESSION_TTL_HOURS", "2")

    settings = get_settings()

    assert settings.database_path == (tmp_path / "x.sqlite").resolve()
    assert settings.session_ttl_hours == 2


@pytest.mark.parametrize("valeur", ["0", "-1", "huit"])
def test_duree_de_session_invalide(monkeypatch: pytest.MonkeyPatch, valeur: str) -> None:
    monkeypatch.setenv("EDT_SESSION_TTL_HOURS", valeur)

    with pytest.raises(ValueError, match="EDT_SESSION_TTL_HOURS"):
        get_settings()


# --- EDT_BACKUP_* (story 1.5) -----------------------------------------------------------

import os  # noqa: E402

from edt.config import MissingSettingError, get_backup_settings  # noqa: E402

BACKUP_ENV = {
    "EDT_BACKUP_REGION": "fr-par",
    "EDT_BACKUP_BUCKET": "edt-sauvegardes",
    "EDT_BACKUP_ACCESS_KEY_ID": "AKIDTEST",
    "EDT_BACKUP_SECRET_ACCESS_KEY": "tres-secret",
    "EDT_BACKUP_RECIPIENT": "age1qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq",
}


@pytest.fixture
def backup_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in list(os.environ):
        if name.startswith("EDT_BACKUP_"):
            monkeypatch.delenv(name)
    for name, value in BACKUP_ENV.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_sauvegarde_valeurs_par_defaut(backup_env: pytest.MonkeyPatch) -> None:
    settings = get_backup_settings()

    assert settings.prefix == "edt/"
    assert settings.hour == 2
    assert settings.retention_days == 30
    assert settings.endpoint_url is None
    assert "tres-secret" not in repr(settings)


def test_sauvegarde_surcharges(backup_env: pytest.MonkeyPatch) -> None:
    backup_env.setenv("EDT_BACKUP_ENDPOINT_URL", "https://s3.fr-par.scw.cloud")
    backup_env.setenv("EDT_BACKUP_PREFIX", "college/")
    backup_env.setenv("EDT_BACKUP_HOUR", "23")
    backup_env.setenv("EDT_BACKUP_RETENTION_DAYS", "45")

    settings = get_backup_settings()

    assert (settings.endpoint_url, settings.prefix, settings.hour, settings.retention_days) == (
        "https://s3.fr-par.scw.cloud",
        "college/",
        23,
        45,
    )


@pytest.mark.parametrize(
    "variable",
    [
        "EDT_BACKUP_REGION",
        "EDT_BACKUP_BUCKET",
        "EDT_BACKUP_ACCESS_KEY_ID",
        "EDT_BACKUP_SECRET_ACCESS_KEY",
        "EDT_BACKUP_RECIPIENT",
    ],
)
def test_sauvegarde_variable_manquante_nommee(backup_env: pytest.MonkeyPatch, variable: str) -> None:
    backup_env.delenv(variable)

    with pytest.raises(MissingSettingError, match=variable) as excinfo:
        get_backup_settings()

    assert "tres-secret" not in str(excinfo.value)


def test_restauration_sans_cle_publique(backup_env: pytest.MonkeyPatch) -> None:
    backup_env.delenv("EDT_BACKUP_RECIPIENT")

    assert get_backup_settings(require_recipient=False).recipient is None


@pytest.mark.parametrize(
    ("variable", "valeur"),
    [
        ("EDT_BACKUP_HOUR", "24"),
        ("EDT_BACKUP_HOUR", "deux"),
        ("EDT_BACKUP_RETENTION_DAYS", "0"),
        ("EDT_BACKUP_RECIPIENT", "AGE-SECRET-KEY-1ABC"),
    ],
)
def test_sauvegarde_valeur_invalide(backup_env: pytest.MonkeyPatch, variable: str, valeur: str) -> None:
    backup_env.setenv(variable, valeur)

    with pytest.raises(MissingSettingError, match=variable) as excinfo:
        get_backup_settings()

    if variable == "EDT_BACKUP_RECIPIENT":
        assert valeur not in str(excinfo.value)


@pytest.mark.parametrize(("valeur", "attendu"), [("edt", "edt/"), ("college/edt/", "college/edt/"), ("", "")])
def test_sauvegarde_prefixe(backup_env: pytest.MonkeyPatch, valeur: str, attendu: str) -> None:
    backup_env.setenv("EDT_BACKUP_PREFIX", valeur)

    assert get_backup_settings().prefix == attendu
