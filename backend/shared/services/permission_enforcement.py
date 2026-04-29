"""
Feature-level Permission Enforcement (Round 2 / Batch A — Apr 28 2026)
======================================================================

Provides `require_permission(code)` as a FastAPI dependency for any
endpoint that needs feature-level authorization.

Resolution order (cheapest first → most permissive wins):
  1. `current_user.is_super_admin == True`           → ALLOW (cluvik_super_admin).
  2. User belongs to `tenant_admin` system group     → ALLOW.
  3. Code is present in the user's effective system_permissions
     (via `permission_cache.get_effective_permissions`) → ALLOW.
  4. Code is present in any of the user's permission_groups in the
     `permission_groups` collection (via `user_permission_groups` table OR
     `user.permission_group_ids`)                    → ALLOW.
  5. Otherwise → 403 with `X-Permission-Required: <code>` header.

Usage
-----

    from shared.services.permission_enforcement import require_permission

    @router.post(
        "/templates",
        dependencies=[Depends(require_permission("docflow.create_template"))],
    )
    async def create_template(...):
        ...

Design notes
------------
* Additive — endpoints that haven't been decorated continue to work
  exactly as before. Only newly-decorated endpoints are gated.
* `require_app_access_dep` (Phase 5) still runs first at the router
  level, so by the time we reach this dependency the user is already
  proven to have app-level access.
* The check is async + uses the existing in-memory permission cache,
  so cost is O(1) hot-path lookup.
"""

from __future__ import annotations

import logging
from typing import Callable, Awaitable

from fastapi import Depends, HTTPException

from shared.auth import get_current_user
from shared.models import User

logger = logging.getLogger(__name__)


_TENANT_ADMIN_KEY = "tenant_admin"


async def _user_has_permission(
    *, tenant_id: str, user_id: str, code: str
) -> bool:
    """Resolve effective permissions and check for `code`.

    Cheapest checks first. Errors during permission lookup are logged
    but result in DENY (fail-closed) so we never accidentally over-grant.
    """
    try:
        from modules.users.services.permission_cache import (
            get_effective_permissions,
        )

        effective = await get_effective_permissions(
            tenant_id=tenant_id, user_id=user_id
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "[permission] effective-permissions lookup failed "
            "user=%s tenant=%s code=%s err=%s",
            user_id, tenant_id, code, exc,
        )
        return False

    if effective.get("is_super_admin"):
        return True

    sys_perms = effective.get("system_permissions") or {}
    if sys_perms.get(code) is True:
        return True

    # Fallback: scan permission_groups the user belongs to. Most tenants
    # will have already migrated to permission_sets which feed
    # `system_permissions` above; this branch keeps the new system-group
    # model from Batch A working before such migration.
    try:
        from config.database import db  # local import to keep module light

        # Users may carry permission_group_ids on their document, OR have
        # rows in user_permission_groups.
        user_doc = await db.users.find_one(
            {"id": user_id, "tenant_id": tenant_id},
            {"_id": 0, "permission_group_ids": 1},
        )
        group_ids: list[str] = list((user_doc or {}).get("permission_group_ids") or [])

        link_rows = await db.user_permission_groups.find(
            {"user_id": user_id, "tenant_id": tenant_id, "is_active": {"$ne": False}},
            {"_id": 0, "permission_group_id": 1, "system_key": 1},
        ).to_list(None)
        for row in link_rows or []:
            if row.get("permission_group_id"):
                group_ids.append(row["permission_group_id"])

        if not group_ids:
            return False

        groups = await db.permission_groups.find(
            {"id": {"$in": group_ids}},
            {"_id": 0, "system_key": 1, "permission_codes": 1},
        ).to_list(None)
        for g in groups or []:
            if g.get("system_key") == _TENANT_ADMIN_KEY:
                return True
            if code in (g.get("permission_codes") or []):
                return True
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "[permission] group-fallback lookup failed "
            "user=%s tenant=%s code=%s err=%s",
            user_id, tenant_id, code, exc,
        )

    return False


def require_permission(code: str) -> Callable[..., Awaitable[None]]:
    """Build a FastAPI dependency that enforces a single permission code.

    The factory produces a unique dependency object per code so FastAPI's
    dependency cache keys correctly. The dependency is async and awaits
    `get_current_user` first (so unauthenticated requests still 401).
    """

    async def _checker(
        current_user: User = Depends(get_current_user),
    ) -> None:
        tenant_id = getattr(current_user, "tenant_id", None)
        user_id = getattr(current_user, "id", None)
        if not tenant_id or not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication")

        if getattr(current_user, "is_super_admin", False):
            return

        allowed = await _user_has_permission(
            tenant_id=tenant_id, user_id=user_id, code=code
        )
        if allowed:
            return

        # Surface the missing code via response header (and the body) so the
        # frontend can render "Need: <code>" inside its error toast. Pass
        # headers through HTTPException so they survive the FastAPI error
        # path (a Response.headers mutation alone gets replaced).
        logger.info(
            "[permission] DENY user=%s tenant=%s code=%s",
            user_id, tenant_id, code,
        )
        raise HTTPException(
            status_code=403,
            detail=f"Missing required permission: {code}",
            headers={"X-Permission-Required": code},
        )

    _checker.__name__ = f"require_permission_{code.replace('.', '_')}"
    return _checker


__all__ = ["require_permission"]
