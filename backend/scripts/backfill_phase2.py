"""
Phase 2 Data Backfill — Tenant App Assignments + Super Admin Migration
======================================================================

Safe, idempotent, reversible. Writes ONLY to:
  - tenant_app_assignments
  - user_permission_assignments

NEVER touches:
  - tenants, tenant_modules, tenant_settings, plans
  - users, user_licenses, tenant_licenses, license_catalog
  - permission_sets, access_bundles, roles, permissions
  - user_permission_sets, user_access_bundles
  - app_registry, permission_catalog, permission_groups (Phase 1 seeded, read-only here)

Usage (from /app/backend):
    python -m scripts.backfill_phase2 --dry-run
    python -m scripts.backfill_phase2 --dry-run --tenant-id <tid>
    python -m scripts.backfill_phase2 --execute
    python -m scripts.backfill_phase2 --execute --tenant-id <tid>
    python -m scripts.backfill_phase2 --rollback
    python -m scripts.backfill_phase2 --rollback --tenant-id <tid>
    python -m scripts.backfill_phase2 --rollback --dry-run
    python -m scripts.backfill_phase2 --validate-only
    python -m scripts.backfill_phase2 --execute --users-only
    python -m scripts.backfill_phase2 --execute --tenants-only

Env guards:
    PLATFORM_BACKFILL_ENABLED=false   → block all --execute runs (safety latch)
"""
import argparse
import asyncio
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv("/app/backend/.env")

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase  # noqa: E402


# ─── Safety constants ─────────────────────────────────────────────────
WRITABLE_COLLECTIONS = {"tenant_app_assignments", "user_permission_assignments"}
CREATED_BY_TAG = "system:phase2_backfill"
SOURCE_TAG = "legacy_migration"
FALLBACK_PLAN_MODULES = None  # Decision: skip tenants with missing plan

# URL → app_code resolution for default-app detection.
# Built at runtime from app_registry (default_route + legacy_route), but we
# also maintain an explicit override map for the known legacy URL strings
# stored in tenant_settings.default_landing_page.
STATIC_URL_TO_APP = {
    "/crm-platform": "sales_console",
    "/sales-console": "sales_console",
    "/setup/docflow": "docflow",
    "/docflow": "docflow",
    "/setup/chatbot-manager": "chatbot",
    "/chatbot": "chatbot",
    "/flows": "flow_builder",
    "/flow-builder": "flow_builder",
    "/form-builder": "form_builder",
    "/surveys": "survey_builder",
    "/survey-builder": "survey_builder",
    "/task-manager": "task_manager",
    "/booking": "booking",
    "/files": "file_manager",
    "/field-service": "field_service",
    "/reports": "reporting",
    "/setup": None,  # not an app
}


# ─── Logging ──────────────────────────────────────────────────────────
def _setup_logging(log_path: Path, verbose: bool) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("backfill_phase2")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(log_path)
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


# ─── Pre-flight checks ────────────────────────────────────────────────
async def preflight(db: AsyncIOMotorDatabase, logger: logging.Logger, mode: str) -> dict:
    """Returns {'ok': True, 'group_id': str} or {'ok': False, 'error': str}."""
    ar = await db.app_registry.count_documents({})
    pc = await db.permission_catalog.count_documents({})
    grp = await db.permission_groups.find_one(
        {"system_key": "cluvik_super_admin", "is_system_group": True},
        {"_id": 0, "id": 1, "permission_codes": 1},
    )
    tenants = await db.tenants.count_documents({})

    logger.info(
        f"Preflight: app_registry={ar} permission_catalog={pc} "
        f"tenants={tenants} cluvik_super_admin_exists={bool(grp)}"
    )

    if ar < 20:
        return {"ok": False, "error": f"app_registry has only {ar} rows (expected ≥20). Run Phase 1 seeder first."}
    if pc < 29:
        return {"ok": False, "error": f"permission_catalog has only {pc} rows (expected ≥29). Run Phase 1 seeder first."}
    if not grp:
        return {"ok": False, "error": "permission_groups missing cluvik_super_admin. Run Phase 1 seeder first."}
    if tenants == 0 and mode == "execute":
        return {"ok": False, "error": "No tenants in DB. Nothing to backfill."}

    if mode == "execute":
        if os.environ.get("PLATFORM_BACKFILL_ENABLED", "true").lower() == "false":
            return {"ok": False, "error": "PLATFORM_BACKFILL_ENABLED=false — execution blocked by safety latch."}

    return {"ok": True, "group_id": grp["id"]}


