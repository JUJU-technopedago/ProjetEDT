"""Story 2.6 : charger et corriger les jours fériés (et story 2.10 : jours travaillés
exceptionnels, en fin de fichier).

Une ligne de la matrice par test ; adaptateurs sur des réponses enregistrées
(``tests/fixtures/holidays``), servies par ``httpx.MockTransport`` : aucun appel réseau.
Règles du domaine (``effective``), isolation, colonnes exactes des trois tables.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import holidays as python_holidays
import httpx
import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.adapters.db.engine import alembic_config, create_sqlite_engine, upgrade_database
from edt.adapters.holidays.france import FranceGovernmentSource
from edt.adapters.holidays.japan import JapanCabinetOfficeSource, parse_csv
from edt.adapters.holidays.python_holidays import (
    PythonHolidaysSource,
    english_names,
    regions,
    supported_countries,
)
from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError, EstablishmentSettings, tab_statuses
from edt.domain.holidays import (
    ACTION_ADD,
    ACTION_CONFIRM,
    ACTION_CORRECT,
    ACTION_DELETE,
    KIND_HOLIDAY,
    KIND_WORKDAY,
    HolidayLoad,
    HolidayOverride,
    DeletedHoliday,
    SourceHoliday,
    clean_holiday_name,
    deleted,
    effective,
    period_dates,
    reminders,
    to_confirm_block,
)
from edt.domain.ports import HolidaySourceUnavailableError, HolidayYearNotCoveredError
from tests.conftest import execute, query
from tests.test_establishments import _introuvable
from tests.test_rooms import _cli, lyon  # noqa: F401  (fixture)
from tests.test_teachers import _introuvable_ressource, deux_etablissements  # noqa: F401

FIXTURES = Path(__file__).parent / "fixtures" / "holidays"
FR_2027 = (FIXTURES / "calendrier-metropole-2027.json").read_bytes()
JP_CSV = (FIXTURES / "syukujitsu-extrait.csv").read_bytes()

FERIES = "/api/establishments/{eid}/holidays"


# --- Sources enregistrées -----------------------------------------------------------------


@dataclass
class Sources:
    """Sert les réponses enregistrées et compte les requêtes ; ``down`` : délai dépassé."""

    requests: list[str] = field(default_factory=list)
    down: bool = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(str(request.url))
        if self.down:
            raise httpx.ConnectTimeout("délai dépassé", request=request)
        if request.url.host == "calendrier.api.gouv.fr":
            if request.url.path == "/jours-feries/metropole/2027.json":
                return httpx.Response(
                    200, content=FR_2027, headers={"content-type": "application/json"}
                )
            return httpx.Response(404)
        if request.url.host == "www8.cao.go.jp":
            return httpx.Response(200, content=JP_CSV, headers={"content-type": "text/csv"})
        return httpx.Response(404)


@pytest.fixture
def sources() -> Sources:
    return Sources()


@pytest.fixture
def holiday_transport(sources: Sources) -> httpx.BaseTransport:
    return httpx.MockTransport(sources)


@dataclass
class FixedClock:
    instant: datetime

    def now(self) -> datetime:
        return self.instant


def _aujourd_hui(app: FastAPI, jour: date) -> None:
    """Fixe « aujourd'hui » pour les rappels des dates à confirmer."""
    app.state.holiday_service._clock = FixedClock(
        datetime(jour.year, jour.month, jour.day, 9, tzinfo=UTC)
    )


# --- Aides ----------------------------------------------------------------------------------


def _regler(client: TestClient, pays: str, zone: str | None = None, eid: int = 1) -> None:
    response = client.put(
        f"/api/establishments/{eid}/settings",
        json={
            "name": "Alliance",
            "country_code": pays,
            "holiday_zone": zone,
            "overtime_threshold_pct": 0,
            "time_step_minutes": 30,
            "date_input_format": "DD/MM/YYYY",
        },
    )
    assert response.status_code == 200, response.text


def _url(eid: int = 1) -> str:
    return FERIES.format(eid=eid)


def _annee(client: TestClient, year: int = 2027, eid: int = 1) -> dict[str, Any]:
    response = client.get(_url(eid), params={"year": year})
    assert response.status_code == 200, response.text
    return response.json()


def _dates(liste: dict[str, Any]) -> list[str]:
    return [h["date"] for h in liste["holidays"]]


