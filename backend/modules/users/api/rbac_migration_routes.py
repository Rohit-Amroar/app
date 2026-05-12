"""
Phase R1 — RBAC Semantics Migration & Effective Access endpoints.

These admin-only endpoints support the migration from role-based admin
detection to permission-set-based admin detection, and surface the
"effective access" computation for the User Detail UI redesign.

Routes:
  POST /api/rbac/migrate           — back-fill SystemAdministrator PS to
                                     every user whose role_id is in the
                                     legacy admin role allow-list.
  GET  /api/rbac/users/{id}/effective-access  — compute & return the user's
                                                effective access summary.
  GET  /api/rbac/audit             — return the current RBAC posture for
                                     the tenant (counts + legacy admins).
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import Any, Dict, List
from datetime import datetime, timezone
import uuid

from config.database import db
from shared.models import User
from modules.users.api.dependencies import (
    require_admin,
    is_system_admin,
    LEGACY_ADMIN_ROLE_IDS,
    SYSTEM_ADMIN_PERMISSION_SET_ID,
)

router = APIRouter(prefix="/api/rbac", tags=["RBAC Migration"])


async def _ensure_system_admin_ps(tenant_id: str) -> None:
    """Idempotently create the canonical System Administrator PS for a tenant."""
    existing = await db.permission_sets.find_one(
        {"id": SYSTEM_ADMIN_PERMISSION_SET_ID, "tenant_id": tenant_id},
        {"_id": 0, "id": 1},
    )
    if existing:
        return
    now = datetime.now(timezone.utc)
    await db.permission_sets.insert_one({
        "id": SYSTEM_ADMIN_PERMISSION_SET_ID,
        "tenant_id": tenant_id,
        "name": "System Administrator",
        "api_name": "system_administrator",
        "description": "Grants all setup, metadata, security, and admin API capabilities. Capability source-of-truth (Phase R1).",
        "is_system": True,
        "is_admin_capability": True,
        "permissions": [],
        "field_permissions": {},
        "created_at": now,
        "updated_at": now,
    })


@router.post("/migrate")
async def migrate_rbac_semantics(current_user: User = Depends(require_admin)) -> Dict[str, Any]:
    """
    Back-fill the SystemAdministrator permission-set assignment onto every
    user in this tenant whose role_id is in the legacy admin allow-list.

    Idempotent and safe to re-run. Does NOT remove the legacy role_id from
    any user (backward compat preserved). The legacy role check remains a
    fallback in `is_system_admin` until removed in a future release.
    """
    tenant_id = current_user.tenant_id
    await _ensure_system_admin_ps(tenant_id)

    # Find all users whose role_id is a legacy admin role.
    legacy_admin_users = await db.users.find(
        {"tenant_id": tenant_id, "role_id": {"$in": list(LEGACY_ADMIN_ROLE_IDS)}},
        {"_id": 0, "id": 1, "email": 1, "role_id": 1, "permission_set_ids": 1},
    ).to_list(None)

    migrated: List[Dict[str, Any]] = []
    already_assigned: List[Dict[str, Any]] = []

    for user in legacy_admin_users:
        psids = user.get("permission_set_ids") or []
        if SYSTEM_ADMIN_PERMISSION_SET_ID in psids:
            already_assigned.append({"user_id": user["id"], "email": user.get("email")})
            continue

        # Add to inline PS list.
        new_psids = list({*psids, SYSTEM_ADMIN_PERMISSION_SET_ID})
        await db.users.update_one(
            {"id": user["id"], "tenant_id": tenant_id},
            {"$set": {"permission_set_ids": new_psids,
                      "updated_at": datetime.now(timezone.utc)}},
        )
        # Also create a row in user_permission_sets for audit consistency.
        await db.user_permission_sets.update_one(
            {
                "user_id": user["id"],
                "permission_set_id": SYSTEM_ADMIN_PERMISSION_SET_ID,
                "tenant_id": tenant_id,
            },
            {"$setOnInsert": {
                "id": str(uuid.uuid4()),
                "assigned_by": current_user.id,
                "assigned_at": datetime.now(timezone.utc),
                "source": "rbac_migration_r1",
            }},
            upsert=True,
        )
        migrated.append({"user_id": user["id"], "email": user.get("email")})

    return {
        "tenant_id": tenant_id,
        "system_admin_permission_set_id": SYSTEM_ADMIN_PERMISSION_SET_ID,
        "legacy_admin_users_found": len(legacy_admin_users),
        "newly_migrated": len(migrated),
        "already_assigned": len(already_assigned),
        "migrated_users": migrated,
        "already_assigned_users": already_assigned,
        "migration_phase": "R1",
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/audit")
async def audit_rbac_posture(current_user: User = Depends(require_admin)) -> Dict[str, Any]:
    """
    Snapshot of the tenant's current RBAC posture — useful for the
    UI to show migration status and remaining work.
    """
    tenant_id = current_user.tenant_id
    total_users = await db.users.count_documents({"tenant_id": tenant_id})
    legacy_admins = await db.users.count_documents({
        "tenant_id": tenant_id,
        "role_id": {"$in": list(LEGACY_ADMIN_ROLE_IDS)},
    })
    ps_assigned = await db.users.count_documents({
        "tenant_id": tenant_id,
        "permission_set_ids": SYSTEM_ADMIN_PERMISSION_SET_ID,
    })
    # Users still relying solely on legacy role_id without PS assignment.
    needs_migration = await db.users.count_documents({
        "tenant_id": tenant_id,
        "role_id": {"$in": list(LEGACY_ADMIN_ROLE_IDS)},
        "permission_set_ids": {"$ne": SYSTEM_ADMIN_PERMISSION_SET_ID},
    })
    return {
        "tenant_id": tenant_id,
        "total_users": total_users,
        "legacy_role_admins": legacy_admins,
        "system_admin_ps_assigned": ps_assigned,
        "needs_migration": needs_migration,
        "migration_phase": "R1",
    }


@router.get("/users/{user_id}/effective-access")
async def effective_access_for_user(
    user_id: str,
    current_user: User = Depends(require_admin),
) -> Dict[str, Any]:
    """
    Return the effective access summary for a user:
      - is_system_admin (capability-based)
      - role_id and hierarchy parent chain
      - assigned permission sets (with names)
      - aggregated object permissions (most-permissive wins)
      - field-level overrides (hidden / read-only counts)

    Powers the new User Detail "Effective Access" section.
    """
    tenant_id = current_user.tenant_id

    user_doc = await db.users.find_one(
        {"id": user_id, "tenant_id": tenant_id},
        {"_id": 0},
    )
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")

    target = User(**user_doc)
    is_admin_capability = await is_system_admin(target)

    # Resolve role & hierarchy chain
    role_chain: List[Dict[str, Any]] = []
    rid = target.role_id
    visited = set()
    while rid and rid not in visited:
        visited.add(rid)
        role = await db.roles.find_one({"id": rid, "tenant_id": tenant_id}, {"_id": 0})
        if not role:
            # Could be a legacy system role id (no DB row); still surface it
            role_chain.append({"id": rid, "name": rid, "is_legacy_role": True})
            break
        role_chain.append({
            "id": role.get("id"),
            "name": role.get("name") or role.get("api_name"),
            "level": role.get("level"),
            "parent_role_id": role.get("parent_role_id"),
        })
        rid = role.get("parent_role_id")

    # Permission sets
    psids = list({*(target.permission_set_ids or [])})
    # also pick up assignments from user_permission_sets
    rows = await db.user_permission_sets.find(
        {"tenant_id": tenant_id, "user_id": user_id},
        {"_id": 0, "permission_set_id": 1},
    ).to_list(None)
    for r in rows:
        psid = r.get("permission_set_id")
        if psid and psid not in psids:
            psids.append(psid)

    ps_docs: List[Dict[str, Any]] = []
    aggregated: Dict[str, Dict[str, bool]] = {}
    field_overrides_count = 0
    for psid in psids:
        ps = await db.permission_sets.find_one(
            {"id": psid, "tenant_id": tenant_id},
            {"_id": 0},
        )
        if not ps:
            # tenant-agnostic system PSs (id "permset_system_administrator")
            ps = await db.permission_sets.find_one({"id": psid}, {"_id": 0})
        if not ps:
            continue
        ps_docs.append({
            "id": ps.get("id"),
            "name": ps.get("name"),
            "api_name": ps.get("api_name"),
            "is_system": ps.get("is_system", False),
            "is_admin_capability": ps.get("is_admin_capability", False),
        })
        # Aggregate object permissions (most-permissive wins)
        for perm in ps.get("permissions", []) or []:
            obj = perm.get("object_name")
            if not obj:
                continue
            current = aggregated.setdefault(obj, {})
            for flag in ("visible", "create", "read", "edit", "delete",
                         "view_all", "modify_all"):
                current[flag] = bool(current.get(flag)) or bool(perm.get(flag))
        # Count field overrides
        fp = ps.get("field_permissions") or {}
        for _obj, fields in fp.items():
            field_overrides_count += len(fields) if isinstance(fields, list) else 0

    # Modify-All implies all other write rights (consistency)
    for obj, flags in aggregated.items():
        if flags.get("modify_all"):
            flags.update({
                "view_all": True, "read": True, "visible": True,
                "edit": True, "create": True, "delete": True,
            })
        elif flags.get("view_all"):
            flags.update({"read": True, "visible": True})

    return {
        "user_id": target.id,
        "email": target.email,
        "is_system_admin": is_admin_capability,
        "capability_source": (
            "super_admin" if getattr(target, "is_super_admin", False)
            else "permission_set" if SYSTEM_ADMIN_PERMISSION_SET_ID in psids
            else "legacy_role" if target.role_id in LEGACY_ADMIN_ROLE_IDS
            else "none"
        ),
        "role_id": target.role_id,
        "role_chain": role_chain,
        "permission_sets": ps_docs,
        "object_permissions": [
            {"object_name": obj, **flags} for obj, flags in sorted(aggregated.items())
        ],
        "field_permission_overrides": field_overrides_count,
    }
