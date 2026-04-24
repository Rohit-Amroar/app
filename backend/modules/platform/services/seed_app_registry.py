"""
Seeder: app_registry
====================

Idempotent. Safe to run on every startup.

- Upserts each entry by app_code
- Preserves existing created_at
- Refreshes updated_at and all content fields
- Also ensures tenant_app_assignments indexes exist (collection stays empty
  in Phase 1; this is preparation for Phase 2)
"""
import logging
import uuid
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..data.app_registry_seed import APP_REGISTRY_DATA, _SEED_VERSION

logger = logging.getLogger(__name__)


async def _ensure_app_registry_indexes(db: AsyncIOMotorDatabase) -> None:
    coll = db.app_registry
    await coll.create_index("app_code", unique=True)
    await coll.create_index("api_name", unique=True)
    await coll.create_index("legacy_module_codes")
    await coll.create_index([("category", 1), ("sort_order", 1)])
    await coll.create_index("is_active")


async def _ensure_tenant_app_assignments_indexes(db: AsyncIOMotorDatabase) -> None:
    """Phase 1: indexes only. No data written here."""
    coll = db.tenant_app_assignments
    await coll.create_index(
        [("tenant_id", 1), ("app_code", 1)], unique=True
    )
    await coll.create_index([("tenant_id", 1), ("enabled", 1)])
    await coll.create_index([("tenant_id", 1), ("is_default_app", 1)])
    await coll.create_index("app_code")


async def seed_app_registry(db: AsyncIOMotorDatabase) -> dict:
    """
    Idempotent seeder for app_registry.

    Returns: {"created": N, "updated": M, "total": N+M, "seed_version": str}
    """
    await _ensure_app_registry_indexes(db)
    await _ensure_tenant_app_assignments_indexes(db)

    created = 0
    updated = 0
    now = datetime.now(timezone.utc)

    for entry in APP_REGISTRY_DATA:
        app_code = entry["app_code"]
        existing = await db.app_registry.find_one(
            {"app_code": app_code}, {"_id": 0, "id": 1}
        )

        doc = {**entry, "updated_at": now, "seed_version": _SEED_VERSION}

        if existing:
            await db.app_registry.update_one(
                {"app_code": app_code}, {"$set": doc}
            )
            updated += 1
        else:
            doc["id"] = str(uuid.uuid4())
            doc["created_at"] = now
            await db.app_registry.insert_one(doc)
            created += 1

    logger.info(
        f"[seed_app_registry] created={created} updated={updated} "
        f"total={created + updated} version={_SEED_VERSION}"
    )
    return {
        "created": created,
        "updated": updated,
        "total": created + updated,
        "seed_version": _SEED_VERSION,
    }