def _par_date(liste: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {h["date"]: h for h in liste["holidays"]}


def _ajouter(client: TestClient, debut: str, fin: str | None, nom: object) -> httpx.Response:
    return client.post(
        f"{_url()}/manual", json={"start_date": debut, "end_date": fin, "name": nom}
    )


def _refus(response: httpx.Response, code: str, field_name: str) -> None:
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["code"] == code
    assert body["params"]["field"] == field_name


@pytest.fixture
def lyon_fr(lyon: TestClient) -> TestClient:  # noqa: F811
    _regler(lyon, "FR", "metropole")
    return lyon


@pytest.fixture
def dubai(lyon: TestClient) -> TestClient:  # noqa: F811
    _regler(lyon, "AE")
    return lyon


# --- Domaine ----------------------------------------------------------------------------------

_LOAD = HolidayLoad(
    country_code="FR",
    holiday_zone="metropole",
    year=2027,
    source="calendrier.api.gouv.fr",
    consulted_at=datetime(2026, 11, 29, tzinfo=UTC),
    failed_source=None,
    holidays=(
        SourceHoliday(date(2027, 4, 8), "Aïd el-Fitr", estimated=True),
        SourceHoliday(date(2027, 7, 14), "14 juillet"),
        SourceHoliday(date(2027, 12, 25), "Jour de Noël"),
    ),
)


def test_effective_sans_correction() -> None:
    liste = effective(2027, _LOAD, [])
    assert [(h.date, h.origin, h.to_confirm) for h in liste] == [
        (date(2027, 4, 8), "source", True),
        (date(2027, 7, 14), "source", False),
        (date(2027, 12, 25), "source", False),
    ]


def test_effective_les_corrections_priment() -> None:
    liste = effective(
        2027,
        _LOAD,
        [
            HolidayOverride(date(2027, 4, 8), False, ACTION_CORRECT, "Aïd el-Fitr", date(2027, 4, 9)),
            HolidayOverride(date(2027, 7, 14), False, ACTION_DELETE),
            HolidayOverride(date(2027, 12, 25), True, ACTION_ADD, "Fermeture de Noël"),
            # Correction d'une date absente du chargement : ignorée.
            HolidayOverride(date(2027, 5, 1), False, ACTION_CONFIRM),
            # Autre année : ignorée.
            HolidayOverride(date(2028, 1, 2), True, ACTION_ADD, "Pont"),
        ],
    )
    assert [(h.date, h.name, h.origin, h.key, h.corrected, h.to_confirm) for h in liste] == [
        (date(2027, 4, 9), "Aïd el-Fitr", "source", date(2027, 4, 8), True, False),
        (date(2027, 12, 25), "Fermeture de Noël", "manual", date(2027, 12, 25), False, False),
    ]


def test_effective_ajout_a_la_main_prime_sur_une_date_corrigee() -> None:
    liste = effective(
        2027,
        _LOAD,
        [
            HolidayOverride(date(2027, 7, 14), False, ACTION_CORRECT, "Fête", date(2027, 7, 15)),
            HolidayOverride(date(2027, 7, 15), True, ACTION_ADD, "Pont"),
        ],
    )

    jour = [h for h in liste if h.date == date(2027, 7, 15)]
    assert [(h.name, h.origin) for h in jour] == [("Pont", "manual")]


def test_effective_confirmer() -> None:
    liste = effective(2027, _LOAD, [HolidayOverride(date(2027, 4, 8), False, ACTION_CONFIRM)])
    assert liste[0].to_confirm is False and liste[0].corrected is False


def test_effective_sans_chargement() -> None:
    liste = effective(2027, None, [HolidayOverride(date(2027, 3, 1), True, ACTION_ADD, "Pont")])
    assert [(h.date, h.origin) for h in liste] == [(date(2027, 3, 1), "manual")]


def test_deleted_dates_de_la_source_supprimees() -> None:
    overrides = [
        HolidayOverride(date(2027, 7, 14), False, ACTION_DELETE),
        HolidayOverride(date(2027, 12, 25), False, ACTION_CORRECT, "Noël", date(2027, 12, 25)),
        # Date absente du chargement : ignorée.
        HolidayOverride(date(2027, 5, 1), False, ACTION_DELETE),
    ]

    assert deleted(2027, _LOAD, overrides) == [
        DeletedHoliday(key=date(2027, 7, 14), name="14 juillet", date=date(2027, 7, 14))
    ]
    assert date(2027, 7, 14) not in [h.date for h in effective(2027, _LOAD, overrides)]
    assert deleted(2027, None, overrides) == []


_BLOC = HolidayLoad(
    country_code="AE",
    holiday_zone=None,
    year=2027,
    source="python-holidays",
    consulted_at=datetime(2026, 11, 29, tzinfo=UTC),
    failed_source=None,
    holidays=(
        SourceHoliday(date(2027, 3, 9), "Eid al-Fitr", estimated=True),
        SourceHoliday(date(2027, 3, 10), "Eid al-Fitr Holiday", estimated=True),
        SourceHoliday(date(2027, 3, 11), "Eid al-Fitr Holiday", estimated=True),
        SourceHoliday(date(2027, 3, 12), "Jour fixe"),
        SourceHoliday(date(2027, 3, 14), "Autre fête", estimated=True),
    ),
)


def test_bloc_a_confirmer() -> None:
    liste = effective(2027, _BLOC, [])

    bloc = to_confirm_block(liste, date(2027, 3, 10))
    assert bloc is not None
    assert [h.date for h in bloc] == [date(2027, 3, 9), date(2027, 3, 10), date(2027, 3, 11)]
    seule = to_confirm_block(liste, date(2027, 3, 14))
    assert seule is not None and [h.date for h in seule] == [date(2027, 3, 14)]
    fixe = to_confirm_block(liste, date(2027, 3, 12))
    assert fixe is not None and [h.date for h in fixe] == [date(2027, 3, 12)]
    assert to_confirm_block(liste, date(2027, 3, 13)) is None


def test_rappels_dans_les_14_jours() -> None:
    liste = effective(2027, _LOAD, [])
    assert [h.date for h in reminders(date(2027, 3, 29), liste)] == [date(2027, 4, 8)]
    assert reminders(date(2027, 3, 24), liste) == []
    assert reminders(date(2027, 4, 9), liste) == []


def test_periode_du_au() -> None:
    assert period_dates(date(2027, 12, 24), date(2027, 12, 31))[-1] == date(2027, 12, 31)
    assert len(period_dates(date(2027, 12, 24), date(2027, 12, 31))) == 8
    assert period_dates(date(2027, 3, 1), None) == [date(2027, 3, 1)]
    with pytest.raises(EstablishmentRuleError) as exc:
        period_dates(date(2027, 12, 31), date(2027, 12, 24))
    assert exc.value.code is Code.PERIODE_FERIE_INVALIDE
    assert exc.value.params["field"] == "end_date"


# --- Adaptateurs (réponses enregistrées) ------------------------------------------------------


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_adaptateur_france(sources: Sources) -> None:
    dates = FranceGovernmentSource(_client(sources)).fetch("FR", "metropole", 2027)

    assert sources.requests == ["https://calendrier.api.gouv.fr/jours-feries/metropole/2027.json"]
    assert len(dates) == 11
    assert dates[0] == SourceHoliday(date(2027, 1, 1), "1er janvier")
    assert SourceHoliday(date(2027, 7, 14), "14 juillet") in dates


@pytest.mark.parametrize(
    "reponse",
    [
        httpx.Response(500),
        httpx.Response(200, content=b"<html>", headers={"content-type": "text/html"}),
        httpx.Response(200, json=["2027-01-01"]),
        httpx.Response(200, json={"pas-une-date": "x"}),
    ],
)
def test_adaptateur_france_reponse_illisible(reponse: httpx.Response) -> None:
    source = FranceGovernmentSource(_client(lambda _request: reponse))
    with pytest.raises(HolidaySourceUnavailableError):
        source.fetch("FR", "metropole", 2027)


def test_adaptateur_france_annee_vide() -> None:
    source = FranceGovernmentSource(_client(lambda _request: httpx.Response(200, json={})))
    with pytest.raises(HolidayYearNotCoveredError):
        source.fetch("FR", "metropole", 2050)


def test_adaptateur_france_delai_depasse() -> None:
    sources = Sources(down=True)
    with pytest.raises(HolidaySourceUnavailableError):
        FranceGovernmentSource(_client(sources)).fetch("FR", "metropole", 2027)


def test_adaptateur_japon_csv_shift_jis(sources: Sources) -> None:
    dates = JapanCabinetOfficeSource(_client(sources)).fetch("JP", None, 2027)

    assert sources.requests == ["https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv"]
    assert dates[0] == SourceHoliday(date(2027, 1, 1), "元日")
    # Jour de substitution (春分の日 un dimanche).
    assert SourceHoliday(date(2027, 3, 22), "休日") in dates
    assert len(dates) == 17


def test_adaptateur_japon_noms_anglais(sources: Sources) -> None:
    noms = {date(2027, 1, 1): "New Year's Day"}
    dates = JapanCabinetOfficeSource(_client(sources), names=lambda _year: noms).fetch(
        "JP", None, 2027
    )

    assert dates[0] == SourceHoliday(date(2027, 1, 1), "New Year's Day")
    # Jour sans nom fourni : nom japonais gardé.
    assert SourceHoliday(date(2027, 3, 22), "休日") in dates


def test_noms_anglais_python_holidays() -> None:
    noms = english_names("JP", 2027)
    assert noms[date(2027, 1, 1)] == "New Year's Day"
    assert noms[date(2027, 3, 22)] == "Substitute Holiday"


def test_adaptateur_japon_hors_horizon(sources: Sources) -> None:
    with pytest.raises(HolidayYearNotCoveredError):
        JapanCabinetOfficeSource(_client(sources)).fetch("JP", None, 2029)


def test_adaptateur_japon_fichier_illisible() -> None:
    with pytest.raises(HolidaySourceUnavailableError):
        parse_csv("2027/1/1,元日".encode("utf-16"))


def test_python_holidays_version_figee() -> None:
    assert python_holidays.__version__ == "0.109"


def test_python_holidays_dates_estimees() -> None:
    dates = PythonHolidaysSource().fetch("AE", None, 2027)

    par_date = {h.date: h for h in dates}
    aid = par_date[date(2027, 3, 9)]
    assert aid.estimated is True
    assert "estimated" not in aid.name and aid.name == "Eid al-Fitr"
    assert par_date[date(2027, 12, 2)].estimated is False


def test_python_holidays_observe_estime() -> None:
    """« (observed, estimated) » : jour observé d'une fête estimée, donc « à confirmer »."""
    par_date = {h.date: h for h in PythonHolidaysSource().fetch("AL", None, 2027)}

    observe = par_date[date(2027, 5, 17)]
    assert observe.estimated is True
    assert observe.name == "Eid al-Adha (observed)"


def test_python_holidays_jour_mixte() -> None:
    """Deux fêtes le même jour, dont une seule estimée : la date n'est pas « à confirmer »."""
    par_date = {h.date: h for h in PythonHolidaysSource().fetch("IN", None, 2027)}

    mixte = par_date[date(2027, 8, 15)]
    assert mixte.estimated is False
    assert mixte.name == "Independence Day; Prophet's Birthday"


def test_python_holidays_noms_en_francais_et_zones() -> None:
    metropole = PythonHolidaysSource().fetch("FR", "metropole", 2027)
    alsace = PythonHolidaysSource().fetch("FR", "alsace-moselle", 2027)

    assert len(metropole) == 11
    assert SourceHoliday(date(2027, 7, 14), "Fête nationale") in metropole
    assert {h.date for h in alsace} - {h.date for h in metropole} == {
        date(2027, 3, 26),
        date(2027, 12, 26),
    }


def test_pays_proposes_calcules_depuis_python_holidays(auth_client: TestClient) -> None:
    codes = [p["code"] for p in auth_client.get("/api/countries").json()]

    assert codes == sorted(supported_countries())
    for pays in ("AE", "SA", "QA", "KW", "BH", "OM", "IL", "JO", "LB", "IR", "JP", "FR"):
        assert pays in codes


# --- Colonnes -------------------------------------------------------------------------------


def _colonnes(database_path: Path, table: str) -> list[str]:
    return [ligne[1] for ligne in query(database_path, f"PRAGMA table_info({table})")]


def test_colonnes_exactes(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    assert _colonnes(database_path, "holiday_load") == [
        "id",
        "establishment_id",
        "country_code",
        "holiday_zone",
        "year",
        "source",
        "consulted_at",
        "failed_source",
    ]
    assert _colonnes(database_path, "holiday") == [
        "id",
        "establishment_id",
        "load_id",
        "date",
        "name",
        "estimated",
        "kind",
    ]
    assert _colonnes(database_path, "holiday_override") == [
        "id",
        "establishment_id",
        "country_code",
        "holiday_zone",
        "date",
        "manual",
        "action",
        "name",
        "new_date",
        "kind",
    ]


# --- Matrice --------------------------------------------------------------------------------


def test_france_premiere_ouverture(
    lyon_fr: TestClient, sources: Sources, database_path: Path
) -> None:
    liste = _annee(lyon_fr)

    assert sources.requests == ["https://calendrier.api.gouv.fr/jours-feries/metropole/2027.json"]
    assert len(liste["holidays"]) == 11
    assert liste["year"] == 2027
    assert liste["country_code"] == "FR" and liste["holiday_zone"] == "metropole"
    assert liste["load"]["source"] == "calendrier.api.gouv.fr"
    assert liste["load"]["official"] is True
    assert liste["load"]["failed_source"] is None
    assert liste["load"]["consulted_at"]
    assert liste["holidays"][0] == {
        "date": "2027-01-01",
        "name": "1er janvier",
        "origin": "source",
        "key": "2027-01-01",
        "corrected": False,
        "to_confirm": False,
        "kind": "holiday",
    }
    assert query(
        database_path,
        "SELECT establishment_id, country_code, holiday_zone, year, source, failed_source "
        "FROM holiday_load",
    ) == [(1, "FR", "metropole", 2027, "calendrier.api.gouv.fr", None)]
    assert query(database_path, "SELECT count(*) FROM holiday") == [(11,)]


def test_deuxieme_ouverture_aucune_requete(lyon_fr: TestClient, sources: Sources) -> None:
    premiere = _annee(lyon_fr)
    sources.requests.clear()

    seconde = _annee(lyon_fr)

    assert sources.requests == []
    assert seconde == premiere


def test_changer_de_zone_charge_une_nouvelle_liste(
    lyon_fr: TestClient, sources: Sources, database_path: Path
) -> None:
    _annee(lyon_fr)
    _regler(lyon_fr, "FR", "alsace-moselle")

    liste = _annee(lyon_fr)

    # Zone absente des réponses enregistrées (404) : repli python-holidays, zone comprise.
    assert sources.requests[-1].endswith("/alsace-moselle/2027.json")
    assert liste["holiday_zone"] == "alsace-moselle"
    assert "2027-12-26" in _dates(liste)
    assert query(database_path, "SELECT count(*) FROM holiday_load") == [(2,)]


def test_japon(lyon: TestClient, sources: Sources) -> None:  # noqa: F811
    _regler(lyon, "JP")

    liste = _annee(lyon)

    assert liste["load"]["source"] == "www8.cao.go.jp"
    assert liste["load"]["official"] is True
    assert len(liste["holidays"]) == 17
    # Noms anglais de python-holidays au même jour (le CSV ne donne que des noms japonais).
    assert _par_date(liste)["2027-01-01"]["name"] == "New Year's Day"
    assert _par_date(liste)["2027-03-22"]["name"] == "Substitute Holiday"


def test_japon_hors_horizon(lyon: TestClient, sources: Sources) -> None:  # noqa: F811
    _regler(lyon, "JP")

    liste = _annee(lyon, 2029)

    assert liste["load"]["source"] == "python-holidays"
    assert liste["load"]["official"] is False
    assert liste["load"]["failed_source"] is None
    assert "2029-01-01" in _dates(liste)


def test_repli_emirats(dubai: TestClient, sources: Sources) -> None:
    liste = _annee(dubai)

    assert sources.requests == []
    assert liste["load"]["source"] == "python-holidays"
    assert liste["load"]["official"] is False
    aid = _par_date(liste)["2027-03-09"]
    assert aid["name"] == "Eid al-Fitr"
    assert aid["to_confirm"] is True
    assert _par_date(liste)["2027-12-02"]["to_confirm"] is False


def test_source_injoignable(lyon_fr: TestClient, sources: Sources) -> None:
    sources.down = True

    liste = _annee(lyon_fr)

    assert liste["load"]["source"] == "python-holidays"
    assert liste["load"]["failed_source"] == "calendrier.api.gouv.fr"
    assert len(liste["holidays"]) == 11
    assert _par_date(liste)["2027-07-14"]["name"] == "Fête nationale"
    # Saisie manuelle toujours possible.
    assert _ajouter(lyon_fr, "2027-06-01", None, "Pont").status_code == 200


def test_ajout_d_une_periode(lyon_fr: TestClient, database_path: Path) -> None:
    _annee(lyon_fr)

    response = _ajouter(lyon_fr, "2027-12-24", "2027-12-31", "Fermeture de Noël")

    assert response.status_code == 200, response.text
    noel = [h for h in response.json()["holidays"] if h["date"] >= "2027-12-24"]
    assert len(noel) == 8
    assert all(h["origin"] == "manual" and h["name"] == "Fermeture de Noël" for h in noel)
    assert query(database_path, "SELECT count(*) FROM holiday_override WHERE manual = 1") == [
        (8,)
    ]


def test_ajout_d_une_periode_sur_deux_annees(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)

    response = _ajouter(lyon_fr, "2027-12-30", "2028-01-02", "Fermeture")

    assert response.status_code == 200, response.text
    assert [h["date"] for h in response.json()["holidays"] if h["origin"] == "manual"] == [
        "2027-12-30",
        "2027-12-31",
    ]
    suivante = _par_date(_annee(lyon_fr, 2028))
    assert suivante["2028-01-01"]["origin"] == "manual"
    assert suivante["2028-01-02"]["origin"] == "manual"
    assert suivante["2028-01-01"]["name"] == "Fermeture"


def test_ajout_d_un_jour(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)

    response = _ajouter(lyon_fr, "2027-05-07", None, "  Pont   de l'Ascension ")

    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-05-07"] == {
        "date": "2027-05-07",
        "name": "Pont de l'Ascension",
        "origin": "manual",
        "key": "2027-05-07",
        "corrected": False,
        "to_confirm": False,
        "kind": "holiday",
    }


@pytest.mark.parametrize("nom", ["", "   ", None, "x" * 81])
def test_nom_vide(lyon_fr: TestClient, database_path: Path, nom: object) -> None:
    _refus(_ajouter(lyon_fr, "2027-06-01", None, nom), "NOM_FERIE_INVALIDE", "name")
    assert query(database_path, "SELECT count(*) FROM holiday_override") == [(0,)]


def test_periode_inversee(lyon_fr: TestClient, database_path: Path) -> None:
    response = _ajouter(lyon_fr, "2027-12-31", "2027-12-24", "Fermeture")

    _refus(response, "PERIODE_FERIE_INVALIDE", "end_date")
    assert query(database_path, "SELECT count(*) FROM holiday_override") == [(0,)]


def test_supprimer_une_date_source(lyon_fr: TestClient, sources: Sources) -> None:
    _annee(lyon_fr)

    response = lyon_fr.delete(f"{_url()}/source/2027-07-14")

    assert response.status_code == 200, response.text
    assert "2027-07-14" not in _dates(response.json())
    recharge = lyon_fr.post(f"{_url()}/reload", params={"year": 2027})
    assert recharge.status_code == 200, recharge.text
    assert "2027-07-14" not in _dates(recharge.json())
    assert len(recharge.json()["holidays"]) == 10


def test_corriger_le_nom_d_une_date_source(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)

    response = lyon_fr.put(
        f"{_url()}/source/2027-07-14", json={"name": "Fête nationale", "date": "2027-07-14"}
    )

    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-07-14"] == {
        "date": "2027-07-14",
        "name": "Fête nationale",
        "origin": "source",
        "key": "2027-07-14",
        "corrected": True,
        "to_confirm": False,
        "kind": "holiday",
    }


