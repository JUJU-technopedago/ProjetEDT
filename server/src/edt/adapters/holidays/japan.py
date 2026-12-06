"""Japon : CSV du Cabinet Office (``syukujitsu.csv``, Shift_JIS), toutes années confondues.

Lignes ``AAAA/M/J,nom`` après un en-tête ; les jours de substitution (« 休日 ») y figurent.
Une année absente du fichier (hors de son horizon) n'est pas un échec : le registre passe
alors au repli.

Le fichier ne donne que des noms japonais : chaque date prend le nom anglais qu'un
fournisseur de noms (python-holidays, ``en_US``) donne au même jour, ou garde son nom
japonais s'il n'en a pas.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import date

import httpx

from edt.domain.holidays import SOURCE_JAPAN, SourceHoliday
from edt.domain.ports import HolidaySourceUnavailableError, HolidayYearNotCoveredError

CSV_URL = "https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv"
# Shift_JIS au sens de Windows (cp932), sur-ensemble du Shift_JIS strict.
ENCODING = "cp932"

# Noms d'une année par date (fournisseur de noms en anglais).
NameProvider = Callable[[int], Mapping[date, str]]


def parse_csv(content: bytes) -> list[SourceHoliday]:
    """Toutes les dates du fichier ; lève :class:`HolidaySourceUnavailableError`."""
    try:
        text = content.decode(ENCODING)
    except UnicodeDecodeError as exc:
        raise HolidaySourceUnavailableError(str(exc)) from exc
    holidays: list[SourceHoliday] = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2 or not row[0][:1].isdigit():
            continue  # en-tête ou ligne vide
        try:
            year, month, day = (int(part) for part in row[0].strip().split("/"))
            holidays.append(SourceHoliday(date(year, month, day), row[1].strip()))
        except ValueError as exc:
            raise HolidaySourceUnavailableError(f"ligne illisible : {row!r}") from exc
    if not holidays:
        raise HolidaySourceUnavailableError("fichier vide")
    return holidays


class JapanCabinetOfficeSource:
    name = SOURCE_JAPAN

    def __init__(self, client: httpx.Client, names: NameProvider | None = None) -> None:
        self._client = client
        self._names = names

    def fetch(self, country_code: str, holiday_zone: str | None, year: int) -> list[SourceHoliday]:
        try:
            response = self._client.get(CSV_URL)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HolidaySourceUnavailableError(str(exc)) from exc
        holidays = [h for h in parse_csv(response.content) if h.date.year == year and h.name]
        if not holidays:
            raise HolidayYearNotCoveredError(year)
        if self._names is not None:
            names = self._names(year)
            holidays = [replace(h, name=names.get(h.date) or h.name) for h in holidays]
        return sorted(holidays)
