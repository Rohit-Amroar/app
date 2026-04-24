"""
Platform Sync — Dual-Write Helper
=================================

Writes tenant app state to BOTH the legacy (tenant_modules) and canonical
(tenant_app_assignments) sources in a single call.

Phase 3: dual-write is enabled by default. Controlled by env flag
PLATFORM_DUAL_WRITE_ENABLED (default true). Flipping to false reverts to
legacy-only writes while the read path of the new endpoints keeps working
against the already-backfilled data.

NEVER transactional. If the canonical write fails, we log ERROR and continue.
The nightly drift_reconcile_job catches and reports drift.
"""
import logging
import os
import uuid
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _dual_write_enabled() -> bool:
    return os.environ.get("PLATFORM_DUAL_WRITE_ENABLED", "true").lower() == "true"


async def _load_legacy_to_app_map(db: AsyncIOMotorDatabase) -> dict:
    """Build legacy_module_code → app_code map from app_registry."""
    mapping: dict[str, str] = {}
    async for doc in db.app_registry.find({}, {"_id": 0, "app_code": 1, "legacy_module_codes": 1}):
        for legacy in doc.get("legacy_module_codes", []) or []:
            mapping[legacy] = doc["app_code"]
    return mapping


async def _load_app_meta(db: AsyncIOMotorDatabase) -> dict:
    """Load full app_registry metadata keyed by app_code."""
    meta: dict[str, dict] = {}
    async for doc in db.app_registry.find({}, {"_id": 0}):
        meta[doc["app_code"]] = doc
    return meta


async def sync_app_assignment_for_module(
    db: AsyncIOMotorDatabase,
    tenant_id: str,
    module_code: str,
    enabled: bool,
    updated_by: str = "system:dual_write",
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> None:
    """
    Upsert one tenant_app_assignments row reflecting the given module state.
    Called by admin_service whenever tenant_modules is written.

    If the legacy module_code does not map to any app, log WARN and skip.
    If another legacy code (e.g. crm/sales_console collapse) already maps to
    the same app and is enabled, the resulting canonical row reflects the
    OR of both — but since admin-explicit writes always call this helper
    per legacy code, the last-write-wins for the collapsed app.
    """
    if not _dual_write_enabled():
        return

    try:
        legacy_to_app = await _load_legacy_to_app_map(db)
        app_code = legacy_to_app.get(module_code)
        if not app_code:
            logger.warning(
                f"[platform_sync] unknown legacy module_code='{module_code}' — skipping canonical write"
            )
            return

        meta_doc = await db.app_registry.find_one(
            {"app_code": app_code},
            {"_id": 0, "sort_order": 1, "show_in_launcher": 1, "show_in_app_manager": 1},
        )
        meta_doc = meta_doc or {}

        now = _now()
        existing = await db.tenant_app_assignments.find_one(
            {"tenant_id": tenant_id, "app_code": app_code}, {"_id": 0, "id": 1, "is_default_app": 1, "source": 1}
        )

        # Do not overwrite manual_override rows
        if existing and existing.get("source") == "manual_override":
            logger.info(
                f"[platform_sync] tenant={tenant_id} app={app_code} SKIPPED (manual_override)"
            )
            return

        set_fields = {
            "tenant_id": tenant_id,
            "app_code": app_code,
            "enabled": bool(enabled),
            "sort_order": meta_doc.get("sort_order", 100),
            "visible_in_launcher": meta_doc.get("show_in_launcher", True),
            "visible_in_app_manager": meta_doc.get("show_in_app_manager", True),
            "start_at": start_at,
            "end_at": end_at,
            "source": "dual_write",
            "updated_by": updated_by,
            "updated_at": now,
        }

        if existing:
            await db.tenant_app_assignments.update_one(
                {"tenant_id": tenant_id, "app_code": app_code},
                {"$set": set_fields},
            )
        else:
            set_fields["id"] = str(uuid.uuid4())
            set_fields["created_at"] = now
            set_fields["created_by"] = updated_by
            set_fields["is_default_app"] = False
            set_fields["label_override"] = None
            set_fields["icon_override"] = None
            set_fields["settings"] = {}
            await db.tenant_app_assignments.insert_one(set_fields)

        logger.debug(
            f"[platform_sync] tenant={tenant_id} legacy={module_code} app={app_code} "
            f"enabled={enabled}"
        )
    except Exception as e:
        # Non-fatal per approved design: log and continue
        logger.error(
            f"[platform_sync] CANONICAL WRITE FAILED tenant={tenant_id} "
            f"module={module_code}: {e}"
        )


async def sync_super_admin_assignment(
    db: AsyncIOMotorDatabase,
    tenant_id: str,
    user_id: str,
    granted_by: str = "system:dual_write",
) -> None:
    """
    Ensure the given super-admin user has a user_permission_assignments row
    pointing to the cluvik_super_admin group.
    """
    if not _dual_write_enabled():
        return

    try:
        group = await db.permission_groups.find_one(
            {"system_key": "cluvik_super_admin", "is_system_group": True},
            {"_id": 0, "id": 1},
        )
        if not group:
            logger.warning("[platform_sync] cluvik_super_admin group missing; skipping user sync")
            return

        group_id = group["id"]
        filt = {
            "tenant_id": tenant_id,
            "user_id": user_id,
            "assignment_type": "permission_group",
            "assignment_ref_id": group_id,
        }
        existing = await db.user_permission_assignments.find_one(filt, {"_id": 0, "id": 1})
        now = _now()

        set_fields = {
            **filt,
            "permission_code": None,
            "status": "active",
            "source": "dual_write",
            "granted_by": granted_by,
            "expires_at": None,
            "updated_at": now,
        }
        if existing:
            await db.user_permission_assignments.update_one(filt, {"$set": set_fields})
        else:
            set_fields["id"] = str(uuid.uuid4())
            set_fields["created_at"] = now
            set_fields["granted_at"] = now
            await db.user_permission_assignments.insert_one(set_fields)
    except Exception as e:
        logger.error(
            f"[platform_sync] USER ASSIGNMENT WRITE FAILED user={user_id} tenant={tenant_id}: {e}"
        )
