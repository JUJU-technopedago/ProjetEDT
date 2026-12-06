"""France : ``https://calendrier.api.gouv.fr/jours-feries/<zone>/<année>.json``.

Réponse : objet JSON ``{"2027-01-01": "1er janvier", …}``.
"""

from __future__ import annotations

from datetime import date

import httpx

from edt.domain.holidays import SOURCE_FRANCE, SourceHoliday
from edt.domain.ports import HolidaySourceUnavailableError, HolidayYearNotCoveredError

BASE_URL = "https://calendrier.api.gouv.fr/jours-feries"


class FranceGovernmentSource:
    name = SOURCE_FRANCE

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch(self, country_code: str, holiday_zone: str | None, year: int) -> list[SourceHoliday]:
        url = f"{BASE_URL}/{holiday_zone or 'metropole'}/{year}.json"
        try:
            response = self._client.get(url)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HolidaySourceUnavailableError(str(exc)) from exc
        if not isinstance(payload, dict):
            raise HolidaySourceUnavailableError("réponse inattendue")
        holidays: list[SourceHoliday] = []
        try:
            for day, name in payload.items():
                parsed = date.fromisoformat(day)
                if parsed.year == year and isinstance(name, str) and name.strip():
                    holidays.append(SourceHoliday(parsed, name.strip()))
        except (TypeError, ValueError) as exc:
            raise HolidaySourceUnavailableError(str(exc)) from exc
        if not holidays:
            raise HolidayYearNotCoveredError(year)
        return sorted(holidays)