# ─── Map loaders ──────────────────────────────────────────────────────
async def load_app_maps(db: AsyncIOMotorDatabase) -> tuple[dict, dict, dict]:
    """Returns (legacy_to_app, url_to_app, app_meta)."""
    legacy_to_app: dict[str, str] = {}
    url_to_app: dict[str, str | None] = dict(STATIC_URL_TO_APP)
    app_meta: dict[str, dict] = {}

    async for doc in db.app_registry.find({}, {"_id": 0}):
        code = doc["app_code"]
        app_meta[code] = doc
        for legacy in doc.get("legacy_module_codes", []) or []:
            legacy_to_app[legacy] = code
        # Prefer explicit static map; fall back to registry routes
        for route_field in ("default_route", "legacy_route"):
            route = doc.get(route_field)
            if route and route not in url_to_app:
                url_to_app[route] = code

    return legacy_to_app, url_to_app, app_meta


# ─── Default app resolver ─────────────────────────────────────────────
async def resolve_default_app(
    db: AsyncIOMotorDatabase,
    tenant_id: str,
    apps_for_tenant: dict,
    url_to_app: dict,
    app_meta: dict,
    logger: logging.Logger,
) -> str | None:
    settings = await db.tenant_settings.find_one({"tenant_id": tenant_id}, {"_id": 0, "default_landing_page": 1})
    url = (settings or {}).get("default_landing_page")
    if url:
        candidate = url_to_app.get(url)
        if candidate and candidate in apps_for_tenant and apps_for_tenant[candidate]["enabled"]:
            return candidate
        if candidate is None:
            logger.debug(f"[tenant={tenant_id}] default_landing_page={url} → no app mapping, using fallback")
        else:
            logger.debug(f"[tenant={tenant_id}] default_landing_page={url} → app '{candidate}' not enabled, using fallback")

    enabled_business = [
        (code, app_meta[code]["sort_order"])
        for code, data in apps_for_tenant.items()
        if data["enabled"]
        and app_meta[code].get("category") == "business_app"
        and app_meta[code].get("show_in_launcher")
    ]
    if enabled_business:
        enabled_business.sort(key=lambda x: x[1])
        return enabled_business[0][0]
    return None