def test_decaler_d_un_jour(dubai: TestClient) -> None:
    _annee(dubai)

    response = dubai.put(
        f"{_url()}/source/2027-06-06", json={"name": "Islamic New Year", "date": "2027-06-07"}
    )

    assert response.status_code == 200, response.text
    liste = _par_date(response.json())
    assert "2027-06-06" not in liste
    assert liste["2027-06-07"] == {
        "date": "2027-06-07",
        "name": "Islamic New Year",
        "origin": "source",
        "key": "2027-06-06",
        "corrected": True,
        "to_confirm": False,
        "kind": "holiday",
    }


def test_decaler_sur_un_autre_ferie(dubai: TestClient) -> None:
    _annee(dubai)

    response = dubai.put(
        f"{_url()}/source/2027-03-09", json={"name": "Eid al-Fitr", "date": "2027-03-10"}
    )

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "DATE_FERIE_OCCUPEE"
    assert response.json()["params"]["field"] == "date"


def test_corriger_hors_de_l_annee(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)

    response = lyon_fr.put(
        f"{_url()}/source/2027-12-25", json={"name": "Noël", "date": "2028-01-03"}
    )

    _refus(response, "DATE_FERIE_INVALIDE", "date")


def test_confirmer(dubai: TestClient, database_path: Path) -> None:
    _annee(dubai)

    response = dubai.post(f"{_url()}/source/2027-03-09/confirm")

    assert response.status_code == 200, response.text
    aid = _par_date(response.json())["2027-03-09"]
    assert aid["to_confirm"] is False and aid["corrected"] is False
    assert query(database_path, "SELECT date, manual, action FROM holiday_override") == [
        ("2027-03-09", 0, "confirm")
    ]


