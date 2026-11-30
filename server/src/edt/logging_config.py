"""Journaux JSON sur la sortie standard, une ligne par événement.

Chaque ligne : ``ts`` (UTC), ``level``, ``logger``, ``event`` puis les champs passés
en ``extra``. Règle : jamais de nom de professeur, d'identifiant de connexion ni de cookie
dans un message ou un champ.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any, TextIO

# Attributs standard d'un LogRecord : tout le reste vient d'``extra``.
_STANDARD_ATTRS = frozenset(
    vars(logging.LogRecord("", 0, "", 0, "", None, None)).keys()
    | {"message", "asctime", "color_message", "taskName"}
)


class JsonFormatter(logging.Formatter):
    """Formate un enregistrement en une ligne JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and key not in payload:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        elif record.exc_text:
            payload["exc"] = record.exc_text
        return json.dumps(payload, ensure_ascii=False, default=str)


class StdoutHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Écrit sur ``sys.stdout`` tel qu'il est au moment de l'écriture."""

    def __init__(self) -> None:
        super().__init__(sys.stdout)
        self.setFormatter(JsonFormatter())

    @property  # type: ignore[override]
    def stream(self) -> TextIO:
        return sys.stdout

    @stream.setter
    def stream(self, _value: TextIO) -> None:
        pass


def configure_logging(level: int = logging.INFO) -> None:
    """Installe le gestionnaire JSON sur la racine ; idempotent.

    Les gestionnaires posés par d'autres (pytest, etc.) sont conservés ; les journaux
    d'uvicorn passent par la racine et son journal d'accès est coupé (remplacé par
    celui de :mod:`edt.web.access_log`).
    """
    root = logging.getLogger()
    if not any(isinstance(handler, StdoutHandler) for handler in root.handlers):
        root.addHandler(StdoutHandler())
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False
    access.disabled = True
    # Bavard et sans intérêt en exploitation (chargement des greffons d'Alembic).
    logging.getLogger("alembic.runtime.plugins").setLevel(logging.WARNING)
    # Client S3 : bavard (découverte des identifiants…) ; seuls les avertissements passent.
    for name in ("boto3", "botocore", "s3transfer", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)
