"""Story 2.5 : indisponibilités récurrentes d'un professeur (grille de la semaine).

Une ligne de la matrice par test, règles du domaine (validation, fusion, tri), isolation,
colonnes exactes de ``weekly_unavailability`` et suppression en cascade."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.unavailability import (
    UnavailabilitySlot,
    aligned,
    merge,
    validate_unavailability,
)
from tests.conftest import query
from tests.test_establishments import _introuvable
from tests.test_rooms import _cli, lyon  # noqa: F401  (fixture)
from tests.test_teachers import (  # noqa: F401  (fixture)
    PAUL,
    PROFS,
    SOPHIE,
    _ajouter,
    _etat,
    _introuvable_ressource,
    _liste,
    _refus_champ,
    _restore,
    deux_etablissements,
)


def _plage(weekday: int, start: int, end: int) -> dict[str, int]:
    return {"weekday": weekday, "start_minute": start, "end_minute": end}


def _saisir(
    client: TestClient, teacher_id: int, plages: list[Any], eid: int = 1
) -> httpx.Response:
    return client.put(
        f"/api/establishments/{eid}/teachers/{teacher_id}/unavailability",
        json={"weekly_unavailability": plages},
    )


def _lignes(database_path: Path) -> list[tuple]:
    return query(
        database_path,
        "SELECT establishment_id, teacher_id, weekday, start_minute, end_minute "
        "FROM weekly_unavailability ORDER BY teacher_id, weekday, start_minute",
    )


def _mise_a_jour(database_path: Path, teacher_id: int) -> tuple:
    return query(
        database_path,
        f"SELECT created_at, updated_at FROM teacher WHERE id = {teacher_id}",
    )[0]


# --- Domaine ---------------------------------------------------------------------------


def test_alignement_sur_le_pas() -> None:
    plages = (UnavailabilitySlot(2, 540, 600), UnavailabilitySlot(3, 570, 660))
    assert aligned(plages, 30)
    assert not aligned(plages, 60)
    assert aligned(plages[:1], 60)
    assert aligned((), 60)


def test_pas_d_une_heure_refuse_la_demi_heure() -> None:
    assert validate_unavailability([(2, 540, 600)], 60) == (UnavailabilitySlot(2, 540, 600),)
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_unavailability([(2, 540, 600), (3, 540, 630)], 60)
    assert exc.value.params == {"field": "end_minute", "index": 1, "step_minutes": 60}


def test_fusion_des_plages_qui_se_touchent_ou_se_recouvrent() -> None:
    plages = validate_unavailability(
        [(4, 840, 960), (2, 600, 720), (2, 540, 600), (2, 660, 690), (1, 420, 450)], 30
    )
    assert plages == (
        UnavailabilitySlot(1, 420, 450),
        UnavailabilitySlot(2, 540, 720),
        UnavailabilitySlot(4, 840, 960),
    )


def test_fusion_jamais_entre_deux_jours() -> None:
    assert merge([UnavailabilitySlot(3, 420, 1320), UnavailabilitySlot(2, 1290, 1320)]) == (
        UnavailabilitySlot(2, 1290, 1320),
        UnavailabilitySlot(3, 420, 1320),
    )


def test_bornes_acceptees() -> None:
    assert validate_unavailability([(1, 420, 1320), (6, 450.0, 480)], 30) == (
        UnavailabilitySlot(1, 420, 1320),
        UnavailabilitySlot(6, 450, 480),
    )
    assert validate_unavailability([], 30) == ()
    assert validate_unavailability(None, 30) == ()


@pytest.mark.parametrize(
    ("plages", "field", "index"),
    [
        ([(2, 390, 600)], "start_minute", 0),
        ([(2, 540, 1350)], "end_minute", 0),
        ([(2, 545, 600)], "start_minute", 0),
        ([(2, 540, 615)], "end_minute", 0),
        ([(2, 600, 600)], "end_minute", 0),
        ([(2, 660, 600)], "end_minute", 0),
        ([(1, 420, 450), (7, 540, 600)], "weekday", 1),
        ([(0, 540, 600)], "weekday", 0),
        ([(None, 540, 600)], "weekday", 0),
        ([(True, 540, 600)], "weekday", 0),
        ([(2.5, 540, 600)], "weekday", 0),
        ([(2, None, 600)], "start_minute", 0),
        ([(2, 540, 600.5)], "end_minute", 0),
    ],
)
def test_regles_du_domaine(plages: list, field: str, index: int) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_unavailability(plages, 30)
    assert exc.value.code is Code.INDISPONIBILITE_INVALIDE
    assert exc.value.params["field"] == field
    assert exc.value.params["index"] == index


# --- Colonnes ----------------------------------------------------------------------------


def test_colonnes_exactes_de_weekly_unavailability(lyon: TestClient, database_path: Path) -> None:
    colonnes = [
        ligne[1] for ligne in query(database_path, "PRAGMA table_info(weekly_unavailability)")
    ]
    assert colonnes == [
        "id",
        "establishment_id",
        "teacher_id",
        "weekday",
        "start_minute",
        "end_minute",
    ]


# --- Matrice -----------------------------------------------------------------------------


def test_sans_plage(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    assert sophie["weekly_unavailability"] == []
    assert _liste(lyon)[0]["weekly_unavailability"] == []


def test_enregistrer(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(
        lyon, sophie["id"], [_plage(4, 840, 960), _plage(2, 600, 720), _plage(2, 540, 600)]
    )

    assert response.status_code == 200, response.text
    attendu = [_plage(2, 540, 720), _plage(4, 840, 960)]
    assert response.json() == {**sophie, "weekly_unavailability": attendu}
    assert _liste(lyon)[0]["weekly_unavailability"] == attendu
    assert _lignes(database_path) == [(1, 1, 2, 540, 720), (1, 1, 4, 840, 960)]


def test_enregistrer_compte_comme_une_modification(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    created_at, updated_at = _mise_a_jour(database_path, sophie["id"])
    assert created_at == updated_at

    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])

    created_at, updated_at = _mise_a_jour(database_path, sophie["id"])
    assert updated_at > created_at


def test_plus_de_deux_plages(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    plages = [_plage(6, 420, 480), _plage(1, 540, 600), _plage(3, 600, 660), _plage(5, 900, 960)]

    response = _saisir(lyon, sophie["id"], plages)

    assert response.status_code == 200, response.text
    assert [p["weekday"] for p in response.json()["weekly_unavailability"]] == [1, 3, 5, 6]


def test_remplace_toutes_les_plages(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720), _plage(4, 840, 960)])

    response = _saisir(lyon, sophie["id"], [_plage(5, 420, 480)])

    assert response.json()["weekly_unavailability"] == [_plage(5, 420, 480)]
    assert _lignes(database_path) == [(1, 1, 5, 420, 480)]


def test_tout_effacer(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])

    response = _saisir(lyon, sophie["id"], [])

    assert response.status_code == 200, response.text
    assert response.json()["weekly_unavailability"] == []
    assert _lignes(database_path) == []


@pytest.mark.parametrize(
    ("plage", "field"),
    [
        (_plage(2, 390, 600), "start_minute"),
        (_plage(2, 540, 1350), "end_minute"),
    ],
)
def test_hors_bornes(lyon: TestClient, database_path: Path, plage: dict, field: str) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(lyon, sophie["id"], [_plage(1, 420, 450), plage])

    _refus_champ(response, "INDISPONIBILITE_INVALIDE", field)
    assert response.json()["params"]["index"] == 1
    assert _lignes(database_path) == []


def test_hors_pas(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(lyon, sophie["id"], [_plage(2, 545, 600)])

    _refus_champ(response, "INDISPONIBILITE_INVALIDE", "start_minute")
    assert response.json()["params"]["index"] == 0
    assert _lignes(database_path) == []


def test_fin_avant_le_debut(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(lyon, sophie["id"], [_plage(2, 600, 600)])

    _refus_champ(response, "INDISPONIBILITE_INVALIDE", "end_minute")
    assert _lignes(database_path) == []


def test_dimanche(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(lyon, sophie["id"], [_plage(7, 540, 600)])

    _refus_champ(response, "INDISPONIBILITE_INVALIDE", "weekday")
    assert _lignes(database_path) == []


def test_refus_garde_les_plages(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])

    refus = _saisir(lyon, sophie["id"], [_plage(7, 540, 600)])

    _refus_champ(refus, "INDISPONIBILITE_INVALIDE", "weekday")

    assert _lignes(database_path) == [(1, 1, 2, 540, 720)]


def test_pas_de_conversion_souple(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(
        lyon, sophie["id"], [{"weekday": "2", "start_minute": 540, "end_minute": 600}]
    )

    assert response.status_code == 422, response.text
    assert _lignes(database_path) == []


def test_trop_de_plages(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    response = _saisir(lyon, sophie["id"], [_plage(1, 420, 450)] * 181)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "REQUETE_INVALIDE"
    assert _lignes(database_path) == []


def test_enregistrer_sans_changement_ne_modifie_pas(
    lyon: TestClient, database_path: Path
) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    paul = _ajouter(lyon, PAUL)
    _saisir(lyon, paul["id"], [_plage(2, 540, 720)])
    paul_avant = _mise_a_jour(database_path, paul["id"])

    assert _saisir(lyon, sophie["id"], []).status_code == 200
    assert _saisir(lyon, paul["id"], [_plage(2, 600, 720), _plage(2, 540, 600)]).status_code == 200

    created_at, updated_at = _mise_a_jour(database_path, sophie["id"])
    assert created_at == updated_at
    assert _mise_a_jour(database_path, paul["id"]) == paul_avant
    # Rien n'a changé : « Annuler » la création reste possible.
    assert _restore(lyon, sophie["id"], _etat(SOPHIE), None).status_code == 204


def test_les_autres_routes_renvoient_les_plages(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    plages = [_plage(2, 540, 720)]
    _saisir(lyon, sophie["id"], plages)

    modifie = lyon.put(f"{PROFS}/{sophie['id']}", json={**SOPHIE, "planned_minutes": 600})
    archive = lyon.post(f"{PROFS}/{sophie['id']}/archive")
    reactive = lyon.post(f"{PROFS}/{sophie['id']}/unarchive")

    for response in (modifie, archive, reactive):
        assert response.status_code == 200, response.text
        assert response.json()["weekly_unavailability"] == plages


def test_archive(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    _introuvable_ressource(_saisir(lyon, sophie["id"], []))

    # L'archivé garde ses plages, affichées en lecture seule.
    assert _lignes(database_path) == [(1, 1, 2, 540, 720)]
    archive = _liste(lyon, archives=True)[0]
    assert archive["archived"] is True
    assert archive["weekly_unavailability"] == [_plage(2, 540, 720)]


def test_professeur_inconnu(lyon: TestClient) -> None:
    _introuvable_ressource(_saisir(lyon, 99, []))


def test_annuler_une_creation_apres_saisie(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])

    response = _restore(lyon, sophie["id"], _etat(SOPHIE), None)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "ANNULATION_IMPOSSIBLE"
    assert len(_liste(lyon)) == 1
    assert _lignes(database_path) == [(1, 1, 2, 540, 720)]


def test_annuler_un_archivage_garde_les_plages(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    # L'état complet de « Annuler » n'inclut pas les plages.
    response = _restore(lyon, sophie["id"], _etat(SOPHIE, True), _etat(SOPHIE))

    assert response.status_code == 204, response.text
    assert _liste(lyon)[0]["weekly_unavailability"] == [_plage(2, 540, 720)]


def test_anonymisation_garde_les_plages(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    assert _cli("teachers", "anonymize", "1", str(sophie["id"])) == 0

    assert _lignes(database_path) == [(1, 1, 2, 540, 720)]


# --- Cascade -----------------------------------------------------------------------------


def _supprimer(database_path: Path, sql: str) -> None:
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(sql)
        connection.commit()
    finally:
        connection.close()


@pytest.fixture
def sophie_indisponible(lyon: TestClient, database_path: Path) -> int:
    sophie = _ajouter(lyon, SOPHIE)
    _saisir(lyon, sophie["id"], [_plage(2, 540, 720)])
    assert _lignes(database_path) == [(1, 1, 2, 540, 720)]
    return sophie["id"]


def test_suppression_du_professeur_supprime_ses_plages(
    sophie_indisponible: int, database_path: Path
) -> None:
    """Seul chemin de suppression d'un professeur (« Annuler » d'une création)."""
    _supprimer(database_path, f"DELETE FROM teacher WHERE id = {sophie_indisponible}")

    assert _lignes(database_path) == []


def test_suppression_de_l_etablissement_supprime_les_plages(
    sophie_indisponible: int, database_path: Path
) -> None:
    _supprimer(database_path, "DELETE FROM establishment WHERE id = 1")

    assert _lignes(database_path) == []


# --- Isolation A/B -------------------------------------------------------------------------


def test_isolation(
    deux_etablissements: tuple[TestClient, TestClient], database_path: Path
) -> None:
    julien, _ = deux_etablissements

    # Établissement d'un autre compte, ou inexistant.
    for eid in (2, 3):
        _introuvable(_saisir(julien, 2, [_plage(2, 540, 600)], eid=eid))
    # Professeur de B (id 2) depuis A.
    _introuvable_ressource(_saisir(julien, 2, [_plage(2, 540, 600)], eid=1))

    assert _lignes(database_path) == []


def test_chacun_ne_voit_que_ses_plages(
    deux_etablissements: tuple[TestClient, TestClient], database_path: Path
) -> None:
    julien, marie = deux_etablissements
    _saisir(julien, 1, [_plage(1, 420, 480)], eid=1)
    _saisir(marie, 2, [_plage(6, 1200, 1320)], eid=2)

    assert _liste(julien, 1)[0]["weekly_unavailability"] == [_plage(1, 420, 480)]
    assert _liste(marie, 2)[0]["weekly_unavailability"] == [_plage(6, 1200, 1320)]
    assert _lignes(database_path) == [(1, 1, 1, 420, 480), (2, 2, 6, 1200, 1320)]


def test_sans_session_401(client: TestClient) -> None:
    assert _saisir(client, 1, []).status_code == 401

