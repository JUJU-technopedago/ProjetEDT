"""``edt create-account`` : création, réinitialisation, mot de passe faible."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from edt.cli import main
from tests.conftest import PASSWORD, execute, query


def _run(
    monkeypatch: pytest.MonkeyPatch, args: list[str], stdin: str | None = None
) -> int:
    if stdin is not None:
        monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    return main(args)


def _create(monkeypatch: pytest.MonkeyPatch, password: str = PASSWORD, *extra: str) -> int:
    return _run(
        monkeypatch,
        ["create-account", "--username", "julien", "--password-stdin", *extra],
        f"{password}\n",
    )


def test_creation_du_compte(
    database_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _create(monkeypatch) == 0

    lignes = query(database_path, "SELECT username, password_hash FROM account")
    assert len(lignes) == 1
    username, password_hash = lignes[0]
    assert username == "julien"
    assert password_hash.startswith("$argon2id$")
    assert PASSWORD.encode() not in database_path.read_bytes()
    sortie = capsys.readouterr()
    assert PASSWORD not in sortie.out + sortie.err


def test_creation_quand_un_compte_existe_conseille_reset(
    database_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _create(monkeypatch) == 0
    capsys.readouterr()

    assert _create(monkeypatch, "un-autre-mot-de-passe-long") == 1

    assert "--reset" in capsys.readouterr().err
    assert query(database_path, "SELECT COUNT(*) FROM account") == [(1,)]


def test_creation_d_un_second_compte(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _create(monkeypatch) == 0

    assert (
        _run(
            monkeypatch,
            ["create-account", "--username", "claire", "--password-stdin"],
            f"{PASSWORD}\n",
        )
        == 0
    )

    assert query(database_path, "SELECT username FROM account ORDER BY username") == [
        ("claire",),
        ("julien",),
    ]


def test_reinitialisation_remplace_le_hash_et_supprime_les_sessions(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _create(monkeypatch) == 0
    (ancien,) = query(database_path, "SELECT password_hash FROM account")[0]
    execute(
        database_path,
        "INSERT INTO auth_session (account_id, token_hash, expires_at, last_activity_at, created_at)"
        " VALUES (1, 'x', '2999-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')",
    )

    assert _create(monkeypatch, "nouveau-mot-de-passe-solide", "--reset") == 0

    (nouveau,) = query(database_path, "SELECT password_hash FROM account")[0]
    assert nouveau != ancien and nouveau.startswith("$argon2id$")
    assert query(database_path, "SELECT COUNT(*) FROM auth_session") == [(0,)]


def test_reinitialisation_sans_compte_refusee(
    database_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _create(monkeypatch, PASSWORD, "--reset") == 1

    assert "Aucun compte" in capsys.readouterr().err
    assert query(database_path, "SELECT COUNT(*) FROM account") == [(0,)]


@pytest.mark.parametrize(
    ("password", "code"),
    [("a" * 11, "MOT_DE_PASSE_TROP_COURT"), ("Qwerty123456", "MOT_DE_PASSE_TROP_COURANT")],
)
def test_mot_de_passe_faible_refuse_rien_n_est_ecrit(
    database_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    password: str,
    code: str,
) -> None:
    assert _create(monkeypatch, password) == 1

    assert code in capsys.readouterr().err
    assert query(database_path, "SELECT COUNT(*) FROM account") == [(0,)]


def test_reinitialisation_avec_mot_de_passe_faible_refusee(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _create(monkeypatch) == 0
    (ancien,) = query(database_path, "SELECT password_hash FROM account")[0]

    assert _create(monkeypatch, "trop-court", "--reset") == 1

    assert query(database_path, "SELECT password_hash FROM account") == [(ancien,)]


def test_saisie_interactive_demande_deux_fois(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    saisies = iter([PASSWORD, "different-mot-de-passe"])
    monkeypatch.setattr("getpass.getpass", lambda _prompt="": next(saisies))

    assert _run(monkeypatch, ["create-account", "--username", "julien"]) == 1
    assert query(database_path, "SELECT COUNT(*) FROM account") == [(0,)]

    saisies = iter([PASSWORD, PASSWORD])
    assert _run(monkeypatch, ["create-account", "--username", "julien"]) == 0
    assert query(database_path, "SELECT COUNT(*) FROM account") == [(1,)]


def test_mot_de_passe_jamais_en_argument() -> None:
    with pytest.raises(SystemExit):
        main(["create-account", "--username", "julien", "--password", PASSWORD])


def test_la_base_est_en_wal_avec_cles_etrangeres(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _create(monkeypatch) == 0

    assert query(database_path, "PRAGMA journal_mode") == [("wal",)]
    cles = query(database_path, "PRAGMA foreign_key_list(auth_session)")
    assert [(c[2], c[3], c[4], c[6]) for c in cles] == [("account", "account_id", "id", "CASCADE")]
