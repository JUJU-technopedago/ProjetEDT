"""Règles des réglages d'un établissement (story 2.1) : nom, pays, zone, seuil, logo, et
pas de saisie des horaires (story 2.9) et format de saisie des dates (story 2.11).

Un établissement est **réglé** quand son pays l'est. Les pays pris en charge sont ceux que
couvre la source de jours fériés de repli (python-holidays) : la liste est calculée par
l'adaptateur et passée aux règles ; les libellés viennent de la SPA (``Intl.DisplayNames``).
Seule la France a des zones (``calendrier.api.gouv.fr/jours-feries/<zone>``). Ailleurs,
``holiday_zone`` porte la région facultative (subdivision de python-holidays : liste
calculée par l'adaptateur et passée aux règles, comme les pays).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from edt.domain.codes import Code

NAME_MAX_LENGTH = 80
OVERTIME_THRESHOLD_MIN_PCT = 0
OVERTIME_THRESHOLD_MAX_PCT = 100
LOGO_MAX_BYTES = 1024 * 1024
# Hauteur du PNG produit à partir d'un logo SVG.
LOGO_SVG_HEIGHT = 256
# Pas de saisie des horaires (story 2.9) : 30 min ou 1 h, 30 par défaut.
TIME_STEPS: tuple[int, ...] = (30, 60)
DEFAULT_TIME_STEP_MINUTES = 30
# Format de saisie des dates (story 2.11) : JJ/MM/AAAA ou AAAA/MM/JJ, JJ/MM/AAAA par défaut.
# Seuls les champs de saisie de la SPA le suivent ; le serveur reçoit toujours des dates ISO.
DATE_INPUT_FORMATS: tuple[str, ...] = ("DD/MM/YYYY", "YYYY/MM/DD")
DEFAULT_DATE_INPUT_FORMAT = "DD/MM/YYYY"

FRANCE = "FR"

# Zones de ``calendrier.api.gouv.fr/jours-feries/<zone>`` (France seulement).
FRANCE_HOLIDAY_ZONES: tuple[str, ...] = (
    "metropole",
    "alsace-moselle",
    "guadeloupe",
    "guyane",
    "la-reunion",
    "martinique",
    "mayotte",
    "nouvelle-caledonie",
    "polynesie-francaise",
    "saint-barthelemy",
    "saint-martin",
    "saint-pierre-et-miquelon",
    "wallis-et-futuna",
)

class EstablishmentRuleError(Exception):
    """Règle refusée : porte le ``code`` du registre et ses ``params``."""

    def __init__(self, code: Code, params: dict[str, Any] | None = None) -> None:
        super().__init__(code.value)
        self.code = code
        self.params = params or {}


@dataclass(frozen=True, slots=True)
class EstablishmentSettings:
    """Réglages validés d'un établissement (sans le logo)."""

    name: str
    country_code: str | None
    holiday_zone: str | None
    overtime_threshold_pct: int
    time_step_minutes: int
    date_input_format: str


def clean_name(name: str) -> str:
    """Nom sans espaces autour ; refusé s'il est vide ou dépasse 80 caractères."""
    cleaned = name.strip()
    if not cleaned or len(cleaned) > NAME_MAX_LENGTH:
        raise EstablishmentRuleError(
            Code.NOM_ETABLISSEMENT_INVALIDE, {"max_length": NAME_MAX_LENGTH}
        )
    return cleaned


def validate_settings(
    name: str,
    country_code: str | None,
    holiday_zone: str | None,
    overtime_threshold_pct: object,
    supported_countries: Collection[str],
    regions: Mapping[str, Collection[str]] | None = None,
    *,
    time_step_minutes: object,
    date_input_format: object,
) -> EstablishmentSettings:
    """Réglages saisis, validés dans l'ordre du formulaire ; ``supported_countries`` : codes
    pris en charge ; ``regions`` : codes des régions par pays (France exclue) ;
    ``time_step_minutes`` : pas de saisie, 30 ou 60 ; ``date_input_format`` : format de
    saisie des dates, ``DD/MM/YYYY`` ou ``YYYY/MM/DD``. Lève :class:`EstablishmentRuleError`."""
    cleaned = clean_name(name)
    if country_code not in supported_countries:
        raise EstablishmentRuleError(Code.PAYS_NON_SUPPORTE, {"country_code": country_code})
    if country_code == FRANCE:
        if holiday_zone not in FRANCE_HOLIDAY_ZONES:
            raise EstablishmentRuleError(Code.ZONE_INVALIDE)
    elif holiday_zone is not None and holiday_zone not in (regions or {}).get(country_code, ()):
        # Région facultative ; inconnue du pays (ou pays sans région) : refusée.
        raise EstablishmentRuleError(Code.ZONE_INVALIDE)
    # ``bool`` est un ``int`` en Python : refusé aussi.
    if (
        isinstance(overtime_threshold_pct, bool)
        or not isinstance(overtime_threshold_pct, int)
        or not OVERTIME_THRESHOLD_MIN_PCT <= overtime_threshold_pct <= OVERTIME_THRESHOLD_MAX_PCT
    ):
        raise EstablishmentRuleError(
            Code.SEUIL_HORS_BORNES,
            {"min_pct": OVERTIME_THRESHOLD_MIN_PCT, "max_pct": OVERTIME_THRESHOLD_MAX_PCT},
        )
    if (
        isinstance(time_step_minutes, bool)
        or not isinstance(time_step_minutes, int)
        or time_step_minutes not in TIME_STEPS
    ):
        raise EstablishmentRuleError(Code.PAS_HORAIRE_INVALIDE, {"allowed": list(TIME_STEPS)})
    # Texte strict : ni casse ni espaces corrigés.
    if not isinstance(date_input_format, str) or date_input_format not in DATE_INPUT_FORMATS:
        raise EstablishmentRuleError(
            Code.FORMAT_DATE_INVALIDE,
            {"field": "date_input_format", "allowed": list(DATE_INPUT_FORMATS)},
        )
    return EstablishmentSettings(
        name=cleaned,
        country_code=country_code,
        holiday_zone=holiday_zone,
        overtime_threshold_pct=overtime_threshold_pct,
        time_step_minutes=time_step_minutes,
        date_input_format=date_input_format,
    )


