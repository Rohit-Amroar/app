"""
Drift Reconciliation Job — logs mismatches between legacy and canonical
app state. Phase 3: LOG-ONLY. Does not mutate data.
"""
import logging
import os
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


async def _load_legacy_map(db: AsyncIOMotorDatabase) -> dict:
    m = {}
    async for doc in db.app_registry.find({}, {"_id": 0, "app_code": 1, "legacy_module_codes": 1}):
        for legacy in doc.get("legacy_module_codes", []) or []:
            m[legacy] = doc["app_code"]
    return m


async def reconcile_drift(db: AsyncIOMotorDatabase) -> dict:
    """Scan all tenants, log drift between legacy and canonical. Returns summary."""
    legacy_map = await _load_legacy_map(db)
    drift_count = 0
    tenants_scanned = 0

    async for tenant in db.tenants.find({}, {"_id": 0, "id": 1, "module_entitlements": 1}):
        tenants_scanned += 1
        tid = tenant["id"]
        entitlements = set(tenant.get("module_entitlements") or [])

        legacy_apps = set()
        async for row in db.tenant_modules.find(
            {"tenant_id": tid, "is_enabled": True}, {"_id": 0, "module_code": 1}
        ):
            ac = legacy_map.get(row.get("module_code"))
            if ac:
                legacy_apps.add(ac)
        for mc in entitlements:
            ac = legacy_map.get(mc)
            if ac:
                legacy_apps.add(ac)

        canonical_apps = set()
        async for row in db.tenant_app_assignments.find(
            {"tenant_id": tid, "enabled": True}, {"_id": 0, "app_code": 1}
        ):
            canonical_apps.add(row["app_code"])

        if canonical_apps and legacy_apps != canonical_apps:
            diff_add = legacy_apps - canonical_apps
            diff_rem = canonical_apps - legacy_apps
            logger.warning(
                f"[drift] tenant={tid} legacy_only={sorted(diff_add)} canonical_only={sorted(diff_rem)}"
            )
            await db.platform_drift_log.insert_one(
                {
                    "tenant_id": tid,
                    "detected_at": datetime.now(timezone.utc),
                    "legacy_only": sorted(diff_add),
                    "canonical_only": sorted(diff_rem),
                }
            )
            drift_count += 1

    summary = {
        "tenants_scanned": tenants_scanned,
        "drift_tenants": drift_count,
        "ran_at": datetime.now(timezone.utc).isoformat(),
    }
    logger.info(f"[drift_reconcile] {summary}")
    return summary


async def run_drift_reconcile_periodically(db: AsyncIOMotorDatabase) -> None:
    """Long-running task; invoked from server startup if enabled."""
    import asyncio

    interval_hours = int(os.environ.get("PLATFORM_DRIFT_RECONCILE_HOURS", "24"))
    while True:
        try:
            await reconcile_drift(db)
        except Exception as e:
            logger.exception(f"drift_reconcile cycle failed: {e}")
        await asyncio.sleep(interval_hours * 3600)
