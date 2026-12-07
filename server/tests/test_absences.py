"""Story 2.7 : absences datées d'un professeur.

Une ligne de la matrice par test, règles du domaine (ordre, pas, chevauchement), colonnes
exactes de ``absence``, suppression en cascade, anonymisation, résumé de la ligne du
professeur et isolation (établissement, et professeur d'un autre établissement)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.domain.absence import (
    Absence,
    absences_aligned,
    overlapping,
    overlaps,
    validate_absence,
)
from edt.domain.codes import Code
from edt.domain.establishment import EstablishmentRuleError
from edt.domain.ports import AbsenceOverlapError
from tests.conftest import execute, query
from tests.test_establishments import _introuvable
from tests.test_rooms import _cli, lyon  # noqa: F401  (fixture)
from tests.test_teachers import (  # noqa: F401  (fixture)
    PAUL,
    PROFS,
    SOPHIE,
    _ajouter,
    _introuvable_ressource,
    _liste,
    deux_etablissements,
)
from tests.test_time_step import _regler


def _absence(start_date: str, start: int, end_date: str, end: int) -> dict[str, Any]:
    return {"start_date": start_date, "start_minute": start, "end_date": end_date, "end_minute": end}


def _jour(day: str) -> dict[str, Any]:
    return _absence(day, 0, day, 1440)


def _chemin(teacher_id: int, eid: int = 1) -> str:
    return f"/api/establishments/{eid}/teachers/{teacher_id}/absences"


def _saisir(
    client: TestClient, teacher_id: int, body: dict[str, Any], eid: int = 1
) -> httpx.Response:
    return client.post(_chemin(teacher_id, eid), json=body)


def _creer(client: TestClient, teacher_id: int, body: dict[str, Any], eid: int = 1) -> dict:
    response = _saisir(client, teacher_id, body, eid)
    assert response.status_code == 201, response.text
    return response.json()


def _lignes(database_path: Path) -> list[tuple]:
    return query(
        database_path,
        "SELECT id, establishment_id, teacher_id, start_date, start_minute, end_date, end_minute "
        "FROM absence ORDER BY id",
    )


def _refus(response: httpx.Response, status: int, code: str, params: dict[str, Any]) -> None:
    assert response.status_code == status, response.text
    assert response.json() == {"code": code, "params": params, "details": []}


@pytest.fixture
def sophie(lyon: TestClient) -> int:  # noqa: F811
    return _ajouter(lyon, SOPHIE)["id"]


# --- Domaine ---------------------------------------------------------------------------


def test_journee_entiere() -> None:
    absence = validate_absence(("2027-03-10", 0, "2027-03-10", 1440), 30)
    assert absence == Absence(date(2027, 3, 10), 0, date(2027, 3, 10), 1440)


@pytest.mark.parametrize(
    ("saisie", "params"),
    [
        (("2027-03-10", 540, "2027-03-10", 540), {"field": "end_minute"}),
        (("2027-03-14", 0, "2027-03-03", 1440), {"field": "end_date"}),
        (("2027-03-10", 570, "2027-03-10", 720), {"field": "start_minute", "step_minutes": 60}),
        (("2027-03-10", 540, "2027-03-10", 690), {"field": "end_minute", "step_minutes": 60}),
        (("2027-02-30", 0, "2027-03-01", 1440), {"field": "start_date"}),
        (("10/03/2027", 0, "2027-03-10", 1440), {"field": "start_date"}),
        (("2027-W10-3", 0, "2027-03-10", 1440), {"field": "start_date"}),
        (("2027-03-10", 0, "2027-W10-3", 1440), {"field": "end_date"}),
        (("2027-03-10", 0, "", 1440), {"field": "end_date"}),
        (("1999-12-31", 0, "2027-03-10", 1440), {"field": "start_date"}),
        (("2027-03-10", 1440, "2027-03-11", 60), {"field": "start_minute", "step_minutes": 60}),
        (("2027-03-10", 0, "2027-03-11", 0), {"field": "end_minute", "step_minutes": 60}),
        (("2027-03-10", True, "2027-03-11", 60), {"field": "start_minute", "step_minutes": 60}),
        (("2027-03-10", 540.0, "2027-03-11", 60), {"field": "start_minute", "step_minutes": 60}),
        (("2027-03-10", -60, "2027-03-11", 60), {"field": "start_minute", "step_minutes": 60}),
        (("2027-03-10", 0, "2027-03-11", 1500), {"field": "end_minute", "step_minutes": 60}),
        (None, {"field": "start_date"}),
    ],
)
def test_regles_du_domaine(saisie: object, params: dict[str, Any]) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_absence(saisie, 60)
    assert exc.value.code is Code.ABSENCE_INVALIDE
    assert exc.value.params == params


def test_chevauchement_semi_ouvert() -> None:
    matin = validate_absence(("2027-03-10", 540, "2027-03-10", 780), 30)
    apres_midi = validate_absence(("2027-03-10", 780, "2027-03-10", 1020), 30)
    periode = validate_absence(("2027-03-03", 0, "2027-03-14", 1440), 30)
    assert not overlaps(matin, apres_midi)
    assert overlaps(matin, periode) and overlaps(periode, apres_midi)
    assert overlapping([(1, periode), (2, matin)], apres_midi) == 1
    assert overlapping([(2, matin)], apres_midi) is None


def test_alignement() -> None:
    demi = validate_absence(("2027-03-10", 810, "2027-03-11", 1440), 30)
    plein = validate_absence(("2027-03-10", 780, "2027-03-11", 1440), 30)
    assert absences_aligned([plein], 60)
    assert not absences_aligned([plein, demi], 60)
    assert absences_aligned([plein, demi], 30)


# --- Colonnes ----------------------------------------------------------------------------


def test_colonnes_exactes_de_absence(lyon: TestClient, database_path: Path) -> None:  # noqa: F811
    colonnes = [ligne[1] for ligne in query(database_path, "PRAGMA table_info(absence)")]
    assert colonnes == [
        "id",
        "establishment_id",
        "teacher_id",
        "start_date",
        "start_minute",
        "end_date",
        "end_minute",
    ]


def test_contraintes_de_la_table(sophie: int, database_path: Path) -> None:
    for valeurs in (
        "'2027-03-10', 0, '2027-03-10', 0",
        "'2027-03-10', 545, '2027-03-10', 600",
        "'2027-03-14', 0, '2027-03-10', 1440",
        "'2027-03-10', 0, '2027-03-10', 1470",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            execute(
                database_path,
                "INSERT INTO absence (establishment_id, teacher_id, start_date, start_minute, "
                f"end_date, end_minute) VALUES (1, {sophie}, {valeurs})",
            )


# --- Matrice -----------------------------------------------------------------------------


def test_un_jour_par_defaut(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _jour("2027-03-10"))

    assert created == {"id": 1, **_jour("2027-03-10")}
    assert _lignes(database_path) == [(1, 1, sophie, "2027-03-10", 0, "2027-03-10", 1440)]


def test_un_jour_plage(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    _creer(lyon, sophie, _absence("2027-03-10", 540, "2027-03-10", 720))

    assert _lignes(database_path) == [(1, 1, sophie, "2027-03-10", 540, "2027-03-10", 720)]


def test_periode_avec_heures(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    """Part à 13:00 le 3 mars, revient à 13:00 le 14 mars."""
    _creer(lyon, sophie, _absence("2027-03-03", 780, "2027-03-14", 780))

    assert _lignes(database_path) == [(1, 1, sophie, "2027-03-03", 780, "2027-03-14", 780)]


def test_deux_mois_une_seule_ligne(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    _creer(lyon, sophie, _absence("2027-03-25", 0, "2027-04-05", 1440))
    _creer(lyon, sophie, _absence("2027-12-28", 0, "2028-01-04", 1440))

    assert [ligne[3:] for ligne in _lignes(database_path)] == [
        ("2027-03-25", 0, "2027-04-05", 1440),
        ("2027-12-28", 0, "2028-01-04", 1440),
    ]


def test_fin_egale_au_debut(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    response = _saisir(lyon, sophie, _absence("2027-03-10", 540, "2027-03-10", 540))

    _refus(response, 422, "ABSENCE_INVALIDE", {"field": "end_minute"})
    assert _lignes(database_path) == []


def test_retour_avant_depart(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    response = _saisir(lyon, sophie, _absence("2027-03-14", 0, "2027-03-03", 1440))

    _refus(response, 422, "ABSENCE_INVALIDE", {"field": "end_date"})
    assert _lignes(database_path) == []


def test_hors_pas(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    assert _regler(lyon, 60).status_code == 200

    response = _saisir(lyon, sophie, _absence("2027-03-10", 570, "2027-03-10", 720))

    _refus(response, 422, "ABSENCE_INVALIDE", {"field": "start_minute", "step_minutes": 60})
    assert _lignes(database_path) == []
    # À 30 min, la demi-heure passe.
    assert _regler(lyon, 30).status_code == 200
    _creer(lyon, sophie, _absence("2027-03-10", 570, "2027-03-10", 720))


@pytest.mark.parametrize(
    "body",
    [
        {**_jour("2027-03-10"), "start_minute": "0"},
        {**_jour("2027-03-10"), "end_minute": 1440.0},
        {**_jour("2027-03-10"), "start_date": 20270310},
        {"start_date": "2027-03-10", "start_minute": 0, "end_date": "2027-03-10"},
    ],
)
def test_pas_de_conversion_souple(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
    body: dict[str, Any],
) -> None:
    response = _saisir(lyon, sophie, body)

    assert response.status_code == 422
    assert response.json()["code"] == "REQUETE_INVALIDE"
    assert _lignes(database_path) == []


def test_passage_a_une_heure_refuse(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    _creer(lyon, sophie, _absence("2027-03-10", 810, "2027-03-10", 1440))
    # Une seconde absence à la demi-heure : Sophie ne compte qu'une fois.
    _creer(lyon, sophie, _absence("2027-03-11", 0, "2027-03-11", 570))

    _refus(_regler(lyon, 60), 409, "PAS_HORAIRE_INCOMPATIBLE", {"count": 1})
    assert query(database_path, "SELECT time_step_minutes FROM establishment") == [(30,)]


def test_passage_a_une_heure_compte_plages_et_absences(
    lyon: TestClient,  # noqa: F811
    sophie: int,
) -> None:
    paul = _ajouter(lyon, PAUL)["id"]
    lea = _ajouter(lyon, {**PAUL, "first_name": "Léa"})["id"]
    _creer(lyon, sophie, _absence("2027-03-10", 810, "2027-03-10", 1440))
    unavailability = {"weekly_unavailability": [{"weekday": 2, "start_minute": 570, "end_minute": 660}]}
    for teacher_id in (sophie, paul):
        assert lyon.put(f"{PROFS}/{teacher_id}/unavailability", json=unavailability).status_code == 200
    # Absence archivée comptée aussi (le professeur peut être réactivé).
    _creer(lyon, lea, _absence("2027-03-10", 30, "2027-03-10", 1440))
    assert lyon.post(f"{PROFS}/{lea}/archive").status_code == 200

    _refus(_regler(lyon, 60), 409, "PAS_HORAIRE_INCOMPATIBLE", {"count": 3})


def test_passage_a_une_heure_permis_sur_l_heure(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    _creer(lyon, sophie, _absence("2027-03-10", 780, "2027-03-11", 600))

    assert _regler(lyon, 60).status_code == 200


def test_chevauchement(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    periode = _creer(lyon, sophie, _absence("2027-03-03", 0, "2027-03-14", 1440))

    response = _saisir(lyon, sophie, _jour("2027-03-10"))

    _refus(
        response,
        409,
        "ABSENCE_CHEVAUCHEMENT",
        {
            "absence_id": periode["id"],
            "start_date": "2027-03-03",
            "start_minute": 0,
            "end_date": "2027-03-14",
            "end_minute": 1440,
        },
    )
    assert len(_lignes(database_path)) == 1


def test_chevauchement_controle_par_le_depot(
    app: FastAPI,
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    """Deux envois simultanés : le second est refusé sous le verrou d'écriture, même sans
    passer par le service."""
    depot = app.state.absence_service._absences
    premiere = validate_absence(("2027-03-10", 0, "2027-03-10", 1440), 30)
    cree = depot.create(1, sophie, premiere)

    with pytest.raises(AbsenceOverlapError) as exc:
        depot.create(1, sophie, premiere)

    assert exc.value.existing == cree
    autre = depot.create(1, sophie, validate_absence(("2027-03-11", 0, "2027-03-11", 1440), 30))
    with pytest.raises(AbsenceOverlapError):
        depot.update(1, sophie, autre.id, premiere)
    assert len(_lignes(database_path)) == 2


def test_bord_a_bord(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    _creer(lyon, sophie, _absence("2027-03-10", 540, "2027-03-10", 780))

    _creer(lyon, sophie, _absence("2027-03-10", 780, "2027-03-10", 1020))
    # Fin de journée puis journée suivante : bord à bord aussi.
    _creer(lyon, sophie, _jour("2027-03-11"))

    assert len(_lignes(database_path)) == 3


def test_chevauchement_entre_professeurs_permis(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    paul = _ajouter(lyon, PAUL)["id"]
    _creer(lyon, sophie, _jour("2027-03-10"))

    _creer(lyon, paul, _jour("2027-03-10"))


def test_modifier(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _absence("2027-03-03", 0, "2027-03-14", 1440))

    # Une modification ne se compare pas à elle-même.
    response = lyon.put(
        f"{_chemin(sophie)}/{created['id']}", json=_absence("2027-03-05", 0, "2027-03-14", 780)
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"id": created["id"], **_absence("2027-03-05", 0, "2027-03-14", 780)}
    assert _lignes(database_path) == [(1, 1, sophie, "2027-03-05", 0, "2027-03-14", 780)]


def test_modifier_chevauchement(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    _creer(lyon, sophie, _jour("2027-03-10"))
    autre = _creer(lyon, sophie, _jour("2027-03-12"))
    avant = _lignes(database_path)

    response = lyon.put(f"{_chemin(sophie)}/{autre['id']}", json=_absence("2027-03-10", 720, "2027-03-12", 1440))

    assert response.status_code == 409
    assert response.json()["code"] == "ABSENCE_CHEVAUCHEMENT"
    assert _lignes(database_path) == avant


def test_modifier_refus_422(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _jour("2027-03-10"))

    response = lyon.put(f"{_chemin(sophie)}/{created['id']}", json=_absence("2027-03-10", 600, "2027-03-10", 540))

    _refus(response, 422, "ABSENCE_INVALIDE", {"field": "end_minute"})
    assert _lignes(database_path)[0][3:] == ("2027-03-10", 0, "2027-03-10", 1440)


def test_liste_chronologique(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    _creer(lyon, sophie, _jour("2027-05-01"))
    _creer(lyon, sophie, _jour("2001-01-02"))
    _creer(lyon, sophie, _absence("2027-03-10", 540, "2027-03-10", 720))

    response = lyon.get(_chemin(sophie))

    assert response.status_code == 200
    assert [a["start_date"] for a in response.json()] == ["2001-01-02", "2027-03-10", "2027-05-01"]


def test_supprimer_puis_annuler(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _absence("2027-03-03", 780, "2027-03-14", 780))
    _creer(lyon, sophie, _jour("2027-04-01"))
    avant = _lignes(database_path)

    assert lyon.delete(f"{_chemin(sophie)}/{created['id']}").status_code == 204
    assert len(_lignes(database_path)) == 1

    body = {key: created[key] for key in ("start_date", "start_minute", "end_date", "end_minute")}
    response = lyon.post(f"{_chemin(sophie)}/{created['id']}/restore", json=body)

    assert response.status_code == 204, response.text
    assert _lignes(database_path) == avant


def test_annuler_bloque(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _jour("2027-03-10"))
    assert lyon.delete(f"{_chemin(sophie)}/{created['id']}").status_code == 204
    _creer(lyon, sophie, _absence("2027-03-10", 540, "2027-03-10", 600))
    avant = _lignes(database_path)

    response = lyon.post(f"{_chemin(sophie)}/{created['id']}/restore", json=_jour("2027-03-10"))

    _refus(response, 409, "ANNULATION_IMPOSSIBLE", {})
    assert _lignes(database_path) == avant


def test_annuler_deux_fois(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _jour("2027-03-10"))
    lyon.delete(f"{_chemin(sophie)}/{created['id']}")
    chemin = f"{_chemin(sophie)}/{created['id']}/restore"
    assert lyon.post(chemin, json=_jour("2027-03-10")).status_code == 204

    _refus(lyon.post(chemin, json=_jour("2027-03-10")), 409, "ANNULATION_IMPOSSIBLE", {})


def test_annuler_un_id_jamais_attribue(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    _introuvable_ressource(lyon.post(f"{_chemin(sophie)}/7/restore", json=_jour("2027-03-10")))


def test_annuler_devenu_hors_pas(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    created = _creer(lyon, sophie, _absence("2027-03-10", 570, "2027-03-10", 720))
    lyon.delete(f"{_chemin(sophie)}/{created['id']}")
    assert _regler(lyon, 60).status_code == 200

    response = lyon.post(
        f"{_chemin(sophie)}/{created['id']}/restore",
        json=_absence("2027-03-10", 570, "2027-03-10", 720),
    )

    _refus(response, 409, "ANNULATION_IMPOSSIBLE", {})


def test_absence_inconnue(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    _introuvable_ressource(lyon.put(f"{_chemin(sophie)}/9", json=_jour("2027-03-10")))
    _introuvable_ressource(lyon.delete(f"{_chemin(sophie)}/9"))


def test_absence_d_un_autre_professeur(lyon: TestClient, sophie: int, database_path: Path) -> None:  # noqa: F811
    paul = _ajouter(lyon, PAUL)["id"]
    created = _creer(lyon, sophie, _jour("2027-03-10"))
    avant = _lignes(database_path)

    _introuvable_ressource(lyon.put(f"{_chemin(paul)}/{created['id']}", json=_jour("2027-03-11")))
    _introuvable_ressource(lyon.delete(f"{_chemin(paul)}/{created['id']}"))
    _introuvable_ressource(
        lyon.post(f"{_chemin(paul)}/{created['id']}/restore", json=_jour("2027-03-11"))
    )
    assert _lignes(database_path) == avant


def test_professeur_inconnu(lyon: TestClient) -> None:  # noqa: F811
    _introuvable_ressource(lyon.get(_chemin(9)))
    _introuvable_ressource(_saisir(lyon, 9, _jour("2027-03-10")))


def test_professeur_archive_garde_ses_absences(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    created = _creer(lyon, sophie, _jour("2027-03-10"))
    assert lyon.post(f"{PROFS}/{sophie}/archive").status_code == 200

    assert len(lyon.get(_chemin(sophie)).json()) == 1
    response = lyon.put(f"{_chemin(sophie)}/{created['id']}", json=_jour("2027-03-11"))
    assert response.status_code == 200, response.text
    _creer(lyon, sophie, _jour("2027-03-12"))
    assert len(_lignes(database_path)) == 2


# --- Résumé de la ligne du professeur ----------------------------------------------------------


def test_resume_sans_absence(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    ligne = _liste(lyon)[0]
    assert ligne["next_absence"] is None
    assert ligne["absence_count"] == 0


def test_resume_prochaine_et_nombre(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    _creer(lyon, sophie, _jour("2001-01-02"))  # passée : comptée, jamais « prochaine »
    _creer(lyon, sophie, _jour("2099-05-01"))
    prochaine = _creer(lyon, sophie, _absence("2099-03-10", 540, "2099-03-10", 720))

    ligne = _liste(lyon)[0]

    assert ligne["absence_count"] == 3
    assert ligne["next_absence"] == prochaine


class _Horloge:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


def test_resume_bornes_de_la_prochaine(
    app: FastAPI,
    lyon: TestClient,  # noqa: F811
    sophie: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Aujourd'hui le 10 mars 2027 : une absence finie la veille est comptée mais n'est pas
    la prochaine ; une absence commencée avant aujourd'hui et qui finit aujourd'hui l'est."""
    monkeypatch.setattr(
        app.state.teacher_service, "_clock", _Horloge(datetime(2027, 3, 10, 12, tzinfo=UTC))
    )
    _creer(lyon, sophie, _absence("2027-03-05", 0, "2027-03-09", 600))  # finie hier
    en_cours = _creer(lyon, sophie, _absence("2027-03-09", 780, "2027-03-10", 600))
    _creer(lyon, sophie, _jour("2027-03-20"))

    ligne = _liste(lyon)[0]

    assert ligne["absence_count"] == 3
    assert ligne["next_absence"] == en_cours


