"""Story 2.4 : professeurs de l'établissement actif (niveaux, volume, archivage, forme
courte du nom), « Annuler » (restore), isolation, anonymisation par la CLI."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.domain.codes import Code
from edt.domain.establishment import (
    EstablishmentRuleError,
    EstablishmentSettings,
    tab_statuses,
)
from edt.domain.teachers import display_names, short_name, validate_teacher
from tests.conftest import query
from tests.test_establishments import _ajouter_compte, _client_de, _introuvable
from tests.test_rooms import _cli, _refus, lyon  # noqa: F401  (fixture)

PROFS = "/api/establishments/1/teachers"

SOPHIE: dict[str, Any] = {
    "first_name": "Sophie",
    "last_name": "MARTIN",
    "allowed_levels": ["A1", "B1"],
    "preferred_levels": ["B1"],
    "planned_minutes": 1920,
}
PAUL: dict[str, Any] = {
    "first_name": "Paul",
    "last_name": "Durand",
    "allowed_levels": ["C1", "C2"],
    "preferred_levels": [],
    "planned_minutes": 600,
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
    response = client.post(f"/api/establishments/{eid}/teachers", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _etat(body: dict[str, Any], archived: bool = False) -> dict[str, Any]:
    return {**{key: body[key] for key in SOPHIE}, "archived": archived}


def _liste(client: TestClient, eid: int = 1, *, archives: bool = False) -> list[dict[str, Any]]:
    suffixe = "?include_archived=true" if archives else ""
    response = client.get(f"/api/establishments/{eid}/teachers{suffixe}")
    assert response.status_code == 200, response.text
    return response.json()


def _affiches(client: TestClient, eid: int = 1, *, archives: bool = False) -> list[str]:
    return [t["display_name"] for t in _liste(client, eid, archives=archives)]


def _lignes(database_path: Path) -> list[tuple]:
    return query(
        database_path,
        "SELECT id, establishment_id, first_name, last_name, allowed_levels, preferred_levels, "
        "planned_minutes, archived_at IS NOT NULL FROM teacher ORDER BY id",
    )


def _restore(
    client: TestClient,
    teacher_id: int,
    expected: dict[str, Any] | None,
    previous: dict[str, Any] | None,
    eid: int = 1,
) -> httpx.Response:
    return client.post(
        f"/api/establishments/{eid}/teachers/{teacher_id}/restore",
        json={"expected": expected, "previous": previous},
    )


def _onglet(client: TestClient) -> dict[str, Any]:
    return client.get("/api/establishments/1/tabs").json()[3]


# --- Domaine ---------------------------------------------------------------------------


def test_professeur_valide_niveaux_dans_l_ordre_sans_doublon() -> None:
    fields = validate_teacher("  Sophie  Anne ", " MARTIN ", ["B1", "A1", "B1"], ["B1"], 1920.0)
    assert (fields.first_name, fields.last_name) == ("Sophie Anne", "MARTIN")
    assert fields.allowed_levels == ("A1", "B1")
    assert fields.preferred_levels == ("B1",)
    assert fields.planned_minutes == 1920


@pytest.mark.parametrize(
    ("args", "code", "field"),
    [
        (("", "M", ["A1"], [], 60), Code.PRENOM_PROFESSEUR_INVALIDE, "first_name"),
        ((None, "M", ["A1"], [], 60), Code.PRENOM_PROFESSEUR_INVALIDE, "first_name"),
        (("x" * 41, "M", ["A1"], [], 60), Code.PRENOM_PROFESSEUR_INVALIDE, "first_name"),
        (("S", "  ", ["A1"], [], 60), Code.NOM_PROFESSEUR_INVALIDE, "last_name"),
        (("S", "x" * 41, ["A1"], [], 60), Code.NOM_PROFESSEUR_INVALIDE, "last_name"),
        (("S", "M", [], [], 60), Code.NIVEAUX_PROFESSEUR_VIDES, "allowed_levels"),
        (("S", "M", None, [], 60), Code.NIVEAUX_PROFESSEUR_VIDES, "allowed_levels"),
        (("S", "M", ["D1"], [], 60), Code.NIVEAU_INVALIDE, "allowed_levels"),
        (("S", "M", ["a1"], [], 60), Code.NIVEAU_INVALIDE, "allowed_levels"),
        (("S", "M", ["A1"], ["Z9"], 60), Code.NIVEAU_INVALIDE, "preferred_levels"),
        (("S", "M", ["A1"], ["B2"], 60), Code.NIVEAU_PREFERE_NON_AUTORISE, "preferred_levels"),
        (("S", "M", ["A1"], [], 59), Code.VOLUME_PROFESSEUR_INVALIDE, "planned_minutes"),
        (("S", "M", ["A1"], [], 0), Code.VOLUME_PROFESSEUR_INVALIDE, "planned_minutes"),
        (("S", "M", ["A1"], [], 12_030), Code.VOLUME_PROFESSEUR_INVALIDE, "planned_minutes"),
        (("S", "M", ["A1"], [], None), Code.VOLUME_PROFESSEUR_INVALIDE, "planned_minutes"),
        (("S", "M", ["A1"], [], 90.5), Code.VOLUME_PROFESSEUR_INVALIDE, "planned_minutes"),
        (("S", "M", ["A1"], [], True), Code.VOLUME_PROFESSEUR_INVALIDE, "planned_minutes"),
    ],
)
def test_regles_du_domaine(args: tuple, code: Code, field: str) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_teacher(*args)
    assert exc.value.code is code
    assert exc.value.params["field"] == field


def test_bornes_du_volume_acceptees() -> None:
    assert validate_teacher("S", "M", ["A1"], [], 60).planned_minutes == 60
    assert validate_teacher("S", "M", ["A1"], [], 12_000).planned_minutes == 12_000


def test_forme_courte() -> None:
    assert short_name("Stéphane", "Zweig") == "Stéphane Z."
    assert short_name("Éva", "élise") == "Éva É."


def test_homonymes_suivis_de_l_identifiant() -> None:
    noms = display_names(
        [
            (4, "Stéphane", "Zweig"),
            (9, "stephane", "Zola"),
            (2, "Sophie", "MARTIN"),
        ]
    )
    assert noms == {4: "Stéphane Z. #4", 9: "stephane Z. #9", 2: "Sophie M."}


def test_onglet_professeurs_selon_le_nombre_d_actifs() -> None:
    reglages = EstablishmentSettings("Lyon", "FR", "metropole", 0, 30, "DD/MM/YYYY")
    vide = tab_statuses(reglages, room_count=0, course_type_count=0, teacher_count=0)
    assert vide[3].state == "todo"
    onglet = tab_statuses(reglages, room_count=0, course_type_count=0, teacher_count=2)[3]
    assert (onglet.tab, onglet.state, onglet.summary_code, onglet.summary_params) == (
        "professeurs",
        "done",
        Code.ONGLET_PROFESSEURS_FAIT,
        {"count": 2},
    )


# --- NFR10 : aucun champ de coordonnées --------------------------------------------------


def test_colonnes_exactes_de_teacher(lyon: TestClient, database_path: Path) -> None:
    colonnes = [ligne[1] for ligne in query(database_path, "PRAGMA table_info(teacher)")]
    assert colonnes == [
        "id",
        "establishment_id",
        "first_name",
        "last_name",
        "allowed_levels",
        "preferred_levels",
        "planned_minutes",
        "archived_at",
        "created_at",
        "updated_at",
    ]


# --- Matrice -----------------------------------------------------------------------------


def test_aucun_professeur(lyon: TestClient) -> None:
    assert _liste(lyon) == []
    assert _onglet(lyon) == {
        "tab": "professeurs",
        "state": "todo",
        "summary": {"code": "ONGLET_A_FAIRE", "params": {}},
    }


def test_creation(lyon: TestClient, database_path: Path) -> None:
    response = lyon.post(PROFS, json=_avec(SOPHIE, last_name=" MARTIN "))

    assert response.status_code == 201, response.text
    assert response.json() == {
        "id": 1,
        **SOPHIE,
        "archived": False,
        "display_name": "Sophie M.",
        "weekly_unavailability": [],
        "next_absence": None,
        "absence_count": 0,
    }
    assert _lignes(database_path) == [(1, 1, "Sophie", "MARTIN", "A1,B1", "B1", 1920, 0)]
    assert _onglet(lyon) == {
        "tab": "professeurs",
        "state": "done",
        "summary": {"code": "ONGLET_PROFESSEURS_FAIT", "params": {"count": 1}},
    }


def test_tri_naturel_par_nom_puis_prenom(lyon: TestClient) -> None:
    for prenom, nom in [("Zoé", "Martin 10"), ("Anne", "Martin 2"), ("Bruno", "martin 2"), ("Yves", "Ábel")]:
        _ajouter(lyon, _avec(PAUL, first_name=prenom, last_name=nom))

    assert [(t["first_name"], t["last_name"]) for t in _liste(lyon)] == [
        ("Yves", "Ábel"),
        ("Anne", "Martin 2"),
        ("Bruno", "martin 2"),
        ("Zoé", "Martin 10"),
    ]


def test_prefere_non_autorise(lyon: TestClient, database_path: Path) -> None:
    body = _avec(SOPHIE, allowed_levels=["A1"], preferred_levels=["B2"])
    _refus_champ(lyon.post(PROFS, json=body), "NIVEAU_PREFERE_NON_AUTORISE", "preferred_levels")
    assert _lignes(database_path) == []


def test_niveau_inconnu(lyon: TestClient, database_path: Path) -> None:
    body = _avec(SOPHIE, allowed_levels=["A1", "D1"], preferred_levels=[])
    _refus_champ(lyon.post(PROFS, json=body), "NIVEAU_INVALIDE", "allowed_levels")
    assert _lignes(database_path) == []


def test_homonymes(lyon: TestClient) -> None:
    premier = _ajouter(lyon, _avec(PAUL, first_name="Stéphane", last_name="Zweig"))
    assert premier["display_name"] == "Stéphane Z."
    _ajouter(lyon, SOPHIE)
    second = _ajouter(lyon, _avec(PAUL, first_name="Stéphane", last_name="Zweig"))
    zola = _ajouter(lyon, _avec(PAUL, first_name="STEPHANE", last_name="zola"))

    assert second["display_name"] == "Stéphane Z. #3"
    assert zola["display_name"] == "STEPHANE Z. #4"
    assert sorted(_affiches(lyon)) == sorted(
        ["Stéphane Z. #1", "Stéphane Z. #3", "STEPHANE Z. #4", "Sophie M."]
    )


def test_homonyme_archive_compte_aussi(lyon: TestClient) -> None:
    ancien = _ajouter(lyon, _avec(PAUL, first_name="Stéphane", last_name="Zweig"))
    lyon.post(f"{PROFS}/{ancien['id']}/archive")

    nouveau = _ajouter(lyon, _avec(PAUL, first_name="Stéphane", last_name="Zola"))

    assert nouveau["display_name"] == "Stéphane Z. #2"
    assert _affiches(lyon) == ["Stéphane Z. #2"]
    assert _affiches(lyon, archives=True) == ["Stéphane Z. #2", "Stéphane Z. #1"]


@pytest.mark.parametrize("nom", ["  ", "", None])
def test_nom_vide(lyon: TestClient, database_path: Path, nom: str | None) -> None:
    _refus_champ(
        lyon.post(PROFS, json=_avec(SOPHIE, last_name=nom)), "NOM_PROFESSEUR_INVALIDE", "last_name"
    )
    assert _lignes(database_path) == []


def test_prenom_vide(lyon: TestClient) -> None:
    _refus_champ(
        lyon.post(PROFS, json=_avec(SOPHIE, first_name=" ")),
        "PRENOM_PROFESSEUR_INVALIDE",
        "first_name",
    )


@pytest.mark.parametrize("niveaux", [[], None])
def test_sans_niveau(lyon: TestClient, database_path: Path, niveaux: list[str] | None) -> None:
    body = _avec(SOPHIE, allowed_levels=niveaux, preferred_levels=[])
    _refus_champ(lyon.post(PROFS, json=body), "NIVEAUX_PROFESSEUR_VIDES", "allowed_levels")
    assert _lignes(database_path) == []


@pytest.mark.parametrize("volume", [0, 12_030, None])
def test_volume_hors_bornes(lyon: TestClient, database_path: Path, volume: int | None) -> None:
    response = lyon.post(PROFS, json=_avec(SOPHIE, planned_minutes=volume))
    _refus_champ(response, "VOLUME_PROFESSEUR_INVALIDE", "planned_minutes")
    assert response.json()["params"] == {
        "field": "planned_minutes",
        "min_minutes": 60,
        "max_minutes": 12_000,
    }
    assert _lignes(database_path) == []


@pytest.mark.parametrize(
    "champs",
    [
        {"planned_minutes": "1920"},
        {"planned_minutes": True},
        {"first_name": 12},
        {"allowed_levels": "A1"},
        {"allowed_levels": [1]},
    ],
)
def test_pas_de_conversion_souple(
    lyon: TestClient, database_path: Path, champs: dict[str, Any]
) -> None:
    _refus(lyon.post(PROFS, json=_avec(SOPHIE, **champs)), "REQUETE_INVALIDE")
    assert _lignes(database_path) == []


def test_archivage(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _ajouter(lyon, PAUL)

    response = lyon.post(f"{PROFS}/{sophie['id']}/archive")

    assert response.status_code == 200, response.text
    assert response.json() == {**sophie, "archived": True}
    assert _affiches(lyon) == ["Paul D."]
    assert _affiches(lyon, archives=True) == ["Paul D.", "Sophie M."]
    assert [t["archived"] for t in _liste(lyon, archives=True)] == [False, True]
    assert _lignes(database_path)[0][-1] == 1
    assert _onglet(lyon)["summary"]["params"] == {"count": 1}


def test_archiver_deux_fois_sans_effet(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    response = lyon.post(f"{PROFS}/{sophie['id']}/archive")

    assert response.status_code == 200
    assert response.json()["archived"] is True


def test_dernier_actif_archive_onglet_a_faire(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    assert _onglet(lyon)["state"] == "todo"


def test_annuler_un_archivage(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    response = _restore(lyon, sophie["id"], _etat(SOPHIE, True), _etat(SOPHIE))

    assert response.status_code == 204, response.text
    assert _affiches(lyon) == ["Sophie M."]
    assert _lignes(database_path)[0][-1] == 0


def test_reactiver(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    response = lyon.post(f"{PROFS}/{sophie['id']}/unarchive")

    assert response.status_code == 200
    assert response.json()["archived"] is False
    assert _affiches(lyon) == ["Sophie M."]
    assert _onglet(lyon)["summary"]["params"] == {"count": 1}


def test_aucune_route_de_suppression(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    assert lyon.delete(f"{PROFS}/{sophie['id']}").status_code == 405
    assert len(_lignes(database_path)) == 1


# --- Modifier -----------------------------------------------------------------------------


def test_modifier_remplace_les_champs(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    modifie = _avec(SOPHIE, last_name="Petit", allowed_levels=["C2"], preferred_levels=["C2"])

    response = lyon.put(f"{PROFS}/{sophie['id']}", json=modifie)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "id": 1,
        **modifie,
        "archived": False,
        "display_name": "Sophie P.",
        "weekly_unavailability": [],
        "next_absence": None,
        "absence_count": 0,
    }
    assert _lignes(database_path) == [(1, 1, "Sophie", "Petit", "C2", "C2", 1920, 0)]


def test_modifier_refus_garde_l_etat(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    _refus_champ(
        lyon.put(f"{PROFS}/{sophie['id']}", json=_avec(SOPHIE, preferred_levels=["C1"])),
        "NIVEAU_PREFERE_NON_AUTORISE",
        "preferred_levels",
    )
    assert _lignes(database_path) == [(1, 1, "Sophie", "MARTIN", "A1,B1", "B1", 1920, 0)]


def test_professeur_inconnu(lyon: TestClient) -> None:
    _introuvable_ressource(lyon.put(f"{PROFS}/99", json=SOPHIE))
    _introuvable_ressource(lyon.post(f"{PROFS}/99/archive"))
    _introuvable_ressource(lyon.post(f"{PROFS}/99/unarchive"))
    _introuvable_ressource(_restore(lyon, 99, _etat(SOPHIE), None))


# --- Annuler (restore) -------------------------------------------------------------------


def test_annuler_une_creation(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    assert _restore(lyon, sophie["id"], _etat(SOPHIE), None).status_code == 204
    assert _lignes(database_path) == []
    assert _onglet(lyon)["state"] == "todo"


def test_annuler_une_creation_deja_modifiee(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    # Modifié puis remis dans le même état : il a un historique, il n'est plus supprimé.
    lyon.post(f"{PROFS}/{sophie['id']}/archive")
    lyon.post(f"{PROFS}/{sophie['id']}/unarchive")

    _refus(_restore(lyon, sophie["id"], _etat(SOPHIE), None), "ANNULATION_IMPOSSIBLE")
    assert len(_lignes(database_path)) == 1


def test_annuler_une_modification(lyon: TestClient, database_path: Path) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    modifie = _avec(SOPHIE, planned_minutes=2400, allowed_levels=["A1", "A2", "B1"])
    lyon.put(f"{PROFS}/{sophie['id']}", json=modifie)

    assert _restore(lyon, sophie["id"], _etat(modifie), _etat(SOPHIE)).status_code == 204
    assert _lignes(database_path) == [(1, 1, "Sophie", "MARTIN", "A1,B1", "B1", 1920, 0)]


def test_annuler_une_modification_changee_entre_temps(
    lyon: TestClient, database_path: Path
) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    modifie = _avec(SOPHIE, planned_minutes=2400)
    lyon.put(f"{PROFS}/{sophie['id']}", json=modifie)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    _refus(_restore(lyon, sophie["id"], _etat(modifie), _etat(SOPHIE)), "ANNULATION_IMPOSSIBLE")
    assert _lignes(database_path)[0][-2:] == (2400, 1)


def test_annuler_deux_fois(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    assert _restore(lyon, sophie["id"], _etat(SOPHIE), None).status_code == 204

    _introuvable_ressource(_restore(lyon, sophie["id"], _etat(SOPHIE), None))


@pytest.mark.parametrize(
    "previous", [_avec(SOPHIE, allowed_levels=[], preferred_levels=[]), _avec(SOPHIE, planned_minutes=0)]
)
def test_annuler_vers_un_etat_impossible(
    lyon: TestClient, database_path: Path, previous: dict[str, Any]
) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    _refus(
        _restore(lyon, sophie["id"], _etat(SOPHIE, True), _etat(previous)),
        "ANNULATION_IMPOSSIBLE",
    )
    assert _lignes(database_path)[0][-1] == 1


def test_annuler_sans_etat_attendu_refuse(lyon: TestClient) -> None:
    sophie = _ajouter(lyon, SOPHIE)

    _refus(_restore(lyon, sophie["id"], None, _etat(SOPHIE)), "REQUETE_INVALIDE")


@pytest.mark.parametrize(
    ("champ", "valeur"),
    [("planned_minutes", "1920"), ("archived", 1), ("first_name", 5)],
)
def test_annuler_sans_conversion_souple(
    lyon: TestClient, database_path: Path, champ: str, valeur: object
) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")

    attendu = _avec(_etat(SOPHIE, True), **{champ: valeur})
    _refus(_restore(lyon, sophie["id"], attendu, _etat(SOPHIE)), "REQUETE_INVALIDE")
    assert _lignes(database_path)[0][-1] == 1


# --- CLI : liste et anonymisation -----------------------------------------------------------


def test_cli_liste(lyon: TestClient, capsys: pytest.CaptureFixture[str]) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    _ajouter(lyon, PAUL)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")
    capsys.readouterr()

    assert _cli("teachers", "list", "1") == 0

    sortie = capsys.readouterr().out.splitlines()
    # Journal JSON (migrations) écarté : seules les lignes de la commande comptent.
    assert [ligne for ligne in sortie if not ligne.startswith("{")] == [
        "identifiant\taffiché\tprénom NOM\tétat",
        "2\tPaul D.\tPaul Durand\tactif",
        "1\tSophie M.\tSophie MARTIN\tarchivé",
    ]


@pytest.mark.parametrize(
    ("etablissement", "message"),
    [
        ("9", "Aucun établissement d'identifiant « 9 »"),
        ("x", "Identifiant d'établissement invalide"),
    ],
)
def test_cli_liste_refus(
    lyon: TestClient, capsys: pytest.CaptureFixture[str], etablissement: str, message: str
) -> None:
    capsys.readouterr()

    assert _cli("teachers", "list", etablissement) == 1

    assert message in capsys.readouterr().err


def test_cli_anonymiser_un_actif_refuse(
    lyon: TestClient, database_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _ajouter(lyon, SOPHIE)
    capsys.readouterr()

    assert _cli("teachers", "anonymize", "1", "1") == 1

    assert "archiver d'abord" in capsys.readouterr().err
    assert _lignes(database_path)[0][2:4] == ("Sophie", "MARTIN")


def test_cli_anonymiser_un_archive(
    lyon: TestClient, database_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sophie = _ajouter(lyon, SOPHIE)
    lyon.post(f"{PROFS}/{sophie['id']}/archive")
    capsys.readouterr()

    assert _cli("teachers", "anonymize", "1", "#1") == 0

    assert "« Professeur A. »" in capsys.readouterr().out
    assert _lignes(database_path) == [
        (1, 1, "Professeur", "Anonymisé", "A1,B1", "B1", 1920, 1)
    ]
    assert _liste(lyon, archives=True)[0]["display_name"] == "Professeur A."


def test_cli_deux_anonymises_suivis_de_l_identifiant(lyon: TestClient) -> None:
    for body in (SOPHIE, PAUL):
        created = _ajouter(lyon, body)
        lyon.post(f"{PROFS}/{created['id']}/archive")
        assert _cli("teachers", "anonymize", "1", str(created["id"])) == 0

    assert _affiches(lyon, archives=True) == ["Professeur A. #1", "Professeur A. #2"]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("9", "1"), "Aucun établissement d'identifiant « 9 »"),
        (("1", "9"), "Aucun professeur d'identifiant « 9 »"),
        (("x", "1"), "Identifiant d'établissement invalide"),
        (("1", "y"), "Identifiant de professeur invalide"),
    ],
)
def test_cli_anonymiser_refus(
    lyon: TestClient, capsys: pytest.CaptureFixture[str], args: tuple[str, str], message: str
) -> None:
    capsys.readouterr()

    assert _cli("teachers", "anonymize", *args) == 1

    assert message in capsys.readouterr().err


def test_cli_anonymiser_professeur_d_un_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient],
    database_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, marie = deux_etablissements
    marie.post("/api/establishments/2/teachers/2/archive")
    capsys.readouterr()

    assert _cli("teachers", "anonymize", "1", "2") == 1

    assert "Aucun professeur d'identifiant « 2 »" in capsys.readouterr().err
    assert _lignes(database_path)[1][2] == "Nadia"


# --- Isolation A/B -------------------------------------------------------------------------

ROUTES = [
    ("GET", "", {}),
    ("GET", "?include_archived=true", {}),
    ("POST", "", {"json": PAUL}),
    ("PUT", "/{id}", {"json": PAUL}),
    ("POST", "/{id}/archive", {}),
    ("POST", "/{id}/unarchive", {}),
    (
        "POST",
        "/{id}/restore",
        {"json": {"expected": _etat(_avec(PAUL, first_name="Nadia")), "previous": None}},
    ),
]


@pytest.fixture
def deux_etablissements(
    app: FastAPI, client: TestClient, account: str, database_path: Path
) -> tuple[TestClient, TestClient]:
    """Julien rattaché à 1 (Léa, id 1), Marie à 2 (Nadia, id 2)."""
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "1")
    _cli("grant", "--username", "marie", "--establishment", "2")
    julien = _client_de(app, account)
    marie = _client_de(app, "marie")
    _ajouter(julien, _avec(PAUL, first_name="Léa"), eid=1)
    _ajouter(marie, _avec(PAUL, first_name="Nadia"), eid=2)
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
        chemin = f"/api/establishments/{eid}/teachers{suffixe.format(id=2)}"
        _introuvable(julien.request(methode, chemin, **options))

    assert _lignes(database_path) == avant


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES[3:])
def test_professeur_d_un_autre_etablissement(
    deux_etablissements: tuple[TestClient, TestClient],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    julien, _ = deux_etablissements
    avant = _lignes(database_path)

    chemin = f"/api/establishments/1/teachers{suffixe.format(id=2)}"
    _introuvable_ressource(julien.request(methode, chemin, **options))

    assert _lignes(database_path) == avant


def test_chacun_ne_voit_que_ses_professeurs(
    deux_etablissements: tuple[TestClient, TestClient],
) -> None:
    julien, marie = deux_etablissements

    assert _affiches(julien, 1, archives=True) == ["Léa D."]
    assert _affiches(marie, 2, archives=True) == ["Nadia D."]


def test_homonymes_jamais_compares_entre_etablissements(
    deux_etablissements: tuple[TestClient, TestClient],
) -> None:
    julien, _ = deux_etablissements

    assert _ajouter(julien, _avec(PAUL, first_name="Nadia"))["display_name"] == "Nadia D."


def test_sans_session_401(client: TestClient) -> None:
    for methode, suffixe, options in ROUTES:
        chemin = f"/api/establishments/1/teachers{suffixe.format(id=1)}"
        assert client.request(methode, chemin, **options).status_code == 401, chemin


def test_suppression_de_l_etablissement_supprime_ses_professeurs(
    lyon: TestClient, database_path: Path
) -> None:
    _ajouter(lyon, SOPHIE)
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM establishment WHERE id = 1")
        connection.commit()
    finally:
        connection.close()

    assert _lignes(database_path) == []
