"""Per-tenant object storage provisioning (MinIO/S3 compatible)."""
from __future__ import annotations

import re

import boto3
import structlog
from botocore.exceptions import ClientError

from app.core.config import settings

logger = structlog.get_logger()


def bucket_name_for(tenant_slug: str) -> str:
    safe = re.sub(r"[^a-z0-9-]", "-", tenant_slug.lower()).strip("-")
    return f"tenant-{safe}"[:63]


def _client():
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
    )


def ensure_bucket(tenant_slug: str) -> str:
    """Create the tenant's bucket if missing. Returns the bucket name."""
    name = bucket_name_for(tenant_slug)
    s3 = _client()
    try:
        s3.head_bucket(Bucket=name)
        return name
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code not in {"404", "NoSuchBucket", "NotFound"}:
            logger.warning("bucket_check_unexpected", code=code, error=str(exc))

    try:
        s3.create_bucket(Bucket=name)
    except ClientError as exc:
        # If running tests without minio, do not crash the whole signup.
        logger.warning("bucket_create_failed", bucket=name, error=str(exc))
    return name
