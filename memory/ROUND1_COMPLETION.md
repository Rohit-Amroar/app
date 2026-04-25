# Round 1 Completion — Workstreams A + C

**Date**: Feb 26, 2026
**Status**: ✅ A + C COMPLETE — Workstream B (legacy cleanup) PAUSED per user decision.

---

## Workstream A — Tenant-Isolation Audit Fixes (P1)

### Outcome
- **31 query-param endpoints** across 7 files migrated from
  `tenant_id: str = Query(...)` → `tenant_id: str = Depends(get_authoritative_tenant_id)`.
- Cross-tenant attacks now blocked at the dependency layer with `403 Tenant scope mismatch`.
- Decision 4 honored: even Cluvik super-admins are blocked from silent
  cross-tenant access on the strict helper.

### New helper module
`/app/backend/shared/services/tenant_scope.py`
- `get_authoritative_tenant_id` — strict (default for business routes).
  Mismatched override → 403 (no super-admin escape).
- `get_admin_authoritative_tenant_id` — relaxed (admin tooling only).
  Allows override only if caller `is_super_admin=True`; logged.

### Audit script
`/app/backend/scripts/audit_tenant_id_trust.py`
- Scans `modules/**` and `shared/services/**` for `tenant_id` Query/Body/Form
  patterns; writes `/app/test_reports/tenant_id_audit.json`.
- Pre-Round-1: 37 hits / 10 files.
- Post-Round-1: 6 hits / 3 files (all intentional / out-of-scope, see below).

### Migrated files (Round 1)

| File | Endpoints |
|---|---|
| `modules/crm_platform/api/platform_routes.py` | 5 (GET object-types, GET object-type/{id}, GET resolve/{id}, GET records, GET record/{id}) |
| `modules/crm_platform/api/console_routes.py` | 3 (GET objects, GET list-view/{name}, GET record/{id}) |
| `modules/crm_platform/api/activity_routes.py` | 4 (GET ``, GET /summary, PATCH /{id}, DELETE /{id}) |
| `modules/crm_platform/api/config_routes.py` | 3 (GET ``, POST /field, POST /validation-rule) |
| `modules/crm_platform/api/file_routes.py` | 3 (POST /upload, GET ``, DELETE /{id}) |
| `modules/crm_platform/api/layout_routes.py` | 6 (GET ``, GET /default, GET /{id}, PATCH /{id}, POST /{id}/set-default, DELETE /{id}) |
| `modules/crm_platform/api/workspace_routes.py` | 7 (GET ``, POST /open-primary-tab, POST /open-subtab, DELETE /close-primary-tab/{id}, DELETE /close-subtab/{id}, POST /reorder-tabs, POST /set-active-tab) |

### Intentionally NOT migrated (deferred or not vulnerable)

| File | Reason |
|---|---|
| `modules/admin/api/admin_routes.py` (2 hits) | Behind `require_admin_auth` (Cluvik super-admin only). `tenant_id` is a legitimate cross-tenant filter. Future: switch to `get_admin_authoritative_tenant_id` when explicit tagging is desired. |
| `modules/docflow/api/template_public_routes.py` (1 hit) | Public unauthenticated API. Will need API-key auth before scope can be derived from caller. Out of Round 1 scope. |
| `shared/services/tenant_scope.py` (3 hits) | Self-references — the helper's own `Optional[str] = Query(None, ...)` parameter and a docstring example. Triage cleanup item: tighten the audit regex, or exclude this file from the scan. |

### Pydantic body-model `tenant_id` (separate vulnerability category, NOT in Round 1)

The audit script flagged only `Query`/`Body`/`Form` parameter syntax. The
following endpoints still trust `tenant_id` from a Pydantic request body
model — same vulnerability category, addressed in a follow-up batch:
- `POST /api/crm-platform/initialize` (`InitializeRequest.tenant_id`)
- `POST /api/crm-platform/global-id` (`CreateGlobalIDRequest.tenant_id`)
- `POST /api/crm-platform/activities` (`CreateActivityRequest.tenant_id`)
- `POST /api/crm-platform/config` (`CreateConfigRequest.tenant_id`)
- `POST /api/crm-platform/layouts` (`CreateLayoutRequest.tenant_id`)
- (likely more across email_templates, task_manager, file_manager, etc.)

### Test coverage
- Unit: `/app/backend/tests/test_tenant_scope.py` (9 cases)
- Integration: `/app/backend/tests/test_tenant_isolation_batch1.py` (48 cases)
                `/app/backend/tests/test_tenant_isolation_batch2.py` (138 cases)
- Total: **195/195 pass** across two testing-agent runs (iterations 25, 26).

---

## Workstream C — Missing app_registry entries (P2)

### Outcome
Two apps brought under the unified Phase 5 authorization umbrella.

| app_code | Router | Prefix | License | Category |
|---|---|---|---|---|
| `lightning_builder` | `lightning_router` | `/api/lightning` | `ADMIN_CONSOLE_SEAT` | `setup_utility` |
| `clu_bot` | `clu_bot_router` | `/api/clu-bot` | none | `business_app` |

### Changes
- Seed script: `/app/backend/scripts/seed_round1_apps.py` (idempotent).
- Two rows inserted into `app_registry` (verified: persisted across startup
  re-seed of phase1.v1 catalogue).
- `server.py`: both routers wrapped with
  `dependencies=[Depends(require_app_access_dep("<app_code>"))]`.
- `/app/backend/.env`: `PLATFORM_APP_GATES_ENABLED` extended with
  `,lightning_builder,clu_bot`.

### Smoke test (live)
| Probe | Expected | Result |
|---|---|---|
| `GET /api/lightning/layouts` no-auth | 4xx | 403 ✅ |
| `GET /api/lightning/layouts` super-admin (CRM) | 200 | 200 ✅ |
| `GET /api/lightning/layouts` non-entitled DocFlow employee | 403 | 403 ✅ |
| `GET /api/clu-bot/conversations` no-auth | 4xx | 403 ✅ |
| `GET /api/clu-bot/conversations` super-admin (CRM) | 200 | 200 ✅ |
| `GET /api/clu-bot/conversations` non-entitled DocFlow employee | 403 | 403 ✅ |

---

## Workstream B — Phase 6 cleanup (PAUSED)

Per user Decision 3, do NOT start legacy cleanup automatically. The
following are tracked as the next step after explicit user re-approval:

- Delete `ModuleEnforcementMiddleware` (backend).
- Migrate residual `<ModuleGate>` → `<AppAccessGate>` (frontend).
- Deprecate `GET /api/runtime/modules/states`.
- Inventory document: `/app/memory/PHASE6_DEPRECATION_INVENTORY.md` (to be created during Workstream B).

---

## Production observation
- `PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true` — unchanged.
- `PLATFORM_APP_GATES_ENABLED` — extended; rollback by removing
  `,lightning_builder,clu_bot` and restarting backend.
- No Phase 5 logic was modified.