# ─── Tenant processor ─────────────────────────────────────────────────
async def process_tenant(
    db: AsyncIOMotorDatabase,
    tenant: dict,
    legacy_to_app: dict,
    url_to_app: dict,
    app_meta: dict,
    dry_run: bool,
    logger: logging.Logger,
    stats: dict,
) -> None:
    tid = tenant["id"]
    tname = tenant.get("name") or tenant.get("tenant_name") or "?"

    # Plan lookup (skip if invalid per approved design)
    plan_code = tenant.get("plan")
    plan = None
    if plan_code:
        plan = await db.plans.find_one({"api_name": plan_code}, {"_id": 0, "enabled_modules": 1})
    if not plan:
        logger.warning(
            f"[tenant={tid} name={tname}] plan='{plan_code}' missing/invalid in plans collection — SKIPPED"
        )
        stats["tenants_skipped_missing_plan"] += 1
        return

    plan_modules = plan.get("enabled_modules", []) or []
    legacy_entitlements = tenant.get("module_entitlements", []) or []

    tm_rows: dict[str, dict] = {}
    async for row in db.tenant_modules.find({"tenant_id": tid}):
        mc = row.get("module_code")
        if not mc:
            continue
        # If duplicate, keep most recently updated
        if mc in tm_rows:
            existing_upd = tm_rows[mc].get("updated_at") or datetime.min.replace(tzinfo=timezone.utc)
            new_upd = row.get("updated_at") or datetime.min.replace(tzinfo=timezone.utc)
            if new_upd > existing_upd:
                tm_rows[mc] = row
        else:
            tm_rows[mc] = row

    all_legacy_codes = set(tm_rows.keys()) | set(legacy_entitlements) | set(plan_modules)

    apps_for_tenant: dict[str, dict] = {}
    unknown_codes: list[str] = []

    for legacy in all_legacy_codes:
        app_code = legacy_to_app.get(legacy)
        if not app_code:
            unknown_codes.append(legacy)
            continue

        tm = tm_rows.get(legacy)
        # Rule: if module_entitlements is non-empty AND this code is NOT in it,
        # treat as admin-disabled (matches legacy runtime logic + login).
        entitlements_whitelist_active = bool(legacy_entitlements)
        excluded_by_entitlements = (
            entitlements_whitelist_active and legacy not in legacy_entitlements
        )

        if tm is not None:
            enabled = bool(tm.get("is_enabled", True))
            start_at = tm.get("start_at")
            end_at = tm.get("end_at")
            source_basis = "tenant_modules"
        elif legacy in legacy_entitlements:
            enabled = True
            start_at = end_at = None
            source_basis = "module_entitlements"
        else:
            # Plan-derived only — honor entitlements whitelist
            enabled = not excluded_by_entitlements
            start_at = end_at = None
            source_basis = (
                "plan_derived_excluded_by_entitlements"
                if excluded_by_entitlements
                else "plan_derived"
            )

        # Admin-explicit disable = a tenant_modules row exists AND is_enabled=false.
        # This flag takes priority over any other source that would enable the app.
        admin_explicit_disable = (tm is not None and enabled is False)

        if app_code not in apps_for_tenant:
            apps_for_tenant[app_code] = {
                "enabled": enabled,
                "has_admin_disable": admin_explicit_disable,
                "start_at": start_at,
                "end_at": end_at,
                "legacy_sources": [legacy],
                "source_bases": [source_basis],
            }
        else:
            merged = apps_for_tenant[app_code]
            if admin_explicit_disable:
                # Admin-explicit disable always wins
                merged["enabled"] = False
                merged["has_admin_disable"] = True
            elif not merged["has_admin_disable"] and enabled:
                # Any non-disabled source that enables the app flips it on
                merged["enabled"] = True
            merged["legacy_sources"].append(legacy)
            merged["source_bases"].append(source_basis)
            if start_at and (not merged["start_at"] or start_at > merged["start_at"]):
                merged["start_at"] = start_at
            if end_at and (not merged["end_at"] or end_at < merged["end_at"]):
                merged["end_at"] = end_at

    if unknown_codes:
        logger.warning(
            f"[tenant={tid} name={tname}] unknown legacy codes skipped: {unknown_codes}"
        )
        stats["unknown_legacy_codes"].extend(unknown_codes)

    if not apps_for_tenant:
        logger.warning(f"[tenant={tid} name={tname}] ZERO apps resolved — flagged for review")
        stats["tenants_empty"] += 1
        return

    default_app = await resolve_default_app(
        db, tid, apps_for_tenant, url_to_app, app_meta, logger
    )

    # Upsert each
    created = updated = unchanged = 0
    skipped_manual = 0

    for app_code, data in apps_for_tenant.items():
        meta = app_meta[app_code]
        is_default = (app_code == default_app) and data["enabled"]

        new_doc_fields = {
            "tenant_id": tid,
            "app_code": app_code,
            "enabled": data["enabled"],
            "label_override": None,
            "icon_override": None,
            "sort_order": meta.get("sort_order", 100),
            "is_default_app": is_default,
            "visible_in_launcher": meta.get("show_in_launcher", True),
            "visible_in_app_manager": meta.get("show_in_app_manager", True),
            "settings": {},
            "start_at": data["start_at"],
            "end_at": data["end_at"],
            "source": SOURCE_TAG,
            "_legacy_sources": data["legacy_sources"],
            "_source_bases": data["source_bases"],
            "created_by": CREATED_BY_TAG,
            "updated_by": CREATED_BY_TAG,
            "updated_at": now_utc(),
        }

        # Respect manual overrides — never clobber
        existing = await db.tenant_app_assignments.find_one(
            {"tenant_id": tid, "app_code": app_code}, {"_id": 0}
        )
        if existing and existing.get("source") == "manual_override":
            logger.info(f"[tenant={tid}] app={app_code} SKIPPED (manual_override)")
            skipped_manual += 1
            continue

        if dry_run:
            if existing:
                # Detect change
                changed = any(
                    existing.get(k) != v
                    for k, v in new_doc_fields.items()
                    if k != "updated_at"
                )
                if changed:
                    updated += 1
                    logger.debug(f"[DRY] [tenant={tid}] app={app_code} WOULD UPDATE")
                else:
                    unchanged += 1
            else:
                created += 1
                logger.debug(f"[DRY] [tenant={tid}] app={app_code} WOULD CREATE (enabled={data['enabled']})")
        else:
            if existing:
                await db.tenant_app_assignments.update_one(
                    {"tenant_id": tid, "app_code": app_code},
                    {"$set": new_doc_fields},
                )
                changed = any(
                    existing.get(k) != v
                    for k, v in new_doc_fields.items()
                    if k != "updated_at"
                )
                if changed:
                    updated += 1
                else:
                    unchanged += 1
            else:
                new_doc_fields["id"] = str(uuid.uuid4())
                new_doc_fields["created_at"] = now_utc()
                await db.tenant_app_assignments.insert_one(new_doc_fields)
                created += 1

    # Enforce single-default invariant
    if not dry_run and default_app:
        await db.tenant_app_assignments.update_many(
            {"tenant_id": tid, "app_code": {"$ne": default_app}, "is_default_app": True},
            {"$set": {"is_default_app": False, "updated_at": now_utc()}},
        )

    logger.info(
        f"[tenant={tid} name={tname}] apps={len(apps_for_tenant)} "
        f"default={default_app or '—'} created={created} updated={updated} "
        f"unchanged={unchanged} manual_skipped={skipped_manual}"
    )
    stats["tenants_processed"] += 1
    stats["app_assignments_created"] += created
    stats["app_assignments_updated"] += updated
    stats["app_assignments_unchanged"] += unchanged
    stats["app_assignments_manual_skipped"] += skipped_manual


