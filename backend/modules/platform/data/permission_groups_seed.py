"""
Phase 1 Seed: System Permission Groups

cluvik_super_admin permissions are dynamically materialized at seed-time
by reading every row from permission_catalog (sentinel pattern).
"""

_SEED_VERSION = "phase1.v1"

SUPER_ADMIN_PERMISSIONS_SENTINEL = "__ALL_PERMISSIONS__"

PERMISSION_GROUPS_DATA = [
    {
        "system_key": "cluvik_super_admin",
        "name": "Cluvik Super Admin",
        "description": (
            "Full platform access. Automatically includes every permission "
            "in the catalog. Assigned to tenant super admins during Phase 2 "
            "backfill and during tenant provisioning from Phase 3 onward."
        ),
        "permission_codes": SUPER_ADMIN_PERMISSIONS_SENTINEL,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "pending_access_user",
        "name": "Pending Access",
        "description": (
            "Default group for users awaiting access configuration. "
            "Holds no permissions — users in this group are redirected "
            "to /access-pending in Phase 5."
        ),
        "permission_codes": [],
        "is_system_group": True,
        "tenant_id": None,
    },
]