def is_configured(settings: EstablishmentSettings) -> bool:
    """Un établissement est réglé quand son pays l'est."""
    return settings.country_code is not None


# --- État des onglets de la page Établissement ------------------------------------------

TAB_SETTINGS = "reglages"
TAB_COURSE_TYPES = "types-de-cours"
TAB_ROOMS = "salles"
TAB_TEACHERS = "professeurs"
TAB_HOLIDAYS = "jours-feries"
TABS: tuple[str, ...] = (TAB_SETTINGS, TAB_COURSE_TYPES, TAB_ROOMS, TAB_TEACHERS, TAB_HOLIDAYS)

STATE_TODO = "todo"
STATE_DONE = "done"
STATE_WARNING = "warning"
STATE_BLOCKING = "blocking"


@dataclass(frozen=True, slots=True)
class TabStatus:
    """État d'un onglet et son résumé ``{code, params}`` (texte dans le catalogue)."""

    tab: str
    state: str
    summary_code: Code
    summary_params: dict[str, Any]


def tab_statuses(
    settings: EstablishmentSettings,
    *,
    room_count: int,
    course_type_count: int,
    teacher_count: int,
    holidays: tuple[int, int, int] | None = None,
) -> list[TabStatus]:
    """État des cinq onglets ; ``teacher_count`` ne compte que les professeurs actifs.
    ``holidays`` : ``(année en cours, nombre de jours fériés effectifs, nombre de jours
    travaillés exceptionnels effectifs)`` quand cette année est chargée pour le pays et la
    zone de l'établissement, ``None`` sinon. Sans jour travaillé, le résumé reste celui des
    seuls jours fériés."""
    if is_configured(settings):
        first = TabStatus(
            TAB_SETTINGS,
            STATE_DONE,
            Code.ONGLET_REGLAGES_FAIT,
            {"name": settings.name, "country_code": settings.country_code},
        )
    else:
        first = TabStatus(TAB_SETTINGS, STATE_TODO, Code.ONGLET_A_FAIRE, {})
    statuses = [first]
    for tab in TABS[1:]:
        if tab == TAB_COURSE_TYPES and course_type_count > 0:
            statuses.append(
                TabStatus(
                    tab, STATE_DONE, Code.ONGLET_TYPES_COURS_FAIT, {"count": course_type_count}
                )
            )
        elif tab == TAB_ROOMS and room_count > 0:
            statuses.append(
                TabStatus(tab, STATE_DONE, Code.ONGLET_SALLES_FAIT, {"count": room_count})
            )
        elif tab == TAB_TEACHERS and teacher_count > 0:
            statuses.append(
                TabStatus(tab, STATE_DONE, Code.ONGLET_PROFESSEURS_FAIT, {"count": teacher_count})
            )
        elif tab == TAB_HOLIDAYS and holidays is not None:
            year, count, workdays = holidays
            if workdays:
                statuses.append(
                    TabStatus(
                        tab,
                        STATE_DONE,
                        Code.ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT,
                        {"count": count, "workdays": workdays, "year": year},
                    )
                )
            else:
                statuses.append(
                    TabStatus(
                        tab,
                        STATE_DONE,
                        Code.ONGLET_JOURS_FERIES_FAIT,
                        {"count": count, "year": year},
                    )
                )
        else:
            statuses.append(TabStatus(tab, STATE_TODO, Code.ONGLET_A_FAIRE, {}))
    return statuses
