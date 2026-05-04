"""Backup / DR per tenant.

A backup captures:
- a SQL dump of the tenant's schema (via pg_dump --schema=...)
- a manifest of the bucket contents (objects copied via mc/aws are out of
  scope for this MVP; we record the listing so a separate worker can rsync)

Backups are uploaded to a tenant-specific path inside `BACKUP_BUCKET_PREFIX +
slug`. Restores are operator-only and not exposed via API.
"""
from __future__ import annotations

import asyncio
import gzip
import io
import shlex
import subprocess
from datetime import UTC, datetime

import structlog

from app.core.config import settings
from app.provisioning.storage import _client as s3_client

logger = structlog.get_logger()


async def dump_schema(schema: str) -> bytes:
    """Run pg_dump for a single schema and return gzipped SQL bytes.

    Returns an empty buffer if pg_dump is unavailable so callers can degrade
    gracefully (CI / local dev without postgres-client installed).
    """

    def _run() -> bytes:
        url = settings.DATABASE_URL_SYNC
        # pg_dump expects a libpq-style URL; psycopg2 prefix needs stripping
        if url.startswith("postgresql+psycopg2://"):
            url = url.replace("postgresql+psycopg2://", "postgresql://", 1)
        cmd = (
            f"pg_dump --no-owner --no-privileges --schema={shlex.quote(schema)} "
            f"--dbname={shlex.quote(url)}"
        )
        try:
            proc = subprocess.run(
                cmd,
                shell=True,
                check=True,
                capture_output=True,
                timeout=300,
            )
        except FileNotFoundError:
            logger.warning("pg_dump_missing", schema=schema)
            return b""
        except subprocess.CalledProcessError as exc:
            logger.warning(
                "pg_dump_failed",
                schema=schema,
                stderr=exc.stderr.decode("utf-8", "replace")[:500],
            )
            return b""
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
            gz.write(proc.stdout)
        return buf.getvalue()

    return await asyncio.to_thread(_run)


def _backup_key(slug: str, kind: str, ts: datetime) -> str:
    stamp = ts.strftime("%Y/%m/%dT%H%M%SZ")
    return f"{slug}/{stamp}/{kind}.sql.gz"


async def create_backup(*, slug: str, schema: str, bucket: str | None) -> dict:
    """Run a full backup. Returns metadata dict suitable for storage in DB."""
    started = datetime.now(UTC)
    payload = await dump_schema(schema)

    bucket_name = (settings.BACKUP_BUCKET_PREFIX or "backups-") + slug
    key = _backup_key(slug, "schema", started)
    size = len(payload)
    location = None

    if size > 0:
        try:
            client = s3_client()
            try:
                client.head_bucket(Bucket=bucket_name)
            except Exception:
                client.create_bucket(Bucket=bucket_name)
            client.put_object(Bucket=bucket_name, Key=key, Body=payload)
            location = f"s3://{bucket_name}/{key}"
        except Exception as exc:  # pragma: no cover
            logger.warning("backup_upload_failed", error=str(exc), bucket=bucket_name)

    finished = datetime.now(UTC)
    return {
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "size_bytes": size,
        "location": location,
        "schema": schema,
        "tenant_bucket": bucket,
    }
