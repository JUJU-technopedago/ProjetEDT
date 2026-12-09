"""Story 2.1 : réglages de l'établissement actif, logo, état des onglets, isolation."""

from __future__ import annotations

import base64
import io
import os
import sqlite3
import struct
import zlib
from pathlib import Path

import httpx
import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from edt.adapters.db.engine import alembic_config, create_sqlite_engine, upgrade_database
from edt.cli import main
from edt.domain.codes import Code
from edt.adapters.holidays.registry import supported_countries
from edt.domain.establishment import (
    FRANCE_HOLIDAY_ZONES,
    EstablishmentRuleError,
)
from edt.domain.establishment import validate_settings as _validate_settings

SUPPORTED_COUNTRIES = supported_countries()


def validate_settings(*args: object):  # noqa: ANN201
    return _validate_settings(
        *args, SUPPORTED_COUNTRIES, time_step_minutes=30, date_input_format="DD/MM/YYYY"
    )
from tests.conftest import execute, query
from tests.test_establishments import _ajouter_compte, _client_de, _introuvable

REGLAGES_LYON = {
    "name": "Alliance de Lyon",
    "country_code": "FR",
    "holiday_zone": "metropole",
    "overtime_threshold_pct": 10,
    "time_step_minutes": 30,
    "date_input_format": "DD/MM/YYYY",
}

SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">'
    b'<rect width="200" height="100" fill="#0F766E"/></svg>'
)


def _png(size: tuple[int, int], noise: bool = False) -> bytes:
    """PNG valide ; ``noise`` le rend peu compressible (taille ≈ 3 octets par pixel)."""
    if noise:
        image = Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))
    else:
        image = Image.new("RGB", size, (15, 118, 110))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def _svg(contenu: str, viewbox: str = "0 0 10 10") -> bytes:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
        f' viewBox="{viewbox}">{contenu}</svg>'
    ).encode()


PNG_SIGNATURE = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])


def _png_aux_dimensions_annoncees(largeur: int, hauteur: int) -> bytes:
    """PNG minimal dont l'en-tête annonce ``largeur`` x ``hauteur`` (bombe de décompression)."""

    def bloc(nom: bytes, donnees: bytes) -> bytes:
        crc = zlib.crc32(nom + donnees) & 0xFFFFFFFF
        return struct.pack(">I", len(donnees)) + nom + donnees + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + bloc(b"IHDR", ihdr)
        + bloc(b"IDAT", zlib.compress(bytes(64)))
        + bloc(b"IEND", b"")
    )


def _jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (32, 32)).save(buffer, "JPEG")
    return buffer.getvalue()


def _cli(*args: str) -> int:
    return main(list(args))


@pytest.fixture
def lyon(auth_client: TestClient, account: str) -> TestClient:
    """Établissement 1 (« Alliance de Lyon », non réglé) rattaché au compte connecté."""
    assert _cli("create-establishment", "Alliance de Lyon") == 0
    assert _cli("grant", "--username", account, "--establishment", "1") == 0
    return auth_client


def _put_logo(client: TestClient, data: bytes, content_type: str, eid: int = 1) -> httpx.Response:
    return client.put(
        f"/api/establishments/{eid}/logo", content=data, headers={"Content-Type": content_type}
    )


def _refus(response: httpx.Response, code: str) -> None:
    assert response.status_code == 422, response.text
    assert response.json()["code"] == code


def _ligne(database_path: Path, eid: int = 1) -> tuple:
    return query(
        database_path,
        "SELECT name, country_code, holiday_zone, overtime_threshold_pct, logo_png, updated_at "
        "FROM establishment WHERE id = ?",
        (eid,),
    )[0]


# --- Règles du domaine ---------------------------------------------------------------


def test_pays_pris_en_charge() -> None:
    """Liste calculée depuis python-holidays (story 2.6), Moyen-Orient compris."""
    assert "FR" in SUPPORTED_COUNTRIES and "DE" in SUPPORTED_COUNTRIES
    assert {"AE", "SA", "QA", "KW", "BH", "OM", "IL", "JO", "LB", "IR"} <= SUPPORTED_COUNTRIES
    assert all(len(c) == 2 and c.isupper() for c in SUPPORTED_COUNTRIES)
    assert "metropole" in FRANCE_HOLIDAY_ZONES


def test_nom_nettoye() -> None:
    reglages = validate_settings("  Alliance  ", "DE", None, 0)
    assert reglages.name == "Alliance"


