from __future__ import annotations

from edt.domain.codes import Code
from edt.domain.password_policy import (
    COMMON_PASSWORDS_FILE,
    MIN_LENGTH,
    common_passwords,
    password_problem,
)


def test_liste_courante_d_au_moins_mille_entrees_avec_source_et_licence() -> None:
    entete = COMMON_PASSWORDS_FILE.read_text(encoding="utf-8")[:1000]

    assert len(common_passwords()) >= 1000
    assert "Source" in entete and "SecLists" in entete
    assert "Licence" in entete and "MIT" in entete


def test_longueur_minimale() -> None:
    assert MIN_LENGTH == 12
    assert password_problem("a" * 11) == (Code.MOT_DE_PASSE_TROP_COURT, {"min_length": 12})
    assert password_problem("cheval-agraf") is None


def test_mot_de_passe_courant_refuse_sans_tenir_compte_de_la_casse() -> None:
    assert password_problem("qwerty123456") == (Code.MOT_DE_PASSE_TROP_COURANT, {})
    assert password_problem("QwErTy123456") == (Code.MOT_DE_PASSE_TROP_COURANT, {})


def test_mot_de_passe_solide_accepte() -> None:
    assert password_problem("cheval-agrafe-correct-batterie") is None
