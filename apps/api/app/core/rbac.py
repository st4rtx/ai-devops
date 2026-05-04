"""Simple role-based access control.

Role hierarchy (high to low):
    owner > admin > member > viewer
Each higher role implicitly grants the permissions of the lower ones.
"""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status

ROLE_LEVELS = {"viewer": 10, "member": 20, "admin": 30, "owner": 40}

ROLES = list(ROLE_LEVELS.keys())


def role_level(role: str) -> int:
    return ROLE_LEVELS.get(role, 0)


def require_role(min_role: str):
    """FastAPI dependency that asserts the caller has at least `min_role`."""
    required = role_level(min_role)

    async def _dep(request: Request) -> None:
        roles = getattr(request.state, "roles", []) or []
        highest = max((role_level(r) for r in roles), default=0)
        if highest < required:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Requires {min_role} or higher",
            )

    return Depends(_dep)