@pytest.mark.parametrize("seuil", [101, -1, 12.5, None, True, "10"])
def test_seuil_refuse_par_le_domaine(seuil: object) -> None:
    with pytest.raises(EstablishmentRuleError) as exc:
        validate_settings("A", "DE", None, seuil)
    assert exc.value.code is Code.SEUIL_HORS_BORNES


def test_liste_des_pays(auth_client: TestClient) -> None:
    pays = auth_client.get("/api/countries").json()

    assert [p["code"] for p in pays] == sorted(SUPPORTED_COUNTRIES)
    par_code = {p["code"]: p["holiday_zones"] for p in pays}
    assert par_code["FR"] == list(FRANCE_HOLIDAY_ZONES)
    assert par_code["DE"] == []
    # Story 2.8 : régions calculées depuis python-holidays, vides pour la France.
    regions = {p["code"]: p["regions"] for p in pays}
    assert regions["FR"] == []
    assert regions["AE"] == []
    assert regions["DE"][:2] == [
        {"code": "BB", "name": "Brandenburg"},
        {"code": "BE", "name": "Berlin"},
    ]


def test_region_validee_par_le_domaine() -> None:
    regions = {"DE": ["BY", "BE"]}

    def regler(pays: str, zone: str | None):  # noqa: ANN202
        return _validate_settings(
            "A",
            pays,
            zone,
            0,
            SUPPORTED_COUNTRIES,
            regions,
            time_step_minutes=30,
            date_input_format="DD/MM/YYYY",
        )

    assert regler("DE", "BY").holiday_zone == "BY"
    assert regler("DE", None).holiday_zone is None
    for pays, zone in (("DE", "XX"), ("AE", "BY"), ("FR", "BY")):
        with pytest.raises(EstablishmentRuleError) as exc:
            regler(pays, zone)
        assert exc.value.code is Code.ZONE_INVALIDE


