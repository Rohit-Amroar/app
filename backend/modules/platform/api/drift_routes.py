"""
Platform Drift Dashboard API — Phase 3 observability.

Admin-only endpoints that surface `platform_drift_log` entries in a
flattened, filterable shape for the admin portal.

Also exposes a manual "reconcile now" trigger so admins can refresh drift
state on demand instead of waiting for the 24h scheduled run.
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query

from modules.admin.api.admin_routes import require_admin_auth
from modules.platform.scheduled.drift_reconcile_job import reconcile_drift

logger = logging.getLogger(__name__)
router = APIRouter()


def _flatten_doc(doc: dict, tenant_name: str | None) -> list[dict]:
    out = []
    for app_code in doc.get("legacy_only") or []:
        out.append({
            "tenant_id": doc.get("tenant_id"),
            "tenant_name": tenant_name,
            "app_code": app_code,
            "drift_type": "legacy_only",
            "detected_at": doc.get("detected_at"),
        })
    for app_code in doc.get("canonical_only") or []:
        out.append({
            "tenant_id": doc.get("tenant_id"),
            "tenant_name": tenant_name,
            "app_code": app_code,
            "drift_type": "canonical_only",
            "detected_at": doc.get("detected_at"),
        })
    return out


@router.get("/platform-drift/summary")
async def drift_summary(_: dict = Depends(require_admin_auth)):
    from server import db  # late import

    # Latest doc per tenant (drift log grows over time; we want most-recent run)
    pipeline = [
        {"$sort": {"detected_at": -1}},
        {"$group": {
            "_id": "$tenant_id",
            "detected_at": {"$first": "$detected_at"},
            "legacy_only": {"$first": "$legacy_only"},
            "canonical_only": {"$first": "$canonical_only"},
        }},
    ]
    total_rows = 0
    tenants_affected = 0
    top_apps: dict[str, int] = {}
    latest_run = None
    async for doc in db.platform_drift_log.aggregate(pipeline):
        la = doc.get("legacy_only") or []
        ca = doc.get("canonical_only") or []
        if la or ca:
            tenants_affected += 1
        total_rows += len(la) + len(ca)
        for a in la + ca:
            top_apps[a] = top_apps.get(a, 0) + 1
        if latest_run is None or (doc.get("detected_at") and doc["detected_at"] > latest_run):
            latest_run = doc.get("detected_at")

    top_sorted = sorted(top_apps.items(), key=lambda kv: -kv[1])[:10]
    return {
        "total_drift_rows": total_rows,
        "tenants_affected": tenants_affected,
        "top_apps": [{"app_code": a, "count": c} for a, c in top_sorted],
        "latest_run_at": latest_run,
    }


@router.get("/platform-drift")
async def list_drift(
    tenant_id: str | None = Query(None),
    app_code: str | None = Query(None),
    drift_type: str | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    _: dict = Depends(require_admin_auth),
):
    from server import db  # late import

    # Latest row per tenant (most recent reconcile cycle)
    match = {}
    if tenant_id:
        match["tenant_id"] = tenant_id
    pipeline = [
        {"$sort": {"detected_at": -1}},
        {"$group": {
            "_id": "$tenant_id",
            "tenant_id": {"$first": "$tenant_id"},
            "detected_at": {"$first": "$detected_at"},
            "legacy_only": {"$first": "$legacy_only"},
            "canonical_only": {"$first": "$canonical_only"},
        }},
    ]
    if match:
        pipeline.insert(0, {"$match": match})

    # Load tenant names in one go
    tenant_ids = set()
    docs_cache = []
    async for doc in db.platform_drift_log.aggregate(pipeline):
        tenant_ids.add(doc.get("tenant_id"))
        docs_cache.append(doc)

    tenant_name_map = {}
    if tenant_ids:
        async for t in db.tenants.find(
            {"id": {"$in": list(tenant_ids)}},
            {"_id": 0, "id": 1, "name": 1, "tenant_name": 1},
        ):
            tenant_name_map[t["id"]] = t.get("name") or t.get("tenant_name")

    rows = []
    for doc in docs_cache:
        for flat in _flatten_doc(doc, tenant_name_map.get(doc.get("tenant_id"))):
            if app_code and flat["app_code"] != app_code:
                continue
            if drift_type and flat["drift_type"] != drift_type:
                continue
            rows.append(flat)

    rows.sort(key=lambda r: r.get("detected_at") or "", reverse=True)
    return {"rows": rows[:limit], "total": len(rows)}


@router.post("/platform-drift/reconcile-now")
async def reconcile_now(_: dict = Depends(require_admin_auth)):
    """
    Trigger an immediate drift reconcile cycle (bypasses the 24h schedule).
    Runs in the background; returns 202 immediately. Poll /summary for results.
    """
    from server import db  # late import
    import asyncio

    async def _run():
        try:
            await reconcile_drift(db)
        except Exception as e:
            logger.exception(f"reconcile_now background failed: {e}")

    asyncio.create_task(_run())
    return {"ok": True, "status": "reconcile_started_in_background"}



@router.get("/platform-enforcement-status")
async def get_enforcement_status(_: dict = Depends(require_admin_auth)):
    """
    Admin-only readout of the current Phase 5 enforcement scope.

    Phase 5 canary: returns whichever tenants have strict denies active.
    Phase 5 cutover: returns global=True with all tenants in scope.
    Phase 3/4: returns scope='off' (current default).

    Use this endpoint after every env change to verify what's active without
    inspecting pod env vars.
    """
    from shared.services.authorization_service import _enforcement_status
    from server import db  # late import

    status = _enforcement_status()

    # Hydrate canary tenant ids with names for readability.
    enriched_canary = []
    if status.get("canary_tenant_ids"):
        async for t in db.tenants.find(
            {"id": {"$in": status["canary_tenant_ids"]}},
            {"_id": 0, "id": 1, "name": 1, "tenant_name": 1, "plan": 1, "status": 1},
        ):
            enriched_canary.append({
                "tenant_id": t.get("id"),
                "name": t.get("name") or t.get("tenant_name"),
                "plan": t.get("plan"),
                "status": t.get("status"),
            })
    status["canary_tenants"] = enriched_canary
    return status
