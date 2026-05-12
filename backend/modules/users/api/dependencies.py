"""
Shared authorization dependencies for the Users module.

Phase R1 refactor (Feb 2026): Salesforce-style separation of role hierarchy
(record visibility) from permission-set capability (setup / admin access).

Admin capability is now determined by Permission-Set assignment
(`permset_system_administrator`), with legacy role_id checks preserved as a
backward-compat fallback. This ensures:

  - Roles strictly represent hierarchy / reporting / record visibility.
  - Permission Sets are the source-of-truth for "what a user can DO".
  - Existing admin users keep their access during/after migration.
  - Deny-by-default: every endpoint that requires admin still raises 403
    on every non-admin user (no temporary privilege escalation).
"""
from fastapi import HTTPException, Depends
from shared.models import User
from modules.auth.api.auth_routes import get_current_user
from config.database import db

# Legacy role IDs that historically conferred admin capability.
# These remain valid during the migration window so existing admins keep
# their access. New admin grants should be done via permission set
# assignment instead.
LEGACY_ADMIN_ROLE_IDS = {
    "system_admin",
    "system_administrator",
    "tenant_admin",
    "platform_admin",
}
ROLE_SYSTEM_ADMIN = "system_admin"
ROLE_SYSTEM_ADMINISTRATOR = "system_administrator"
ROLE_STANDARD_USER = "standard_user"

# Canonical System Administrator permission set id (seeded per tenant).
SYSTEM_ADMIN_PERMISSION_SET_ID = "permset_system_administrator"


async def is_system_admin(user: User) -> bool:
    """
    Return True if the user holds System Administrator capability.

    Resolution order (each step is sufficient):
      1. Platform super admin flag.
      2. NEW (R1): user.permission_set_ids contains the System Admin PS id.
      3. NEW (R1): user_permission_sets collection has an active assignment
         to the System Admin PS for this user.
      4. LEGACY: user's role_id is in the admin-role allow-list (backward
         compat during migration; safe to keep — it can only *grant*, never
         deny, and deny-by-default still applies below).

    All checks are scoped by tenant_id.
    """
    # 1. Platform super admin
    if getattr(user, "is_super_admin", False):
        return True

    # 2. In-memory PS list (fastest path — already loaded onto the User model)
    psids = getattr(user, "permission_set_ids", None) or []
    if SYSTEM_ADMIN_PERMISSION_SET_ID in psids:
        return True

    # 3. Persistent assignment lookup (covers users whose PS list isn't
    #    inlined yet — direct grants made via /users/{id}/permission-sets)
    try:
        assignment = await db.user_permission_sets.find_one(
            {
                "tenant_id": user.tenant_id,
                "user_id": user.id,
                "permission_set_id": SYSTEM_ADMIN_PERMISSION_SET_ID,
                # We intentionally do NOT filter by an "active" flag here:
                # the existing assign endpoint does not soft-delete, so a
                # row present means the PS is assigned.
            },
            {"_id": 0, "id": 1},
        )
        if assignment:
            return True
    except Exception:
        # Database errors must not silently bypass admin checks.
        # Fall through to the legacy role check below; if that also fails
        # the user will be denied as expected.
        pass

    # 4. Legacy role-based admin check (backward compat)
    role_id = getattr(user, "role_id", None)
    if role_id in LEGACY_ADMIN_ROLE_IDS:
        return True

    return False


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """
    Centralized admin-capability gate.

    All setup-class endpoints depend on this. It enforces deny-by-default:
    if `is_system_admin` returns False, the request is rejected with HTTP 403
    and the canonical body `{"detail":"Admin access required"}`.

    NOTE: the message text is intentionally stable — the runtime security
    harness asserts on this exact string for regression tests.
    """
    if await is_system_admin(current_user):
        return current_user
    raise HTTPException(status_code=403, detail="Admin access required")


def require_admin_sync(user) -> None:
    """
    Synchronous best-effort admin check for routers that load the user
    object themselves (e.g. via HTTPBearer + `get_current_user(credentials)`).

    This is used by `_ensure_admin` helpers in record_types_routes etc.
    It can only consult the cheap in-memory fields (super_admin flag,
    role_id, permission_set_ids); it cannot fall through to the
    user_permission_sets DB lookup. Callers that need the full async
    resolution should use `require_admin` as a FastAPI dependency.
    """
    if getattr(user, "is_super_admin", False):
        return
    psids = getattr(user, "permission_set_ids", None) or []
    if SYSTEM_ADMIN_PERMISSION_SET_ID in psids:
        return
    role_id = getattr(user, "role_id", None)
    if role_id in LEGACY_ADMIN_ROLE_IDS:
        return
    raise HTTPException(status_code=403, detail="Admin access required")
