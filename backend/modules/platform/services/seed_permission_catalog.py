"""
Seeder: permission_catalog
==========================

Idempotent. Safe to run on every startup.

- Upserts each entry by permission_code
- Preserves existing created_at
- Refreshes updated_at and all content fields
- Also ensures user_permission_assignments indexes exist (collection stays
  empty in Phase 1; preparation for Phase 2)
"""
import logging
import uuid
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..data.permission_catalog_seed import (
    PERMISSION_CATALOG_DATA,
    _SEED_VERSION,
)

logger = logging.getLogger(__name__)


async def _ensure_permission_catalog_indexes(db: AsyncIOMotorDatabase) -> None:
    coll = db.permission_catalog
    await coll.create_index("permission_code", unique=True)
    await coll.create_index([("category", 1), ("sort_order", 1)])
    await coll.create_index("app_code")


async def _ensure_user_permission_assignments_indexes(
    db: AsyncIOMotorDatabase,
) -> None:
    """Phase 1: indexes only. No data written here."""
    coll = db.user_permission_assignments
    await coll.create_index([("tenant_id", 1), ("user_id", 1)])
    await coll.create_index([("user_id", 1), ("status", 1)])
    await coll.create_index(
        [("assignment_type", 1), ("assignment_ref_id", 1)]
    )
    await coll.create_index("permission_code")
    await coll.create_index(
        [
            ("tenant_id", 1),
            ("user_id", 1),
            ("assignment_type", 1),
            ("assignment_ref_id", 1),
        ],
        unique=True,
        sparse=True,
    )


async def seed_permission_catalog(db: AsyncIOMotorDatabase) -> dict:
    """
    Idempotent seeder for permission_catalog.

    Returns: {"created": N, "updated": M, "total": N+M, "seed_version": str}
    """
    await _ensure_permission_catalog_indexes(db)
    await _ensure_user_permission_assignments_indexes(db)

    created = 0
    updated = 0
    now = datetime.now(timezone.utc)

    for entry in PERMISSION_CATALOG_DATA:
        code = entry["permission_code"]
        existing = await db.permission_catalog.find_one(
            {"permission_code": code}, {"_id": 0, "id": 1}
        )

        doc = {**entry, "updated_at": now, "seed_version": _SEED_VERSION}

        if existing:
            await db.permission_catalog.update_one(
                {"permission_code": code}, {"$set": doc}
            )
            updated += 1
        else:
            doc["id"] = str(uuid.uuid4())
            doc["created_at"] = now
            await db.permission_catalog.insert_one(doc)
            created += 1

    logger.info(
        f"[seed_permission_catalog] created={created} updated={updated} "
        f"total={created + updated} version={_SEED_VERSION}"
    )
    return {
        "created": created,
        "updated": updated,
        "total": created + updated,
        "seed_version": _SEED_VERSION,
    }
