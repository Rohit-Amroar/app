"""
PHASE B Cleanup #2 — Tenant-scoped capability roles (Feb 12, 2026).

The tenant-provisioning service historically created a hierarchy-role row
named "System Administrator" (and sometimes "Standard User") for every
new tenant. Per the post-management-review feedback, those are CAPABILITY
concepts and must not exist inside the Roles table.

This script:
  1. Walks every tenant role named "System Administrator" / "Standard User".
  2. For every user that still references such a role, migrates them:
        - "System Administrator" → ensure they hold the System Administrator
          permission set (capability preserved), then clear role_id.
        - "Standard User"        → clear role_id (capability already
          handled by their assigned permission sets, if any).
  3. Deletes the capability-style hierarchy role rows.

Idempotent. Safe to re-run. Logs every step.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone

from config.database import db
from modules.users.api.dependencies import SYSTEM_ADMIN_PERMISSION_SET_ID

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tenant_capability_role_cleanup")

CAPABILITY_ROLE_NAMES = {"System Administrator", "Standard User"}


async def ensure_admin_ps_in_tenant(tenant_id: str) -> None:
    if await db.permission_sets.find_one(
        {"id": SYSTEM_ADMIN_PERMISSION_SET_ID, "tenant_id": tenant_id},
        {"_id": 0, "id": 1},
    ):
        return
    now = datetime.now(timezone.utc)
    await db.permission_sets.insert_one({
        "id": SYSTEM_ADMIN_PERMISSION_SET_ID,
        "tenant_id": tenant_id,
        "name": "System Administrator",
        "api_name": "system_administrator",
        "description": "Grants all setup, metadata, security, and admin API capabilities. Capability source-of-truth (Phase R1).",
        "is_system": True,
        "is_system_permission_set": True,
        "is_admin_capability": True,
        "permissions": [],
        "field_permissions": {},
        "created_at": now,
        "updated_at": now,
    })


async def assign_admin_ps(user_id: str, tenant_id: str, psids: list) -> None:
    now = datetime.now(timezone.utc)
    if SYSTEM_ADMIN_PERMISSION_SET_ID not in psids:
        psids = list({*psids, SYSTEM_ADMIN_PERMISSION_SET_ID})
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"permission_set_ids": psids, "updated_at": now}},
        )
    await db.user_permission_sets.update_one(
        {"user_id": user_id, "tenant_id": tenant_id,
         "permission_set_id": SYSTEM_ADMIN_PERMISSION_SET_ID},
        {"$setOnInsert": {
            "id": str(uuid.uuid4()),
            "assigned_by": "system:tenant_capability_role_cleanup",
            "assigned_at": now,
            "source": "tenant_capability_role_cleanup_2026_02",
            "is_active": True,
        }},
        upsert=True,
    )


async def main():
    cap_roles = await db.roles.find(
        {"name": {"$in": list(CAPABILITY_ROLE_NAMES)}},
        {"_id": 0},
    ).to_list(None)
    log.info("Found %d tenant-scoped capability-named roles to clean.", len(cap_roles))

    role_ids_to_delete = set()
    migrated_admin = 0
    cleared_standard = 0

    for role in cap_roles:
        role_id = role.get("id")
        tenant_id = role.get("tenant_id")
        name = role.get("name")
        if not role_id or not tenant_id:
            continue
        users_with_role = await db.users.find(
            {"role_id": role_id, "tenant_id": tenant_id},
            {"_id": 0},
        ).to_list(None)

        if name == "System Administrator":
            await ensure_admin_ps_in_tenant(tenant_id)
            for u in users_with_role:
                await assign_admin_ps(u["id"], tenant_id, u.get("permission_set_ids") or [])
                migrated_admin += 1

        # Always clear the role_id on users that pointed at this row
        if users_with_role:
            await db.users.update_many(
                {"role_id": role_id, "tenant_id": tenant_id},
                {"$set": {"role_id": None, "role_name": None,
                          "updated_at": datetime.now(timezone.utc)}},
            )
            if name == "Standard User":
                cleared_standard += len(users_with_role)
        role_ids_to_delete.add(role_id)

    if role_ids_to_delete:
        res = await db.roles.delete_many({"id": {"$in": list(role_ids_to_delete)}})
        log.info("Deleted %d capability-named hierarchy role row(s).", res.deleted_count)

    log.info(
        "Cleanup complete: migrated_admin_users=%d  cleared_standard_users=%d",
        migrated_admin, cleared_standard,
    )


if __name__ == "__main__":
    asyncio.run(main())
