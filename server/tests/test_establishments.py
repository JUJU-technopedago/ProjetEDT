"""Story 1.6 : établissements, rattachement des comptes et isolation (AD-19)."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from edt.adapters.db.models import Base
from edt.adapters.security.argon2 import Argon2idPasswordHasher
from edt.cli import main
from tests.conftest import BASE_URL, PASSWORD, USERNAME, execute, query

# --- Garde-fou : toute table métier porte establishment_id ---------------------------

TABLES_DISPENSEES = {"account", "auth_session", "establishment", "account_establishment"}


def test_toute_table_metier_porte_establishment_id_non_nul_avec_fk() -> None:
    fautives = []
    for table in Base.metadata.sorted_tables:
        if table.name in TABLES_DISPENSEES:
            continue
        colonne = table.columns.get("establishment_id")
        if (
            colonne is None
            or colonne.nullable
            or not any(fk.column.table.name == "establishment" for fk in colonne.foreign_keys)
        ):
            fautives.append(table.name)
    assert not fautives, f"tables sans establishment_id non nul (FK establishment) : {fautives}"


def test_les_tables_dispensees_existent() -> None:
    # Le garde-fou ne doit pas passer parce que la liste viserait des tables disparues.
    assert TABLES_DISPENSEES <= set(Base.metadata.tables)


# --- CLI ---------------------------------------------------------------------------------


def _cli(*args: str) -> int:
    return main(list(args))


def _ajouter_compte(database_path: Path, username: str) -> None:
    """Compte inséré directement (hash Argon2id), sans passer par la saisie du mot de passe."""
    maintenant = datetime.now(UTC).replace(tzinfo=None).isoformat(" ")
    execute(
        database_path,
        "INSERT INTO account (username, password_hash, created_at) VALUES (?, ?, ?)",
        (username, Argon2idPasswordHasher().hash(PASSWORD), maintenant),
    )


def _rattacher(username: str, establishment_id: int) -> None:
    assert _cli("grant", "--username", username, "--establishment", str(establishment_id)) == 0


def test_creation_affiche_l_identifiant(
    database_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _cli("create-establishment", "  Alliance de Lyon  ") == 0

    assert query(database_path, "SELECT id, name FROM establishment") == [(1, "Alliance de Lyon")]
    assert "identifiant 1" in capsys.readouterr().out


def test_nom_non_unique(database_path: Path) -> None:
    assert _cli("create-establishment", "Alliance") == 0
    assert _cli("create-establishment", "Alliance") == 0

    assert query(database_path, "SELECT COUNT(*) FROM establishment") == [(2,)]


@pytest.mark.parametrize("nom", ["", "   ", "x" * 81])
def test_nom_vide_ou_trop_long_refuse(
    database_path: Path, capsys: pytest.CaptureFixture[str], nom: str
) -> None:
    assert _cli("create-establishment", nom) == 1

    assert "Rien n'a été écrit" in capsys.readouterr().err
    assert query(database_path, "SELECT COUNT(*) FROM establishment") == [(0,)]


def test_nom_de_80_caracteres_accepte(database_path: Path) -> None:
    assert _cli("create-establishment", "x" * 80) == 0


def test_nom_vide_refuse_aussi_par_la_base(database_path: Path) -> None:
    _cli("list-establishments")  # crée et migre la base
    with pytest.raises(sqlite3.IntegrityError):
        execute(
            database_path,
            "INSERT INTO establishment (name, created_at) VALUES ('  ', '2026-12-01 00:00:00')",
        )


def test_grant_idempotent(database_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _ajouter_compte(database_path, USERNAME)

    _rattacher(USERNAME, 1)
    _rattacher(USERNAME, 1)

    assert query(
        database_path, "SELECT account_id, establishment_id FROM account_establishment"
    ) == [(1, 1)]
    assert "déjà rattaché" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("username", "establishment", "message"),
    [
        ("inconnu", "1", "Aucun compte « inconnu »"),
        (USERNAME, "2", "Aucun établissement d'identifiant « 2 »"),
        (USERNAME, "abc", "Aucun établissement d'identifiant « abc »"),
    ],
)
@pytest.mark.parametrize("commande", ["grant", "revoke"])
def test_compte_ou_etablissement_inconnu_refuse(
    database_path: Path,
    capsys: pytest.CaptureFixture[str],
    commande: str,
    username: str,
    establishment: str,
    message: str,
) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _ajouter_compte(database_path, USERNAME)
    if commande == "revoke":
        _rattacher(USERNAME, 1)
    capsys.readouterr()

    assert _cli(commande, "--username", username, "--establishment", establishment) == 1

    erreur = capsys.readouterr().err
    assert message in erreur and "Rien n'a été écrit" in erreur
    attendu = [(1, 1)] if commande == "revoke" else []
    assert query(database_path, "SELECT * FROM account_establishment") == attendu


def test_revoke_supprime_la_ligne_et_est_idempotent(
    database_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _ajouter_compte(database_path, USERNAME)
    _rattacher(USERNAME, 1)

    assert _cli("revoke", "--username", USERNAME, "--establishment", "1") == 0
    assert _cli("revoke", "--username", USERNAME, "--establishment", "1") == 0

    assert query(database_path, "SELECT COUNT(*) FROM account_establishment") == [(0,)]
    assert "n'était pas rattaché" in capsys.readouterr().out


def test_list_establishments(database_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _cli("list-establishments") == 0
    assert "Aucun établissement." in capsys.readouterr().out

    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _ajouter_compte(database_path, USERNAME)
    _ajouter_compte(database_path, "marie")
    _rattacher(USERNAME, 1)
    _rattacher("marie", 1)
    capsys.readouterr()

    assert _cli("list-establishments") == 0

    lignes = capsys.readouterr().out.splitlines()
    assert lignes[-2:] == [
        "1\tAlliance de Lyon\tjulien, marie",
        "2\tAlliance de Nice\t(aucun compte)",
    ]


def test_suppression_d_un_compte_supprime_ses_rattachements(database_path: Path) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _ajouter_compte(database_path, USERNAME)
    _rattacher(USERNAME, 1)

    connexion = sqlite3.connect(database_path)
    try:
        connexion.execute("PRAGMA foreign_keys=ON")
        connexion.execute("DELETE FROM account")
        connexion.commit()
    finally:
        connexion.close()

    assert query(database_path, "SELECT COUNT(*) FROM account_establishment") == [(0,)]


# --- API ---------------------------------------------------------------------------------


def _client_de(app: FastAPI, username: str) -> TestClient:
    client = TestClient(app, base_url=BASE_URL)
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 204, response.text
    return client


def _introuvable(response: httpx.Response) -> None:
    assert response.status_code == 404
    assert response.json() == {"code": "ETABLISSEMENT_INTROUVABLE", "params": {}, "details": []}


def test_aucun_rattachement_liste_vide(auth_client: TestClient) -> None:
    response = auth_client.get("/api/establishments")

    assert response.status_code == 200
    assert response.json() == []


def test_un_seul_etablissement(auth_client: TestClient, account: str) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _rattacher(account, 1)

    attendu = {"id": 1, "name": "Alliance de Lyon", "configured": False, "logo_version": None}
    assert auth_client.get("/api/establishments").json() == [attendu]
    response = auth_client.get("/api/establishments/1")
    assert response.status_code == 200
    assert response.json() == attendu


def test_plusieurs_etablissements_tries_par_nom(auth_client: TestClient, account: str) -> None:
    noms = ("Alliance de Nice", "alliance de Bordeaux", "Alliance de Lyon", "Fontaine", "École Zola")
    for nom in (*noms, "Autre"):
        _cli("create-establishment", nom)
    for identifiant in (1, 2, 3, 4, 5):
        _rattacher(account, identifiant)

    assert [e["name"] for e in auth_client.get("/api/establishments").json()] == [
        "alliance de Bordeaux",
        "Alliance de Lyon",
        "Alliance de Nice",
        "École Zola",
        "Fontaine",
    ]


def test_isolation_meme_reponse_non_rattache_ou_inexistant(
    auth_client: TestClient, account: str
) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _rattacher(account, 1)

    non_rattache = auth_client.get("/api/establishments/2")
    inexistant = auth_client.get("/api/establishments/3")

    _introuvable(non_rattache)
    _introuvable(inexistant)
    assert non_rattache.content == inexistant.content


def test_revoke_puis_requete_suivante_404(auth_client: TestClient, account: str) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _rattacher(account, 1)
    assert auth_client.get("/api/establishments/1").status_code == 200

    assert _cli("revoke", "--username", account, "--establishment", "1") == 0

    _introuvable(auth_client.get("/api/establishments/1"))
    assert auth_client.get("/api/establishments").json() == []


def test_deux_comptes_chacun_ne_voit_que_le_sien(
    app: FastAPI, client: TestClient, account: str, database_path: Path
) -> None:
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _rattacher(account, 1)
    _rattacher("marie", 2)

    julien = _client_de(app, account)
    marie = _client_de(app, "marie")

    assert [e["name"] for e in julien.get("/api/establishments").json()] == ["Alliance de Lyon"]
    assert [e["name"] for e in marie.get("/api/establishments").json()] == ["Alliance de Nice"]
    _introuvable(julien.get("/api/establishments/2"))
    _introuvable(marie.get("/api/establishments/1"))


def test_sans_session_401(client: TestClient) -> None:
    for path in ("/api/establishments", "/api/establishments/1"):
        response = client.get(path)
        assert response.status_code == 401, path
        assert response.json()["code"] == "NON_AUTHENTIFIE"


def test_journal_d_acces_porte_establishment_id(
    auth_client: TestClient, account: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _cli("create-establishment", "Alliance de Lyon")
    _rattacher(account, 1)
    capsys.readouterr()

    auth_client.get("/api/establishments/1")
    auth_client.get("/api/establishments/2")
    auth_client.get("/api/establishments")

    lignes = [
        json.loads(ligne)
        for ligne in capsys.readouterr().out.splitlines()
        if ligne.startswith("{") and '"edt.access"' in ligne
    ]
    par_chemin = {ligne["path"]: ligne for ligne in lignes}
    assert par_chemin["/api/establishments/1"]["establishment_id"] == 1
    assert "establishment_id" not in par_chemin["/api/establishments/2"]
    assert "establishment_id" not in par_chemin["/api/establishments"]


def test_migration_0002_ne_cree_aucun_etablissement(database_path: Path, account: str) -> None:
    assert query(database_path, "SELECT COUNT(*) FROM establishment") == [(0,)]
    assert query(database_path, "SELECT COUNT(*) FROM account_establishment") == [(0,)]
    assert query(database_path, "SELECT version_num FROM alembic_version") == [("0005",)]
