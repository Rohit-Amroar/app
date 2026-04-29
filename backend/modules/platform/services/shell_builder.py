"""
Shell Builder — composes /api/runtime/shell response.
"""
import logging
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

from shared.services.runtime_access_service import get_runtime_access_service

logger = logging.getLogger(__name__)

SHELL_VERSION = "phase3.v1"


async def build_shell_payload(db: AsyncIOMotorDatabase, user_doc: dict) -> dict:
    svc = get_runtime_access_service(db)
    apps, data_source = await svc.get_effective_apps(user_doc)
    default_app = await svc.get_default_app(user_doc, apps)
    setup = await svc.get_setup_access(user_doc)

    tenant = await db.tenants.find_one(
        {"id": user_doc.get("tenant_id")},
        {"_id": 0, "id": 1, "name": 1, "tenant_name": 1, "plan": 1, "status": 1,
         "default_app_code": 1, "module_entitlements": 1},
    )
    tenant = tenant or {}

    # Legacy default_landing_page computation (byte-identical to auth/login)
    tenant_settings = await db.tenant_settings.find_one(
        {"tenant_id": user_doc.get("tenant_id")}, {"_id": 0, "default_landing_page": 1}
    )
    default_landing_page = "/crm-platform"
    if tenant_settings and tenant_settings.get("default_landing_page"):
        default_landing_page = tenant_settings["default_landing_page"]
    module_entitlements = tenant.get("module_entitlements") or []
    if module_entitlements and "crm" not in module_entitlements:
        default_landing_page = "/setup"

    launcher_items = [
        a.to_dict() for a in apps if a.visible_in_launcher and a.enabled
    ]

    # ── Round 2 / Batch B — layer per-user app preferences ────────────
    user_default_app_code: str | None = None
    prefs: dict = {}
    # Note: get_current_user_dict returns {"user_id": ..., "tenant_id": ...}
    # but other call sites may pass a richer User dict that uses `id`.
    # Tolerate both shapes.
    pref_user_id = user_doc.get("user_id") or user_doc.get("id")
    pref_tenant_id = user_doc.get("tenant_id")
    if pref_user_id and pref_tenant_id:
        try:
            from modules.platform.api.user_preferences_routes import (
                get_user_app_preferences_map,
            )
            prefs = await get_user_app_preferences_map(
                tenant_id=pref_tenant_id, user_id=pref_user_id
            )
            logger.info(
                "[shell] prefs_loaded user=%s tenant=%s count=%s codes=%s",
                pref_user_id, pref_tenant_id,
                len(prefs), list(prefs.keys()),
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("[shell] user_app_preferences load failed: %s", e)
            prefs = {}

        if prefs:
            for entry in launcher_items:
                p = prefs.get(entry.get("app_code"))
                if not p:
                    entry["is_pinned"] = False
                    continue
                if p.get("label_override"):
                    entry["label"] = p["label_override"]
                    entry["label_overridden"] = True
                if p.get("icon_override"):
                    entry["icon"] = p["icon_override"]
                    entry["icon_overridden"] = True
                entry["is_pinned"] = bool(p.get("is_pinned", False))
                if p.get("sort_order") is not None:
                    entry["user_sort_order"] = p["sort_order"]
                if p.get("is_default") is True:
                    user_default_app_code = entry.get("app_code")

            # Stable ordering: pinned first, then by user_sort_order if
            # present (None sorts to the end), then by canonical sort_order.
            launcher_items.sort(
                key=lambda e: (
                    0 if e.get("is_pinned") else 1,
                    e.get("user_sort_order")
                    if e.get("user_sort_order") is not None
                    else float("inf"),
                    e.get("sort_order", 9999),
                    e.get("label", ""),
                )
            )

    # Permission summary
    group_keys = []
    direct_permissions = []
    effective_codes: set[str] = set()
    if user_doc.get("id"):
        # Groups
        group_ids = []
        async for a in db.user_permission_assignments.find(
            {
                "user_id": user_doc["id"],
                "assignment_type": "permission_group",
                "status": "active",
            },
            {"_id": 0, "assignment_ref_id": 1},
        ):
            group_ids.append(a["assignment_ref_id"])
        if group_ids:
            async for g in db.permission_groups.find(
                {"id": {"$in": group_ids}},
                {"_id": 0, "system_key": 1, "name": 1, "permission_codes": 1},
            ):
                group_keys.append(g.get("system_key") or g.get("name"))
                for c in g.get("permission_codes") or []:
                    effective_codes.add(c)
        # Direct permissions
        async for a in db.user_permission_assignments.find(
            {
                "user_id": user_doc["id"],
                "assignment_type": "direct_permission",
                "status": "active",
            },
            {"_id": 0, "permission_code": 1},
        ):
            if a.get("permission_code"):
                direct_permissions.append(a["permission_code"])
                effective_codes.add(a["permission_code"])

    payload = {
        "currentUser": {
            "id": user_doc.get("id"),
            "email": user_doc.get("email"),
            "first_name": user_doc.get("first_name"),
            "last_name": user_doc.get("last_name"),
            "is_super_admin": bool(user_doc.get("is_super_admin")),
            "tenant_id": user_doc.get("tenant_id"),
        },
        "tenant": {
            "id": tenant.get("id"),
            "name": tenant.get("name") or tenant.get("tenant_name"),
            "plan": tenant.get("plan"),
            "status": tenant.get("status"),
            "default_app_code": tenant.get("default_app_code"),
        },
        "effectiveAppAccessList": [a.to_dict() for a in apps],
        "launcherItems": launcher_items,
        "defaultLandingApp": (
            # Round 2 / Batch B — user override wins over tenant default.
            (
                {
                    "app_code": user_default_app_code,
                    "route": next(
                        (a.route for a in apps if a.app_code == user_default_app_code),
                        None,
                    ),
                    "legacy_route": next(
                        (a.legacy_route for a in apps if a.app_code == user_default_app_code),
                        None,
                    ),
                    "source": "user_preference",
                }
                if user_default_app_code
                and any(a.app_code == user_default_app_code and a.enabled for a in apps)
                else None
            )
            or (
                {
                    "app_code": default_app.app_code,
                    "route": default_app.route,
                    "legacy_route": default_app.legacy_route,
                    "source": "tenant_default",
                }
                if default_app
                else None
            )
        ),
        "accessPending": not any(a.enabled for a in apps),
        "setupVisibility": setup,
        "permissionSummary": {
            "groups": group_keys,
            "direct_permissions": direct_permissions,
            "effective_codes_count": len(effective_codes),
        },
        "legacy": {
            "default_landing_page": default_landing_page,
            "enabled_modules": module_entitlements,
        },
        "meta": {
            "shell_version": SHELL_VERSION,
            "data_source": data_source,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
    }
    return payload
