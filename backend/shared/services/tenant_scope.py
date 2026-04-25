"""
Tenant Scope Resolver — Round 1 P0 Security Hardening
=====================================================

Canonical helper for endpoints that previously trusted user-supplied
`tenant_id` query parameters or body fields. Eliminates horizontal
privilege escalation (Issue #1, P1 Tenant-Isolation Audit).

Usage
-----
Replace patterns like:

    @router.get("/things")
    async def list_things(tenant_id: str = Query(...)):
        ...

with:

    from shared.services.tenant_scope import get_authoritative_tenant_id

    @router.get("/things")
    async def list_things(tenant_id: str = Depends(get_authoritative_tenant_id)):
        ...

Two helpers are exposed:

* `get_authoritative_tenant_id`  — STRICT. For normal business routes.
  Always returns the JWT's tenant_id. If the request also supplies a
  `tenant_id` query parameter, it MUST match the JWT or the request is
  rejected with 403. Never allows silent cross-tenant access, even for
  super-admins. This is the default for the entire migration.

* `get_admin_authoritative_tenant_id` — RELAXED. For explicit admin /
  cross-tenant operations only (e.g., Cluvik super-admin tooling).
  Allows the request to override the JWT's tenant_id ONLY if the caller
  is `is_super_admin=True`. All overrides are logged.

Both helpers preserve the existing authentication chain (`get_current_user`)
so deactivation / freeze checks remain in effect.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import Depends, HTTPException, Query

from shared.auth import get_current_user
from shared.models import User

logger = logging.getLogger(__name__)


async def get_authoritative_tenant_id(
    tenant_id: Optional[str] = Query(
        None,
        description=(
            "Optional. If provided, must match the authenticated user's "
            "tenant_id. Mismatches are rejected. Prefer omitting."
        ),
    ),
    current_user: User = Depends(get_current_user),
) -> str:
    """Strict tenant scope resolver for normal business endpoints.

    Always returns the JWT-derived `tenant_id`. If the caller supplies a
    `tenant_id` query parameter that does not match the JWT, the request
    is rejected with HTTP 403. No exception is granted for super-admins
    on this path — cross-tenant access for super-admins must use the
    explicit admin helper.
    """
    user_tenant_id = getattr(current_user, "tenant_id", None)
    if not user_tenant_id:
        # Should be impossible — get_current_user enforces this — but guard anyway.
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

    if tenant_id and tenant_id != user_tenant_id:
        logger.warning(
            "[tenant_scope] cross-tenant attempt blocked user_id=%s "
            "user_tenant=%s requested_tenant=%s",
            getattr(current_user, "id", "?"),
            user_tenant_id,
            tenant_id,
        )
        raise HTTPException(status_code=403, detail="Tenant scope mismatch")

    return user_tenant_id


async def get_admin_authoritative_tenant_id(
    tenant_id: Optional[str] = Query(
        None,
        description=(
            "Optional. Cluvik super-admins may pass a different tenant_id "
            "to operate on behalf of another tenant. Non-admins are rejected."
        ),
    ),
    current_user: User = Depends(get_current_user),
) -> str:
    """Relaxed tenant scope resolver for explicit admin operations.

    Returns the JWT tenant_id by default. If a different `tenant_id` is
    supplied, the caller must have `is_super_admin=True`; otherwise the
    request is rejected with HTTP 403. Every override is logged for audit.
    """
    user_tenant_id = getattr(current_user, "tenant_id", None)
    if not user_tenant_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

    if tenant_id and tenant_id != user_tenant_id:
        if not getattr(current_user, "is_super_admin", False):
            logger.warning(
                "[tenant_scope:admin] non-admin override attempt blocked "
                "user_id=%s user_tenant=%s requested_tenant=%s",
                getattr(current_user, "id", "?"),
                user_tenant_id,
                tenant_id,
            )
            raise HTTPException(status_code=403, detail="Tenant scope mismatch")
        logger.info(
            "[tenant_scope:admin] super-admin cross-tenant override "
            "user_id=%s from_tenant=%s to_tenant=%s",
            getattr(current_user, "id", "?"),
            user_tenant_id,
            tenant_id,
        )
        return tenant_id

    return user_tenant_id


__all__ = [
    "get_authoritative_tenant_id",
    "get_admin_authoritative_tenant_id",
]
