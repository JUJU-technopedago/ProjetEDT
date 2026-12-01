"""Logos d'établissement : PNG validé par Pillow, SVG converti en PNG par resvg.

Un SVG ne doit charger aucune ressource externe (fichier local, réseau) : resvg lit
les chemins absolus des ``<image href>``, donc toute référence autre qu'une ancre
interne (``#…``) ou une image ``data:`` est refusée, de même que les DTD. Chaque image
``data:`` embarquée est décodée par Pillow avant le rendu, sous les mêmes limites que
les PNG envoyés (bombe de décompression refusée).
"""

from __future__ import annotations

import base64
import binascii
import io
import re
import warnings
from urllib.parse import unquote_to_bytes

import resvg_py
from PIL import Image

from edt.domain.ports import ImageRejectedError

# Rapport largeur/hauteur maximal d'un logo SVG (dans les deux sens) : borne la taille
# du PNG produit et refuse les logos réduits à un trait.
MAX_SVG_ASPECT_RATIO = 16
# Hauteur de la sonde des logos étroits : à 1:16, la largeur rendue vaut 2 px.
_NARROW_PROBE_HEIGHT = 2 * MAX_SVG_ASPECT_RATIO

_HREF = re.compile(r"""(?:^|[\s:])href\s*=\s*(["'])(.*?)\1""", re.IGNORECASE | re.DOTALL)
_SAFE_HREF = re.compile(r"^\s*(#|data:image/(png|jpeg|gif|webp)[;,])", re.IGNORECASE)
_DATA_URI = re.compile(r"^\s*data:image/(png|jpeg|gif|webp)((?:;[^,;]*)*?)(;base64)?,(.*)$",
                       re.IGNORECASE | re.DOTALL)
_CSS_URL = re.compile(r"url\s*\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE | re.DOTALL)
_FORBIDDEN = re.compile(r"<!DOCTYPE|<!ENTITY|@import", re.IGNORECASE)

_PILLOW_FORMATS = {"png": "PNG", "jpeg": "JPEG", "gif": "GIF", "webp": "WEBP"}


def _check_image(data: bytes, pillow_format: str) -> tuple[int, int]:
    """Taille de l'image si Pillow la lit sans dépasser ses limites ; sinon refus."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=[pillow_format]) as image:
                image.verify()
                return image.size
    except Exception as exc:  # Pillow : toute erreur de lecture vaut refus.
        raise ImageRejectedError("image illisible") from exc


def _check_embedded_image(uri: str) -> None:
    match = _DATA_URI.match(uri)
    # Entités XML (``&…;``) : resvg les décoderait, pas nous ; refusées.
    if match is None or "&" in uri:
        raise ImageRejectedError("image embarquée refusée")
    kind, _params, is_base64, payload = match.groups()
    try:
        if is_base64:
            data = base64.b64decode("".join(payload.split()), validate=True)
        else:
            data = unquote_to_bytes(payload)
    except (binascii.Error, ValueError) as exc:
        raise ImageRejectedError("image embarquée illisible") from exc
    _check_image(data, _PILLOW_FORMATS[kind.lower()])


def _check_svg_source(svg: str) -> None:
    if _FORBIDDEN.search(svg):
        raise ImageRejectedError("DTD ou import interdit")
    for _quote, value in _HREF.findall(svg):
        if not _SAFE_HREF.match(value):
            raise ImageRejectedError("ressource externe")
        if not value.strip().startswith("#"):
            _check_embedded_image(value)
    for _quote, value in _CSS_URL.findall(svg):
        if not value.strip().startswith("#"):
            raise ImageRejectedError("ressource externe")


def _render(svg: str, height: int) -> tuple[bytes, int]:
    """PNG rendu par resvg et sa largeur ; toute erreur de rendu ou de lecture vaut refus."""
    try:
        png = bytes(resvg_py.svg_to_bytes(svg_string=svg, height=height))
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:  # pyo3 : une panique Rust n'est pas une ``Exception``.
        raise ImageRejectedError("SVG illisible") from exc
    width, _ = _check_image(png, "PNG")
    if width < 1:
        raise ImageRejectedError("SVG sans largeur")
    return png, width


class LogoImageConverter:
    """Implémente ``LogoConverter`` avec Pillow et resvg."""

    def png_from_png(self, data: bytes) -> bytes:
        _check_image(data, "PNG")
        return data

    def png_from_svg(self, data: bytes, height: int) -> bytes:
        try:
            svg = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ImageRejectedError("SVG non UTF-8") from exc
        _check_svg_source(svg)
        # Sondes peu coûteuses avant le vrai rendu : trop large, puis trop étroit.
        _, width = _render(svg, 1)
        if width > MAX_SVG_ASPECT_RATIO:
            raise ImageRejectedError("SVG trop large")
        _, width = _render(svg, _NARROW_PROBE_HEIGHT)
        if width < _NARROW_PROBE_HEIGHT // MAX_SVG_ASPECT_RATIO:
            raise ImageRejectedError("SVG trop étroit")
        png, _ = _render(svg, height)
        return png
