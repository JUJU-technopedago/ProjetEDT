"""Story 2.3 : types de cours de l'établissement actif, cohérence volume/horaires,
« Annuler » (restore), isolation."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.domain.codes import Code
from edt.domain.course_types import (
    Schedule,
    coherence,
    draft_coherence,
    validate_course_type,
)
from edt.domain.establishment import (
    EstablishmentRuleError,
    EstablishmentSettings,
    tab_statuses,
)
from tests.conftest import execute, query
from tests.test_establishments import _ajouter_compte, _client_de, _introuvable
from tests.test_rooms import _cli, _refus, lyon  # noqa: F401  (fixture)

TYPES = "/api/establishments/1/course-types"

INTENSIF: dict[str, Any] = {
    "name": "Intensif matin",
    "weekdays": [1, 2, 3, 4, 5],
    "start_minute": 540,
    "end_minute": 720,
    "session_weeks": 4,
    "planned_minutes": 3600,
}
SOIR: dict[str, Any] = {
    "name": "Soir",
    "weekdays": [2, 4],
    "start_minute": 1080,
    "end_minute": 1200,
    "session_weeks": 4,
    "planned_minutes": 1200,
}


def _avec(base: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {**base, **changes}


def _introuvable_ressource(response: httpx.Response) -> None:
    assert response.status_code == 404, response.text
    assert response.json() == {"code": "RESSOURCE_INTROUVABLE", "params": {}, "details": []}


def _refus_champ(response: httpx.Response, code: str, field: str) -> None:
    _refus(response, code)
    assert response.json()["params"]["field"] == field


def _ajouter(client: TestClient, body: dict[str, Any], eid: int = 1) -> dict[str, Any]:
    response = client.post(f"/api/establishments/{eid}/course-types", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _etat(body: dict[str, Any]) -> dict[str, Any]:
    return {key: body[key] for key in INTENSIF}


def _noms(client: TestClient, eid: int = 1) -> list[str]:
    return [c["name"] for c in client.get(f"/api/establishments/{eid}/course-types").json()]


def _lignes(database_path: Path) -> list[tuple]:
    return query(
        database_path,
        "SELECT id, establishment_id, name, weekdays, start_minute, end_minute, "
        "session_weeks, planned_minutes FROM course_type ORDER BY id",
    )


def _restore(
    client: TestClient,
    course_type_id: int,
    expected: dict[str, Any] | None,
    previous: dict[str, Any] | None,
    eid: int = 1,
) -> httpx.Response:
    return client.post(
        f"/api/establishments/{eid}/course-types/{course_type_id}/restore",
        json={"expected": expected, "previous": previous},
    )


def _onglet(client: TestClient) -> dict[str, Any]:
    return client.get("/api/establishments/1/tabs").json()[1]


# --- Domaine : règles et cohérence -----------------------------------------------------


def test_type_valide_jours_tries_sans_doublon() -> None:
    fields = validate_course_type("  Intensif  ", [5, 1, 3, 1], 540, 720.0, 4, 3600)
    assert fields.name == "Intensif"
    assert fields.weekdays == (1, 3, 5)
    assert fields.end_minute == 720


@pytest.mark.parametrize(
    ("args", "code", "field"),
    [
        (("", [1], 540, 720, 4, 60), Code.NOM_TYPE_COURS_INVALIDE, "name"),
        (("x" * 41, [1], 540, 720, 4, 60), Code.NOM_TYPE_COURS_INVALIDE, "name"),
        (("A", [], 540, 720, 4, 60), Code.JOURS_COURS_VIDE, "weekdays"),
        (("A", [0], 540, 720, 4, 60), Code.JOURS_COURS_INVALIDE, "weekdays"),
        (("A", [7], 540, 720, 4, 60), Code.JOURS_COURS_INVALIDE, "weekdays"),
        (("A", [1], None, 720, 4, 60), Code.HORAIRE_COURS_INVALIDE, "start_minute"),
        (("A", [1], -1, 720, 4, 60), Code.HORAIRE_COURS_INVALIDE, "start_minute"),
        (("A", [1], 720, 540, 4, 60), Code.HORAIRE_COURS_INVALIDE, "end_minute"),
        (("A", [1], 540, 540, 4, 60), Code.HORAIRE_COURS_INVALIDE, "end_minute"),
        (("A", [1], 540, 1441, 4, 60), Code.HORAIRE_COURS_INVALIDE, "end_minute"),
        (("A", [1], 540, 720, 0, 60), Code.DUREE_SESSION_INVALIDE, "session_weeks"),
        (("A", [1], 540, 720, 53, 60), Code.DUREE_SESSION_INVALIDE, "session_weeks"),
        (("A", [1], 540, 720, 4.5, 60), Code.DUREE_SESSION_INVALIDE, "session_weeks"),
        (("A", [1], 540, 720, True, 60), Code.DUREE_SESSION_INVALIDE, "session_weeks"),
        (("A", [1], 540, 720, 4, 0), Code.VOLUME_COURS_INVALIDE, "planned_minutes"),
        (("A", [1], 540, 720, 4, 60_001), Code.VOLUME_COURS_INVALIDE, "planned_minutes"),
        (("A", [1], 540, 720, 4, None), Code.VOLUME_COURS_INVALIDE, "planned_minutes"),
    ],
)
def test_regles_du_domaine(args: tuple, code: Code, field: str) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_course_type(*args)
    assert exc.value.code is code
    assert exc.value.params["field"] == field


def _horaires(planned: int) -> Schedule:
    return Schedule((1, 2, 3, 4, 5), 540, 720, 4, planned)


def test_coherence_egale() -> None:
    result = coherence(_horaires(3600))
    assert (result.code, result.params) == (Code.COHERENCE_OK, {"planned_minutes": 3600})


@pytest.mark.parametrize("planned", [3420, 3780])
def test_coherence_moins_ou_plus(planned: int) -> None:
    result = coherence(_horaires(planned))
    assert (result.code, result.params) == (
        Code.VOLUME_INCOHERENT,
        {"planned_minutes": planned, "possible_minutes": 3600},
    )


def test_coherence_brouillon_incomplet() -> None:
    assert draft_coherence(None, 540, 720, 4, 3600) is None
    assert draft_coherence([1], 720, 540, 4, 3600) is None
    assert draft_coherence([1], 540, 720, None, 3600) is None


def test_onglet_types_de_cours_selon_le_nombre() -> None:
    reglages = EstablishmentSettings("Lyon", "FR", "metropole", 0, 30, "DD/MM/YYYY")
    assert tab_statuses(reglages, room_count=0, course_type_count=0, teacher_count=0)[1].state == "todo"
    onglet = tab_statuses(reglages, room_count=0, course_type_count=2, teacher_count=0)[1]
    assert (onglet.tab, onglet.state, onglet.summary_code, onglet.summary_params) == (
        "types-de-cours",
        "done",
        Code.ONGLET_TYPES_COURS_FAIT,
        {"count": 2},
    )


# --- Matrice : ajouter, cohérence ------------------------------------------------------


def test_aucun_type(lyon: TestClient) -> None:
    assert lyon.get(TYPES).json() == []
    assert _onglet(lyon) == {
        "tab": "types-de-cours",
        "state": "todo",
        "summary": {"code": "ONGLET_A_FAIRE", "params": {}},
    }


def test_coherent(lyon: TestClient, database_path: Path) -> None:
    response = lyon.post(TYPES, json=_avec(INTENSIF, weekdays=[5, 4, 3, 2, 1, 1]))

    assert response.status_code == 201, response.text
    assert response.json() == {
        "id": 1,
        **INTENSIF,
        "coherence": {"code": "COHERENCE_OK", "params": {"planned_minutes": 3600}},
    }
    assert _lignes(database_path) == [(1, 1, "Intensif matin", "1,2,3,4,5", 540, 720, 4, 3600)]
    assert _onglet(lyon) == {
        "tab": "types-de-cours",
        "state": "done",
        "summary": {"code": "ONGLET_TYPES_COURS_FAIT", "params": {"count": 1}},
    }


def test_incoherent_enregistre_avec_avertissement(lyon: TestClient) -> None:
    created = _ajouter(lyon, SOIR)

    assert created["coherence"] == {
        "code": "VOLUME_INCOHERENT",
        "params": {"planned_minutes": 1200, "possible_minutes": 960},
    }
    assert lyon.get(TYPES).json()[0]["coherence"] == created["coherence"]


def test_coherence_en_direct_sans_ecriture(lyon: TestClient, database_path: Path) -> None:
    brouillon = {k: v for k, v in INTENSIF.items() if k != "name"}

    response = lyon.post(f"{TYPES}/coherence", json=_avec(brouillon, end_minute=705))

    assert response.status_code == 200
    assert response.json() == {
        "coherence": {
            "code": "VOLUME_INCOHERENT",
            "params": {"planned_minutes": 3600, "possible_minutes": 3300},
        }
    }
    assert _lignes(database_path) == []


@pytest.mark.parametrize(
    "brouillon",
    [
        {},
        {"weekdays": [1], "start_minute": 540},
        {"weekdays": [], "start_minute": 540, "end_minute": 720, "session_weeks": 4,
         "planned_minutes": 60},
        {"weekdays": [1], "start_minute": 720, "end_minute": 540, "session_weeks": 4,
         "planned_minutes": 60},
    ],
)
def test_coherence_brouillon_incomplet_colonne_vide(
    lyon: TestClient, brouillon: dict[str, Any]
) -> None:
    response = lyon.post(f"{TYPES}/coherence", json=brouillon)
    assert response.status_code == 200
    assert response.json() == {"coherence": None}


@pytest.mark.parametrize("jours", [[], None])
def test_aucun_jour(lyon: TestClient, database_path: Path, jours: list[int] | None) -> None:
    _refus_champ(
        lyon.post(TYPES, json=_avec(INTENSIF, weekdays=jours)), "JOURS_COURS_VIDE", "weekdays"
    )
    assert _lignes(database_path) == []


@pytest.mark.parametrize(("start", "end"), [(720, 540), (540, 540)])
def test_fin_avant_debut(lyon: TestClient, database_path: Path, start: int, end: int) -> None:
    _refus_champ(
        lyon.post(TYPES, json=_avec(INTENSIF, start_minute=start, end_minute=end)),
        "HORAIRE_COURS_INVALIDE",
        "end_minute",
    )
    assert _lignes(database_path) == []


@pytest.mark.parametrize(
    ("changes", "code", "field"),
    [
        ({"session_weeks": 0}, "DUREE_SESSION_INVALIDE", "session_weeks"),
        ({"session_weeks": 53}, "DUREE_SESSION_INVALIDE", "session_weeks"),
        ({"session_weeks": None}, "DUREE_SESSION_INVALIDE", "session_weeks"),
        ({"planned_minutes": 0}, "VOLUME_COURS_INVALIDE", "planned_minutes"),
        ({"start_minute": None}, "HORAIRE_COURS_INVALIDE", "start_minute"),
        ({"name": "  "}, "NOM_TYPE_COURS_INVALIDE", "name"),
    ],
)
def test_bornes(
    lyon: TestClient, database_path: Path, changes: dict[str, Any], code: str, field: str
) -> None:
    _refus_champ(lyon.post(TYPES, json=_avec(INTENSIF, **changes)), code, field)
    assert _lignes(database_path) == []


@pytest.mark.parametrize("doublon", ["intensif MATIN", " Intensif mâtin "])
def test_doublon(lyon: TestClient, doublon: str) -> None:
    _ajouter(lyon, INTENSIF)

    _refus_champ(
        lyon.post(TYPES, json=_avec(SOIR, name=doublon)), "NOM_TYPE_COURS_DEJA_UTILISE", "name"
    )
    assert _noms(lyon) == ["Intensif matin"]


def test_unicite_aussi_en_base(lyon: TestClient, database_path: Path) -> None:
    _ajouter(lyon, INTENSIF)
    with pytest.raises(sqlite3.IntegrityError):
        execute(
            database_path,
            "INSERT INTO course_type (establishment_id, name, name_key, weekdays, start_minute, "
            "end_minute, session_weeks, planned_minutes, created_at, updated_at) VALUES "
            "(1, 'X', 'intensif matin', '1', 540, 720, 4, 60, '2026-12-05', '2026-12-05')",
        )


def test_corps_invalide(lyon: TestClient) -> None:
    _refus(lyon.post(TYPES, json={"name": "A"}), "REQUETE_INVALIDE")
    _refus(lyon.post(TYPES, json=_avec(INTENSIF, weekdays="lundi")), "REQUETE_INVALIDE")


@pytest.mark.parametrize(
    "champs",
    [
        {"start_minute": "540"},
        {"session_weeks": True},
        {"planned_minutes": "3600"},
        {"weekdays": [True]},
        {"weekdays": ["1"]},
    ],
)
def test_pas_de_conversion_souple(
    lyon: TestClient, database_path: Path, champs: dict[str, Any]
) -> None:
    _refus(lyon.post(TYPES, json=_avec(INTENSIF, **champs)), "REQUETE_INVALIDE")
    response = lyon.post(f"{TYPES}/coherence", json=_avec(INTENSIF, **champs))
    assert response.status_code == 422
    assert _lignes(database_path) == []


def test_liste_en_ordre_naturel(lyon: TestClient) -> None:
    for nom in ("Soir 10", "Soir 2", "atelier"):
        _ajouter(lyon, _avec(SOIR, name=nom))

    assert _noms(lyon) == ["atelier", "Soir 2", "Soir 10"]
    assert _onglet(lyon)["summary"]["params"] == {"count": 3}


# --- Modifier, supprimer ----------------------------------------------------------------


def test_modifier_remplace_tous_les_champs(lyon: TestClient, database_path: Path) -> None:
    created = _ajouter(lyon, INTENSIF)

    response = lyon.put(f"{TYPES}/{created['id']}", json=_avec(SOIR, name="Intensif matin"))

    assert response.status_code == 200, response.text
    assert _etat(response.json()) == _avec(SOIR, name="Intensif matin")
    assert response.json()["coherence"]["code"] == "VOLUME_INCOHERENT"
    assert _lignes(database_path) == [(1, 1, "Intensif matin", "2,4", 1080, 1200, 4, 1200)]


def test_modifier_refus_garde_l_etat(lyon: TestClient, database_path: Path) -> None:
    created = _ajouter(lyon, INTENSIF)
    _ajouter(lyon, SOIR)

    _refus_champ(
        lyon.put(f"{TYPES}/{created['id']}", json=_avec(INTENSIF, name="SOIR")),
        "NOM_TYPE_COURS_DEJA_UTILISE",
        "name",
    )
    _refus_champ(
        lyon.put(f"{TYPES}/{created['id']}", json=_avec(INTENSIF, weekdays=[])),
        "JOURS_COURS_VIDE",
        "weekdays",
    )
    assert _lignes(database_path)[0] == (1, 1, "Intensif matin", "1,2,3,4,5", 540, 720, 4, 3600)


def test_supprimer(lyon: TestClient, database_path: Path) -> None:
    created = _ajouter(lyon, INTENSIF)

    assert lyon.delete(f"{TYPES}/{created['id']}").status_code == 204
    assert _lignes(database_path) == []
    assert _onglet(lyon)["state"] == "todo"


def test_type_inconnu(lyon: TestClient) -> None:
    _introuvable_ressource(lyon.put(f"{TYPES}/99", json=INTENSIF))
    _introuvable_ressource(lyon.delete(f"{TYPES}/99"))
    _introuvable_ressource(_restore(lyon, 99, None, INTENSIF))


# --- Annuler (restore) -------------------------------------------------------------------


def test_annuler_un_ajout(lyon: TestClient, database_path: Path) -> None:
    created = _ajouter(lyon, INTENSIF)

    assert _restore(lyon, created["id"], INTENSIF, None).status_code == 204
    assert _lignes(database_path) == []


def test_annuler_une_modification(lyon: TestClient, database_path: Path) -> None:
    created = _ajouter(lyon, INTENSIF)
    modifie = _avec(INTENSIF, start_minute=600, end_minute=705, weekdays=[1, 3])
    lyon.put(f"{TYPES}/{created['id']}", json=modifie)

    assert _restore(lyon, created["id"], modifie, INTENSIF).status_code == 204
    assert _lignes(database_path) == [(1, 1, "Intensif matin", "1,2,3,4,5", 540, 720, 4, 3600)]


def test_annuler_une_modification_changee_entre_temps(
    lyon: TestClient, database_path: Path
) -> None:
    created = _ajouter(lyon, INTENSIF)
    modifie = _avec(INTENSIF, end_minute=705)
    lyon.put(f"{TYPES}/{created['id']}", json=modifie)
    # Seul le volume change ensuite : l'état complet n'est plus celui attendu.
    lyon.put(f"{TYPES}/{created['id']}", json=_avec(modifie, planned_minutes=3300))

    _refus(_restore(lyon, created["id"], modifie, INTENSIF), "ANNULATION_IMPOSSIBLE")
    assert _lignes(database_path)[0][-1] == 3300


def test_annuler_une_suppression_meme_id(lyon: TestClient, database_path: Path) -> None:
    _ajouter(lyon, SOIR)
    created = _ajouter(lyon, INTENSIF)
    lyon.delete(f"{TYPES}/{created['id']}")

    assert _restore(lyon, created["id"], None, INTENSIF).status_code == 204
    assert _lignes(database_path)[-1] == (2, 1, "Intensif matin", "1,2,3,4,5", 540, 720, 4, 3600)
    assert _onglet(lyon)["summary"]["params"] == {"count": 2}


def test_annuler_une_suppression_nom_repris(lyon: TestClient, database_path: Path) -> None:
    created = _ajouter(lyon, INTENSIF)
    lyon.delete(f"{TYPES}/{created['id']}")
    _ajouter(lyon, _avec(SOIR, name="INTENSIF MATIN"))

    _refus(_restore(lyon, created["id"], None, INTENSIF), "ANNULATION_IMPOSSIBLE")
    assert [ligne[:3] for ligne in _lignes(database_path)] == [(2, 1, "INTENSIF MATIN")]


def test_annuler_deux_fois(lyon: TestClient) -> None:
    created = _ajouter(lyon, INTENSIF)
    assert _restore(lyon, created["id"], INTENSIF, None).status_code == 204

    _refus(_restore(lyon, created["id"], INTENSIF, None), "ANNULATION_IMPOSSIBLE")


@pytest.mark.parametrize(
    "previous", [None, _avec(INTENSIF, weekdays=[]), _avec(INTENSIF, end_minute=500)]
)
def test_annuler_vers_un_etat_impossible(
    lyon: TestClient, database_path: Path, previous: dict[str, Any] | None
) -> None:
    created = _ajouter(lyon, INTENSIF)
    lyon.delete(f"{TYPES}/{created['id']}")

    _refus(_restore(lyon, created["id"], None, previous), "ANNULATION_IMPOSSIBLE")
    assert _lignes(database_path) == []


def test_annuler_ne_cree_pas_un_id_jamais_attribue(lyon: TestClient) -> None:
    _ajouter(lyon, INTENSIF)

    _introuvable_ressource(_restore(lyon, 2, None, SOIR))
    _introuvable_ressource(_restore(lyon, 2**62, None, SOIR))
    assert _noms(lyon) == ["Intensif matin"]


def test_ids_independants_des_salles(lyon: TestClient) -> None:
    lyon.post("/api/establishments/1/rooms", json={"name": "Salle 1"})
    lyon.post("/api/establishments/1/rooms", json={"name": "Salle 2"})

    assert _ajouter(lyon, INTENSIF)["id"] == 1
    # Un id de salle n'autorise pas la recréation d'un type de cours.
    _introuvable_ressource(_restore(lyon, 2, None, SOIR))


# --- Isolation A/B -------------------------------------------------------------------------

ROUTES = [
    ("GET", "", {}),
    ("POST", "", {"json": SOIR}),
    ("POST", "/coherence", {"json": {"weekdays": [1]}}),
    ("PUT", "/{id}", {"json": SOIR}),
    ("DELETE", "/{id}", {}),
    ("POST", "/{id}/restore", {"json": {"expected": _avec(SOIR, name="N"), "previous": None}}),
]


@pytest.fixture
def deux_etablissements(
    app: FastAPI, client: TestClient, account: str, database_path: Path
) -> tuple[TestClient, TestClient]:
    """Julien rattaché à 1 (type « L », id 1), Marie à 2 (type « N », id 2)."""
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "1")
    _cli("grant", "--username", "marie", "--establishment", "2")
    julien = _client_de(app, account)
    marie = _client_de(app, "marie")
    _ajouter(julien, _avec(SOIR, name="L"), eid=1)
    _ajouter(marie, _avec(SOIR, name="N"), eid=2)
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
    avant = _lignes(database_path)

    for eid in (2, 3):
        chemin = f"/api/establishments/{eid}/course-types{suffixe.format(id=2)}"
        _introuvable(julien.request(methode, chemin, **options))

    assert _lignes(database_path) == avant


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES[3:])
def test_type_d_un_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    julien, _ = deux_etablissements
    avant = _lignes(database_path)

    chemin = f"/api/establishments/1/course-types{suffixe.format(id=2)}"
    _introuvable_ressource(julien.request(methode, chemin, **options))

    assert _lignes(database_path) == avant


def test_chacun_ne_voit_que_ses_types(
    deux_etablissements: tuple[TestClient, TestClient],
) -> None:
    julien, marie = deux_etablissements

    assert _noms(julien, 1) == ["L"]
    assert _noms(marie, 2) == ["N"]


def test_sans_session_401(client: TestClient) -> None:
    for methode, suffixe, options in ROUTES:
        chemin = f"/api/establishments/1/course-types{suffixe.format(id=1)}"
        assert client.request(methode, chemin, **options).status_code == 401, chemin


def test_suppression_de_l_etablissement_supprime_ses_types(
    lyon: TestClient, database_path: Path
) -> None:
    _ajouter(lyon, INTENSIF)
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM establishment WHERE id = 1")
        connection.commit()
    finally:
        connection.close()

    assert _lignes(database_path) == []
