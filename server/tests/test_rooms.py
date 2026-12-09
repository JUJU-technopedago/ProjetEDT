"""Story 2.2 : salles de l'établissement actif, « Annuler » (restore), isolation."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.cli import main
from edt.domain.codes import Code
from edt.domain.establishment import (
    EstablishmentRuleError,
    EstablishmentSettings,
    tab_statuses,
)
from edt.domain.rooms import ROOM_NAME_MAX_LENGTH, clean_room_name, room_name_key
from edt.domain.text import fold, natural_key
from tests.conftest import execute, query
from tests.test_establishments import _ajouter_compte, _client_de, _introuvable

ROOMS = "/api/establishments/1/rooms"


def _cli(*args: str) -> int:
    return main(list(args))


@pytest.fixture
def lyon(auth_client: TestClient, account: str) -> TestClient:
    """Établissement 1 (« Alliance de Lyon ») rattaché au compte connecté."""
    assert _cli("create-establishment", "Alliance de Lyon") == 0
    assert _cli("grant", "--username", account, "--establishment", "1") == 0
    return auth_client


def _refus(response: httpx.Response, code: str) -> None:
    assert response.status_code == 422, response.text
    assert response.json()["code"] == code


def _salle_introuvable(response: httpx.Response) -> None:
    assert response.status_code == 404, response.text
    assert response.json() == {"code": "RESSOURCE_INTROUVABLE", "params": {}, "details": []}


def _ajouter(client: TestClient, name: str, eid: int = 1) -> dict:
    response = client.post(f"/api/establishments/{eid}/rooms", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _noms(client: TestClient, eid: int = 1) -> list[str]:
    return [room["name"] for room in client.get(f"/api/establishments/{eid}/rooms").json()]


def _lignes(database_path: Path) -> list[tuple]:
    return query(database_path, "SELECT id, establishment_id, name FROM room ORDER BY id")


def _restore(
    client: TestClient, room_id: int, expected: str | None, previous: str | None, eid: int = 1
) -> httpx.Response:
    return client.post(
        f"/api/establishments/{eid}/rooms/{room_id}/restore",
        json={
            "expected": None if expected is None else {"name": expected},
            "previous": None if previous is None else {"name": previous},
        },
    )


# --- Règles du domaine ---------------------------------------------------------------


def test_nom_nettoye() -> None:
    assert clean_room_name("  Salle 1  ") == "Salle 1"
    assert clean_room_name("x" * ROOM_NAME_MAX_LENGTH) == "x" * ROOM_NAME_MAX_LENGTH


@pytest.mark.parametrize("nom", ["", "   ", "x" * (ROOM_NAME_MAX_LENGTH + 1)])
def test_nom_refuse_par_le_domaine(nom: str) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        clean_room_name(nom)
    assert exc.value.code is Code.NOM_SALLE_INVALIDE
    assert exc.value.params == {"max_length": 40}


def test_cle_sans_casse_ni_accents() -> None:
    assert room_name_key("Salle Étoile") == room_name_key("salle etoile") == fold("SALLE ÉTOILE")


def test_tri_naturel() -> None:
    noms = ["Salle 10", "salle 2", "Atelier", "Salle 1", "Éveil", "Salle 2b"]
    assert sorted(noms, key=natural_key) == [
        "Atelier",
        "Éveil",
        "Salle 1",
        "salle 2",
        "Salle 2b",
        "Salle 10",
    ]


def test_tri_naturel_chiffres_non_decimaux() -> None:
    # « ፩ » (chiffre éthiopien) est un chiffre pour ``isdigit`` mais pas un nombre décimal.
    noms = ["Salle ፩", "Salle 2", "፩"]
    assert sorted(noms, key=natural_key) == ["Salle 2", "Salle ፩", "፩"]


def test_onglet_salles_selon_le_nombre() -> None:
    reglages = EstablishmentSettings("Lyon", "FR", "metropole", 0, 30, "DD/MM/YYYY")
    assert tab_statuses(reglages, room_count=0, course_type_count=0, teacher_count=0)[2].state == "todo"
    salles = tab_statuses(reglages, room_count=4, course_type_count=0, teacher_count=0)[2]
    assert (salles.state, salles.summary_code, salles.summary_params) == (
        "done",
        Code.ONGLET_SALLES_FAIT,
        {"count": 4},
    )


# --- Lister, ajouter ------------------------------------------------------------------


def test_aucune_salle(lyon: TestClient) -> None:
    assert lyon.get(ROOMS).json() == []
    salles = lyon.get("/api/establishments/1/tabs").json()[2]
    assert salles == {
        "tab": "salles",
        "state": "todo",
        "summary": {"code": "ONGLET_A_FAIRE", "params": {}},
    }


def test_ajouter(lyon: TestClient, database_path: Path) -> None:
    response = lyon.post(ROOMS, json={"name": "  Salle 1 "})

    assert response.status_code == 201
    assert response.json() == {"id": 1, "name": "Salle 1"}
    assert _lignes(database_path) == [(1, 1, "Salle 1")]
    salles = lyon.get("/api/establishments/1/tabs").json()[2]
    assert salles == {
        "tab": "salles",
        "state": "done",
        "summary": {"code": "ONGLET_SALLES_FAIT", "params": {"count": 1}},
    }


def test_liste_en_ordre_naturel(lyon: TestClient) -> None:
    for nom in ("Salle 10", "Salle 2", "atelier", "Salle 1"):
        _ajouter(lyon, nom)

    assert lyon.get(ROOMS).json() == [
        {"id": 3, "name": "atelier"},
        {"id": 4, "name": "Salle 1"},
        {"id": 2, "name": "Salle 2"},
        {"id": 1, "name": "Salle 10"},
    ]
    assert lyon.get("/api/establishments/1/tabs").json()[2]["summary"]["params"] == {"count": 4}


@pytest.mark.parametrize("nom", ["", "  ", "x" * 41])
def test_nom_invalide(lyon: TestClient, database_path: Path, nom: str) -> None:
    _refus(lyon.post(ROOMS, json={"name": nom}), "NOM_SALLE_INVALIDE")
    assert _lignes(database_path) == []


@pytest.mark.parametrize("doublon", ["Salle 1", "salle 1", " SÀLLE 1 "])
def test_doublon_sans_casse_ni_accents(lyon: TestClient, database_path: Path, doublon: str) -> None:
    _ajouter(lyon, "Salle 1")

    _refus(lyon.post(ROOMS, json={"name": doublon}), "NOM_SALLE_DEJA_UTILISE")
    assert _lignes(database_path) == [(1, 1, "Salle 1")]


def test_unicite_aussi_en_base(lyon: TestClient, database_path: Path) -> None:
    _ajouter(lyon, "Salle 1")
    with pytest.raises(sqlite3.IntegrityError):
        execute(
            database_path,
            "INSERT INTO room (establishment_id, name, name_key, created_at, updated_at) "
            "VALUES (1, 'SALLE 1', 'salle 1', '2026-12-05', '2026-12-05')",
        )


def test_meme_nom_dans_deux_etablissements(lyon: TestClient, account: str) -> None:
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "2")
    _ajouter(lyon, "Salle 1")

    assert _ajouter(lyon, "Salle 1", eid=2)["name"] == "Salle 1"
    assert _noms(lyon, 1) == ["Salle 1"]
    assert _noms(lyon, 2) == ["Salle 1"]


def test_nom_non_texte(lyon: TestClient) -> None:
    _refus(lyon.post(ROOMS, json={"name": 12}), "REQUETE_INVALIDE")


# --- Renommer, supprimer --------------------------------------------------------------


def test_renommer(lyon: TestClient, database_path: Path) -> None:
    salle = _ajouter(lyon, "Salle 1")

    response = lyon.put(f"{ROOMS}/{salle['id']}", json={"name": " Salle A "})

    assert response.status_code == 200
    assert response.json() == {"id": 1, "name": "Salle A"}
    assert _lignes(database_path) == [(1, 1, "Salle A")]


def test_renommer_en_changeant_la_casse(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "salle 1")

    response = lyon.put(f"{ROOMS}/{salle['id']}", json={"name": "Salle 1"})

    assert response.status_code == 200
    assert _noms(lyon) == ["Salle 1"]


def test_renommer_refuse(lyon: TestClient) -> None:
    _ajouter(lyon, "Salle 1")
    salle = _ajouter(lyon, "Salle 2")

    _refus(lyon.put(f"{ROOMS}/{salle['id']}", json={"name": "SALLE 1"}), "NOM_SALLE_DEJA_UTILISE")
    _refus(lyon.put(f"{ROOMS}/{salle['id']}", json={"name": " "}), "NOM_SALLE_INVALIDE")
    assert _noms(lyon) == ["Salle 1", "Salle 2"]


def test_supprimer(lyon: TestClient, database_path: Path) -> None:
    salle = _ajouter(lyon, "Salle 1")

    response = lyon.delete(f"{ROOMS}/{salle['id']}")

    assert response.status_code == 204
    assert _lignes(database_path) == []
    assert lyon.get("/api/establishments/1/tabs").json()[2]["state"] == "todo"


def test_salle_inconnue(lyon: TestClient) -> None:
    _salle_introuvable(lyon.put(f"{ROOMS}/99", json={"name": "A"}))
    _salle_introuvable(lyon.delete(f"{ROOMS}/99"))
    _salle_introuvable(_restore(lyon, 99, None, "A"))


def test_id_jamais_reattribue(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    lyon.delete(f"{ROOMS}/{salle['id']}")

    assert _ajouter(lyon, "Salle 2")["id"] == 2


# --- Annuler (restore) ----------------------------------------------------------------


def test_annuler_un_ajout(lyon: TestClient, database_path: Path) -> None:
    salle = _ajouter(lyon, "Salle 1")

    response = _restore(lyon, salle["id"], "Salle 1", None)

    assert response.status_code == 204
    assert _lignes(database_path) == []


def test_annuler_un_renommage(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    lyon.put(f"{ROOMS}/{salle['id']}", json={"name": "A"})

    assert _restore(lyon, salle["id"], "A", "Salle 1").status_code == 204
    assert lyon.get(ROOMS).json() == [{"id": 1, "name": "Salle 1"}]


def test_annuler_un_renommage_apres_un_autre_renommage(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    lyon.put(f"{ROOMS}/{salle['id']}", json={"name": "A"})
    lyon.put(f"{ROOMS}/{salle['id']}", json={"name": "B"})

    _refus(_restore(lyon, salle["id"], "A", "Salle 1"), "ANNULATION_IMPOSSIBLE")
    assert _noms(lyon) == ["B"]


def test_annuler_un_renommage_nom_repris(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    lyon.put(f"{ROOMS}/{salle['id']}", json={"name": "A"})
    _ajouter(lyon, "salle 1")

    _refus(_restore(lyon, salle["id"], "A", "Salle 1"), "ANNULATION_IMPOSSIBLE")
    assert _noms(lyon) == ["A", "salle 1"]


def test_annuler_une_suppression_meme_id(lyon: TestClient, database_path: Path) -> None:
    _ajouter(lyon, "Salle 1")
    _ajouter(lyon, "Salle 2")
    salle = _ajouter(lyon, "Salle 3")
    lyon.delete(f"{ROOMS}/{salle['id']}")

    assert _restore(lyon, salle["id"], None, "Salle 3").status_code == 204
    assert _lignes(database_path)[-1] == (3, 1, "Salle 3")
    assert lyon.get("/api/establishments/1/tabs").json()[2]["summary"]["params"] == {"count": 3}


def test_annuler_une_suppression_nom_repris(lyon: TestClient, database_path: Path) -> None:
    salle = _ajouter(lyon, "Salle 3")
    lyon.delete(f"{ROOMS}/{salle['id']}")
    _ajouter(lyon, "Salle 3")

    _refus(_restore(lyon, salle["id"], None, "Salle 3"), "ANNULATION_IMPOSSIBLE")
    assert _lignes(database_path) == [(2, 1, "Salle 3")]


def test_annuler_deux_fois(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    assert _restore(lyon, salle["id"], "Salle 1", None).status_code == 204

    _refus(_restore(lyon, salle["id"], "Salle 1", None), "ANNULATION_IMPOSSIBLE")


def test_annuler_une_suppression_deja_annulee(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    lyon.delete(f"{ROOMS}/{salle['id']}")
    assert _restore(lyon, salle["id"], None, "Salle 1").status_code == 204

    _refus(_restore(lyon, salle["id"], None, "Salle 1"), "ANNULATION_IMPOSSIBLE")
    assert _noms(lyon) == ["Salle 1"]


@pytest.mark.parametrize(
    ("expected", "previous"), [(None, None), (None, "  "), (None, "x" * 41)]
)
def test_annuler_vers_un_etat_impossible(
    lyon: TestClient, database_path: Path, expected: str | None, previous: str | None
) -> None:
    salle = _ajouter(lyon, "Salle 1")
    lyon.delete(f"{ROOMS}/{salle['id']}")

    _refus(_restore(lyon, salle["id"], expected, previous), "ANNULATION_IMPOSSIBLE")
    assert _lignes(database_path) == []


def test_annuler_ne_cree_pas_un_id_jamais_attribue(lyon: TestClient, database_path: Path) -> None:
    _ajouter(lyon, "Salle 1")

    _salle_introuvable(_restore(lyon, 2, None, "Salle 2"))
    _salle_introuvable(_restore(lyon, 2**62, None, "Salle 2"))
    assert _lignes(database_path) == [(1, 1, "Salle 1")]


def test_restore_corps_incomplet(lyon: TestClient) -> None:
    salle = _ajouter(lyon, "Salle 1")
    _refus(
        lyon.post(f"{ROOMS}/{salle['id']}/restore", json={"expected": {"name": "Salle 1"}}),
        "REQUETE_INVALIDE",
    )


# --- Isolation A/B ---------------------------------------------------------------------

ROUTES = [
    ("GET", "", {}),
    ("POST", "", {"json": {"name": "Salle X"}}),
    ("PUT", "/{room}", {"json": {"name": "Salle X"}}),
    ("DELETE", "/{room}", {}),
    ("POST", "/{room}/restore", {"json": {"expected": {"name": "Salle N"}, "previous": None}}),
]


@pytest.fixture
def deux_etablissements(
    app: FastAPI, client: TestClient, account: str, database_path: Path
) -> tuple[TestClient, TestClient]:
    """Julien rattaché à 1 (salle « Salle L », id 1), Marie à 2 (salle « Salle N », id 2)."""
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "1")
    _cli("grant", "--username", "marie", "--establishment", "2")
    julien = _client_de(app, account)
    marie = _client_de(app, "marie")
    _ajouter(julien, "Salle L", eid=1)
    _ajouter(marie, "Salle N", eid=2)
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
        chemin = f"/api/establishments/{eid}/rooms{suffixe.format(room=2)}"
        _introuvable(julien.request(methode, chemin, **options))

    assert _lignes(database_path) == avant


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES[2:])
def test_salle_d_un_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    julien, _ = deux_etablissements
    avant = _lignes(database_path)

    chemin = f"/api/establishments/1/rooms{suffixe.format(room=2)}"
    _salle_introuvable(julien.request(methode, chemin, **options))

    assert _lignes(database_path) == avant


def test_restaurer_une_salle_supprimee_d_un_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient], database_path: Path
) -> None:
    julien, marie = deux_etablissements
    marie.delete("/api/establishments/2/rooms/2")

    # Marie retrouve sa salle ; Julien ne peut ensuite ni la viser ni la reprendre.
    assert _restore(marie, 2, None, "Salle N", eid=2).status_code == 204
    _salle_introuvable(_restore(julien, 2, None, "Salle N", eid=1))
    assert _lignes(database_path) == [(1, 1, "Salle L"), (2, 2, "Salle N")]


def test_chacun_ne_voit_que_ses_salles(deux_etablissements: tuple[TestClient, TestClient]) -> None:
    julien, marie = deux_etablissements

    assert _noms(julien, 1) == ["Salle L"]
    assert _noms(marie, 2) == ["Salle N"]


def test_sans_session_401(client: TestClient) -> None:
    for methode, suffixe, options in ROUTES:
        chemin = f"/api/establishments/1/rooms{suffixe.format(room=1)}"
        response = client.request(methode, chemin, **options)
        assert response.status_code == 401, chemin


def test_suppression_de_l_etablissement_supprime_ses_salles(
    lyon: TestClient, database_path: Path
) -> None:
    _ajouter(lyon, "Salle 1")
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM establishment WHERE id = 1")
        connection.commit()
    finally:
        connection.close()

    assert _lignes(database_path) == []
