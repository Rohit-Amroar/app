"""
Authorization Service
=====================

3-tier fallback evaluator for "can this user access this app/permission?"

Tier 1 (canonical): user_permission_assignments + cluvik_super_admin group
Tier 2 (canonical tenant enable): tenant_app_assignments.enabled
Tier 3 (legacy): is_super_admin flag, legacy admin roles, tenant_modules, licenses

Phase 3: all three tiers active → no user loses access. Tier 3 is scheduled
for removal in Phase 5.
"""
import logging
import os
from dataclasses import dataclass, field
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

LEGACY_ADMIN_ROLE_IDS = {"admin", "system_administrator", "system_admin"}
LEGACY_ADMIN_ROLE_NAME_SUBSTRINGS = ("admin", "administrator")


def _enforcement_enabled_for(tenant_id: str | None) -> bool:
    """
    Returns True iff strict denies should be applied for this tenant_id.

    Evaluation order (first match wins):
      1. PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true → enforce for ALL tenants
         (global cutover; Phase 5 final state).
      2. PLATFORM_ACCESS_ENFORCEMENT_TENANTS=<csv tenant_ids> AND tenant_id is
         in that list → CANARY mode for those tenants only.
      3. Else → False (legacy fallback path; current Phase-3 default).

    Rationale: keeping this as a env-driven evaluator means rollback is
    literally `unset PLATFORM_ACCESS_ENFORCEMENT_TENANTS && supervisorctl
    restart backend` — no DB mutation, no route registration changes.
    """
    if os.environ.get("PLATFORM_ACCESS_ENFORCEMENT_ENABLED", "false").lower() == "true":
        return True
    canary_csv = os.environ.get("PLATFORM_ACCESS_ENFORCEMENT_TENANTS", "").strip()
    if canary_csv and tenant_id:
        canary_set = {t.strip() for t in canary_csv.split(",") if t.strip()}
        if tenant_id in canary_set:
            return True
    return False


def _enforcement_status() -> dict:
    """Snapshot of the current enforcement configuration (for admin readouts)."""
    global_on = os.environ.get(
        "PLATFORM_ACCESS_ENFORCEMENT_ENABLED", "false"
    ).lower() == "true"
    canary_csv = os.environ.get("PLATFORM_ACCESS_ENFORCEMENT_TENANTS", "").strip()
    canary_list = sorted({t.strip() for t in canary_csv.split(",") if t.strip()}) if canary_csv else []
    return {
        "global_enforcement_enabled": global_on,
        "canary_tenant_ids": canary_list,
        "scope": (
            "global"
            if global_on
            else ("canary" if canary_list else "off")
        ),
    }


# Backwards-compatible alias used by older imports. Returns the global state
# only — DO NOT add new call sites; use _enforcement_enabled_for(tenant_id).
def _enforcement_enabled() -> bool:
    return _enforcement_enabled_for(None) or os.environ.get(
        "PLATFORM_ACCESS_ENFORCEMENT_ENABLED", "false"
    ).lower() == "true"


@dataclass
class AccessResult:
    allowed: bool
    reason: str
    tier: str = "canonical"
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "tier": self.tier,
            "details": self.details,
        }


