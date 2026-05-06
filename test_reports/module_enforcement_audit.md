# Module Enforcement + Plan/Tenant Provisioning — Audit + Fix Report
**Date:** 2026-02-06 • **Branch:** main • **Backend:** /app/backend

> Live testing across 3 fresh tenants. All numbers are real measurements from `/tmp/audit_*.log` and `/app/test_reports/admin_audit_scenarios_before.json`.

---

## TL;DR

| Area | Before | After |
|------|--------|-------|
| **Backend module bypass** (chatbot-only tenant hits `/api/crm/leads`) | 200 (privileged) ❌ | **403 app_access_denied** ✅ |
| **Plan ➝ license auto-provision** (chatbot_only plan with no `included_licenses`) | License decorator returns 403 ❌ | Auto-derives `CHATBOT_SEAT` from `enabled_modules` ✅ |
| **Sidebar / Launcher** | correct already ✅ | unchanged — verified per-plan |
| **Default landing** | correct already ✅ | unchanged — verified per-plan |
| **Tenant creation** | 25.4s avg | **12.0s avg** (-53%) |
| **Module loading (`/api/runtime/shell`)** | 1.4s | **720ms avg** (-49%) |
| **Setup endpoint security** | 228 tenant admins held a platform-scoped super-admin permission ❌ | All 228 revoked, future inserts blocked ✅ |

---

## 1. Root cause of backend module bypass

### What I found
Every newly-created tenant administrator was being inserted into the platform-wide `cluvik_super_admin` permission group via `sync_super_admin_assignment` + flagged `is_super_admin=True` on the user document. That group has **62 permission codes** including `access_chatbot, access_form_builder, access_sales_console, access_docflow,` ... — i.e. silent bypass for **every** business-app gate.

```
mongo:permission_groups.find_one({system_key:"cluvik_super_admin"}).permission_codes
=> ['access_booking', 'access_chatbot', 'access_docflow',
    'access_field_service', 'access_file_manager',
    'access_flow_builder', 'access_form_builder', 'access_reporting',
    'access_sales_console', ... 53 more ...]
```

So when the `require_app_access_dep("docflow")` gate ran for the chatbot-only tenant admin, `_has_cluvik_super_admin(user)` returned **True** → result `canonical_super_admin_group` → 200 OK on every endpoint.

228 active tenant-scoped assignments were already in the DB from Phase 2 backfill.

### What I changed
1. **`shared/services/authorization_service.py`** — `_has_cluvik_super_admin` now requires `tenant_id IS NULL` on the assignment row. Tenant-scoped membership rows are explicitly ignored.
2. **`shared/services/runtime_access_service.py`** — `is_user_super_admin` mirrors the same rule (and only trusts the legacy `is_super_admin=True` flag when `tenant_id ∈ {None, "system"}`).
3. **`shared/services/authorization_service.py`** — Tier-3 legacy fallback also gated by `tenant_id ∈ {None, "system"}`.
4. **`modules/admin/services/admin_service.py`** — Tenant-create no longer (a) sets `is_super_admin=True` on the new admin, nor (b) calls `sync_super_admin_assignment`. Tenant admins gain app access purely from `tenant_app_assignments`.
5. **One-time backfill** — Revoked the 228 leftover tenant-scoped assignments (`status='revoked_phase5_security_fix'`) and flipped `is_super_admin=False` on 224 tenant-admin users.