def test_enregistrer_une_region(lyon: TestClient, database_path: Path) -> None:
    response = lyon.put(
        "/api/establishments/1/settings",
        json={**REGLAGES_LYON, "country_code": "DE", "holiday_zone": "BY"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["holiday_zone"] == "BY"
    assert _ligne(database_path)[1:3] == ("DE", "BY")


# --- Entrée non réglée -----------------------------------------------------------------


def test_etablissement_neuf_non_regle(lyon: TestClient) -> None:
    assert lyon.get("/api/establishments").json() == [
        {"id": 1, "name": "Alliance de Lyon", "configured": False, "logo_version": None}
    ]
    assert lyon.get("/api/establishments/1/settings").json() == {
        "name": "Alliance de Lyon",
        "country_code": None,
        "holiday_zone": None,
        "overtime_threshold_pct": 0,
        "time_step_minutes": 30,
        "date_input_format": "DD/MM/YYYY",
        "has_logo": False,
    }
    onglets = lyon.get("/api/establishments/1/tabs").json()
    assert [o["tab"] for o in onglets] == [
        "reglages",
        "types-de-cours",
        "salles",
        "professeurs",
        "jours-feries",
    ]
    assert all(o["state"] == "todo" for o in onglets)
    assert onglets[0]["summary"] == {"code": "ONGLET_A_FAIRE", "params": {}}


# --- Enregistrer, modifier ------------------------------------------------------------


def test_enregistrer(lyon: TestClient, database_path: Path) -> None:
    response = lyon.put("/api/establishments/1/settings", json=REGLAGES_LYON)

    assert response.status_code == 200, response.text
    assert response.json() == {**REGLAGES_LYON, "has_logo": False}
    assert lyon.get("/api/establishments").json()[0]["configured"] is True
    reglages = lyon.get("/api/establishments/1/tabs").json()[0]
    assert reglages == {
        "tab": "reglages",
        "state": "done",
        "summary": {
            "code": "ONGLET_REGLAGES_FAIT",
            "params": {"name": "Alliance de Lyon", "country_code": "FR"},
        },
    }
    assert _ligne(database_path)[:4] == ("Alliance de Lyon", "FR", "metropole", 10)


def test_modifier_le_seuil_met_a_jour_la_meme_ligne(lyon: TestClient, database_path: Path) -> None:
    lyon.put("/api/establishments/1/settings", json=REGLAGES_LYON)
    avant = _ligne(database_path)

    response = lyon.put(
        "/api/establishments/1/settings", json={**REGLAGES_LYON, "overtime_threshold_pct": 15}
    )

    assert response.status_code == 200
    apres = _ligne(database_path)
    assert apres[3] == 15
    assert apres[5] != avant[5]
    assert query(database_path, "SELECT COUNT(*) FROM establishment") == [(1,)]


def test_pays_hors_france_sans_zone(lyon: TestClient) -> None:
    response = lyon.put(
        "/api/establishments/1/settings",
        json={**REGLAGES_LYON, "country_code": "DE", "holiday_zone": None},
    )
    assert response.status_code == 200
    assert response.json()["holiday_zone"] is None


# --- Refus : rien n'est écrit ---------------------------------------------------------


@pytest.mark.parametrize(
    ("changement", "code"),
    [
        ({"overtime_threshold_pct": 101}, "SEUIL_HORS_BORNES"),
        ({"overtime_threshold_pct": -1}, "SEUIL_HORS_BORNES"),
        ({"overtime_threshold_pct": 12.5}, "SEUIL_HORS_BORNES"),
        ({"overtime_threshold_pct": None}, "SEUIL_HORS_BORNES"),
        ({"overtime_threshold_pct": True}, "SEUIL_HORS_BORNES"),
        ({"overtime_threshold_pct": "10"}, "SEUIL_HORS_BORNES"),
        ({"holiday_zone": None}, "ZONE_INVALIDE"),
        ({"holiday_zone": "atlantide"}, "ZONE_INVALIDE"),
        ({"country_code": "DE", "holiday_zone": "metropole"}, "ZONE_INVALIDE"),
        ({"country_code": "DE", "holiday_zone": "XX"}, "ZONE_INVALIDE"),
        ({"country_code": "AE", "holiday_zone": "BY"}, "ZONE_INVALIDE"),
        ({"country_code": "XX"}, "PAYS_NON_SUPPORTE"),
        ({"country_code": None}, "PAYS_NON_SUPPORTE"),
        ({"name": ""}, "NOM_ETABLISSEMENT_INVALIDE"),
        ({"name": "   "}, "NOM_ETABLISSEMENT_INVALIDE"),
        ({"name": "x" * 81}, "NOM_ETABLISSEMENT_INVALIDE"),
    ],
)
def test_reglages_refuses(
    lyon: TestClient, database_path: Path, changement: dict, code: str
) -> None:
    avant = _ligne(database_path)

    response = lyon.put("/api/establishments/1/settings", json={**REGLAGES_LYON, **changement})

    _refus(response, code)
    assert _ligne(database_path) == avant


def test_seuil_hors_bornes_refuse_aussi_par_la_base(lyon: TestClient, database_path: Path) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        execute(database_path, "UPDATE establishment SET overtime_threshold_pct = 101")


# --- Logo ------------------------------------------------------------------------------


def test_logo_png_stocke_tel_quel(lyon: TestClient, database_path: Path) -> None:
    png = _png((256, 256), noise=True)
    assert 150_000 < len(png) < 1_000_000

    assert _put_logo(lyon, png, "image/png").status_code == 204

    assert _ligne(database_path)[4] == png
    response = lyon.get("/api/establishments/1/logo")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == png
    assert lyon.get("/api/establishments/1/settings").json()["has_logo"] is True
    assert lyon.get("/api/establishments").json()[0]["logo_version"] is not None


def test_logo_svg_converti_en_png_de_256_px(lyon: TestClient) -> None:
    assert _put_logo(lyon, SVG, "image/svg+xml").status_code == 204

    png = lyon.get("/api/establishments/1/logo").content
    with Image.open(io.BytesIO(png)) as image:
        assert image.format == "PNG"
        assert image.size == (512, 256)


def test_logo_version_change_a_chaque_envoi(lyon: TestClient) -> None:
    _put_logo(lyon, _png((10, 10)), "image/png")
    premiere = lyon.get("/api/establishments").json()[0]["logo_version"]
    _put_logo(lyon, SVG, "image/svg+xml")
    seconde = lyon.get("/api/establishments").json()[0]["logo_version"]

    assert premiere is not None and seconde is not None and premiere != seconde


@pytest.mark.parametrize(
    ("contenu", "type_", "code"),
    [
        (b"<svg pas fini", "image/svg+xml", "LOGO_FORMAT_REFUSE"),
        (b"\x89PNG pas vraiment", "image/png", "LOGO_FORMAT_REFUSE"),
        (SVG, "image/png", "LOGO_FORMAT_REFUSE"),
        (b"", "image/png", "LOGO_FORMAT_REFUSE"),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
            b' viewBox="0 0 10 10"><image width="10" height="10" xlink:href="/etc/passwd"/></svg>',
            "image/svg+xml",
            "LOGO_FORMAT_REFUSE",
        ),
    ],
)
def test_logo_illisible_refuse(
    lyon: TestClient, database_path: Path, contenu: bytes, type_: str, code: str
) -> None:
    precedent = _png((10, 10))
    _put_logo(lyon, precedent, "image/png")

    _refus(_put_logo(lyon, contenu, type_), code)

    assert _ligne(database_path)[4] == precedent


RECT = '<rect width="100%" height="100%" fill="#0F766E"/>'
BOMBE = base64.b64encode(_png_aux_dimensions_annoncees(60_000, 60_000)).decode()


@pytest.mark.parametrize(
    "svg",
    [
        pytest.param(
            b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY e "x">]>'
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1">&e;</svg>',
            id="doctype-entity",
        ),
        pytest.param(_svg('<style>@import "https://exemple.org/x.css";</style>' + RECT), id="import"),
        pytest.param(_svg('<rect width="10" height="10" style="fill:url(/etc/passwd)"/>'), id="css-url"),
        pytest.param(_svg('<image width="10" height="10" href="/etc/passwd"/>'), id="href"),
        pytest.param(_svg(RECT, viewbox="0 0 17 1"), id="17-sur-1"),
        pytest.param(_svg(RECT, viewbox="0 0 1 1000"), id="trait-vertical"),
        pytest.param(
            _svg(f'<image width="10" height="10" href="data:image/png;base64,{BOMBE}"/>'),
            id="image-embarquee-geante",
        ),
        pytest.param(
            _svg('<image width="10" height="10" href="data:image/png;base64,cGFzIHVuIHBuZw=="/>'),
            id="image-embarquee-illisible",
        ),
    ],
)
def test_svg_dangereux_ou_hors_format_refuse(
    lyon: TestClient, database_path: Path, svg: bytes
) -> None:
    precedent = _png((10, 10))
    _put_logo(lyon, precedent, "image/png")

    _refus(_put_logo(lyon, svg, "image/svg+xml"), "LOGO_FORMAT_REFUSE")

    assert _ligne(database_path)[4] == precedent