def test_rappel_puis_decaler(app: FastAPI, dubai: TestClient) -> None:
    """Critère d'acceptation : une date à confirmer dans 10 jours est rappelée ; décalée au
    lendemain, elle est confirmée et le rappel disparaît."""
    _aujourd_hui(app, date(2027, 5, 27))

    liste = _annee(dubai)

    assert [(r["date"], r["name"]) for r in liste["reminders"]] == [
        ("2027-06-06", "Islamic New Year")
    ]
    decale = dubai.post(f"{_url()}/source/2027-06-06/shift", json={"days": 1})
    assert decale.status_code == 200, decale.text
    assert decale.json()["reminders"] == []
    assert _par_date(decale.json())["2027-06-07"]["corrected"] is True


def test_rappel_debut_janvier_vu_fin_decembre(
    app: FastAPI,
    lyon: TestClient,  # noqa: F811
) -> None:
    """Le 25/12, une date à confirmer du début de janvier suivant (année déjà chargée) est
    rappelée."""
    _regler(lyon, "BD")
    _aujourd_hui(app, date(2028, 12, 25))
    assert _par_date(_annee(lyon, 2029))["2029-01-01"]["to_confirm"] is True

    rappels = _annee(lyon, 2028)["reminders"]

    assert ("2029-01-01", "Mid-Sha'ban") in [(r["date"], r["name"]) for r in rappels]


def test_rappels_d_une_autre_annee_chargee(app: FastAPI, dubai: TestClient) -> None:
    _aujourd_hui(app, date(2027, 5, 27))
    _annee(dubai)

    # L'année 2028 ouverte affiche aussi le rappel de 2027.
    assert [r["date"] for r in _annee(dubai, 2028)["reminders"]] == ["2027-06-06"]


def test_recharger_garde_les_corrections(
    lyon_fr: TestClient, sources: Sources, database_path: Path
) -> None:
    sources.down = True
    avant = _annee(lyon_fr)
    assert avant["load"]["failed_source"] == "calendrier.api.gouv.fr"
    lyon_fr.delete(f"{_url()}/source/2027-07-14")
    _ajouter(lyon_fr, "2027-06-01", None, "Pont")
    sources.down = False

    response = lyon_fr.post(f"{_url()}/reload", params={"year": 2027})

    assert response.status_code == 200, response.text
    apres = response.json()
    assert apres["load"]["source"] == "calendrier.api.gouv.fr"
    assert apres["load"]["failed_source"] is None
    assert apres["load"]["consulted_at"] >= avant["load"]["consulted_at"]
    assert "2027-07-14" not in _dates(apres)
    assert _par_date(apres)["2027-06-01"]["origin"] == "manual"
    assert _par_date(apres)["2027-01-01"]["name"] == "1er janvier"
    assert query(database_path, "SELECT count(*) FROM holiday_load") == [(1,)]
    assert query(database_path, "SELECT count(*) FROM holiday") == [(11,)]


def test_modifier_et_retirer_un_ajout(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)
    _ajouter(lyon_fr, "2027-06-01", None, "Pont")

    modifie = lyon_fr.put(
        f"{_url()}/manual/2027-06-01", json={"name": "Journée pédagogique", "date": "2027-06-02"}
    )
    assert modifie.status_code == 200, modifie.text
    assert _par_date(modifie.json())["2027-06-02"]["name"] == "Journée pédagogique"
    assert "2027-06-01" not in _dates(modifie.json())

    retire = lyon_fr.delete(f"{_url()}/manual/2027-06-02")
    assert retire.status_code == 200, retire.text
    assert "2027-06-02" not in _dates(retire.json())
    _introuvable_ressource(lyon_fr.delete(f"{_url()}/manual/2027-06-02"))


def test_date_inconnue(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)

    _introuvable_ressource(lyon_fr.delete(f"{_url()}/source/2027-06-01"))
    _introuvable_ressource(lyon_fr.post(f"{_url()}/source/2027-06-01/confirm"))
    _introuvable_ressource(
        lyon_fr.put(f"{_url()}/source/2027-06-01", json={"name": "X", "date": "2027-06-01"})
    )


def test_annee_invalide(lyon_fr: TestClient) -> None:
    _refus(lyon_fr.get(_url(), params={"year": 1800}), "ANNEE_INVALIDE", "year")


def test_sans_pays(lyon: TestClient, sources: Sources) -> None:  # noqa: F811
    response = lyon.get(_url(), params={"year": 2027})

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "PAYS_NON_REGLE"
    assert sources.requests == []


def test_onglet_termine_quand_l_annee_en_cours_est_chargee(dubai: TestClient) -> None:
    onglet = dubai.get("/api/establishments/1/tabs").json()[4]
    assert onglet["tab"] == "jours-feries" and onglet["state"] == "todo"

    annee = date.today().year
    liste = _annee(dubai, annee)

    onglet = dubai.get("/api/establishments/1/tabs").json()[4]
    assert onglet == {
        "tab": "jours-feries",
        "state": "done",
        "summary": {
            "code": "ONGLET_JOURS_FERIES_FAIT",
            "params": {"count": len(liste["holidays"]), "year": annee},
        },
    }


def test_onglet_ne_charge_rien(lyon_fr: TestClient, sources: Sources) -> None:
    lyon_fr.get("/api/establishments/1/tabs")
    assert sources.requests == []


# --- Revue 1 : bloc décalé, corrections par pays, Rétablir, correctifs ----------------------


def _overrides(database_path: Path) -> list[tuple[Any, ...]]:
    return query(
        database_path,
        "SELECT country_code, holiday_zone, date, manual, action, name, new_date "
        "FROM holiday_override ORDER BY date",
    )


def test_decaler_d_un_jour_route_shift(dubai: TestClient) -> None:
    _annee(dubai)

    response = dubai.post(f"{_url()}/source/2027-06-06/shift", json={"days": 1})

    assert response.status_code == 200, response.text
    liste = _par_date(response.json())
    assert "2027-06-06" not in liste
    assert liste["2027-06-07"] == {
        "date": "2027-06-07",
        "name": "Islamic New Year",
        "origin": "source",
        "key": "2027-06-06",
        "corrected": True,
        "to_confirm": False,
        "kind": "holiday",
    }


def test_decaler_un_bloc(dubai: TestClient, database_path: Path) -> None:
    """Aïd el-Fitr du 9 au 11/3, tout « à confirmer » : le lendemain du 9/3 déplace le bloc
    entier au 10-12/3, confirmé ; aucun refus DATE_FERIE_OCCUPEE."""
    _annee(dubai)

    response = dubai.post(f"{_url()}/source/2027-03-09/shift", json={"days": 1})

    assert response.status_code == 200, response.text
    liste = _par_date(response.json())
    assert "2027-03-09" not in liste
    assert [
        tuple(liste[jour][champ] for champ in ("name", "key", "corrected", "to_confirm"))
        for jour in ("2027-03-10", "2027-03-11", "2027-03-12")
    ] == [
        ("Eid al-Fitr", "2027-03-09", True, False),
        ("Eid al-Fitr Holiday", "2027-03-10", True, False),
        ("Eid al-Fitr Holiday", "2027-03-11", True, False),
    ]
    assert _overrides(database_path) == [
        ("AE", "", "2027-03-09", 0, "correct", "Eid al-Fitr", "2027-03-10"),
        ("AE", "", "2027-03-10", 0, "correct", "Eid al-Fitr Holiday", "2027-03-11"),
        ("AE", "", "2027-03-11", 0, "correct", "Eid al-Fitr Holiday", "2027-03-12"),
    ]