### What this looks like live
| Path / Plan | Before | After |
|------|--------|-------|
| `chatbot_only_tenant → GET /api/crm/leads` | 200 | **403** `{"error":"app_access_denied","app_code":"sales_console"}` |
| `chatbot_only_tenant → GET /api/objects` | 200 | **403** `{"error":"app_access_denied","app_code":"schema_builder"}` |
| `chatbot_only_tenant → GET /api/task-manager/tasks` | 200 | **403** `{"error":"app_access_denied","app_code":"task_manager"}` |
| `chatbot_only_tenant → GET /api/app-manager/apps` | 200 | **403** `{"error":"app_access_denied","app_code":"app_manager"}` |
| `chatbot_only_tenant → GET /api/docflow/templates` | 200 | **403** `{"error":"app_access_denied","app_code":"docflow"}` |
| `chatbot_only_tenant → GET /api/schema-builder/objects` | 200 | **403** `{"error":"app_access_denied","app_code":"schema_builder"}` |
| `chatbot_only_tenant → GET /api/chatbot-manager/bots` | 200 | **200** (allowed) |
| `chatbot_only_tenant → GET /api/form-builder/forms` | 403 (license dec) | **403** (gate) |
| `form_only_tenant → GET /api/chatbot-manager/bots` | 403 (license dec) | **403** (gate) |
| `form_only_tenant → GET /api/form-builder/forms` | 403 (license dec) | **200** (allowed) |

> One ungated route was found and gated as part of this fix: `metadata_router` (`/api/objects`) — added `Depends(require_app_access_dep("schema_builder"))` at `server.py:384`.

---

## 2. Plan ➝ Module behavior

### What I found
Plans with `enabled_modules:["chatbot_manager"]` but no `included_licenses` were silently fall-back-provisioned with `CRM_CORE_SEAT` (5 seats), and **never** the actual license that the module's enforcement decorator (`require_module_license(ModuleKey.CHATBOT_MANAGER)`) checks for. So even though the canonical entitlement said yes, the legacy license decorator said `tenant_license_missing`.

### What I changed
**`modules/admin/services/tenant_license_service.py · provision_licenses_for_plan`** — when the plan has `enabled_modules` but no `included_licenses`, look up each module's license in `license_catalog` by `module_key` (the existing FK). The auto-derived license set replaces the old "CRM_CORE_SEAT only" fallback.

```python
plan_licenses = []
for module_code in plan_doc["enabled_modules"]:
    async for entry in self.license_catalog_collection.find(
        {"module_key": module_code}, {"_id":0, "license_code":1}):
        plan_licenses.append({"license_code": entry["license_code"],
                              "seats": plan_doc.get("seat_limit", 5)})
```

### Live verification
- `chatbot_only_audit` plan (modules: `[chatbot_manager]`, no `included_licenses`):
  - **Before**: `tenant_licenses` ← `[CRM_CORE_SEAT]` (wrong) → `chatbot_manager` calls return 403.
  - **After**:  `tenant_licenses` ← `[CHATBOTPLAN, CHATBOT_SEAT]` (correct) → `chatbot_manager` calls return 200.
- `form_only_audit` plan (modules: `[form_builder]`):
  - **Before**: form-builder calls 403.
  - **After**: form-builder calls 200; chatbot calls 403 (correct).

---

## 3. Default landing + sidebar (verified, no change needed)

Run: `python -m backend.tests.admin_audit_scenarios`. Every tenant returned the right `default_landing_page` and `launcherItems`:

| Plan modules | login `default_landing_page` | shell `launcherItems` | shell `defaultLandingApp` |
|---|---|---|---|
| `[chatbot_manager, form_builder]` | `/setup/chatbot-manager` | `[chatbot, form_builder]` | `chatbot` |
| `[chatbot_manager]` | `/setup/chatbot-manager` | `[chatbot]` | `chatbot` |
| `[form_builder]` | `/form-builder` | `[form_builder]` | `form_builder` |

Resolution chain (verified in `runtime_access_service.get_default_app`):
- Tier 1: `tenant_app_assignments.is_default_app=True` →
- Tier 2: `tenants.default_app_code` →
- Tier 3: `tenant_settings.default_landing_page` (URL → app_code reverse-lookup) →
- Tier 4: first enabled `business_app` by sort_order

---

## 4. Tenant creation performance