@pytest.mark.parametrize(
    ("svg", "taille"),
    [
        pytest.param(_svg(RECT, viewbox="0 0 16 1"), (4096, 256), id="16-sur-1"),
        pytest.param(
            b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>',
            (256, 256),
            id="sans-taille",
        ),
        pytest.param(b'<svg xmlns="http://www.w3.org/2000/svg"/>', (256, 256), id="vide"),
        pytest.param(
            _svg(
                '<image width="10" height="10" href="data:image/png;base64,'
                + base64.b64encode(_png((4, 4))).decode()
                + '"/>'
            ),
            (256, 256),
            id="image-embarquee",
        ),
    ],
)
def test_svg_accepte(lyon: TestClient, svg: bytes, taille: tuple[int, int]) -> None:
    assert _put_logo(lyon, svg, "image/svg+xml").status_code == 204

    with Image.open(io.BytesIO(lyon.get("/api/establishments/1/logo").content)) as image:
        assert image.size == taille


def test_logo_jpeg_refuse_logo_precedent_conserve(lyon: TestClient, database_path: Path) -> None:
    precedent = _png((10, 10))
    _put_logo(lyon, precedent, "image/png")

    _refus(_put_logo(lyon, _jpeg(), "image/jpeg"), "LOGO_FORMAT_REFUSE")

    assert _ligne(database_path)[4] == precedent


def test_logo_trop_lourd_refuse_logo_precedent_conserve(
    lyon: TestClient, database_path: Path
) -> None:
    precedent = _png((10, 10))
    _put_logo(lyon, precedent, "image/png")
    lourd = _png((640, 640), noise=True)
    assert len(lourd) > 1.1 * 1024 * 1024

    _refus(_put_logo(lyon, lourd, "image/png"), "LOGO_TROP_LOURD")

    assert _ligne(database_path)[4] == precedent


