"""Story 3.1 : créer un mois de planification et ses sessions ; copie transactionnelle des
valeurs habituelles (AD-18), statut et onglets calculés, isolation (AD-19)."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.months import (
    Month,
    default_start,
    missing_prerequisites,
    month_tabs,
    out_of_month,
    parse_month,
    session_end,
    validate_month,
)
from tests.conftest import execute, query
from tests.test_establishments import _ajouter_compte, _client_de, _introuvable
from tests.test_rooms import _cli, _refus, lyon  # noqa: F401  (fixture)

MOIS = "/api/establishments/1/planning-months"

INTENSIF: dict[str, Any] = {
    "name": "Intensif matin",
    "weekdays": [1, 2, 3, 4, 5],
    "start_minute": 540,
    "end_minute": 720,
    "session_weeks": 4,
    "planned_minutes": 3600,
}
SOIR: dict[str, Any] = {
    "name": "Cours du soir",
    "weekdays": [2, 4],
    "start_minute": 1080,
    "end_minute": 1200,
    "session_weeks": 4,
    "planned_minutes": 960,
}
SOPHIE: dict[str, Any] = {
    "first_name": "Sophie",
    "last_name": "MARTIN",
    "allowed_levels": ["A1", "B1"],
    "preferred_levels": ["B1"],
    "planned_minutes": 1920,
}


def _avec(base: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {**base, **changes}


def _cree(response: httpx.Response) -> dict[str, Any]:
    assert response.status_code in (200, 201), response.text
    return response.json()


def _introuvable_ressource(response: httpx.Response) -> None:
    assert response.status_code == 404, response.text
    assert response.json() == {"code": "RESSOURCE_INTROUVABLE", "params": {}, "details": []}


def _regler(client: TestClient, eid: int = 1, *, pays: str | None = "FR", seuil: int = 10) -> None:
    response = client.put(
        f"/api/establishments/{eid}/settings",
        json={
            "name": "Alliance",
            "country_code": pays,
            "holiday_zone": "metropole" if pays == "FR" else None,
            "overtime_threshold_pct": seuil,
            "time_step_minutes": 30,
            "date_input_format": "DD/MM/YYYY",
        },
    )
    assert response.status_code == 200, response.text


def _charger_feries(client: TestClient, annee: int, eid: int = 1) -> None:
    """Chargement existant (story 2.6) : python-holidays, la source officielle étant
    injoignable en test."""
    _cree(client.get(f"/api/establishments/{eid}/holidays", params={"year": annee}))


def _preparer(
    client: TestClient, eid: int = 1, *, profs: int = 1, annee: int | None = 2027
) -> dict[str, Any]:
    """Établissement réglé (France), une salle, deux types de cours, ``profs`` professeurs
    actifs ; jours fériés de ``annee`` chargés. Renvoie les ids des types de cours."""
    base = f"/api/establishments/{eid}"
    _regler(client, eid)
    _cree(client.post(f"{base}/rooms", json={"name": "Salle 1"}))
    intensif = _cree(client.post(f"{base}/course-types", json=INTENSIF))
    soir = _cree(client.post(f"{base}/course-types", json=SOIR))
    for index in range(profs):
        _cree(client.post(f"{base}/teachers", json=_avec(SOPHIE, first_name=f"Prof{index}")))
    if annee is not None:
        _charger_feries(client, annee, eid)
    return {"intensif": intensif["id"], "soir": soir["id"]}


def _creer(
    client: TestClient,
    month: str,
    sessions: list[dict[str, Any]],
    eid: int = 1,
    **extra: Any,
) -> httpx.Response:
    return client.post(
        f"/api/establishments/{eid}/planning-months",
        json={"month": month, "sessions": sessions, **extra},
    )


def _tables(database_path: Path) -> dict[str, list[tuple]]:
    return {
        table: query(database_path, f"SELECT * FROM {table} ORDER BY id")  # noqa: S608
        for table in (
            "planning_month",
            "session",
            "month_teacher",
            "month_unavailability",
            "month_holiday",
        )
    }


# --- Domaine --------------------------------------------------------------------------------


def test_mois_lu_et_valide() -> None:
    assert parse_month("2027-03") == Month(2027, 3)
    assert str(Month(2027, 3)) == "2027-03"
    for invalide in ("2027-3", "2027-13", "2027-00", "1999-12", "2101-01", "mars", 202703, None):
        assert parse_month(invalide) is None
    with pytest.raises(EstablishmentRuleError) as refus:
        validate_month("2027-13")
    assert refus.value.code == Code.MOIS_INVALIDE


@pytest.mark.parametrize(
    ("mois", "dernier"),
    [((2027, 2), 28), ((2028, 2), 29), ((2027, 4), 30), ((2027, 3), 31)],
)
def test_mois_de_28_a_31_jours(mois: tuple[int, int], dernier: int) -> None:
    month = Month(*mois)
    assert month.last_day == date(*mois, dernier)
    assert month.contains(month.last_day)
    assert not month.contains(month.first_day - timedelta(days=1))
    assert not month.contains(month.last_day + timedelta(days=1))


def test_debut_par_defaut_premier_jour_prevu() -> None:
    # 1er mars 2027 : un lundi.
    assert default_start(Month(2027, 3), (1, 2, 3, 4, 5)) == date(2027, 3, 1)
    assert default_start(Month(2027, 3), (2, 4)) == date(2027, 3, 2)
    assert default_start(Month(2027, 3), (6,)) == date(2027, 3, 6)
    # Février 2027 commence un lundi ; mai 2027 un samedi.
    assert default_start(Month(2027, 5), (1,)) == date(2027, 5, 3)


def test_fin_dernier_jour_de_cours_de_la_fenetre() -> None:
    lundi_vendredi = (1, 2, 3, 4, 5)
    # Exemple de la décision 1B : lun.–ven., 4 semaines, début lun. 1er mars → ven. 26 mars.
    assert session_end(date(2027, 3, 1), lundi_vendredi, 4) == date(2027, 3, 26)
    # Début modifié un mercredi : fenêtre du mer. 3 au mar. 30 mars.
    assert session_end(date(2027, 3, 3), lundi_vendredi, 4) == date(2027, 3, 30)
    # Début un dimanche (jour sans cours) : la fenêtre part quand même de ce jour.
    assert session_end(date(2027, 3, 7), lundi_vendredi, 1) == date(2027, 3, 12)
    assert session_end(date(2027, 3, 2), (2, 4), 4) == date(2027, 3, 25)
    assert session_end(date(2027, 3, 1), (1,), 1) == date(2027, 3, 1)


def test_debord_hors_mois() -> None:
    mars = Month(2027, 3)
    fin = session_end(date(2027, 3, 15), (1, 2, 3, 4, 5), 4)
    assert fin == date(2027, 4, 9)
    assert out_of_month(mars, date(2027, 3, 15), fin)
    assert out_of_month(mars, date(2027, 2, 26), date(2027, 3, 20))
    assert not out_of_month(mars, date(2027, 3, 1), date(2027, 3, 31))
    # Février de 28 jours : 4 semaines lun.–ven. depuis le lun. 1er → ven. 26.
    assert not out_of_month(Month(2027, 2), date(2027, 2, 1), session_end(date(2027, 2, 1), (1, 2, 3, 4, 5), 4))
    assert out_of_month(Month(2027, 2), date(2027, 2, 1), session_end(date(2027, 2, 1), (1, 2, 3, 4, 5), 5))


def test_prerequis_manquants() -> None:
    assert missing_prerequisites(room_count=0, course_type_count=0, teacher_count=0) == (
        "rooms",
        "course_types",
        "teachers",
    )
    assert missing_prerequisites(room_count=1, course_type_count=0, teacher_count=2) == (
        "course_types",
    )
    assert missing_prerequisites(room_count=1, course_type_count=1, teacher_count=1) == ()


def test_onglets_du_mois() -> None:
    tabs = month_tabs(session_count=2, teacher_count=12, holiday_kinds=["holiday", "workday"])
    assert [(t.tab, t.state, t.summary_code, t.summary_params) for t in tabs] == [
        ("groupes", "todo", Code.ONGLET_MOIS_SESSIONS, {"count": 2}),
        ("professeurs-du-mois", "done", Code.ONGLET_PROFESSEURS_FAIT, {"count": 12}),
        ("feries-et-rattrapages", "done", Code.ONGLET_MOIS_FERIES, {"count": 1}),
        ("planning", "todo", Code.ONGLET_MOIS_NON_GENERE, {}),
    ]
    sans = month_tabs(session_count=1, teacher_count=1, holiday_kinds=["workday"])
    assert sans[2].summary_code == Code.ONGLET_MOIS_AUCUN_FERIE


# --- Liste et prérequis ---------------------------------------------------------------------


def test_liste_vide_creation_bloquee_tant_qu_il_manque_tout(lyon: TestClient) -> None:
    response = lyon.get(MOIS)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "months": [],
        "create_blocked": {
            "code": "CREATION_MOIS_IMPOSSIBLE",
            "missing": ["rooms", "course_types", "teachers"],
        },
    }


def test_creation_bloquee_sans_salle(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)
    execute(database_path, "DELETE FROM room")

    assert lyon.get(MOIS).json()["create_blocked"]["missing"] == ["rooms"]
    response = _creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}])
    _refus(response, "CREATION_MOIS_IMPOSSIBLE")
    assert response.json()["params"] == {"missing": ["rooms"]}
    assert _tables(database_path)["planning_month"] == []


def test_professeurs_archives_ne_comptent_pas_comme_prerequis(lyon: TestClient) -> None:
    _preparer(lyon)
    lyon.post("/api/establishments/1/teachers/1/archive")

    assert lyon.get(MOIS).json()["create_blocked"]["missing"] == ["teachers"]


# --- Création nominale et copie (AD-18) -----------------------------------------------------


def test_creation_nominale_copie_exacte(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon, profs=3)
    # Indisponibilités du professeur 2, archivage du 3 (non copié).
    lyon.put(
        "/api/establishments/1/teachers/2/unavailability",
        json={"weekly_unavailability": [{"weekday": 1, "start_minute": 480, "end_minute": 600}]},
    )
    lyon.post("/api/establishments/1/teachers/3/archive")
    _cree(lyon.post("/api/establishments/1/teachers", json=_avec(SOPHIE, first_name="Zoé")))

    response = _creer(
        lyon,
        "2027-03",
        [{"course_type_id": ids["intensif"]}, {"course_type_id": ids["soir"], "start_date": None}],
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["month"] == "2027-03"
    assert body["status"] == "preparing"
    assert body["manual_holidays"] is False
    assert [(s["name"], s["start_date"], s["end_date"]) for s in body["sessions"]] == [
        ("Cours du soir", "2027-03-02", "2027-03-25"),
        ("Intensif matin", "2027-03-01", "2027-03-26"),
    ]
    tables = _tables(database_path)
    (mois,) = tables["planning_month"]
    assert mois[:6] == (1, 1, "2027-03", 10, 0, mois[5])
    assert [row[1:] for row in tables["session"]] == [
        (1, 1, ids["soir"], "Cours du soir", "2,4", 1080, 1200, 4, 960, "2027-03-02", "2027-03-25"),
        (1, 1, ids["intensif"], "Intensif matin", "1,2,3,4,5", 540, 720, 4, 3600, "2027-03-01", "2027-03-26"),
    ]
    # Professeurs actifs seulement (le 3, archivé, n'est pas copié), présents.
    assert [row[1:] for row in tables["month_teacher"]] == [
        (1, 1, 1, 1, "A1,B1", "B1", 1920),
        (1, 1, 2, 1, "A1,B1", "B1", 1920),
        (1, 1, 4, 1, "A1,B1", "B1", 1920),
    ]
    month_teacher_2 = tables["month_teacher"][1][0]
    assert [row[1:] for row in tables["month_unavailability"]] == [
        (1, month_teacher_2, 1, 480, 600)
    ]
    # Fériés effectifs de mars 2027 (python-holidays, France) : lundi de Pâques.
    assert [(row[1], row[2], row[3], row[5]) for row in tables["month_holiday"]] == [
        (1, 1, "2027-03-29", "holiday")
    ]
    assert tables["month_holiday"][0][4]


def test_liste_du_plus_recent_au_plus_ancien(lyon: TestClient) -> None:
    ids = _preparer(lyon)
    _charger_feries(lyon, 2026)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}, {"course_type_id": ids["soir"]}]))
    _cree(_creer(lyon, "2026-12", [{"course_type_id": ids["soir"]}]))
    _cree(_creer(lyon, "2027-04", [{"course_type_id": ids["soir"]}]))

    assert lyon.get(MOIS).json() == {
        "months": [
            {"month": "2027-04", "status": "preparing", "session_count": 1},
            {"month": "2027-03", "status": "preparing", "session_count": 2},
            {"month": "2026-12", "status": "preparing", "session_count": 1},
        ],
        "create_blocked": None,
    }


def test_debut_modifie(lyon: TestClient) -> None:
    ids = _preparer(lyon)

    body = _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"], "start_date": "2027-03-03"}]))

    assert (body["sessions"][0]["start_date"], body["sessions"][0]["end_date"]) == (
        "2027-03-03",
        "2027-03-30",
    )


def test_seuil_copie_et_mois_immuable(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}]))
    avant = _tables(database_path)
    page = lyon.get(f"{MOIS}/2027-03").json()

    # L'établissement change ensuite : volume, horaires, seuil, indisponibilités, fériés.
    _regler(lyon, seuil=40)
    _cree(lyon.put(f"/api/establishments/1/teachers/1", json=_avec(SOPHIE, planned_minutes=600)))
    lyon.put(
        "/api/establishments/1/teachers/1/unavailability",
        json={"weekly_unavailability": [{"weekday": 2, "start_minute": 480, "end_minute": 600}]},
    )
    _cree(
        lyon.put(
            f"/api/establishments/1/course-types/{ids['intensif']}",
            json=_avec(INTENSIF, start_minute=600, weekdays=[1, 3]),
        )
    )
    _cree(lyon.post("/api/establishments/1/holidays/manual", json={"start_date": "2027-03-10", "name": "Fermeture"}))

    assert _tables(database_path) == avant
    assert lyon.get(f"{MOIS}/2027-03").json() == page


def test_type_de_cours_supprime_la_session_reste(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}]))

    assert lyon.delete(f"/api/establishments/1/course-types/{ids['intensif']}").status_code == 204

    session = lyon.get(f"{MOIS}/2027-03").json()["sessions"][0]
    assert session["course_type_id"] is None
    assert session["name"] == "Intensif matin"
    assert session["weekdays"] == [1, 2, 3, 4, 5]


def test_professeur_copie_annuler_sa_creation_refuse(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}]))

    response = lyon.post(
        "/api/establishments/1/teachers/1/restore",
        json={"expected": {**SOPHIE, "first_name": "Prof0", "archived": False}, "previous": None},
    )

    _refus(response, "ANNULATION_IMPOSSIBLE")
    assert len(_tables(database_path)["month_teacher"]) == 1


# --- Refus : rien n'est écrit -----------------------------------------------------------------


def test_session_hors_mois(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)

    response = _creer(
        lyon,
        "2027-03",
        [{"course_type_id": ids["soir"]}, {"course_type_id": ids["intensif"], "start_date": "2027-03-15"}],
    )

    _refus(response, "SESSION_HORS_MOIS")
    assert response.json()["params"] == {"course_type": "Intensif matin", "end_date": "2027-04-09"}
    assert all(rows == [] for rows in _tables(database_path).values())


def test_debut_hors_du_mois(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)

    response = _creer(lyon, "2027-03", [{"course_type_id": ids["soir"], "start_date": "2027-02-23"}])

    _refus(response, "SESSION_HORS_MOIS")
    assert all(rows == [] for rows in _tables(database_path).values())


def test_aucune_session(lyon: TestClient, database_path: Path) -> None:
    _preparer(lyon)

    _refus(_creer(lyon, "2027-03", []), "AUCUNE_SESSION")
    assert all(rows == [] for rows in _tables(database_path).values())


def test_session_en_double_refusee(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)

    response = _creer(lyon, "2027-03", [{"course_type_id": ids["soir"]}, {"course_type_id": ids["soir"]}])

    _refus(response, "REQUETE_INVALIDE")
    assert all(rows == [] for rows in _tables(database_path).values())


def test_doublon_de_mois(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}]))
    avant = _tables(database_path)

    response = _creer(lyon, "2027-03", [{"course_type_id": ids["soir"]}])

    assert response.status_code == 409, response.text
    assert response.json() == {"code": "MOIS_DEJA_CREE", "params": {"month": "2027-03"}, "details": []}
    assert _tables(database_path) == avant


@pytest.mark.parametrize("mois", ["2027-13", "mars", "27-03", ""])
def test_mois_invalide(lyon: TestClient, mois: str) -> None:
    ids = _preparer(lyon)

    _refus(_creer(lyon, mois, [{"course_type_id": ids["intensif"]}]), "MOIS_INVALIDE")


def test_type_de_cours_inconnu(lyon: TestClient, database_path: Path) -> None:
    _preparer(lyon)

    _introuvable_ressource(_creer(lyon, "2027-03", [{"course_type_id": 99}]))
    assert _tables(database_path)["planning_month"] == []


def test_feries_non_charges(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)

    response = _creer(lyon, "2028-03", [{"course_type_id": ids["intensif"]}])

    _refus(response, "JOURS_FERIES_NON_CHARGES")
    assert response.json()["params"] == {"year": 2028, "country_set": True}
    assert all(rows == [] for rows in _tables(database_path).values())
    # Aucun chargement implicite.
    assert query(database_path, "SELECT year FROM holiday_load ORDER BY year") == [(2027,)]


def test_saisie_manuelle_confirmee(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)
    # Ajouts à la main de 2028, sans chargement de l'année.
    execute(
        database_path,
        "INSERT INTO holiday_override (establishment_id, country_code, holiday_zone, date, manual, "
        "action, name, kind) VALUES (1, 'FR', 'metropole', '2028-03-08', 1, 'add', 'Fermeture', 'holiday'), "
        "(1, 'FR', 'metropole', '2028-04-08', 1, 'add', 'Autre mois', 'holiday')",
    )

    body = _cree(
        _creer(lyon, "2028-03", [{"course_type_id": ids["intensif"]}], manual_holidays=True)
    )

    assert body["manual_holidays"] is True
    rows = _tables(database_path)
    assert rows["planning_month"][0][4] == 1
    assert [(r[3], r[4], r[5]) for r in rows["month_holiday"]] == [("2028-03-08", "Fermeture", "holiday")]
    assert query(database_path, "SELECT year FROM holiday_load ORDER BY year") == [(2027,)]


def test_case_manuelle_ignoree_si_l_annee_est_chargee(lyon: TestClient) -> None:
    ids = _preparer(lyon)

    body = _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}], manual_holidays=True))

    assert body["manual_holidays"] is False


def test_pays_non_regle(lyon: TestClient, database_path: Path) -> None:
    _cree(lyon.post("/api/establishments/1/rooms", json={"name": "Salle 1"}))
    intensif = _cree(lyon.post("/api/establishments/1/course-types", json=INTENSIF))
    _cree(lyon.post("/api/establishments/1/teachers", json=SOPHIE))

    response = _creer(lyon, "2027-03", [{"course_type_id": intensif["id"]}])
    _refus(response, "JOURS_FERIES_NON_CHARGES")
    assert response.json()["params"] == {"year": 2027, "country_set": False}

    body = _cree(_creer(lyon, "2027-03", [{"course_type_id": intensif["id"]}], manual_holidays=True))
    assert body["manual_holidays"] is True
    assert _tables(database_path)["month_holiday"] == []


# --- Aperçu (dialogue) ------------------------------------------------------------------------


def test_apercu_defaut_et_debut_modifie(lyon: TestClient, database_path: Path) -> None:
    ids = _preparer(lyon)

    response = lyon.post(
        f"{MOIS}/preview",
        json={"month": "2027-03", "starts": [{"course_type_id": ids["intensif"], "start_date": "2027-03-15"}]},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["month"] == "2027-03"
    assert body["exists"] is False
    assert body["holidays"] == {"year": 2027, "country_set": True, "loaded": True}
    soir, intensif = body["sessions"]
    assert (soir["name"], soir["start_date"], soir["end_date"], soir["error"]) == (
        "Cours du soir",
        "2027-03-02",
        "2027-03-25",
        None,
    )
    assert (intensif["start_date"], intensif["end_date"]) == ("2027-03-15", "2027-04-09")
    assert intensif["error"] == {
        "code": "SESSION_HORS_MOIS",
        "params": {"course_type": "Intensif matin", "end_date": "2027-04-09"},
    }
    assert _tables(database_path)["planning_month"] == []


def test_apercu_annee_non_chargee_et_mois_existant(lyon: TestClient) -> None:
    ids = _preparer(lyon)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}]))

    assert lyon.post(f"{MOIS}/preview", json={"month": "2028-01"}).json()["holidays"] == {
        "year": 2028,
        "country_set": True,
        "loaded": False,
    }
    assert lyon.post(f"{MOIS}/preview", json={"month": "2027-03"}).json()["exists"] is True
    _refus(lyon.post(f"{MOIS}/preview", json={"month": "2027-3"}), "MOIS_INVALIDE")


# --- Page d'un mois ---------------------------------------------------------------------------


def test_page_du_mois(lyon: TestClient) -> None:
    ids = _preparer(lyon, profs=12)
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}, {"course_type_id": ids["soir"]}]))

    body = lyon.get(f"{MOIS}/2027-03").json()

    assert body["status"] == "preparing"
    assert body["tabs"] == [
        {"tab": "groupes", "state": "todo", "summary": {"code": "ONGLET_MOIS_SESSIONS", "params": {"count": 2}}},
        {
            "tab": "professeurs-du-mois",
            "state": "done",
            "summary": {"code": "ONGLET_PROFESSEURS_FAIT", "params": {"count": 12}},
        },
        {
            "tab": "feries-et-rattrapages",
            "state": "done",
            "summary": {"code": "ONGLET_MOIS_FERIES", "params": {"count": 1}},
        },
        {"tab": "planning", "state": "todo", "summary": {"code": "ONGLET_MOIS_NON_GENERE", "params": {}}},
    ]
    assert body["generate_blocked"] == {
        "code": "GENERATION_GROUPES_MANQUANTS",
        "params": {},
        "tab": "groupes",
    }
    assert body["sessions"][1] == {
        "id": 2,
        "course_type_id": ids["intensif"],
        "name": "Intensif matin",
        "weekdays": [1, 2, 3, 4, 5],
        "start_minute": 540,
        "end_minute": 720,
        "session_weeks": 4,
        "planned_minutes": 3600,
        "start_date": "2027-03-01",
        "end_date": "2027-03-26",
    }


def test_page_sans_ferie(lyon: TestClient) -> None:
    ids = _preparer(lyon)
    _cree(_creer(lyon, "2027-02", [{"course_type_id": ids["intensif"]}]))

    tabs = lyon.get(f"{MOIS}/2027-02").json()["tabs"]
    assert tabs[2]["summary"] == {"code": "ONGLET_MOIS_AUCUN_FERIE", "params": {}}


@pytest.mark.parametrize("mois", ["2027-04", "2027-3", "abc"])
def test_page_mois_inconnu(lyon: TestClient, mois: str) -> None:
    _introuvable_ressource(lyon.get(f"{MOIS}/{mois}"))


def test_suppression_de_l_etablissement_supprime_ses_mois(
    lyon: TestClient, database_path: Path
) -> None:
    ids = _preparer(lyon)
    lyon.put(
        "/api/establishments/1/teachers/1/unavailability",
        json={"weekly_unavailability": [{"weekday": 1, "start_minute": 480, "end_minute": 600}]},
    )
    _cree(_creer(lyon, "2027-03", [{"course_type_id": ids["intensif"]}]))
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM establishment WHERE id = 1")
        connection.commit()
    finally:
        connection.close()

    assert all(rows == [] for rows in _tables(database_path).values())


# --- Isolation A/B ----------------------------------------------------------------------------

ROUTES = [
    ("GET", "", {}),
    ("POST", "/preview", {"json": {"month": "2027-03"}}),
    ("POST", "", {"json": {"month": "2027-04", "sessions": [{"course_type_id": 1}]}}),
    ("GET", "/2027-03", {}),
]


@pytest.fixture
def deux_etablissements(
    app: FastAPI, client: TestClient, account: str, database_path: Path
) -> tuple[TestClient, TestClient]:
    """Julien rattaché à 1, Marie à 2 ; chacun a son mois de mars 2027."""
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "1")
    _cli("grant", "--username", "marie", "--establishment", "2")
    julien = _client_de(app, account)
    marie = _client_de(app, "marie")
    lyon_ids = _preparer(julien, 1)
    nice_ids = _preparer(marie, 2)
    _cree(_creer(julien, "2027-03", [{"course_type_id": lyon_ids["intensif"]}], eid=1))
    _cree(_creer(marie, "2027-03", [{"course_type_id": nice_ids["soir"]}], eid=2))
    _cree(_creer(marie, "2027-05", [{"course_type_id": nice_ids["soir"]}], eid=2))
    return julien, marie


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES)
def test_isolation_chaque_route(
    deux_etablissements: tuple[TestClient, TestClient],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    julien, _ = deux_etablissements
    avant = _tables(database_path)

    for eid in (2, 3):
        _introuvable(julien.request(methode, f"/api/establishments/{eid}/planning-months{suffixe}", **options))

    assert _tables(database_path) == avant


def test_mois_d_un_autre_etablissement(deux_etablissements: tuple[TestClient, TestClient]) -> None:
    julien, marie = deux_etablissements

    _introuvable_ressource(julien.get(f"{MOIS}/2027-05"))
    assert [m["month"] for m in julien.get(MOIS).json()["months"]] == ["2027-03"]
    assert [m["month"] for m in marie.get("/api/establishments/2/planning-months").json()["months"]] == [
        "2027-05",
        "2027-03",
    ]
    assert julien.get(f"{MOIS}/2027-03").json()["sessions"][0]["name"] == "Intensif matin"
    assert marie.get("/api/establishments/2/planning-months/2027-03").json()["sessions"][0]["name"] == (
        "Cours du soir"
    )


def test_type_de_cours_d_un_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient], database_path: Path
) -> None:
    julien, _ = deux_etablissements
    avant = _tables(database_path)

    # Types 3 et 4 : ceux de Nice.
    _introuvable_ressource(_creer(julien, "2027-04", [{"course_type_id": 3}]))
    apercu = julien.post(f"{MOIS}/preview", json={"month": "2027-04"}).json()
    assert [s["course_type_id"] for s in apercu["sessions"]] == [2, 1]
    assert _tables(database_path) == avant


def test_copie_ne_prend_que_l_etablissement(
    deux_etablissements: tuple[TestClient, TestClient], database_path: Path
) -> None:
    rows = query(
        database_path,
        "SELECT mt.establishment_id, t.establishment_id FROM month_teacher mt "
        "JOIN teacher t ON t.id = mt.teacher_id",
    )
    assert rows and all(a == b for a, b in rows)


def test_sans_session_401(client: TestClient) -> None:
    for methode, suffixe, options in ROUTES:
        chemin = f"/api/establishments/1/planning-months{suffixe}"
        assert client.request(methode, chemin, **options).status_code == 401, chemin
