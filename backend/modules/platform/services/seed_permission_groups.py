"""
Seeder: permission_groups (system groups only)
==============================================

Idempotent. Safe to run on every startup.

- Upserts each system group by system_key
- Resolves the SUPER_ADMIN_PERMISSIONS_SENTINEL by reading the full
  permission_catalog at seed-time, so newly-added permissions
  automatically expand cluvik_super_admin on the next run.
- Preserves existing created_at
"""
import logging
import uuid
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..data.permission_groups_seed import (
    PERMISSION_GROUPS_DATA,
    SUPER_ADMIN_PERMISSIONS_SENTINEL,
    TENANT_ADMIN_PERMISSIONS_SENTINEL,
    _SEED_VERSION,
)

logger = logging.getLogger(__name__)


async def _ensure_permission_groups_indexes(db: AsyncIOMotorDatabase) -> None:
    coll = db.permission_groups
    await coll.create_index(
        [("tenant_id", 1), ("name", 1)], unique=True, sparse=True
    )
    await coll.create_index(
        [("is_system_group", 1), ("system_key", 1)],
        unique=True,
        sparse=True,
    )
    await coll.create_index("tenant_id")


async def _resolve_all_permission_codes(db: AsyncIOMotorDatabase) -> list:
    """Read every permission_code from the catalog, sorted."""
    codes = await db.permission_catalog.distinct("permission_code")
    return sorted(codes)


async def _resolve_all_tenant_permission_codes(db: AsyncIOMotorDatabase) -> list:
    """All permission codes scoped to a tenant (excludes platform-only).

    Round 2 / Batch A: today every catalog row is `scope_type=tenant`, so this
    returns the full sorted catalog. The function exists as a guard for
    future platform-only codes; filter is applied in the query so callers
    cannot accidentally over-grant.
    """
    cursor = db.permission_catalog.find(
        {"scope_type": "tenant"}, {"_id": 0, "permission_code": 1}
    )
    rows = await cursor.to_list(None)
    return sorted({r["permission_code"] for r in rows if r.get("permission_code")})


async def seed_system_permission_groups(
    db: AsyncIOMotorDatabase,
) -> dict:
    """
    Idempotent seeder for system-scoped permission_groups.

    Returns: {"created": N, "updated": M, "total": N+M,
              "super_admin_permission_count": int, "seed_version": str}
    """
    await _ensure_permission_groups_indexes(db)

    all_codes = await _resolve_all_permission_codes(db)
    tenant_codes = await _resolve_all_tenant_permission_codes(db)

    created = 0
    updated = 0
    now = datetime.now(timezone.utc)

    for entry in PERMISSION_GROUPS_DATA:
        system_key = entry["system_key"]

        # Resolve sentinels.
        perm_codes = entry["permission_codes"]
        if perm_codes == SUPER_ADMIN_PERMISSIONS_SENTINEL:
            perm_codes = all_codes
        elif perm_codes == TENANT_ADMIN_PERMISSIONS_SENTINEL:
            perm_codes = tenant_codes

        doc = {
            "system_key": system_key,
            "name": entry["name"],
            "description": entry["description"],
            "permission_codes": perm_codes,
            "is_system_group": entry["is_system_group"],
            "tenant_id": entry["tenant_id"],
            "updated_at": now,
            "seed_version": _SEED_VERSION,
        }

        existing = await db.permission_groups.find_one(
            {"system_key": system_key, "is_system_group": True},
            {"_id": 0, "id": 1},
        )

        if existing:
            await db.permission_groups.update_one(
                {"system_key": system_key, "is_system_group": True},
                {"$set": doc},
            )
            updated += 1
        else:
            doc["id"] = str(uuid.uuid4())
            doc["created_at"] = now
            await db.permission_groups.insert_one(doc)
            created += 1

    logger.info(
        f"[seed_permission_groups] created={created} updated={updated} "
        f"super_admin_permissions={len(all_codes)} version={_SEED_VERSION}"
    )
    return {
        "created": created,
        "updated": updated,
        "total": created + updated,
        "super_admin_permission_count": len(all_codes),
        "seed_version": _SEED_VERSION,
    }