class AuthorizationService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def _has_cluvik_super_admin(self, user: dict) -> bool:
        """True ONLY when the user is a member of the platform-scoped
        `cluvik_super_admin` group. Tenant-scoped membership rows
        (legacy phase-2 backfill) are explicitly ignored so that
        tenant-administrators do NOT silently bypass the per-app gate.
        """
        group = await self.db.permission_groups.find_one(
            {"system_key": "cluvik_super_admin", "is_system_group": True},
            {"_id": 0, "id": 1},
        )
        if not group:
            return False
        exists = await self.db.user_permission_assignments.find_one(
            {
                "user_id": user.get("id"),
                "assignment_type": "permission_group",
                "assignment_ref_id": group["id"],
                "status": "active",
                # CRITICAL — only platform-scoped rows count. A row whose
                # tenant_id matches the user's own tenant is a *tenant
                # administrator* and must NOT bypass canonical gates.
                "tenant_id": None,
            },
            {"_id": 0, "id": 1},
        )
        return bool(exists)

    async def _has_direct_permission(self, user: dict, permission_code: str) -> bool:
        exists = await self.db.user_permission_assignments.find_one(
            {
                "user_id": user.get("id"),
                "$or": [
                    {"permission_code": permission_code, "status": "active"},
                ],
            },
            {"_id": 0, "id": 1},
        )
        if exists:
            return True
        # Permission may also come from a group membership
        group_ids = [
            a["assignment_ref_id"]
            async for a in self.db.user_permission_assignments.find(
                {
                    "user_id": user.get("id"),
                    "assignment_type": "permission_group",
                    "status": "active",
                },
                {"_id": 0, "assignment_ref_id": 1},
            )
        ]
        if not group_ids:
            return False
        group = await self.db.permission_groups.find_one(
            {"id": {"$in": group_ids}, "permission_codes": permission_code},
            {"_id": 0, "id": 1},
        )
        return bool(group)

    async def is_super_admin(self, user: dict) -> bool:
        """Either legacy boolean or canonical group membership."""
        if user.get("is_super_admin"):
            return True
        return await self._has_cluvik_super_admin(user)

    async def user_has_app_access(self, user: dict, app_code: str) -> AccessResult:
        tenant_id = user.get("tenant_id")
        # Tenant status fast path
        tenant = await self.db.tenants.find_one(
            {"id": tenant_id}, {"_id": 0, "status": 1}
        )
        if not tenant:
            return AccessResult(False, "tenant_not_found", "canonical")
        status = (tenant.get("status") or "").upper()
        if status in ("SUSPENDED", "TERMINATED", "DELETED"):
            return AccessResult(False, "tenant_inactive", "canonical")

        enforce_strict = _enforcement_enabled_for(tenant_id)

        # === TIER 1: canonical ===
        if await self._has_cluvik_super_admin(user):
            return AccessResult(True, "canonical_super_admin_group", "canonical")

        if await self._has_direct_permission(user, f"access_{app_code}"):
            return AccessResult(True, "canonical_permission", "canonical")

        # === TIER 2: canonical tenant-app-assignment ===
        row = await self.db.tenant_app_assignments.find_one(
            {"tenant_id": tenant_id, "app_code": app_code},
            {"_id": 0, "enabled": 1, "source": 1},
        )
        tenant_enabled_canonically = bool(row and row.get("enabled"))
        if row and not row.get("enabled"):
            # Explicit admin-disable in canonical → DENY (only when enforcement ON)
            if enforce_strict:
                return AccessResult(False, "canonical_admin_disabled", "canonical")

        # If canonical says YES, accept regardless of enforcement state.
        if tenant_enabled_canonically:
            return AccessResult(True, "canonical_tenant_enabled", "canonical")

        # === Strict mode: short-circuit BEFORE Tier 3 legacy fallback ===
        # Canary / global enforcement: if canonical says no AND user is not a
        # super-admin (already returned above), refuse to fall back to legacy.
        if enforce_strict:
            return AccessResult(
                False,
                "no_canonical_access_strict_mode",
                "canonical",
                {
                    "scope": _enforcement_status()["scope"],
                    "tenant_id": tenant_id,
                },
            )

        # === TIER 3: LEGACY fallback (only when enforcement is OFF for tenant) ===
        # The `is_super_admin` flag is set on EVERY tenant-admin user at
        # tenant-creation time (admin_service.py). It must therefore be
        # treated as "super admin only when scoped to the platform tenant"
        # (tenant_id == "system" or null) — otherwise tenant admins inherit
        # cross-app bypass.
        if user.get("is_super_admin") and user.get("tenant_id") in (None, "system"):
            return AccessResult(True, "legacy_super_admin_flag", "legacy_fallback")

        role_id = (user.get("role_id") or "").lower()
        role_name = (user.get("role_name") or user.get("role") or "").lower()
        if role_id in LEGACY_ADMIN_ROLE_IDS or any(
            s in role_name for s in LEGACY_ADMIN_ROLE_NAME_SUBSTRINGS
        ):
            return AccessResult(True, "legacy_admin_role", "legacy_fallback")

        # Check legacy tenant_modules + license via existing engine
        try:
            from shared.services.feature_access_service import get_feature_access_service

            fas = get_feature_access_service(self.db)
            # Map app_code back to a legacy module_code via app_registry
            meta = await self.db.app_registry.find_one(
                {"app_code": app_code}, {"_id": 0, "legacy_module_codes": 1}
            )
            legacy_codes = (meta or {}).get("legacy_module_codes") or [app_code]
            for legacy_code in legacy_codes:
                res = await fas.check_feature_access(
                    tenant_id=tenant_id,
                    user_id=user.get("id"),
                    module_key=legacy_code,
                )
                if getattr(res, "allowed", False):
                    return AccessResult(
                        True, "legacy_license_implies_access", "legacy_fallback"
                    )
        except Exception as e:
            logger.debug(f"[authz] legacy fallback error: {e}")

        return AccessResult(False, "no_access", "canonical")

    async def user_has_permission(self, user: dict, permission_code: str) -> AccessResult:
        if await self._has_cluvik_super_admin(user):
            return AccessResult(True, "canonical_super_admin_group", "canonical")
        if await self._has_direct_permission(user, permission_code):
            return AccessResult(True, "canonical_permission", "canonical")
        if user.get("is_super_admin"):
            return AccessResult(True, "legacy_super_admin_flag", "legacy_fallback")
        return AccessResult(False, "no_permission", "canonical")


_authz_singleton: AuthorizationService | None = None


def get_authorization_service(db: AsyncIOMotorDatabase) -> AuthorizationService:
    global _authz_singleton
    if _authz_singleton is None or _authz_singleton.db is not db:
        _authz_singleton = AuthorizationService(db)
    return _authz_singleton
