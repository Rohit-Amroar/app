# Phase 5 Canary — Rollback Runbook

## Two independent flags

The Phase 5 architecture uses **two orthogonal flags** so each stage of the
rollout can be toggled without affecting the others:

| Flag | Purpose | Scope |
|---|---|---|
| `PLATFORM_ACCESS_ENFORCEMENT_TENANTS` | Which tenants get **strict denies** (no Tier-3 legacy fallback). | Tenant-level canary list. |
| `PLATFORM_ACCESS_ENFORCEMENT_ENABLED` | Global cutover — every tenant gets strict denies. Overrides the canary list. | Global. |
| `PLATFORM_APP_GATES_ENABLED` | Which **app-router groups** have the `require_app_access_dep` actually applied. CSV of `app_code`s. | Stage-level. |

### Concrete examples

```bash
# Pure observation (Phase 3 default) — no enforcement, no gates active
# (no env vars set)

# Canary observation only — strict denies enabled for one tenant, but no
# router-level gate code path is run yet
PLATFORM_ACCESS_ENFORCEMENT_TENANTS=29f1108a-...

# Stage 1 (DocFlow only) — DocFlow router-level gate active globally,
# but only the canary tenant gets strict denies
PLATFORM_ACCESS_ENFORCEMENT_TENANTS=29f1108a-...
PLATFORM_APP_GATES_ENABLED=docflow

# Stage 1 + 2 (DocFlow + Sales Console)
PLATFORM_APP_GATES_ENABLED=docflow,sales_console

# Phase 5 final cutover — global enforcement on all gated apps
PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true
PLATFORM_APP_GATES_ENABLED=docflow,sales_console,chatbot,...
```

## Current state
- Canary scope: **1 tenant** (`PLATFORM_ACCESS_ENFORCEMENT_TENANTS`)
  - `29f1108a-efea-4785-b227-cab900b52624` (Demo Corp, free plan, ACTIVE)
- App router-level gates: **all 13 active apps** (`PLATFORM_APP_GATES_ENABLED=docflow,sales_console,chatbot,form_builder,flow_builder,schema_builder,survey_builder,import_builder,field_service,file_manager,booking,connections,email_templates,task_manager,app_manager`)
  - **DocFlow gated routers** (12): template, template_enhanced, document, trigger, docflow_crm,
    generate_links, salesforce, cluebot, cluebot_lifecycle, package, package_template, email_template
  - **DocFlow public (untouched)**: package_public, package_public_link, package_public_api, template_public
  - **Sales Console gated routers** (8 + leads): platform, activity, file, layout, crm_config,
    workspace, console, crm_records, leads
  - **Sales Console explicit public bypass**: `/web-to-lead/`
  - **Chatbot gated routers** (4): chatbots, conversations, knowledge, knowledge_enhanced
  - **Chatbot explicit public bypass**: `/chat$` (widget chat endpoint)
  - **Form Builder gated**: form_builder_router with bypass `/submit$`, `/submit-with-crm$`
  - **Flow Builder gated**: flows_router (no public)
  - **Schema Builder gated**: 5 schema routers (objects, fields, relationships, metadata, visualization)
  - **Survey Builder gated**: survey_v2_router with bypass `POST:/responses$` (method-aware)
  - **Import Builder gated**: object_import_router (no public)
  - **Field Service gated**: field_service_router (mounted at `/api`, no public)
  - **File Manager gated** (3 routers): file, setup, admin — implicit `/public/` covers `/api/files/public/{token}`
  - **Booking gated**: booking_router — implicit `/public/` covers all 3 booking public routes
  - **Connections gated**: connection_router with bypass `/callback$` (Salesforce OAuth redirect)
  - **Email Templates gated**: email_templates_router (no public)
  - **Task Manager gated** (6 routers): task_manager, integrations, governance, recurring_tasks,
    reports, custom_dashboards — bypass `/webhook/` for GitHub webhook
  - **App Manager gated**: app_manager_router (no public)
  - **Implicit `/public/` substring + `/public$` suffix bypass** applies to all
  - **NOT gated**:
    - `lightning_router` — no `app_registry` entry yet (TODO: add `lightning_builder` registry entry, then gate)
    - `clu_bot_router` — no `app_registry` entry (separate AI CRM Assistant)
    - `admin_integration_router` — admin-only via `require_admin_auth`, separate auth model
    - `formula_router` — cross-cutting (CRM + custom objects), no clean app mapping
    - `ai_features` — registry entry exists but no actual module/router
    - `reporting`, `export_builder` — registry entries exist but no actual module/router
