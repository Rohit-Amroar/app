"""
Runtime Access Service
======================

Answers "what does this user see in the shell?" by reading the canonical
tenant_app_assignments collection with a safe fallback to the legacy
(tenant_modules + module_entitlements) path.

Phase 3: this service is INSTALLED but only consumed by /api/runtime/shell
and by downstream services. Existing endpoints are not rewired.
"""
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


@dataclass
class AppAccessEntry:
    app_code: str
    label: str
    icon: str
    route: str
    legacy_route: str | None
    category: str
    enabled: bool
    state: str
    state_reason: str
    is_default_app: bool
    visible_in_launcher: bool
    visible_in_app_manager: bool
    sort_order: int
    source: str
    license_code: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class RuntimeAccessService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self._app_meta_cache: dict | None = None
        self._legacy_map_cache: dict | None = None

    async def _app_meta(self) -> dict:
        if self._app_meta_cache is None:
            meta = {}
            async for doc in self.db.app_registry.find({}, {"_id": 0}):
                meta[doc["app_code"]] = doc
            self._app_meta_cache = meta
        return self._app_meta_cache

    async def _legacy_map(self) -> dict:
        if self._legacy_map_cache is None:
            m = {}
            async for doc in self.db.app_registry.find(
                {}, {"_id": 0, "app_code": 1, "legacy_module_codes": 1}
            ):
                for legacy in doc.get("legacy_module_codes", []) or []:
                    m[legacy] = doc["app_code"]
            self._legacy_map_cache = m
        return self._legacy_map_cache

    async def is_user_super_admin(self, user: dict) -> bool:
        """True ONLY for platform-scoped super admins.

        Tenant administrators were historically backfilled with
        ``cluvik_super_admin`` group membership scoped to their own
        tenant_id; those rows are NOT super admin and must be ignored
        here so default-app resolution + setup access don't silently
        treat tenant admins as platform staff.
        """
        if user.get("is_super_admin") and user.get("tenant_id") in (None, "system"):
            return True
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
                "tenant_id": None,  # platform-scoped only
            },
            {"_id": 0, "id": 1},
        )
        return bool(exists)

    async def get_effective_apps(self, user: dict) -> tuple[list[AppAccessEntry], str]:
        """
        Returns (apps_list, data_source) where data_source is
        'canonical' or 'legacy_fallback'.
        """
        tenant_id = user.get("tenant_id")
        if not tenant_id:
            return [], "empty"

        app_meta = await self._app_meta()

        # === Canonical path ===
        canonical_rows: list[dict] = []
        async for row in self.db.tenant_app_assignments.find({"tenant_id": tenant_id}, {"_id": 0}):
            canonical_rows.append(row)

        if canonical_rows:
            apps = []
            for row in canonical_rows:
                meta = app_meta.get(row["app_code"])
                if not meta:
                    continue
                apps.append(
                    AppAccessEntry(
                        app_code=row["app_code"],
                        label=row.get("label_override") or meta["label"],
                        icon=row.get("icon_override") or meta.get("default_icon", "Grid"),
                        route=meta.get("default_route", "/"),
                        legacy_route=meta.get("legacy_route"),
                        category=meta.get("category", "business_app"),
                        enabled=bool(row.get("enabled")),
                        state="ACTIVE" if row.get("enabled") else "ADMIN_DISABLED",
                        state_reason="" if row.get("enabled") else "admin_disabled",
                        is_default_app=bool(row.get("is_default_app")),
                        visible_in_launcher=bool(row.get("visible_in_launcher", True)),
                        visible_in_app_manager=bool(row.get("visible_in_app_manager", True)),
                        sort_order=int(row.get("sort_order", 100)),
                        source="tenant_app_assignments",
                        license_code=meta.get("license_code"),
                    )
                )
            apps.sort(key=lambda a: a.sort_order)
            return apps, "canonical"

        # === Legacy fallback ===
        logger.debug(f"[runtime_access] tenant={tenant_id} no canonical rows; using legacy fallback")
        legacy_map = await self._legacy_map()

        tenant = await self.db.tenants.find_one(
            {"id": tenant_id}, {"_id": 0, "module_entitlements": 1}
        )
        entitlements = set((tenant or {}).get("module_entitlements") or [])

        tm_enabled: dict[str, dict] = {}
        async for row in self.db.tenant_modules.find({"tenant_id": tenant_id}):
            mc = row.get("module_code")
            if mc:
                tm_enabled[mc] = row

        covered_apps: dict[str, dict] = {}
        for legacy_code in set(tm_enabled.keys()) | entitlements:
            app_code = legacy_map.get(legacy_code)
            if not app_code or app_code not in app_meta:
                continue
            tm_row = tm_enabled.get(legacy_code)
            enabled = bool(tm_row.get("is_enabled", True)) if tm_row else True

            if app_code not in covered_apps:
                covered_apps[app_code] = {"enabled": enabled}
            else:
                covered_apps[app_code]["enabled"] = (
                    covered_apps[app_code]["enabled"] or enabled
                )
                # admin explicit disable wins if present
                if tm_row is not None and tm_row.get("is_enabled") is False:
                    covered_apps[app_code]["enabled"] = False

        apps = []
        for app_code, data in covered_apps.items():
            meta = app_meta[app_code]
            apps.append(
                AppAccessEntry(
                    app_code=app_code,
                    label=meta["label"],
                    icon=meta.get("default_icon", "Grid"),
                    route=meta.get("default_route", "/"),
                    legacy_route=meta.get("legacy_route"),
                    category=meta.get("category", "business_app"),
                    enabled=data["enabled"],
                    state="ACTIVE" if data["enabled"] else "ADMIN_DISABLED",
                    state_reason="" if data["enabled"] else "admin_disabled",
                    is_default_app=False,
                    visible_in_launcher=bool(meta.get("show_in_launcher", True)),
                    visible_in_app_manager=bool(meta.get("show_in_app_manager", True)),
                    sort_order=int(meta.get("sort_order", 100)),
                    source="legacy_fallback",
                    license_code=meta.get("license_code"),
                )
            )
        apps.sort(key=lambda a: a.sort_order)
        return apps, "legacy_fallback"

    async def get_default_app(
        self, user: dict,
        apps: list[AppAccessEntry] | None = None,
        tenant: dict | None = None,
        tenant_settings: dict | None = None,
    ) -> AppAccessEntry | None:
        """Canonical-first default app resolution.

        ``tenant`` / ``tenant_settings`` may be passed by callers that
        already loaded those docs to avoid duplicate Atlas round-trips.
        """
        if apps is None:
            apps, _ = await self.get_effective_apps(user)

        # Tier 1: explicit is_default_app=true in canonical
        for a in apps:
            if a.is_default_app and a.enabled:
                return a

        # Tier 2: tenants.default_app_code
        if tenant is None:
            tenant = await self.db.tenants.find_one(
                {"id": user.get("tenant_id")}, {"_id": 0, "default_app_code": 1}
            )
        desired = (tenant or {}).get("default_app_code")
        if desired:
            for a in apps:
                if a.app_code == desired and a.enabled:
                    return a

        # Tier 3: tenant_settings.default_landing_page → url_to_app
        if tenant_settings is None:
            tenant_settings = await self.db.tenant_settings.find_one(
                {"tenant_id": user.get("tenant_id")}, {"_id": 0, "default_landing_page": 1}
            )
        url = (tenant_settings or {}).get("default_landing_page")
        if url:
            meta = await self._app_meta()
            for app_code, m in meta.items():
                if m.get("default_route") == url or m.get("legacy_route") == url:
                    for a in apps:
                        if a.app_code == app_code and a.enabled:
                            return a
                    break

        # Tier 4: first enabled business_app by sort order
        for a in apps:
            if a.enabled and a.category == "business_app" and a.visible_in_launcher:
                return a
        return None

    async def get_setup_access(self, user: dict, apps: list[AppAccessEntry] | None = None) -> dict:
        """Returns setup utilities visible to the user.

        ``apps`` is an optional pre-resolved list (avoids a redundant
        ``get_effective_apps`` round-trip when the caller already has it).
        """
        app_meta = await self._app_meta()
        items = []
        for code, meta in app_meta.items():
            if meta.get("show_in_setup"):
                items.append(
                    {
                        "app_code": code,
                        "label": meta["label"],
                        "route": meta.get("default_route", "/setup"),
                        "visible": True,
                    }
                )
        items.sort(key=lambda x: x["app_code"])
        # In Phase 3, canAccess mirrors "user has any apps" — Phase 5 will
        # tighten this to an explicit access_setup permission check.
        if apps is None:
            apps, _ = await self.get_effective_apps(user)
        can_access = any(a.enabled for a in apps) or bool(user.get("is_super_admin"))
        return {"canAccess": can_access, "items": items}


_service_singleton: RuntimeAccessService | None = None


def get_runtime_access_service(db: AsyncIOMotorDatabase) -> RuntimeAccessService:
    global _service_singleton
    if _service_singleton is None or _service_singleton.db is not db:
        _service_singleton = RuntimeAccessService(db)
    return _service_singleton
