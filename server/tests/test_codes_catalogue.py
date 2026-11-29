"""Chaque code du registre a sa clé ``codes.<CODE>`` dans ``i18n/fr.json``."""

from __future__ import annotations

import json
import re

from edt.domain.codes import Code
from tests.conftest import REPO_ROOT

CATALOGUE = REPO_ROOT / "i18n" / "fr.json"
FORMAT_CODE = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$")


def _catalogue() -> dict:
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


def test_les_codes_sont_en_majuscules_snake() -> None:
    invalides = [c.value for c in Code if not FORMAT_CODE.match(c.value) or c.name != c.value]
    assert not invalides, f"codes mal formés : {invalides}"


def test_chaque_code_a_son_texte_dans_le_catalogue() -> None:
    textes = _catalogue().get("codes", {})
    manquants = [c.value for c in Code if not isinstance(textes.get(c.value), str) or not textes[c.value].strip()]
    assert not manquants, f"codes sans clé codes.<CODE> dans i18n/fr.json : {manquants}"


def test_chaque_cle_du_catalogue_correspond_a_un_code() -> None:
    connus = {c.value for c in Code}
    orphelines = sorted(set(_catalogue().get("codes", {})) - connus)
    assert not orphelines, f"clés codes.* sans code dans le registre : {orphelines}"