def test_decaler_un_bloc_deux_fois(dubai: TestClient) -> None:
    """Une requête envoyée deux fois ne décale pas le bloc de deux jours : la date choisie
    n'est plus « à confirmer »."""
    _annee(dubai)
    dubai.post(f"{_url()}/source/2027-03-09/shift", json={"days": 1})

    response = dubai.post(f"{_url()}/source/2027-03-09/shift", json={"days": 1})

    assert response.status_code == 200, response.text
    liste = _par_date(response.json())
    assert [jour for jour in liste if "2027-03-08" <= jour <= "2027-03-14"] == [
        "2027-03-10",
        "2027-03-11",
        "2027-03-12",
    ]


def test_decaler_un_bloc_depuis_le_milieu_la_veille(dubai: TestClient) -> None:
    _annee(dubai)

    response = dubai.post(f"{_url()}/source/2027-05-17/shift", json={"days": -1})

    assert response.status_code == 200, response.text
    liste = _par_date(response.json())
    assert [jour for jour in liste if "2027-05-13" <= jour <= "2027-05-19"] == [
        "2027-05-14",
        "2027-05-15",
        "2027-05-16",
        "2027-05-17",
    ]
    assert all(liste[jour]["corrected"] for jour in ("2027-05-14", "2027-05-17"))


def test_decaler_un_bloc_hors_de_l_annee(
    lyon: TestClient,  # noqa: F811
    database_path: Path,
) -> None:
    _regler(lyon, "BD")
    assert _par_date(_annee(lyon, 2029))["2029-01-01"]["to_confirm"] is True

    _refus(
        lyon.post(f"{_url()}/source/2029-01-01/shift", json={"days": -1}),
        "DATE_FERIE_INVALIDE",
        "date",
    )
    assert _overrides(database_path) == []


@pytest.mark.parametrize("jours", [0, 2, "1", None])
def test_decaler_pas_invalide(dubai: TestClient, jours: object) -> None:
    _annee(dubai)
    response = dubai.post(f"{_url()}/source/2027-06-06/shift", json={"days": jours})
    assert response.status_code == 422, response.text


def test_retablir_une_date_supprimee(lyon_fr: TestClient, database_path: Path) -> None:
    _annee(lyon_fr)
    supprime = lyon_fr.delete(f"{_url()}/source/2027-07-14").json()
    assert supprime["deleted"] == [
        {"key": "2027-07-14", "name": "14 juillet", "date": "2027-07-14", "kind": "holiday"}
    ]

    response = lyon_fr.delete(f"{_url()}/source/2027-07-14/override")

    assert response.status_code == 200, response.text
    liste = response.json()
    assert liste["deleted"] == []
    assert _par_date(liste)["2027-07-14"] == {
        "date": "2027-07-14",
        "name": "14 juillet",
        "origin": "source",
        "key": "2027-07-14",
        "corrected": False,
        "to_confirm": False,
        "kind": "holiday",
    }
    assert _overrides(database_path) == []
    # Plus de correction : 404.
    _introuvable_ressource(lyon_fr.delete(f"{_url()}/source/2027-07-14/override"))


def test_revenir_a_la_source(dubai: TestClient) -> None:
    _annee(dubai)
    dubai.post(f"{_url()}/source/2027-06-06/shift", json={"days": 1})

    response = dubai.delete(f"{_url()}/source/2027-06-06/override")

    assert response.status_code == 200, response.text
    liste = _par_date(response.json())
    assert "2027-06-07" not in liste
    assert liste["2027-06-06"]["corrected"] is False
    assert liste["2027-06-06"]["to_confirm"] is True


def test_revenir_sans_correction(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)
    _introuvable_ressource(lyon_fr.delete(f"{_url()}/source/2027-07-14/override"))
    _introuvable_ressource(lyon_fr.delete(f"{_url()}/source/2027-06-01/override"))


def test_changer_de_pays_corrections_par_pays_et_zone(
    lyon_fr: TestClient, database_path: Path
) -> None:
    _annee(lyon_fr)
    lyon_fr.delete(f"{_url()}/source/2027-01-01")

    _regler(lyon_fr, "JP")
    japon = _annee(lyon_fr)
    assert "2027-01-01" in _dates(japon)
    assert japon["deleted"] == []

    _regler(lyon_fr, "FR", "metropole")
    france = _annee(lyon_fr)
    assert "2027-01-01" not in _dates(france)
    assert [d["key"] for d in france["deleted"]] == ["2027-01-01"]
    assert _overrides(database_path) == [
        ("FR", "metropole", "2027-01-01", 0, "delete", None, None)
    ]


def test_changer_de_zone_repart_sans_correction(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)
    _ajouter(lyon_fr, "2027-06-01", None, "Pont")

    _regler(lyon_fr, "FR", "alsace-moselle")

    assert "2027-06-01" not in _dates(_annee(lyon_fr))


def test_routes_de_correction_annee_hors_bornes(lyon_fr: TestClient, sources: Sources) -> None:
    """Une date hors 2000-2100 est refusée (422) sans appel à la source."""
    corps = {"name": "X", "date": "1800-01-02"}
    for response in (
        lyon_fr.delete(f"{_url()}/source/1800-01-01"),
        lyon_fr.put(f"{_url()}/source/1800-01-01", json=corps),
        lyon_fr.post(f"{_url()}/source/1800-01-01/confirm"),
        lyon_fr.post(f"{_url()}/source/1800-01-01/shift", json={"days": 1}),
        lyon_fr.delete(f"{_url()}/source/1800-01-01/override"),
        lyon_fr.put(f"{_url()}/manual/2101-01-01", json=corps),
        lyon_fr.delete(f"{_url()}/manual/2101-01-01"),
    ):
        _refus(response, "ANNEE_INVALIDE", "year")
    assert sources.requests == []


_NOM_LONG = (
    "Journée du héros national Laurent Désiré Kabila; "
    "Journée du héros national Patrice Emery Lumumba (observé)"
)


def test_corriger_le_jour_d_un_nom_long_de_la_source(lyon: TestClient) -> None:  # noqa: F811
    """Un nom de la source de plus de 80 caractères renvoyé tel quel n'est pas refusé."""
    _regler(lyon, "CD")
    assert _par_date(_annee(lyon))["2027-01-16"]["name"] == _NOM_LONG
    assert len(_NOM_LONG) > 80

    response = lyon.put(
        f"{_url()}/source/2027-01-16", json={"name": _NOM_LONG, "date": "2027-01-18"}
    )
    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-01-18"]["name"] == _NOM_LONG

    # Un autre nom de plus de 80 caractères reste refusé.
    _refus(
        lyon.put(f"{_url()}/source/2027-01-16", json={"name": "x" * 81, "date": "2027-01-16"}),
        "NOM_FERIE_INVALIDE",
        "name",
    )


def test_deplacer_un_ajout_sur_un_jour_ferie(lyon_fr: TestClient) -> None:
    _annee(lyon_fr)
    _ajouter(lyon_fr, "2027-06-01", None, "Pont")

    response = lyon_fr.put(
        f"{_url()}/manual/2027-06-01", json={"name": "Pont", "date": "2027-07-14"}
    )

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "DATE_FERIE_OCCUPEE"
    assert response.json()["params"]["field"] == "date"


def test_correction_sans_changement(lyon_fr: TestClient, database_path: Path) -> None:
    _annee(lyon_fr)

    response = lyon_fr.put(
        f"{_url()}/source/2027-07-14", json={"name": " 14  juillet ", "date": "2027-07-14"}
    )

    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-07-14"]["corrected"] is False
    assert _overrides(database_path) == []


def test_compte_de_l_onglet_apres_corrections(dubai: TestClient) -> None:
    annee = date.today().year
    liste = _annee(dubai, annee)
    premiere = liste["holidays"][0]
    libres = [
        jour
        for jour in (f"{annee}-12-20", f"{annee}-12-21", f"{annee}-12-22", f"{annee}-12-23")
        if jour not in _dates(liste)
    ][:2]
    assert len(libres) == 2

    dubai.delete(f"{_url()}/source/{premiere['key']}")
    for jour in libres:
        assert _ajouter(dubai, jour, None, "Fermeture").status_code == 200
    apres = _annee(dubai, annee)

    onglet = dubai.get("/api/establishments/1/tabs").json()[4]
    assert onglet["summary"]["params"] == {"count": len(apres["holidays"]), "year": annee}
    assert len(apres["holidays"]) == len(liste["holidays"]) + 1