def test_resume_finie_hier_jamais_prochaine(
    app: FastAPI,
    lyon: TestClient,  # noqa: F811
    sophie: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        app.state.teacher_service, "_clock", _Horloge(datetime(2027, 3, 10, 0, 30, tzinfo=UTC))
    )
    _creer(lyon, sophie, _absence("2027-03-08", 0, "2027-03-09", 1440))

    ligne = _liste(lyon)[0]

    assert ligne["absence_count"] == 1
    assert ligne["next_absence"] is None


def test_resume_professeur_archive(lyon: TestClient, sophie: int) -> None:  # noqa: F811
    _creer(lyon, sophie, _jour("2099-05-01"))
    lyon.post(f"{PROFS}/{sophie}/archive")

    ligne = _liste(lyon, archives=True)[0]

    assert ligne["absence_count"] == 1


# --- Anonymisation et cascade --------------------------------------------------------------


def test_anonymisation_supprime_les_absences(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    paul = _ajouter(lyon, PAUL)["id"]
    for day in ("2027-03-10", "2027-03-11", "2027-03-12"):
        _creer(lyon, sophie, _jour(day))
    _creer(lyon, paul, _jour("2027-03-10"))
    lyon.post(f"{PROFS}/{sophie}/archive")

    assert _cli("teachers", "anonymize", "1", str(sophie)) == 0

    assert [ligne[2] for ligne in _lignes(database_path)] == [paul]


def _supprimer(database_path: Path, sql: str) -> None:
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(sql)
        connection.commit()
    finally:
        connection.close()


def test_suppression_du_professeur_supprime_ses_absences(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    _creer(lyon, sophie, _jour("2027-03-10"))

    _supprimer(database_path, f"DELETE FROM teacher WHERE id = {sophie}")

    assert _lignes(database_path) == []


def test_suppression_de_l_etablissement_supprime_les_absences(
    lyon: TestClient,  # noqa: F811
    sophie: int,
    database_path: Path,
) -> None:
    _creer(lyon, sophie, _jour("2027-03-10"))

    _supprimer(database_path, "DELETE FROM establishment WHERE id = 1")

    assert _lignes(database_path) == []


# --- Isolation A/B -------------------------------------------------------------------------

ROUTES = [
    ("GET", "", {}),
    ("POST", "", {"json": _jour("2027-03-10")}),
    ("PUT", "/{aid}", {"json": _jour("2027-03-11")}),
    ("DELETE", "/{aid}", {}),
    ("POST", "/{aid}/restore", {"json": _jour("2027-03-11")}),
]


@pytest.fixture
def absence_de_nadia(
    deux_etablissements: tuple[TestClient, TestClient],  # noqa: F811
) -> tuple[TestClient, int]:
    """Nadia (professeur 2, établissement 2) a une absence."""
    julien, marie = deux_etablissements
    return julien, _creer(marie, 2, _jour("2027-03-10"), eid=2)["id"]


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES)
def test_isolation_etablissement(
    absence_de_nadia: tuple[TestClient, int],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    julien, aid = absence_de_nadia
    avant = _lignes(database_path)

    for eid in (2, 3):
        _introuvable(julien.request(methode, _chemin(2, eid) + suffixe.format(aid=aid), **options))

    assert _lignes(database_path) == avant


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES)
def test_professeur_d_un_autre_etablissement(
    absence_de_nadia: tuple[TestClient, int],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    julien, aid = absence_de_nadia
    avant = _lignes(database_path)

    # Professeur de B (id 2) depuis A.
    _introuvable_ressource(julien.request(methode, _chemin(2, 1) + suffixe.format(aid=aid), **options))

    assert _lignes(database_path) == avant


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES[2:])
def test_absence_d_un_autre_etablissement(
    absence_de_nadia: tuple[TestClient, int],
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    """Professeur de A (Léa, id 1), absence de B."""
    julien, aid = absence_de_nadia
    avant = _lignes(database_path)

    _introuvable_ressource(julien.request(methode, _chemin(1, 1) + suffixe.format(aid=aid), **options))

    assert _lignes(database_path) == avant


def test_chacun_ne_voit_que_ses_absences(
    absence_de_nadia: tuple[TestClient, int],
) -> None:
    julien, _ = absence_de_nadia
    _creer(julien, 1, _jour("2027-03-10"))

    assert [a["id"] for a in julien.get(_chemin(1)).json()] == [2]


def test_sans_session_401(client: TestClient) -> None:
    for methode, suffixe, options in ROUTES:
        chemin = _chemin(1) + suffixe.format(aid=1)
        assert client.request(methode, chemin, **options).status_code == 401, chemin