- Global enforcement: **OFF**

## Pattern syntax for `extra_public_patterns`

| Pattern | Match | Example |
|---|---|---|
| `"foo"` | substring | `/api/foo/bar` |
| `"foo$"` | endsWith | `/api/x/foo` (not `/api/foo/x`) |
| `"^/api/foo"` | startsWith | `/api/foo/anything` |
| `"POST:/foo$"` | method + suffix | only `POST` requests ending in `/foo` |
| `"GET:/foo"` | method + substring | only `GET` requests containing `/foo` |

## Test users for stage validation
- Admin (super-admin, bypasses strict denies): `admin@democorp.com / DemoPass123!`
- **Non-admin (validates strict denies)**: `employee@democorp.com / Employee123!`

## Verify scope at any time
```bash
curl -s "$REACT_APP_BACKEND_URL/api/admin/platform-enforcement-status" \
  -H "Authorization: Bearer <admin_token>" | python3 -m json.tool
```

## Rollback options

### Option 1: Disable a stage (keep canary observation)
```bash
sed -i 's|^PLATFORM_APP_GATES_ENABLED=.*|PLATFORM_APP_GATES_ENABLED=|' /app/backend/.env
sudo supervisorctl restart backend
# → no router-level gate runs; only the silent-shadow `_enforcement_status` snapshot remains
```

### Option 2: Disable canary entirely
```bash
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_TENANTS=/d' /app/backend/.env
sudo supervisorctl restart backend
# → scope becomes "off"; gates that were ON keep running, but never strict-deny
#   (Tier-3 legacy fallback re-enabled for everyone)
```

### Option 3: Full rollback (back to Phase 3 default)
```bash
sed -i '/^PLATFORM_APP_GATES_ENABLED=/d' /app/backend/.env
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_TENANTS=/d' /app/backend/.env
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_ENABLED=/d' /app/backend/.env
sudo supervisorctl restart backend
```

## Add another canary tenant
```bash
# CSV append in /app/backend/.env
PLATFORM_ACCESS_ENFORCEMENT_TENANTS=29f1108a-...,<new_tenant_id>
sudo supervisorctl restart backend
```

## Add a new stage (e.g., Stage 2 — Sales Console)
1. Apply `dependencies=[Depends(require_app_access_dep("sales_console"))]`
   to the relevant routers in `server.py`.
2. Append `sales_console` to `PLATFORM_APP_GATES_ENABLED`.
3. Restart backend.

## Global cutover (Phase 5 final)
1. `echo "PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true" >> /app/backend/.env`
2. `sudo supervisorctl restart backend`
3. Verify: `scope` becomes `global`. The canary list is then ignored (global wins).

## Observability
- Backend log on every authz decision (decorator path):
  `[AUTHZ] app=<app_code> user=<id> tenant=<id> allowed=<bool> tier=<canonical|legacy_fallback> reason=<reason_code>`
- Backend log on every router-level dep decision:
  `[AUTHZ:dep] app=<app_code> path=<url> user=<id> tenant=<id> allowed=<bool> tier=<t> reason=<r>`
- Audit log of all denied attempts on `/api/admin/setup`: collection
  `admin_setup_audit` (180-day TTL).
- Drift dashboard remains at `/admin/platform-drift`.

## Reason codes (when denied under canary/global)
| Reason | Meaning |
|---|---|
| `tenant_inactive` | Tenant suspended/terminated/deleted |
| `tenant_not_found` | Hard error (ID unknown) |
| `canonical_admin_disabled` | Tenant explicitly disabled the app |
| `no_canonical_access_strict_mode` | No canonical entitlement; legacy fallback skipped due to enforcement |
| `no_access` | Catch-all (legacy path also denied — only seen with enforcement OFF) |