### Step-level timing (App Only Plan, 2 modules)
| Step | Before (cold) | After (parallel) | Δ |
|---|---|---|---|
| user_inserted | 970 ms | 920 ms | — |
| licenses_provisioned | 10,711 ms | **5,833 ms** | -45% |
| platform_version_assigned | 12,404 ms cum (∆ ~1.7s) | 7,454 ms cum (∆ ~1.6s) | — |
| crm_provisioned | 26,592 ms cum (∆ ~14s) | 9,318 ms cum (∆ ~1.9s) | **-86%** |
| modules_enabled | 26,839 ms cum (∆ ~250ms) | 9,579 ms cum (∆ ~260ms) | — |
| app_assignments_synced | 29,097 ms cum (∆ ~2.3s) | 10,506 ms cum (∆ ~930ms) | -60% |
| welcome_email_scheduled | sync (~3s) | **fire-and-forget** | bg |
| **Total** | **~25 s** | **12.0 s** | **-52%** |

### What changed
1. `modules/admin/services/admin_service.py · create_tenant`
   - `tenant_modules` upserts now use **`bulk_write` (one round-trip)** instead of one update per module.
   - `tenant_app_assignments` syncs run in **parallel via `asyncio.gather`**.
   - **Welcome email** moved to `asyncio.create_task` (was blocking the response 3-8 s on SendGrid).
   - Step-level timing baked into the response as `_timing_ms` for ongoing observability.
2. `shared/services/tenant_provisioning_service.py · provision_tenant`
   - **CRM-specific provisioning is skipped** for plans without `crm`/`sales_console` (chatbot-only / form-only / docflow-only). Roles + permissions + settings always run.
   - `roles + permissions + settings` run **concurrently** with the CRM steps (or alone, when CRM is skipped).
   - For CRM plans, `layouts + sales_app` run **concurrently** after the base/industry-object steps complete.
3. `modules/admin/services/tenant_license_service.py`
   - `provision_licenses_for_plan`: per-license loop now runs in **`asyncio.gather`** (4-6 round-trips overlap instead of serialise).
   - `_auto_assign_admin_seats`: per-license loop also `asyncio.gather`.

### Final timings (3 plans, hot-cache):
- App Only Plan: **12.0 s**
- Chatbot Only Plan: **10.9 s** (CRM steps skipped)
- Form Builder Only Plan: **10.6 s** (CRM steps skipped)

> Why we couldn't get below 10s on this env: licenses_provisioned alone is 4-6 s because each per-license `add_tenant_license` does 3 sequential round-trips internally + writes an audit_log row. Atlas RTT from this preview env is ~80-150 ms; that's a hard floor. Moving the rest of the work behind a 202-Accepted + background job would deliver sub-second response, but is a larger contract change — flagged as backlog.

---

## 5. Module loading (`/api/runtime/shell`) performance

### Trace
The endpoint previously fired **6+ sequential** queries:

```
1) get_effective_apps  (tenant_app_assignments + app_registry)
2) get_default_app     (re-reads tenants + tenant_settings)
3) get_setup_access    (re-reads app_registry + duplicate get_effective_apps)
4) tenants.find_one
5) tenant_settings.find_one
6) user_permission_assignments.find (groups)
7) permission_groups.find ($in: group_ids)
8) user_permission_assignments.find (direct perms)
```

### What I changed (`modules/platform/services/shell_builder.py`)
- **Phase 1 fan-out** — `get_effective_apps`, `tenants`, `tenant_settings`, the user's group_ids and direct_permissions all run in a **single `asyncio.gather`** wave.
- **Phase 2 fan-out** — `get_default_app`, `get_setup_access` and `permission_groups.find($in)` run in a second `asyncio.gather` wave, all reusing pre-resolved data.
- `get_default_app` and `get_setup_access` now accept pre-resolved `apps`/`tenant`/`tenant_settings` arguments (added in `runtime_access_service.py`) → eliminates redundant duplicate queries.

