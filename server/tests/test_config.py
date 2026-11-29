from __future__ import annotations

from collections.abc import Iterator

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
