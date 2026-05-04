"""Tenant-scoped secret encryption (envelope-style).

For Phase 2 we use a per-tenant Fernet key derived from a master KEK + tenant id.
In production this should be replaced with KMS (AWS KMS / GCP KMS / Vault Transit).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
from uuid import UUID

from cryptography.fernet import Fernet

from app.core.config import settings


def _derive_tenant_key(tenant_id: UUID | str) -> bytes:
    """Derive a 32-byte URL-safe key from MASTER_KEK + tenant_id (HKDF-lite)."""
    tid = str(tenant_id).encode()
    kek = (settings.MASTER_KEK or settings.JWT_SECRET).encode()
    digest = hmac.new(kek, b"aidevops-tenant-key:" + tid, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_for_tenant(tenant_id: UUID | str, plaintext: str) -> str:
    f = Fernet(_derive_tenant_key(tenant_id))
    return f.encrypt(plaintext.encode()).decode()


def decrypt_for_tenant(tenant_id: UUID | str, ciphertext: str) -> str:
    f = Fernet(_derive_tenant_key(tenant_id))
    return f.decrypt(ciphertext.encode()).decode()


def hmac_sign(data: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()


def hmac_verify(data: bytes, secret: str, signature: str) -> bool:
    expected = hmac_sign(data, secret)
    return hmac.compare_digest(expected, signature)