def test_retirer_le_logo(lyon: TestClient, database_path: Path) -> None:
    _put_logo(lyon, _png((10, 10)), "image/png")

    assert lyon.delete("/api/establishments/1/logo").status_code == 204

    assert _ligne(database_path)[4] is None
    response = lyon.get("/api/establishments/1/logo")
    assert response.status_code == 404
    assert response.json()["code"] == "RESSOURCE_INTROUVABLE"
    assert lyon.get("/api/establishments").json()[0]["logo_version"] is None


def test_les_reglages_ne_touchent_pas_au_logo(lyon: TestClient, database_path: Path) -> None:
    png = _png((10, 10))
    _put_logo(lyon, png, "image/png")

    lyon.put("/api/establishments/1/settings", json=REGLAGES_LYON)

    assert _ligne(database_path)[4] == png


# --- Isolation A/B -------------------------------------------------------------------

ROUTES = [
    ("GET", "/settings", {}),
    ("PUT", "/settings", {"json": REGLAGES_LYON}),
    ("GET", "/logo", {}),
    ("PUT", "/logo", {"content": SVG, "headers": {"Content-Type": "image/svg+xml"}}),
    ("DELETE", "/logo", {}),
    ("GET", "/tabs", {}),
]


@pytest.mark.parametrize(("methode", "suffixe", "options"), ROUTES)
def test_isolation_chaque_route(
    app: FastAPI,
    client: TestClient,
    account: str,
    database_path: Path,
    methode: str,
    suffixe: str,
    options: dict,
) -> None:
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "1")
    _cli("grant", "--username", "marie", "--establishment", "2")
    marie = _client_de(app, "marie")
    marie.put("/api/establishments/2/settings", json={**REGLAGES_LYON, "name": "Nice"})
    _put_logo(marie, _png((10, 10)), "image/png", eid=2)
    avant = [_ligne(database_path, 1), _ligne(database_path, 2)]
    julien = _client_de(app, account)

    for eid in (2, 3):
        _introuvable(julien.request(methode, f"/api/establishments/{eid}{suffixe}", **options))

    assert [_ligne(database_path, 1), _ligne(database_path, 2)] == avant


def test_chacun_regle_le_sien(
    app: FastAPI, client: TestClient, account: str, database_path: Path
) -> None:
    _ajouter_compte(database_path, "marie")
    _cli("create-establishment", "Alliance de Lyon")
    _cli("create-establishment", "Alliance de Nice")
    _cli("grant", "--username", account, "--establishment", "1")
    _cli("grant", "--username", "marie", "--establishment", "2")
    julien = _client_de(app, account)
    marie = _client_de(app, "marie")

    julien.put("/api/establishments/1/settings", json=REGLAGES_LYON)
    marie.put(
        "/api/establishments/2/settings",
        json={**REGLAGES_LYON, "name": "Nice", "country_code": "IT", "holiday_zone": None},
    )

    assert _ligne(database_path, 1)[:4] == ("Alliance de Lyon", "FR", "metropole", 10)
    assert _ligne(database_path, 2)[:4] == ("Nice", "IT", None, 10)


def test_acces_retire_puis_enregistrement_404(lyon: TestClient, account: str) -> None:
    assert _cli("revoke", "--username", account, "--establishment", "1") == 0

    _introuvable(lyon.put("/api/establishments/1/settings", json=REGLAGES_LYON))


def test_sans_session_401(client: TestClient) -> None:
    for methode, suffixe, options in ROUTES:
        response = client.request(methode, f"/api/establishments/1{suffixe}", **options)
        assert response.status_code == 401, suffixe


# --- Migration 0003 --------------------------------------------------------------------


def test_migration_0003_conserve_les_etablissements(database_path: Path) -> None:
    engine = create_sqlite_engine(database_path)
    try:
        config = alembic_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0002")
        execute(
            database_path,
            "INSERT INTO establishment (name, created_at) VALUES ('Lyon', '2026-12-01 10:00:00')",
        )
        upgrade_database(engine)
    finally:
        engine.dispose()

    assert query(
        database_path,
        "SELECT name, country_code, holiday_zone, overtime_threshold_pct, logo_png, updated_at "
        "FROM establishment",
    ) == [("Lyon", None, None, 0, None, "2026-12-01 10:00:00")]
    # La contrainte du nom (0002) survit à la recréation de la table.
    with pytest.raises(sqlite3.IntegrityError):
        execute(
            database_path,
            "INSERT INTO establishment (name, created_at, updated_at) "
            "VALUES (' ', '2026-12-01', '2026-12-01')",
        )