# ─── User processor ───────────────────────────────────────────────────
async def process_super_admin(
    db: AsyncIOMotorDatabase,
    user: dict,
    group_id: str,
    dry_run: bool,
    logger: logging.Logger,
    stats: dict,
) -> None:
    uid = user["id"]
    tid = user.get("tenant_id")
    email = user.get("email", "?")

    if not tid:
        logger.warning(f"[user={uid} email={email}] has no tenant_id — SKIPPED")
        stats["users_skipped_no_tenant"] += 1
        return

    filt = {
        "tenant_id": tid,
        "user_id": uid,
        "assignment_type": "permission_group",
        "assignment_ref_id": group_id,
    }

    existing = await db.user_permission_assignments.find_one(filt, {"_id": 0})

    set_fields = {
        "tenant_id": tid,
        "user_id": uid,
        "assignment_type": "permission_group",
        "assignment_ref_id": group_id,
        "permission_code": None,
        "status": "active",
        "source": SOURCE_TAG,
        "granted_by": CREATED_BY_TAG,
        "updated_at": now_utc(),
        "expires_at": None,
    }

    if dry_run:
        if existing:
            stats["user_assignments_unchanged"] += 1
            logger.debug(f"[DRY] [user={uid}] already has cluvik_super_admin")
        else:
            stats["user_assignments_created"] += 1
            logger.debug(f"[DRY] [user={uid} email={email}] WOULD CREATE cluvik_super_admin assignment")
        stats["users_processed"] += 1
        return

    if existing:
        await db.user_permission_assignments.update_one(filt, {"$set": set_fields})
        stats["user_assignments_unchanged"] += 1
    else:
        set_fields["id"] = str(uuid.uuid4())
        set_fields["created_at"] = now_utc()
        set_fields["granted_at"] = now_utc()
        await db.user_permission_assignments.insert_one(set_fields)
        stats["user_assignments_created"] += 1

    stats["users_processed"] += 1


