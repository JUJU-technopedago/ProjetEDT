"""Le domaine n'importe que la bibliothèque standard (complète import-linter)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import edt.domain

DOMAIN_DIR = Path(edt.domain.__file__).resolve().parent


def _resoudre_relatif(path: Path, level: int, module: str | None) -> str:
    paquet = ["edt", "domain", *path.relative_to(DOMAIN_DIR).parent.parts]
    base = paquet[: len(paquet) - (level - 1)] if level > 1 else paquet
    return ".".join([*base, module] if module else base)


def _imports_hors_stdlib(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    fautifs: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                modules = [_resoudre_relatif(path, node.level, node.module)]
            else:
                modules = [node.module or ""]
        else:
            continue
        for module in modules:
            racine = module.split(".")[0]
            if module == "edt.domain" or module.startswith("edt.domain."):
                continue
            if racine == "__future__" or racine in sys.stdlib_module_names:
                continue
            fautifs.append(module)
    return fautifs


def test_le_domaine_n_importe_que_la_bibliotheque_standard() -> None:
    fichiers = sorted(DOMAIN_DIR.rglob("*.py"))
    assert fichiers, "aucun fichier dans edt.domain"

    violations = {
        str(f.relative_to(DOMAIN_DIR)): mods
        for f in fichiers
        if (mods := _imports_hors_stdlib(f))
    }

    assert not violations, f"imports hors bibliothèque standard dans le domaine : {violations}"
