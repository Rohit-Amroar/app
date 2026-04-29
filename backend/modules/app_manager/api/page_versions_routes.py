"""
Sales Console Page Versions (Round 2 / Batch D — May 1 2026)
============================================================

Append-only version history for `crm_pages`. Lets users snapshot the current
state of a custom Sales Console page, list every version, and restore any
prior version.

Storage: `crm_page_versions` — one row per snapshot.

Schema:
    {
        id, tenant_id, page_id, app_id, version_number,
        name, description, page_type, layout, components,
        snapshot:   dict   — full copy of the page doc at snapshot-time
        comment:    str    — optional note
        created_at, created_by
    }

Routes (mounted under `/api/app-manager`, gated by app_manager app access
already applied at the parent router level):

    POST   /pages/{page_id}/versions                 — snapshot now
    GET    /pages/{page_id}/versions                 — list (newest first)
    GET    /pages/{page_id}/versions/{version_id}    — full snapshot
    POST   /pages/{page_id}/versions/{version_id}/restore  — restore page
    DELETE /pages/{page_id}/versions/{version_id}    — purge one version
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

router = APIRouter(prefix="/app-manager", tags=["App Manager — Page Versions"])


_VERSION_PROJECTION = {"_id": 0}


async def _ensure_indexes() -> None:
    coll = db.crm_page_versions
    await coll.create_index([("tenant_id", 1), ("page_id", 1), ("version_number", -1)])
    await coll.create_index([("tenant_id", 1), ("page_id", 1), ("created_at", -1)])


async def _load_page(tenant_id: str, page_id: str) -> Dict[str, Any]:
    page = await db.crm_pages.find_one(
        {"id": page_id, "tenant_id": tenant_id}, {"_id": 0}
    )
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    return page


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class VersionSnapshotRequest(BaseModel):
    comment: Optional[str] = Field(None, max_length=500)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/pages/{page_id}/versions")
async def create_version(
    page_id: str,
    body: VersionSnapshotRequest,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Snapshot the current state of a page."""
    await _ensure_indexes()
    page = await _load_page(current_user.tenant_id, page_id)

    # Determine next version number (atomic-ish via descending sort).
    last = await db.crm_page_versions.find_one(
        {"tenant_id": current_user.tenant_id, "page_id": page_id},
        {"_id": 0, "version_number": 1},
        sort=[("version_number", -1)],
    )
    next_number = int((last or {}).get("version_number") or 0) + 1

    now = datetime.now(timezone.utc)
    record = {
        "id": str(uuid.uuid4()),
        "tenant_id": current_user.tenant_id,
        "page_id": page_id,
        "app_id": page.get("app_id"),
        "version_number": next_number,
        "name": page.get("name"),
        "description": page.get("description"),
        "page_type": page.get("page_type"),
        "layout": page.get("layout"),
        "components": page.get("components") or [],
        "snapshot": page,
        "comment": (body.comment or "").strip()[:500] or None,
        "created_at": now,
        "created_by": getattr(current_user, "id", None),
        "created_by_email": getattr(current_user, "email", None),
    }
    await db.crm_page_versions.insert_one(record.copy())  # copy() guards _id mutation
    logger.info(
        "[page-versions] snapshot tenant=%s page=%s v=%d by=%s",
        current_user.tenant_id, page_id, next_number, getattr(current_user, "id", "?"),
    )
    record.pop("_id", None)
    return record


@router.get("/pages/{page_id}/versions")
async def list_versions(
    page_id: str,
    current_user: User = Depends(get_current_user),
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """List versions for a page (newest first). Excludes the heavy snapshot blob."""
    await _load_page(current_user.tenant_id, page_id)
    cursor = db.crm_page_versions.find(
        {"tenant_id": current_user.tenant_id, "page_id": page_id},
        {**_VERSION_PROJECTION, "snapshot": 0, "components": 0, "layout": 0},
    ).sort([("version_number", -1)]).limit(max(1, min(int(limit), 500)))
    return await cursor.to_list(None)


@router.get("/pages/{page_id}/versions/{version_id}")
async def get_version(
    page_id: str,
    version_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Full snapshot for one version."""
    await _load_page(current_user.tenant_id, page_id)
    row = await db.crm_page_versions.find_one(
        {"id": version_id, "page_id": page_id, "tenant_id": current_user.tenant_id},
        _VERSION_PROJECTION,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Version not found")
    return row


@router.post("/pages/{page_id}/versions/{version_id}/restore")
async def restore_version(
    page_id: str,
    version_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Apply a prior version to the live page document.

    Implementation: snapshot the *current* page first (auto-versioning so
    restore is always reversible), then overwrite the live page's editable
    fields with the chosen version's values.
    """
    await _ensure_indexes()
    page = await _load_page(current_user.tenant_id, page_id)

    target = await db.crm_page_versions.find_one(
        {"id": version_id, "page_id": page_id, "tenant_id": current_user.tenant_id},
        _VERSION_PROJECTION,
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Version not found")

    # Auto-snapshot the current state before overwriting.
    last = await db.crm_page_versions.find_one(
        {"tenant_id": current_user.tenant_id, "page_id": page_id},
        {"_id": 0, "version_number": 1},
        sort=[("version_number", -1)],
    )
    next_number = int((last or {}).get("version_number") or 0) + 1
    now = datetime.now(timezone.utc)
    auto_snapshot = {
        "id": str(uuid.uuid4()),
        "tenant_id": current_user.tenant_id,
        "page_id": page_id,
        "app_id": page.get("app_id"),
        "version_number": next_number,
        "name": page.get("name"),
        "description": page.get("description"),
        "page_type": page.get("page_type"),
        "layout": page.get("layout"),
        "components": page.get("components") or [],
        "snapshot": page,
        "comment": f"Auto-snapshot before restoring v{target.get('version_number')}",
        "created_at": now,
        "created_by": getattr(current_user, "id", None),
        "created_by_email": getattr(current_user, "email", None),
        "is_auto": True,
    }
    await db.crm_page_versions.insert_one(auto_snapshot.copy())

    # Overwrite the live page document with the restored version's editable fields.
    update = {
        "name": target.get("name") or page.get("name"),
        "description": target.get("description"),
        "page_type": target.get("page_type") or page.get("page_type"),
        "layout": target.get("layout"),
        "components": target.get("components") or [],
        "updated_at": now,
        "restored_from_version_id": version_id,
        "restored_from_version_number": target.get("version_number"),
    }
    await db.crm_pages.update_one(
        {"id": page_id, "tenant_id": current_user.tenant_id},
        {"$set": update},
    )
    logger.info(
        "[page-versions] restored tenant=%s page=%s v=%d by=%s",
        current_user.tenant_id, page_id, target.get("version_number"),
        getattr(current_user, "id", "?"),
    )
    refreshed = await _load_page(current_user.tenant_id, page_id)
    return {
        "status": "restored",
        "from_version_number": target.get("version_number"),
        "auto_snapshot_id": auto_snapshot["id"],
        "page": refreshed,
    }


@router.delete("/pages/{page_id}/versions/{version_id}")
async def delete_version(
    page_id: str,
    version_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Purge a single version row (does not affect the live page)."""
    res = await db.crm_page_versions.delete_one(
        {"id": version_id, "page_id": page_id, "tenant_id": current_user.tenant_id}
    )
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Version not found")
    return {"status": "deleted", "id": version_id}


__all__ = ["router"]