# ─── Validation ───────────────────────────────────────────────────────
async def validate(
    db: AsyncIOMotorDatabase,
    group_id: str,
    logger: logging.Logger,
    tenant_id: str | None = None,
) -> list[str]:
    errors: list[str] = []

    # A. No tenant_app_assignments references unknown app_code
    known_apps = {d["app_code"] async for d in db.app_registry.find({}, {"_id": 0, "app_code": 1})}
    assignment_filter = {"tenant_id": tenant_id} if tenant_id else {}
    async for doc in db.tenant_app_assignments.find(
        assignment_filter, {"_id": 0, "tenant_id": 1, "app_code": 1}
    ):
        if doc["app_code"] not in known_apps:
            errors.append(
                f"tenant_app_assignments references unknown app_code='{doc['app_code']}' (tenant={doc['tenant_id']})"
            )

    # B. At most one is_default_app=true per tenant
    match = {"is_default_app": True}
    if tenant_id:
        match["tenant_id"] = tenant_id
    pipeline = [
        {"$match": match},
        {"$group": {"_id": "$tenant_id", "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 1}}},
    ]
    async for doc in db.tenant_app_assignments.aggregate(pipeline):
        errors.append(f"tenant={doc['_id']} has {doc['count']} is_default_app=true rows (must be 1)")

    # C. Every source value is known
    source_filter = {"source": {"$nin": [SOURCE_TAG, "manual_override", "plan", "dual_write"]}}
    if tenant_id:
        source_filter["tenant_id"] = tenant_id
    async for doc in db.tenant_app_assignments.find(
        source_filter, {"_id": 0, "tenant_id": 1, "app_code": 1, "source": 1}
    ):
        errors.append(f"tenant_app_assignments unknown source='{doc['source']}' tenant={doc['tenant_id']}")

    # D. Every is_super_admin=true AND is_admin_portal_user!=true user has assignment
    # If tenant_id is scoped, only check users in that tenant
    user_filter = {"is_super_admin": True, "is_admin_portal_user": {"$ne": True}}
    if tenant_id:
        user_filter["tenant_id"] = tenant_id
    missing_admins = 0
    async for user in db.users.find(
        user_filter, {"_id": 0, "id": 1, "tenant_id": 1, "email": 1}
    ):
        if not user.get("tenant_id"):
            continue
        exists = await db.user_permission_assignments.find_one(
            {
                "user_id": user["id"],
                "assignment_type": "permission_group",
                "assignment_ref_id": group_id,
            },
            {"_id": 0, "id": 1},
        )
        if not exists:
            errors.append(
                f"super_admin user={user['id']} email={user.get('email')} missing cluvik_super_admin assignment"
            )
            missing_admins += 1

    scope_note = f" (scope=tenant_id={tenant_id})" if tenant_id else ""
    logger.info(f"Validation: errors={len(errors)} missing_admins={missing_admins}{scope_note}")
    return errors


# ─── Rollback ─────────────────────────────────────────────────────────
async def rollback(
    db: AsyncIOMotorDatabase,
    tenant_id: str | None,
    users_only: bool,
    tenants_only: bool,
    dry_run: bool,
    logger: logging.Logger,
) -> dict:
    result = {"tenant_app_assignments_deleted": 0, "user_permission_assignments_deleted": 0}

    if not users_only:
        filt = {"source": SOURCE_TAG, "created_by": CREATED_BY_TAG}
        if tenant_id:
            filt["tenant_id"] = tenant_id
        count = await db.tenant_app_assignments.count_documents(filt)
        logger.info(f"[rollback] tenant_app_assignments match: {count}")
        if not dry_run:
            r = await db.tenant_app_assignments.delete_many(filt)
            result["tenant_app_assignments_deleted"] = r.deleted_count
            logger.info(f"[rollback] tenant_app_assignments deleted={r.deleted_count}")

    if not tenants_only:
        filt = {"source": SOURCE_TAG, "granted_by": CREATED_BY_TAG}
        if tenant_id:
            filt["tenant_id"] = tenant_id
        count = await db.user_permission_assignments.count_documents(filt)
        logger.info(f"[rollback] user_permission_assignments match: {count}")
        if not dry_run:
            r = await db.user_permission_assignments.delete_many(filt)
            result["user_permission_assignments_deleted"] = r.deleted_count
            logger.info(f"[rollback] user_permission_assignments deleted={r.deleted_count}")

    return result


# ─── Main ─────────────────────────────────────────────────────────────
def _init_stats() -> dict:
    return {
        "tenants_processed": 0,
        "tenants_skipped_missing_plan": 0,
        "tenants_empty": 0,
        "app_assignments_created": 0,
        "app_assignments_updated": 0,
        "app_assignments_unchanged": 0,
        "app_assignments_manual_skipped": 0,
        "users_processed": 0,
        "users_skipped_no_tenant": 0,
        "users_skipped_admin_portal": 0,
        "user_assignments_created": 0,
        "user_assignments_unchanged": 0,
        "unknown_legacy_codes": [],
    }


async def run(args: argparse.Namespace, logger: logging.Logger) -> int:
    mongo_url = os.environ.get("MONGO_URL")
    db_name = os.environ.get("DB_NAME")
    if not mongo_url or not db_name:
        logger.error("MONGO_URL and DB_NAME must be set")
        return 2

    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]

    mode = "rollback" if args.rollback else ("validate" if args.validate_only else ("dry_run" if args.dry_run else "execute"))

    # ROLLBACK path
    if args.rollback:
        result = await rollback(
            db, args.tenant_id, args.users_only, args.tenants_only, args.dry_run, logger
        )
        logger.info(f"=== ROLLBACK SUMMARY ===\n{json.dumps(result, indent=2, default=str)}")
        client.close()
        return 0

    # PREFLIGHT (needed for validate + dry_run + execute)
    pre = await preflight(db, logger, mode)
    if not pre["ok"]:
        logger.error(f"PREFLIGHT FAILED: {pre['error']}")
        client.close()
        return 3
    group_id = pre["group_id"]

    # VALIDATE-ONLY path
    if args.validate_only:
        errors = await validate(db, group_id, logger, tenant_id=args.tenant_id)
        if errors:
            logger.error(f"VALIDATION FAILED with {len(errors)} error(s):")
            for e in errors[:50]:
                logger.error(f"  - {e}")
            client.close()
            return 1
        logger.info("VALIDATION PASSED")
        client.close()
        return 0

    # DRY-RUN or EXECUTE
    legacy_to_app, url_to_app, app_meta = await load_app_maps(db)
    logger.info(
        f"Loaded maps: legacy_to_app={len(legacy_to_app)} url_to_app={len(url_to_app)} "
        f"app_meta={len(app_meta)}"
    )

    stats = _init_stats()
    t0 = datetime.now()

    # TENANTS
    if not args.users_only:
        tenant_filter = {"id": args.tenant_id} if args.tenant_id else {}
        count = await db.tenants.count_documents(tenant_filter)
        logger.info(f"Processing {count} tenant(s)...")
        async for tenant in db.tenants.find(tenant_filter, {"_id": 0}):
            try:
                await process_tenant(
                    db, tenant, legacy_to_app, url_to_app, app_meta,
                    args.dry_run, logger, stats,
                )
            except Exception as e:
                logger.exception(f"[tenant={tenant.get('id')}] FAILED: {e}")

    # USERS
    if not args.tenants_only:
        user_filter = {"is_super_admin": True}
        if args.tenant_id:
            user_filter["tenant_id"] = args.tenant_id
        count = await db.users.count_documents(user_filter)
        logger.info(f"Processing {count} super_admin user(s)...")
        async for user in db.users.find(user_filter, {"_id": 0}):
            if user.get("is_admin_portal_user"):
                stats["users_skipped_admin_portal"] += 1
                logger.debug(f"[user={user.get('id')}] is_admin_portal_user=true — SKIPPED")
                continue
            try:
                await process_super_admin(db, user, group_id, args.dry_run, logger, stats)
            except Exception as e:
                logger.exception(f"[user={user.get('id')}] FAILED: {e}")

    stats["duration_seconds"] = (datetime.now() - t0).total_seconds()
    stats["mode"] = mode
    stats["unknown_legacy_codes"] = sorted(set(stats["unknown_legacy_codes"]))

    logger.info(f"=== {mode.upper()} SUMMARY ===\n{json.dumps(stats, indent=2, default=str)}")

    # Auto-validate after execute
    if mode == "execute":
        errors = await validate(db, group_id, logger)
        if errors:
            logger.error(f"POST-EXECUTE VALIDATION FAILED ({len(errors)} error(s)):")
            for e in errors[:50]:
                logger.error(f"  - {e}")
            client.close()
            return 1
        logger.info("POST-EXECUTE VALIDATION PASSED")

    client.close()
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Phase 2 Backfill — Tenant App Assignments + Super Admin Migration")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="Simulate; no writes")
    g.add_argument("--execute", action="store_true", help="Perform writes")
    g.add_argument("--rollback", action="store_true", help="Delete rows created by this backfill")
    g.add_argument("--validate-only", action="store_true", help="Run validation checks only")
    p.add_argument("--tenant-id", default=None, help="Scope to a single tenant")
    p.add_argument("--users-only", action="store_true", help="Skip tenant app assignment processing")
    p.add_argument("--tenants-only", action="store_true", help="Skip super admin processing")
    p.add_argument("--verbose", action="store_true", help="Debug-level logs")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = Path(f"/app/backend/scripts/backfill_phase2_{ts}.log")
    logger = _setup_logging(log_path, args.verbose)
    logger.info(f"Log file: {log_path}")
    return asyncio.run(run(args, logger))


if __name__ == "__main__":
    sys.exit(main())