# --- Isolation A/B ----------------------------------------------------------------------------


def test_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient],  # noqa: F811
    database_path: Path,
) -> None:
    julien, marie = deux_etablissements
    _regler(julien, "AE", eid=1)
    _regler(marie, "AE", eid=2)
    assert marie.post(
        f"{_url(2)}/manual", json={"start_date": "2027-12-24", "name": "Fermeture"}
    ).status_code == 200
    avant = query(database_path, "SELECT * FROM holiday_override")

    # Date de B corrigée depuis A : introuvable dans A.
    _introuvable_ressource(
        julien.put(f"{_url(1)}/manual/2027-12-24", json={"name": "X", "date": "2027-12-24"})
    )
    _introuvable_ressource(julien.delete(f"{_url(1)}/manual/2027-12-24"))
    # Routes de B depuis A, ou d'un établissement inexistant.
    for eid in (2, 3):
        _introuvable(julien.get(_url(eid), params={"year": 2027}))
        _introuvable(julien.delete(f"{_url(eid)}/manual/2027-12-24"))
        _introuvable(julien.post(f"{_url(eid)}/reload", params={"year": 2027}))

    assert query(database_path, "SELECT * FROM holiday_override") == avant
    assert [h["date"] for h in _annee(marie, eid=2)["holidays"] if h["origin"] == "manual"] == [
        "2027-12-24"
    ]
    assert all(h["origin"] == "source" for h in _annee(julien, eid=1)["holidays"])


def test_sans_session_401(client: TestClient) -> None:
    assert client.get(_url(), params={"year": 2027}).status_code == 401


# --- Story 2.8 : jours fériés d'une région ---------------------------------------------------

DE_NATIONAUX_2027 = {
    "2027-01-01",
    "2027-03-26",
    "2027-03-29",
    "2027-05-01",
    "2027-05-06",
    "2027-05-17",
    "2027-10-03",
    "2027-12-25",
    "2027-12-26",
}


def test_regions_calculees_depuis_python_holidays() -> None:
    toutes = regions()

    # 38 pays à subdivisions en 0.109 ; France exclue, Belgique et Pays-Bas sans région nommée.
    assert len(toutes) == 35
    assert "FR" not in toutes and "AE" not in toutes and "JP" not in toutes
    allemagne = dict(toutes["DE"])
    assert allemagne["BY"] == "Bayern" and allemagne["BE"] == "Berlin"
    # Premier alias du code, sauf un alias qui ressemble à un code (IN TS : « TG »).
    assert dict(toutes["ES"])["CT"] == "Cataluña"
    assert dict(toutes["IN"])["TS"] == "Telangana"
    courts = {("CH", "UR"): "Uri", ("CH", "ZG"): "Zug", ("IN", "GA"): "Goa", ("CV", "SL"): "Sal"}
    courts |= {("BT", "13"): "Haa", ("FM", "YAP"): "Yap", ("TV", "NUI"): "Nui"}
    for (pays, code), nom in courts.items():
        assert dict(toutes[pays])[code] == nom
    for pays, liste in toutes.items():
        cls = python_holidays.country_holidays(pays).__class__
        nommees = set(cls.subdivisions_aliases.values())
        assert [code for code, _ in liste] == [s for s in cls.subdivisions if s in nommees]


def test_regions_sans_villes_ni_zones_scolaires(auth_client: TestClient) -> None:
    toutes = {pays: dict(liste) for pays, liste in regions().items()}

    assert "Augsburg" not in toutes["DE"]
    assert "Barcelona" not in toutes["ES"]
    assert "São Paulo Capital" not in toutes["BR"]
    assert "South Canterbury" not in toutes["NZ"]
    assert not {"Andria", "Barletta", "Cesena", "Pesaro", "Trani", "Urbino"} & set(toutes["IT"])
    assert "BE" not in toutes and "NL" not in toutes
    pays = {p["code"]: p for p in auth_client.get("/api/countries").json()}
    assert pays["BE"]["regions"] == [] and pays["NL"]["regions"] == []


def test_ville_refusee(lyon: TestClient) -> None:  # noqa: F811
    response = lyon.put(
        "/api/establishments/1/settings",
        json={
            "name": "A",
            "country_code": "DE",
            "holiday_zone": "Augsburg",
            "overtime_threshold_pct": 0,
            "time_step_minutes": 30,
            "date_input_format": "DD/MM/YYYY",
        },
    )

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "ZONE_INVALIDE"


def test_python_holidays_region() -> None:
    baviere = {h.date.isoformat() for h in PythonHolidaysSource().fetch("DE", "BY", 2027)}
    national = {h.date.isoformat() for h in PythonHolidaysSource().fetch("DE", None, 2027)}

    assert national == DE_NATIONAUX_2027
    assert baviere - national == {"2027-01-06", "2027-05-27", "2027-11-01"}


def test_region_choisie(lyon: TestClient, sources: Sources) -> None:  # noqa: F811
    _regler(lyon, "DE", "BY")

    liste = _annee(lyon)

    assert sources.requests == []
    assert liste["country_code"] == "DE" and liste["holiday_zone"] == "BY"
    assert liste["load"]["source"] == "python-holidays"
    assert set(_dates(liste)) == DE_NATIONAUX_2027 | {"2027-01-06", "2027-05-27", "2027-11-01"}
    assert all(h["origin"] == "source" for h in liste["holidays"])


def test_sans_region(lyon: TestClient) -> None:  # noqa: F811
    _regler(lyon, "DE")

    liste = _annee(lyon)

    assert liste["holiday_zone"] is None
    assert set(_dates(liste)) == DE_NATIONAUX_2027


