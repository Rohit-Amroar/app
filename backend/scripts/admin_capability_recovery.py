"""
RECOVERY SCRIPT — One-shot Admin Capability Restoration (Feb 12, 2026)

Context:
The initial Salesforce-style cleanup pass in `seed_roles()` ran BEFORE the
admin-preservation logic was deployed. That left 316 tenants without an
admin user (role_id cleared but System Administrator PS never assigned).

This script restores capability by walking every tenant and ensuring at
least one admin exists. Restoration rule:

  1. If the tenant already has any user holding `permset_system_administrator`,
     do nothing (already healthy).
  2. Otherwise, pick a candidate admin:
        a. tenants.admin_user_id  (canonical reference, if set)
        b. user where is_admin_portal_user=True for that tenant
        c. oldest user in the tenant by created_at (the original tenant admin)
     and grant them the System Administrator permission set.

Idempotent — safe to run repeatedly. Logs every action to stdout.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone

from config.database import db
from modules.users.api.dependencies import SYSTEM_ADMIN_PERMISSION_SET_ID

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("admin_capability_recovery")


async def ensure_admin_ps_in_tenant(tenant_id: str) -> bool:
    """Insert the canonical System Administrator PS for a tenant if missing."""
    if await db.permission_sets.find_one(
        {"id": SYSTEM_ADMIN_PERMISSION_SET_ID, "tenant_id": tenant_id},
        {"_id": 0, "id": 1},
    ):
        return False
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
    return True


async def pick_recovery_admin_user(tenant_id: str, tenant_doc: dict):
    """Resolve the user that should be promoted to admin for this tenant."""
    # 1. canonical reference
    admin_id = tenant_doc.get("admin_user_id")
    if admin_id:
        u = await db.users.find_one(
            {"id": admin_id, "tenant_id": tenant_id},
            {"_id": 0},
        )
        if u:
            return u, "tenants.admin_user_id"

    # 2. admin portal user flag
    u = await db.users.find_one(
        {"tenant_id": tenant_id, "is_admin_portal_user": True},
        {"_id": 0},
    )
    if u:
        return u, "is_admin_portal_user"

    # 3. oldest active user in tenant
    cursor = db.users.find(
        {"tenant_id": tenant_id, "is_active": {"$ne": False}},
        {"_id": 0},
    ).sort("created_at", 1).limit(1)
    docs = await cursor.to_list(1)
    if docs:
        return docs[0], "oldest_active_user"

    # 4. very last resort — any user
    u = await db.users.find_one({"tenant_id": tenant_id}, {"_id": 0})
    if u:
        return u, "any_user_in_tenant"

    return None, None


async def assign_admin_ps(user_doc: dict) -> None:
    now = datetime.now(timezone.utc)
    psids = user_doc.get("permission_set_ids") or []
    if SYSTEM_ADMIN_PERMISSION_SET_ID not in psids:
        psids = list({*psids, SYSTEM_ADMIN_PERMISSION_SET_ID})
        await db.users.update_one(
            {"id": user_doc["id"]},
            {"$set": {"permission_set_ids": psids, "updated_at": now}},
        )
    await db.user_permission_sets.update_one(
        {
            "user_id": user_doc["id"],
            "tenant_id": user_doc["tenant_id"],
            "permission_set_id": SYSTEM_ADMIN_PERMISSION_SET_ID,
        },
        {"$setOnInsert": {
            "id": str(uuid.uuid4()),
            "assigned_by": "system:admin_capability_recovery",
            "assigned_at": now,
            "source": "admin_capability_recovery_2026_02",
            "is_active": True,
        }},
        upsert=True,
    )


async def main():
    tenants = await db.tenants.find({}, {"_id": 0}).to_list(None)
    log.info("Scanning %d tenants for missing admin capability …", len(tenants))

    already_healthy = 0
    healed = 0
    skipped_no_users = 0

    for t in tenants:
        tid = t.get("id")
        if not tid:
            continue
        # Skip if already healthy
        existing_admin = await db.users.find_one(
            {"tenant_id": tid, "permission_set_ids": SYSTEM_ADMIN_PERMISSION_SET_ID},
            {"_id": 0, "id": 1},
        )
        if existing_admin:
            already_healthy += 1
            continue

        # Make sure the PS row exists in this tenant
        created_ps = await ensure_admin_ps_in_tenant(tid)
        if created_ps:
            log.info("Tenant %s — seeded missing System Administrator PS", tid)

        user_doc, source = await pick_recovery_admin_user(tid, t)
        if not user_doc:
            skipped_no_users += 1
            log.warning("Tenant %s — no users found; cannot heal", tid)
            continue

        await assign_admin_ps(user_doc)
        healed += 1
        log.info(
            "Tenant %s — promoted %s (id=%s) via %s",
            tid, user_doc.get("email"), user_doc.get("id"), source,
        )

    log.info(
        "Recovery complete: already_healthy=%d  healed=%d  no_users=%d",
        already_healthy, healed, skipped_no_users,
    )


if __name__ == "__main__":
    asyncio.run(main())
