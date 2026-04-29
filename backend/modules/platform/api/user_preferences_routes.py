"""
User App Preferences API (Round 2 / Batch B — Apr 29 2026)
==========================================================

Per-user customisation of the app launcher. Each user can:
  * Pick a default landing app (overrides tenant default).
  * Pin/unpin apps.
  * Override label & icon on a per-app basis.
  * Reorder apps.

Storage: `user_app_preferences` collection. One row per (tenant_id, user_id, app_code).
Schema (canonical):
    {
        id, tenant_id, user_id, app_code,
        label_override: str | None,
        icon_override:  str | None,
        is_pinned:      bool,
        is_default:     bool,
        sort_order:     int | None,
        created_at, updated_at
    }

The shell route (`/api/runtime/shell`) layers these on top of the canonical
catalog so `launcherItems` already reflects the user's customisation.

All mutations are JWT-tenant scoped via `get_authoritative_tenant_id`.
Self-only — a user can only edit their own preferences. Admins editing
another user's prefs is out of scope here (will be added in a future round).
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from config.database import db
from shared.auth import get_current_user
from shared.models import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/platform/me", tags=["User App Preferences"])

_VALID_FIELDS = {"label_override", "icon_override", "is_pinned", "sort_order"}


async def _ensure_indexes() -> None:
    coll = db.user_app_preferences
    await coll.create_index([("tenant_id", 1), ("user_id", 1)])
    await coll.create_index(
        [("tenant_id", 1), ("user_id", 1), ("app_code", 1)],
        unique=True,
    )


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class AppPreferenceUpsert(BaseModel):
    """Partial update for a single app. Any omitted field is left untouched."""

    label_override: Optional[str] = Field(None, max_length=80)
    icon_override: Optional[str] = Field(None, max_length=40)
    is_pinned: Optional[bool] = None
    sort_order: Optional[int] = Field(None, ge=0, le=10000)


class DefaultAppRequest(BaseModel):
    app_code: Optional[str] = Field(None, max_length=80)


# ---------------------------------------------------------------------------
# Public helper used by /api/runtime/shell to layer overrides.
# ---------------------------------------------------------------------------


async def get_user_app_preferences_map(
    *, tenant_id: str, user_id: str
) -> Dict[str, Dict[str, Any]]:
    """Return `{app_code: pref_doc}` for fast O(1) lookups in the shell route."""
    cursor = db.user_app_preferences.find(
        {"tenant_id": tenant_id, "user_id": user_id},
        {"_id": 0},
    )
    rows = await cursor.to_list(None)
    return {r["app_code"]: r for r in rows if r.get("app_code")}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/app-preferences")
async def list_my_app_preferences(
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List every app preference row for the current user."""
    cursor = db.user_app_preferences.find(
        {"tenant_id": current_user.tenant_id, "user_id": current_user.id},
        {"_id": 0},
    ).sort([("sort_order", 1), ("app_code", 1)])
    return await cursor.to_list(None)


@router.put("/app-preferences/default")
async def set_default_app(
    body: DefaultAppRequest,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Set (or clear) the user's default landing app. Passing `app_code=null`
    clears the override and falls back to the tenant default.
    """
    await _ensure_indexes()
    now = datetime.now(timezone.utc)

    # Clear all existing default flags first (only one default at a time).
    await db.user_app_preferences.update_many(
        {"tenant_id": current_user.tenant_id, "user_id": current_user.id, "is_default": True},
        {"$set": {"is_default": False, "updated_at": now}},
    )

    if not body.app_code:
        return {"status": "cleared"}

    # Validate the app exists in the canonical registry.
    app = await db.app_registry.find_one(
        {"app_code": body.app_code, "is_active": True}, {"_id": 0, "id": 1}
    )
    if app is None:
        raise HTTPException(status_code=404, detail="App not found in registry")

    await db.user_app_preferences.update_one(
        {
            "tenant_id": current_user.tenant_id,
            "user_id": current_user.id,
            "app_code": body.app_code,
        },
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "created_at": now,
            },
            "$set": {
                "is_default": True,
                "updated_at": now,
            },
        },
        upsert=True,
    )
    logger.info(
        "[app-prefs] default_app set user=%s tenant=%s app_code=%s",
        current_user.id, current_user.tenant_id, body.app_code,
    )
    return {"status": "updated", "app_code": body.app_code}


@router.put("/app-preferences/{app_code}")
async def upsert_my_app_preference(
    app_code: str,
    body: AppPreferenceUpsert,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Set / partially update label, icon, pin, or sort order for a single app."""
    await _ensure_indexes()

    app = await db.app_registry.find_one(
        {"app_code": app_code, "is_active": True}, {"_id": 0, "id": 1}
    )
    if app is None:
        raise HTTPException(status_code=404, detail="App not found in registry")

    payload = body.dict(exclude_unset=True)
    payload = {k: v for k, v in payload.items() if k in _VALID_FIELDS}
    if not payload:
        raise HTTPException(status_code=400, detail="No valid fields supplied")

    now = datetime.now(timezone.utc)
    payload["updated_at"] = now

    await db.user_app_preferences.update_one(
        {
            "tenant_id": current_user.tenant_id,
            "user_id": current_user.id,
            "app_code": app_code,
        },
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "created_at": now,
            },
            "$set": payload,
        },
        upsert=True,
    )
    return {"status": "updated", "app_code": app_code, "fields": list(payload.keys())}


@router.delete("/app-preferences/{app_code}")
async def reset_my_app_preference(
    app_code: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Reset all overrides for a single app — falls back to canonical defaults."""
    res = await db.user_app_preferences.delete_one(
        {
            "tenant_id": current_user.tenant_id,
            "user_id": current_user.id,
            "app_code": app_code,
        }
    )
    if res.deleted_count == 0:
        return {"status": "noop", "app_code": app_code}
    return {"status": "reset", "app_code": app_code}


__all__ = ["router", "get_user_app_preferences_map"]