def test_changer_de_region(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    _regler(lyon, "DE", "BY")
    _annee(lyon)
    lyon.delete(f"{_url()}/source/2027-01-01")
    assert "2027-01-01" not in _dates(_annee(lyon))

    _regler(lyon, "DE", "BE")
    berlin = _annee(lyon)

    assert "2027-03-08" in _dates(berlin)
    assert "2027-01-06" not in _dates(berlin)
    # Corrections de la Bavière non appliquées à Berlin.
    assert "2027-01-01" in _dates(berlin)
    assert berlin["deleted"] == []
    assert query(
        database_path, "SELECT country_code, holiday_zone FROM holiday_load ORDER BY id"
    ) == [("DE", "BY"), ("DE", "BE")]


def test_pays_sans_region(auth_client: TestClient) -> None:
    pays = {p["code"]: p for p in auth_client.get("/api/countries").json()}

    assert pays["AE"]["regions"] == []
    assert pays["FR"]["regions"] == []
    assert {"code": "BY", "name": "Bayern"} in pays["DE"]["regions"]


@pytest.mark.parametrize(("pays", "zone"), [("DE", "XX"), ("DE", "metropole"), ("AE", "BY")])
def test_region_inconnue(lyon: TestClient, pays: str, zone: str) -> None:  # noqa: F811
    response = lyon.put(
        "/api/establishments/1/settings",
        json={
            "name": "A",
            "country_code": pays,
            "holiday_zone": zone,
            "overtime_threshold_pct": 0,
            "time_step_minutes": 30,
            "date_input_format": "DD/MM/YYYY",
        },
    )

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "ZONE_INVALIDE"
    assert lyon.get("/api/establishments/1/settings").json()["country_code"] is None


def test_france_inchangee(lyon: TestClient, sources: Sources) -> None:  # noqa: F811
    _regler(lyon, "FR", "alsace-moselle")

    liste = _annee(lyon)

    # Toujours la source officielle de la zone (absente des réponses enregistrées : repli).
    assert sources.requests == [
        "https://calendrier.api.gouv.fr/jours-feries/alsace-moselle/2027.json"
    ]
    assert {"2027-03-26", "2027-12-26"} <= set(_dates(liste))


# --- Story 2.10 : jours travaillés exceptionnels ---------------------------------------------

CN_TRAVAILLES_2026 = [
    "2026-01-04",
    "2026-02-14",
    "2026-02-28",
    "2026-05-09",
    "2026-09-20",
    "2026-10-10",
]


@pytest.fixture
def pekin(lyon: TestClient) -> TestClient:  # noqa: F811
    _regler(lyon, "CN")
    return lyon


def _travailles(liste: dict[str, Any]) -> list[dict[str, Any]]:
    return [h for h in liste["holidays"] if h["kind"] == "workday"]


def _ajouter_sorte(
    client: TestClient, debut: str, fin: str | None, nom: object, sorte: str, eid: int = 1
) -> httpx.Response:
    return client.post(
        f"{_url(eid)}/manual",
        json={"start_date": debut, "end_date": fin, "name": nom, "kind": sorte},
    )


def test_python_holidays_jours_travailles_de_l_annee_seulement() -> None:
    """python-holidays mêle d'autres années (2001, 2005…) : seules celles de 2026 restent."""
    dates = PythonHolidaysSource().fetch("CN", None, 2026)

    travailles = [h for h in dates if h.kind == KIND_WORKDAY]
    assert [h.date.isoformat() for h in travailles] == CN_TRAVAILLES_2026
    assert all(h.name == "" and h.estimated is False for h in travailles)
    assert all(h.kind == KIND_HOLIDAY for h in dates if h.name)
    assert [h.date for h in dates] == sorted(h.date for h in dates)
    assert not [h for h in PythonHolidaysSource().fetch("CN", None, 2027) if h.kind == KIND_WORKDAY]
    assert not [
        h for h in PythonHolidaysSource().fetch("FR", "metropole", 2027) if h.kind == KIND_WORKDAY
    ]


def test_effective_jours_travailles() -> None:
    load = replace(
        _LOAD,
        holidays=(
            SourceHoliday(date(2027, 7, 14), "14 juillet"),
            SourceHoliday(date(2027, 2, 6), "", kind=KIND_WORKDAY),
            SourceHoliday(date(2027, 9, 25), "", estimated=True, kind=KIND_WORKDAY),
        ),
    )
    overrides = [
        HolidayOverride(date(2027, 1, 30), True, ACTION_ADD, "", kind=KIND_WORKDAY),
        HolidayOverride(date(2027, 2, 6), False, ACTION_CORRECT, "", date(2027, 2, 7)),
    ]

    liste = {h.date: h for h in effective(2027, load, overrides)}

    assert liste[date(2027, 1, 30)].kind == KIND_WORKDAY
    assert liste[date(2027, 1, 30)].origin == "manual" and liste[date(2027, 1, 30)].name == ""
    # La correction d'une date de la source hérite de sa sorte.
    assert liste[date(2027, 2, 7)].kind == KIND_WORKDAY and liste[date(2027, 2, 7)].corrected
    # Un jour travaillé n'est jamais « à confirmer ».
    assert liste[date(2027, 9, 25)].to_confirm is False
    assert liste[date(2027, 7, 14)].kind == KIND_HOLIDAY
    # Un férié sans nom reste ignoré ; le nom est facultatif pour un jour travaillé seulement.
    sans_nom = HolidayOverride(date(2027, 3, 1), True, ACTION_ADD, "")
    assert date(2027, 3, 1) not in {h.date for h in effective(2027, load, [sans_nom])}
    assert clean_holiday_name("  ", KIND_WORKDAY) == ""
    with pytest.raises(EstablishmentRuleError):
        clean_holiday_name("  ", KIND_HOLIDAY)


def test_onglet_compte_les_deux_sortes() -> None:
    reglages = EstablishmentSettings("Alliance", "CN", None, 0, 30, "DD/MM/YYYY")
    avec = tab_statuses(
        reglages, room_count=0, course_type_count=0, teacher_count=0, holidays=(2026, 22, 6)
    )[4]
    sans = tab_statuses(
        reglages, room_count=0, course_type_count=0, teacher_count=0, holidays=(2027, 11, 0)
    )[4]

    assert (avec.summary_code, avec.summary_params) == (
        Code.ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT,
        {"count": 22, "workdays": 6, "year": 2026},
    )
    assert (sans.summary_code, sans.summary_params) == (
        Code.ONGLET_JOURS_FERIES_FAIT,
        {"count": 11, "year": 2027},
    )


def test_chine_2026(pekin: TestClient) -> None:
    liste = _annee(pekin, 2026)

    assert _dates(liste) == sorted(_dates(liste))
    travailles = _travailles(liste)
    assert [h["date"] for h in travailles] == CN_TRAVAILLES_2026
    assert travailles[0] == {
        "date": "2026-01-04",
        "name": "",
        "origin": "source",
        "key": "2026-01-04",
        "corrected": False,
        "to_confirm": False,
        "kind": "workday",
    }
    assert liste["load"]["source"] == "python-holidays"
    assert len(liste["holidays"]) - len(travailles) == 22


def test_chine_annee_non_publiee(pekin: TestClient) -> None:
    liste = _annee(pekin, 2027)

    assert liste["holidays"] and _travailles(liste) == []


def test_france_sans_jour_travaille(lyon_fr: TestClient) -> None:
    liste = _annee(lyon_fr)

    assert len(liste["holidays"]) == 11 and _travailles(liste) == []


@pytest.mark.parametrize("nom", [None, "", "   "])
def test_ajout_d_un_jour_travaille_sans_nom(
    pekin: TestClient, database_path: Path, nom: object
) -> None:
    _annee(pekin)

    response = _ajouter_sorte(pekin, "2027-01-30", None, nom, "workday")

    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-01-30"] == {
        "date": "2027-01-30",
        "name": "",
        "origin": "manual",
        "key": "2027-01-30",
        "corrected": False,
        "to_confirm": False,
        "kind": "workday",
    }
    assert query(database_path, "SELECT kind, action FROM holiday_override") == [
        ("workday", "add")
    ]


def test_ajout_d_un_jour_travaille_nomme(pekin: TestClient) -> None:
    _annee(pekin)

    response = _ajouter_sorte(pekin, "2027-01-30", None, " Rattrapage ", "workday")

    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-01-30"]["name"] == "Rattrapage"


def test_ajout_d_un_ferie_par_defaut_nom_obligatoire(pekin: TestClient) -> None:
    _annee(pekin)
    # Sans ``kind`` : un jour férié, dont le nom reste obligatoire.
    _refus(_ajouter(pekin, "2027-01-30", None, ""), "NOM_FERIE_INVALIDE", "name")
    assert pekin.post(
        f"{_url()}/manual", json={"start_date": "2027-01-30", "name": "X", "kind": "autre"}
    ).status_code == 422


def test_jour_travaille_sur_un_ferie_existant(pekin: TestClient, database_path: Path) -> None:
    _annee(pekin)

    response = _ajouter_sorte(pekin, "2027-01-01", None, None, "workday")

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "DATE_FERIE_OCCUPEE"
    assert response.json()["params"] == {"field": "date", "date": "2027-01-01"}
    assert query(database_path, "SELECT count(*) FROM holiday_override") == [(0,)]


def test_ferie_sur_un_jour_travaille_existant(pekin: TestClient) -> None:
    _annee(pekin, 2026)

    response = pekin.post(
        f"{_url()}/manual",
        json={"start_date": "2026-01-03", "end_date": "2026-01-05", "name": "Fermeture"},
    )

    assert response.status_code == 409, response.text
    assert response.json()["params"]["date"] == "2026-01-04"


def test_corriger_un_jour_travaille_vers_un_ferie(pekin: TestClient) -> None:
    _annee(pekin, 2026)

    response = pekin.put(f"{_url()}/source/2026-02-14", json={"name": "", "date": "2026-02-16"})

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "DATE_FERIE_OCCUPEE"


def test_supprimer_un_jour_travaille_garde_apres_recharger(
    pekin: TestClient, database_path: Path
) -> None:
    _annee(pekin, 2026)

    supprime = pekin.delete(f"{_url()}/source/2026-01-04")

    assert supprime.status_code == 200, supprime.text
    assert supprime.json()["deleted"] == [
        {"key": "2026-01-04", "name": "", "date": "2026-01-04", "kind": "workday"}
    ]
    recharge = pekin.post(f"{_url()}/reload", params={"year": 2026}).json()
    assert "2026-01-04" not in _dates(recharge)
    assert [d["date"] for d in recharge["deleted"]] == ["2026-01-04"]
    assert query(database_path, "SELECT action, kind FROM holiday_override") == [
        ("delete", "workday")
    ]
    # « Rétablir » : la date de la source revient telle qu'elle a été chargée.
    retabli = pekin.delete(f"{_url()}/source/2026-01-04/override").json()
    assert _par_date(retabli)["2026-01-04"]["kind"] == "workday"
    assert retabli["deleted"] == []


