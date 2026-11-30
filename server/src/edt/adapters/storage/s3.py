"""Stockage S3 compatible (``boto3``) : seul module autorisé à importer ``boto3``."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from edt.domain.ports import StorageError, StoredObject

# Un seul envoi (pas de multipart) jusqu'à 64 Mo : compatible avec tous les fournisseurs.
_TRANSFER = TransferConfig(multipart_threshold=64 * 1024 * 1024, use_threads=False)


class S3BackupStorage:
    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        access_key_id: str,
        secret_access_key: str,
        endpoint_url: str | None = None,
    ) -> None:
        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=region,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=Config(
                # Adressage par chemin pour les fournisseurs non AWS (Scaleway, OVH, MinIO…).
                s3={"addressing_style": "path" if endpoint_url else "auto"},
                # Sommes de contrôle CRC par défaut non reconnues par certains S3 compatibles.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=10,
                read_timeout=60,
            ),
        )

    def put(self, key: str, source: Path, metadata: Mapping[str, str]) -> None:
        try:
            self._client.upload_file(
                str(source),
                self._bucket,
                key,
                ExtraArgs={"Metadata": dict(metadata)},
                Config=_TRANSFER,
            )
        except (BotoCoreError, ClientError, OSError) as exc:
            raise StorageError(f"envoi de {key} impossible : {exc}") from exc

    def list(self, prefix: str) -> list[StoredObject]:
        objects: list[StoredObject] = []
        try:
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                for item in page.get("Contents", []):
                    objects.append(StoredObject(key=item["Key"], size=int(item["Size"])))
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"liste du préfixe {prefix!r} impossible : {exc}") from exc
        return objects

    def get(self, key: str, destination: Path) -> dict[str, str]:
        try:
            head = self._client.head_object(Bucket=self._bucket, Key=key)
            self._client.download_file(self._bucket, key, str(destination), Config=_TRANSFER)
        except (BotoCoreError, ClientError, OSError) as exc:
            raise StorageError(f"téléchargement de {key} impossible : {exc}") from exc
        return {str(k).lower(): str(v) for k, v in head.get("Metadata", {}).items()}

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"suppression de {key} impossible : {exc}") from exc
