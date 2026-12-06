"""python-holidays (licence MIT), embarquée : tous les pays, jours nationaux seulement,
sans réseau. Sert aussi de repli quand une source officielle est injoignable.

Les fêtes dont python-holidays estime la date (calendrier lunaire islamique, fixé par
l'observation de la lune) portent son libellé « (estimated) » : elles sont rendues « à
confirmer », sous leur nom sans ce libellé.
"""

from __future__ import annotations

from datetime import date

import holidays
from holidays.registry import COUNTRIES

from edt.domain.holidays import SOURCE_PYTHON_HOLIDAYS, SourceHoliday

# Langue des noms : le français quand le pays le propose, sinon l'anglais.
LANGUAGES = ("fr", "en_US")
# Plusieurs fêtes le même jour : python-holidays les joint par ce séparateur.
SEPARATOR = "; "

# Zones de ``calendrier.api.gouv.fr`` → subdivisions françaises de python-holidays (repli).
FRANCE_SUBDIVISIONS: dict[str, str | None] = {
    "metropole": None,
    "alsace-moselle": "6AE",
    "guadeloupe": "971",
    "guyane": "973",
    "la-reunion": "974",
    "martinique": "972",
    "mayotte": "976",
    "nouvelle-caledonie": "NC",
    "polynesie-francaise": "PF",
    "saint-barthelemy": "BL",
    "saint-martin": "MF",
    "saint-pierre-et-miquelon": "PM",
    "wallis-et-futuna": "WF",
}


def supported_countries() -> frozenset[str]:
    """Codes ISO 3166-1 alpha-2 des pays que couvre python-holidays."""
    return frozenset(entry[1] for entry in COUNTRIES.values())


def english_names(country_code: str, year: int) -> dict[date, str]:
    """Noms anglais (``en_US``) des fêtes de ``year`` par date : noms du CSV japonais."""
    instance = holidays.country_holidays(country_code, years=year, language="en_US")
    return dict(instance.items())


def _label_parts(instance: holidays.HolidayBase, attribute: str) -> tuple[str, str] | None:
    label = getattr(instance, attribute, None)
    if not label:
        return None
    translated = instance.tr(label)
    if translated.count("%s") != 1:
        return None
    prefix, suffix = translated.split("%s")
    return (prefix, suffix) if prefix or suffix else None


def _unlabel(name: str, parts: tuple[str, str] | None) -> str | None:
    """Nom sans le libellé d'estimation, ou ``None`` s'il ne le porte pas."""
    if parts is None:
        return None
    prefix, suffix = parts
    if len(name) > len(prefix) + len(suffix) and name.startswith(prefix) and name.endswith(suffix):
        return name[len(prefix) : len(name) - len(suffix)]
    return None


class PythonHolidaysSource:
    name = SOURCE_PYTHON_HOLIDAYS

    def fetch(self, country_code: str, holiday_zone: str | None, year: int) -> list[SourceHoliday]:
        cls = holidays.country_holidays(country_code).__class__
        languages = getattr(cls, "supported_languages", ())
        language = next((lang for lang in LANGUAGES if lang in languages), None)
        subdiv = FRANCE_SUBDIVISIONS.get(holiday_zone or "") if country_code == "FR" else None
        instance = holidays.country_holidays(
            country_code, subdiv=subdiv, years=year, language=language
        )
        estimated = _label_parts(instance, "estimated_label")
        observed_estimated = _label_parts(instance, "observed_estimated_label")
        observed = getattr(instance, "observed_label", None)
        result: list[SourceHoliday] = []
        for day, full_name in sorted(instance.items()):
            names: list[str] = []
            flags: list[bool] = []
            for part in full_name.split(SEPARATOR):
                base = _unlabel(part, estimated)
                if base is None and (base := _unlabel(part, observed_estimated)) is not None:
                    base = instance.tr(observed) % base if observed else base
                names.append(part if base is None else base)
                flags.append(base is not None)
            # Une date n'est « à confirmer » que si toutes ses fêtes sont estimées.
            result.append(SourceHoliday(day, SEPARATOR.join(names), all(flags)))
        return result
