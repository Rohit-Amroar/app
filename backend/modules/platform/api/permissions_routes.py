"""
Platform Permissions Read-Only API (Round 2 / Batch A — Apr 28 2026)
=====================================================================

Read-only endpoints exposing the canonical permission catalog and the
system permission groups so the new Permission Manager UI can render
without scraping back-end internals.

Routes mounted under `/api/platform`:
  GET /api/platform/permission-catalog
  GET /api/platform/permission-groups
  GET /api/platform/users/{user_id}/permission-groups
  POST /api/platform/users/{user_id}/permission-groups   {group_id}
  DELETE /api/platform/users/{user_id}/permission-groups/{group_id}
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from config.database import db
from shared.auth import get_current_user
from shared.models import User
from shared.services.permission_enforcement import require_permission

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/platform", tags=["Platform Permissions"])


# ---------------------------------------------------------------------------
# Catalog (read-only) — open to any authenticated tenant member so the UI can
# render the catalog browser. Mutations of the catalog are platform-only.
# ---------------------------------------------------------------------------

@router.get("/permission-catalog")
async def list_permission_catalog(
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List every permission code in the canonical catalog."""
    cursor = db.permission_catalog.find({}, {"_id": 0}).sort(
        [("category", 1), ("sort_order", 1)]
    )
    return await cursor.to_list(None)


@router.get("/permission-groups")
async def list_permission_groups(
    current_user: User = Depends(get_current_user),
    include_codes: bool = True,
) -> List[Dict[str, Any]]:
    """List all system permission groups (and tenant-scoped groups for the caller's tenant)."""
    query: Dict[str, Any] = {
        "$or": [
            {"is_system_group": True},
            {"tenant_id": current_user.tenant_id},
        ]
    }
    projection: Dict[str, Any] = {"_id": 0}
    if not include_codes:
        projection["permission_codes"] = 0
    cursor = db.permission_groups.find(query, projection).sort([("name", 1)])
    return await cursor.to_list(None)


# ---------------------------------------------------------------------------
# User ↔ Permission Group assignments
# ---------------------------------------------------------------------------

class AssignGroupRequest(BaseModel):
    group_id: str


async def _ensure_user_permission_groups_indexes() -> None:
    coll = db.user_permission_groups
    await coll.create_index([("tenant_id", 1), ("user_id", 1)])
    await coll.create_index(
        [("tenant_id", 1), ("user_id", 1), ("permission_group_id", 1)],
        unique=True,
        sparse=True,
    )


@router.get("/users/{user_id}/permission-groups")
async def list_user_permission_groups(
    user_id: str,
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List permission groups currently assigned to a user."""
    # Tenant scope is JWT-derived (Round 1 hardening still applies).
    user = await db.users.find_one(
        {"id": user_id, "tenant_id": current_user.tenant_id},
        {"_id": 0, "id": 1, "permission_group_ids": 1},
    )
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    direct_ids: List[str] = list(user.get("permission_group_ids") or [])

    link_rows = await db.user_permission_groups.find(
        {"user_id": user_id, "tenant_id": current_user.tenant_id,
         "is_active": {"$ne": False}},
        {"_id": 0, "permission_group_id": 1},
    ).to_list(None)
    for row in link_rows:
        if row.get("permission_group_id"):
            direct_ids.append(row["permission_group_id"])

    if not direct_ids:
        return []

    cursor = db.permission_groups.find(
        {"id": {"$in": list(set(direct_ids))}}, {"_id": 0}
    )
    return await cursor.to_list(None)


@router.post(
    "/users/{user_id}/permission-groups",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def assign_user_permission_group(
    user_id: str,
    body: AssignGroupRequest,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Assign a system / tenant permission group to a user."""
    user = await db.users.find_one(
        {"id": user_id, "tenant_id": current_user.tenant_id}, {"_id": 0, "id": 1}
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    group = await db.permission_groups.find_one(
        {"id": body.group_id,
         "$or": [{"is_system_group": True},
                 {"tenant_id": current_user.tenant_id}]},
        {"_id": 0, "id": 1, "name": 1, "system_key": 1},
    )
    if not group:
        raise HTTPException(status_code=404, detail="Permission group not found")

    await _ensure_user_permission_groups_indexes()

    now = datetime.now(timezone.utc)
    await db.user_permission_groups.update_one(
        {
            "tenant_id": current_user.tenant_id,
            "user_id": user_id,
            "permission_group_id": body.group_id,
        },
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "created_at": now,
            },
            "$set": {
                "is_active": True,
                "system_key": group.get("system_key"),
                "assigned_by": getattr(current_user, "id", None),
                "updated_at": now,
            },
        },
        upsert=True,
    )

    # Best-effort cache bust so subsequent require_permission checks
    # see the new grant immediately.
    try:
        from modules.users.services.permission_cache import (
            invalidate_user_permission_cache,
        )
        await invalidate_user_permission_cache(current_user.tenant_id, user_id)
    except Exception:
        pass

    logger.info(
        "[platform-perms] assigned group=%s to user=%s tenant=%s by=%s",
        group.get("system_key") or group.get("id"),
        user_id, current_user.tenant_id, getattr(current_user, "id", "?"),
    )
    return {"status": "assigned", "group_id": body.group_id}


@router.delete(
    "/users/{user_id}/permission-groups/{group_id}",
    dependencies=[Depends(require_permission("system.assign_permissions"))],
)
async def revoke_user_permission_group(
    user_id: str,
    group_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Revoke a permission group from a user."""
    res = await db.user_permission_groups.update_one(
        {
            "tenant_id": current_user.tenant_id,
            "user_id": user_id,
            "permission_group_id": group_id,
        },
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc)}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Assignment not found")

    try:
        from modules.users.services.permission_cache import (
            invalidate_user_permission_cache,
        )
        await invalidate_user_permission_cache(current_user.tenant_id, user_id)
    except Exception:
        pass

    return {"status": "revoked", "group_id": group_id}


__all__ = ["router"]