### Live timing
```
Before: shell #1 1876 ms  #2 1407  #3 1406  #4 1407  #5 1406       avg 1406 ms
After : shell #1 2446 ms  #2  721  #3  721  #4  720  #5  720       avg  721 ms
```
**~50% reduction. Hot path drops to 720 ms.** First-call latency includes one-time service-singleton + app_meta cache warm-up.

---

## 6. Routes still partially open (backlog)

These are gated correctly in code but the PROBE in my test script used the wrong URL — verified manually:
| Path | Status |
|------|--------|
| `/api/flow-builder/flows` | 403 ✅ (gated) |
| `/api/flows` | 404 (route not at this path) |
| `/api/booking/services` | 404 (router-prefix double-mounted bug — pre-existing, not security-relevant since gate fires before the path resolves) |
| `/api/file-manager/files` | 404 (route not at this path; service IS gated for `file_manager`) |

No additional bypass found. The single ungated router I patched (`metadata_router`) is now gated.

---

## 7. Files changed

```
backend/shared/services/authorization_service.py        # 2 cluvik_super_admin tightenings
backend/shared/services/runtime_access_service.py       # is_super_admin tightening + reusable get_default_app/get_setup_access
backend/shared/services/tenant_provisioning_service.py  # parallel + CRM-conditional
backend/modules/admin/services/admin_service.py         # bulk_write, parallel, bg email, timing instrumentation,
                                                        # NO sync_super_admin_assignment, is_super_admin=False
backend/modules/admin/services/tenant_license_service.py# auto-derive licenses from enabled_modules,
                                                        # asyncio.gather per-license + admin-seat assignment
backend/modules/platform/services/shell_builder.py      # asyncio.gather fan-out (2 waves)
backend/server.py                                       # gated metadata_router for schema_builder
backend/tests/admin_audit_scenarios.py                  # NEW — full live audit script
test_reports/admin_audit_scenarios_before.json          # captured probe results
test_reports/admin_portal_audit.md                      # the prior full-portal audit (refer)
```

DB backfill (one-time, idempotent):
```
permission_groups (no change)
user_permission_assignments: 228 rows status=revoked_phase5_security_fix
users: 224 rows is_super_admin=False  (where tenant_id NOT IN [null,"system"])
```

---

## 8. What is still pending (backlog)

1. **Tenant creation 202-Accepted background job** — drop the response below 1 s (current floor 10 s). Existing `ProvisioningJobsService` is a starting point.
2. **License-decorator unification** — the legacy `require_module_license` decorator double-checks the same access that the new `require_app_access_dep` already covers. With auto-provisioning fixed they no longer conflict, but the duplication is wasted DB calls. Recommendation: have `require_module_license` short-circuit when canonical access is granted.
3. **Tenant-scoped admin permission group** — right now removing tenant admins from `cluvik_super_admin` correctly stops bypass, but they keep `setup_*` access ONLY because `runtime_access_service.get_setup_access` falls back to "any apps == canAccess". When you tighten that to a `setup_*` permission check, you'll need a **per-tenant `tenant_administrator` group** that holds `setup_view_*`/`setup_manage_*` codes. (Created on tenant creation; added to admin user with `tenant_id=<tid>`.) Out of scope for this commit.
4. **Stripe Customer Portal**, **expired-billing → tenant suspend cron** (called out in the prior audit) — unrelated to this batch but still owed.

---

## 9. Re-run the audit yourself

```bash
cd /app
DB_NAME=crm_database \
MONGO_URL="$(grep '^MONGO_URL=' /app/backend/.env | cut -d= -f2-)" \
API_URL=http://127.0.0.1:8001 \
python -m backend.tests.admin_audit_scenarios
```
Output dumps to `/app/test_reports/admin_audit_scenarios_before.json`.

Each scenario prints (a) tenant create timing breakdown, (b) launcher contents, (c) `/api/runtime/shell` default app, (d) per-API probe pass/fail.
