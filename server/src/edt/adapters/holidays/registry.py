"""Registre pays → source officielle ; python-holidays pour tous les autres et en repli."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from edt.adapters.holidays.france import FranceGovernmentSource
from edt.adapters.holidays.japan import JapanCabinetOfficeSource
from edt.adapters.holidays.python_holidays import (
    PythonHolidaysSource,
    english_names,
    regions,
    supported_countries,
)
from edt.domain.ports import HolidaySource

__all__ = ["HolidaySources", "build_sources", "regions", "supported_countries"]

# Délai d'une requête vers une source officielle, au-delà : repli.
TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True, slots=True)
class HolidaySources:
    official: dict[str, HolidaySource] = field(default_factory=dict)
    fallback: HolidaySource = field(default_factory=PythonHolidaysSource)
    client: httpx.Client | None = None

    def close(self) -> None:
        if self.client is not None:
            self.client.close()


def build_sources(transport: httpx.BaseTransport | None = None) -> HolidaySources:
    """Sources par pays ; ``transport`` remplace le réseau (tests, réponses enregistrées)."""
    client = httpx.Client(
        transport=transport, timeout=TIMEOUT_SECONDS, follow_redirects=True
    )
    return HolidaySources(
        official={
            "FR": FranceGovernmentSource(client),
            "JP": JapanCabinetOfficeSource(client, names=lambda year: english_names("JP", year)),
        },
        fallback=PythonHolidaysSource(),
        client=client,
    )