def test_deplacer_un_jour_travaille_garde_apres_recharger(pekin: TestClient) -> None:
    _annee(pekin, 2026)

    response = pekin.put(f"{_url()}/source/2026-02-14", json={"name": "", "date": "2026-02-15"})

    assert response.status_code == 200, response.text
    attendu = {
        "date": "2026-02-15",
        "name": "",
        "origin": "source",
        "key": "2026-02-14",
        "corrected": True,
        "to_confirm": False,
        "kind": "workday",
    }
    assert _par_date(response.json())["2026-02-15"] == attendu
    assert "2026-02-14" not in _dates(response.json())
    recharge = pekin.post(f"{_url()}/reload", params={"year": 2026}).json()
    assert _par_date(recharge)["2026-02-15"] == attendu
    # « Revenir à la source ».
    revenu = pekin.delete(f"{_url()}/source/2026-02-14/override").json()
    assert _par_date(revenu)["2026-02-14"]["corrected"] is False
    assert "2026-02-15" not in _dates(revenu)


def test_modifier_un_jour_travaille_ajoute_garde_sa_sorte(pekin: TestClient) -> None:
    _annee(pekin)
    _ajouter_sorte(pekin, "2027-01-30", None, None, "workday")

    response = pekin.put(f"{_url()}/manual/2027-01-30", json={"name": "", "date": "2027-01-31"})

    assert response.status_code == 200, response.text
    assert _par_date(response.json())["2027-01-31"]["kind"] == "workday"
    # Déplacé sur un jour férié : refusé, toutes sortes confondues.
    occupe = pekin.put(f"{_url()}/manual/2027-01-31", json={"name": "", "date": "2027-01-01"})
    assert occupe.status_code == 409, occupe.text


def test_jour_travaille_ni_a_confirmer_ni_decalable(pekin: TestClient) -> None:
    _annee(pekin, 2026)

    decale = pekin.post(f"{_url()}/source/2026-01-04/shift", json={"days": 1})
    confirme = pekin.post(f"{_url()}/source/2026-01-04/confirm")

    # Sans effet, sans refus : un jour travaillé n'est jamais « à confirmer ».
    assert decale.status_code == 200, decale.text
    assert confirme.status_code == 200, confirme.text
    for liste in (decale.json(), confirme.json()):
        assert _par_date(liste)["2026-01-04"]["corrected"] is False
        assert all(not h["to_confirm"] for h in _travailles(liste))


def test_onglet_chine_compte_les_jours_travailles(app: FastAPI, pekin: TestClient) -> None:
    """Année en cours fixée à 2026 : 22 jours fériés et 6 jours travaillés (CN, figé)."""
    _aujourd_hui(app, date(2026, 3, 10))
    app.state.establishment_service._clock = FixedClock(datetime(2026, 3, 10, 9, tzinfo=UTC))
    _annee(pekin, 2026)

    onglet = pekin.get("/api/establishments/1/tabs").json()[4]

    assert onglet == {
        "tab": "jours-feries",
        "state": "done",
        "summary": {
            "code": "ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT",
            "params": {"count": 22, "workdays": 6, "year": 2026},
        },
    }


def test_jour_travaille_sur_un_ferie_ajoute_a_la_main(pekin: TestClient) -> None:
    _annee(pekin)
    assert _ajouter(pekin, "2027-06-01", None, "Pont").status_code == 200

    response = _ajouter_sorte(pekin, "2027-06-01", None, None, "workday")

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "DATE_FERIE_OCCUPEE"
    assert _par_date(_annee(pekin))["2027-06-01"]["kind"] == "holiday"


def test_jour_travaille_ajoute_sur_un_jour_travaille_de_la_source(pekin: TestClient) -> None:
    """Même sorte : l'ajout à la main prime sur la date de la source, comme pour un férié."""
    _annee(pekin, 2026)

    response = _ajouter_sorte(pekin, "2026-01-04", None, "Rattrapage", "workday")

    assert response.status_code == 200, response.text
    jour = _par_date(response.json())["2026-01-04"]
    assert (jour["origin"], jour["kind"], jour["name"]) == ("manual", "workday", "Rattrapage")


def test_retablir_un_jour_travaille_sur_un_ferie_ajoute_refuse(
    pekin: TestClient, database_path: Path
) -> None:
    _annee(pekin, 2026)
    assert pekin.delete(f"{_url()}/source/2026-01-04").status_code == 200
    assert _ajouter(pekin, "2026-01-04", None, "Fermeture").status_code == 200
    avant = query(database_path, "SELECT * FROM holiday_override ORDER BY id")

    response = pekin.delete(f"{_url()}/source/2026-01-04/override")

    assert response.status_code == 409, response.text
    assert response.json()["code"] == "DATE_FERIE_OCCUPEE"
    assert query(database_path, "SELECT * FROM holiday_override ORDER BY id") == avant


def test_ajout_d_une_periode_ne_charge_pas_l_annee_suivante(
    lyon_fr: TestClient, sources: Sources
) -> None:
    _annee(lyon_fr)
    sources.requests.clear()

    response = _ajouter(lyon_fr, "2027-12-30", "2028-01-02", "Fermeture")

    assert response.status_code == 200, response.text
    assert all("/2028" not in url for url in sources.requests)


def test_jours_travailles_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient],  # noqa: F811
    database_path: Path,
) -> None:
    julien, marie = deux_etablissements
    _regler(julien, "CN", eid=1)
    _regler(marie, "CN", eid=2)
    assert _ajouter_sorte(marie, "2027-01-30", None, None, "workday", eid=2).status_code == 200
    avant = query(database_path, "SELECT * FROM holiday_override")

    _introuvable_ressource(
        julien.put(f"{_url(1)}/manual/2027-01-30", json={"name": "", "date": "2027-01-31"})
    )
    _introuvable(_ajouter_sorte(julien, "2027-01-29", None, None, "workday", eid=2))

    assert query(database_path, "SELECT * FROM holiday_override") == avant
    assert _travailles(_annee(julien, eid=1)) == []
    assert [h["date"] for h in _travailles(_annee(marie, eid=2))] == ["2027-01-30"]


def test_migration_0012_lignes_existantes_jours_feries(database_path: Path) -> None:
    """Dates et corrections existantes avant 0012 : des jours fériés ; le nom reste
    obligatoire pour un férié, facultatif pour un jour travaillé."""
    engine = create_sqlite_engine(database_path)
    try:
        config = alembic_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0011")
        execute(
            database_path,
            "INSERT INTO establishment (name, created_at, updated_at) "
            "VALUES ('Lyon', '2026-12-01 10:00:00', '2026-12-01 10:00:00')",
        )
        execute(
            database_path,
            "INSERT INTO holiday_load (establishment_id, country_code, holiday_zone, year, "
            "source, consulted_at) VALUES (1, 'FR', 'metropole', 2027, 'x', '2026-12-01')",
        )
        execute(
            database_path,
            "INSERT INTO holiday (establishment_id, load_id, date, name, estimated) "
            "VALUES (1, 1, '2027-07-14', '14 juillet', 0)",
        )
        execute(
            database_path,
            "INSERT INTO holiday_override (establishment_id, country_code, holiday_zone, date, "
            "manual, action, name) VALUES (1, 'FR', 'metropole', '2027-06-01', 1, 'add', 'Pont')",
        )
        upgrade_database(engine)
    finally:
        engine.dispose()

    assert query(database_path, "SELECT name, kind FROM holiday") == [("14 juillet", "holiday")]
    assert query(database_path, "SELECT name, kind FROM holiday_override") == [("Pont", "holiday")]
    execute(
        database_path,
        "INSERT INTO holiday (establishment_id, load_id, date, name, estimated, kind) "
        "VALUES (1, 1, '2027-01-30', '', 0, 'workday')",
    )
    execute(
        database_path,
        "INSERT INTO holiday_override (establishment_id, country_code, holiday_zone, date, "
        "manual, action, name, kind) VALUES (1, 'FR', 'metropole', '2027-01-31', 1, 'add', '', "
        "'workday')",
    )
    for sql in (
        "INSERT INTO holiday (establishment_id, load_id, date, name, estimated) "
        "VALUES (1, 1, '2027-01-29', '', 0)",
        "INSERT INTO holiday (establishment_id, load_id, date, name, estimated, kind) "
        "VALUES (1, 1, '2027-01-28', 'X', 0, 'autre')",
        "INSERT INTO holiday_override (establishment_id, country_code, holiday_zone, date, "
        "manual, action, name) VALUES (1, 'FR', 'metropole', '2027-02-01', 1, 'add', '')",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            execute(database_path, sql)
