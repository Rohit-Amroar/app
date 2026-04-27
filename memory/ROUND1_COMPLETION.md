# Round 1 Completion — Workstreams A + C (incl. Pydantic body-model follow-up)

**Date**: Feb 26 – Apr 27, 2026
**Status**: ✅ A + C **FULLY CLOSED** — Workstream B (legacy cleanup) PAUSED per user decision.

---

## Workstream A — Tenant-Isolation Audit Fixes (P1) — CLOSED

### Outcome
- **Query / Body / Form parameter migration** (initial pass): 31 endpoints across 7 files. Audit `audit_tenant_id_trust.py` 37 → 6 (intentional only).
- **Pydantic body-model `tenant_id` migration** (follow-up pass): 6 endpoints across 5 files. Audit `audit_tenant_id_body_trust.py` reports 6/6 PROTECTED, 0 unprotected.
- Cross-tenant attacks now blocked at the dependency / handler layer with `403 Tenant scope mismatch`.
- Decision 4 honored: even Cluvik super-admins are blocked from silent cross-tenant access on the strict helper.

### Migrated body-model endpoints (Apr 27)

| File | Handler | Body model | Auth |
|---|---|---|---|
| `crm_platform/api/activity_routes.py` | `create_activity` | `CreateActivityRequest` | JWT |
| `crm_platform/api/config_routes.py` | `create_or_update_config` | `CreateConfigRequest` | JWT |
| `crm_platform/api/layout_routes.py` | `create_layout` | `CreateLayoutRequest` | JWT |
| `crm_platform/api/platform_routes.py` | `initialize_platform` | `InitializeRequest` | JWT |
| `crm_platform/api/platform_routes.py` | `create_global_id` | `CreateGlobalIDRequest` | JWT |
| `docflow/api/package_public_api_routes.py` | `create_package` | `CreatePackageRequest` | API key |

**Migration pattern (additive, non-breaking)**:
1. Body field made `Optional[str] = None` so callers may omit it.
2. Handler accepts `Depends(get_authoritative_tenant_id)` (JWT) **or** uses API-key tenant.
3. If body `tenant_id` is set AND mismatches the authoritative source → `HTTP 403 Tenant scope mismatch`.
4. Body `tenant_id` is then canonicalised to authoritative value before passing to service.

### New audit script (Apr 27)
`/app/backend/scripts/audit_tenant_id_body_trust.py` — AST-based scanner that
identifies Pydantic `BaseModel` subclasses with a `tenant_id` field, then
finds route handlers using them as body parameters. Tags each finding as
`PROTECTED` (uses `get_authoritative_tenant_id` Depends OR has a `Tenant
scope mismatch` guard string) or `UNPROTECTED`.

### Helper module (unchanged, Feb 26)
`/app/backend/shared/services/tenant_scope.py`
- `get_authoritative_tenant_id` — strict (default for business routes).
- `get_admin_authoritative_tenant_id` — relaxed admin variant.

### Test coverage
- Unit: `tests/test_tenant_scope.py` (9 cases).
- Integration:
  - `tests/test_tenant_isolation_batch1.py` (48 — Query-param batch).
  - `tests/test_tenant_isolation_batch2.py` (138 — Query-param batch + writes).
  - `tests/test_round1_app_gates.py` (8 — new app gates lightning/clu_bot).
  - `tests/test_tenant_id_body_guard.py` (18 — body-model batch).
- **Total: 221/221 pass** across iterations 25, 26, 27, 28.

### Out-of-scope items intentionally NOT fixed
- `admin_routes.py` (2 hits) — behind `require_admin_auth`, legitimate cross-tenant filtering.
- `template_public_routes.py` (1 hit) — public unauth API, awaits API-key auth refactor.
- `tenant_scope.py` (3 self-refs) — docstring + helper's own `Optional[str]=Query`.
- **Pre-existing `ActivityService` `_id` / `ObjectId` JSON-encoding bug** — not introduced by Round 1, separate ticket.

---

## Workstream C — Missing app_registry entries (P2) — CLOSED (Feb 26)

| app_code | Router | Prefix | License | Category |
|---|---|---|---|---|
| `lightning_builder` | `lightning_router` | `/api/lightning` | `ADMIN_CONSOLE_SEAT` | `setup_utility` |
| `clu_bot` | `clu_bot_router` | `/api/clu-bot` | none | `business_app` |

- Idempotent seed: `/app/backend/scripts/seed_round1_apps.py`.
- `server.py`: both routers gated with `Depends(require_app_access_dep("<app_code>"))`.
- `.env`: `PLATFORM_APP_GATES_ENABLED` extended.
- Live smoke + 8 targeted integration tests pass (iteration 27).

---

## Workstream B — Phase 6 cleanup (PAUSED)

Per user Decision 3, do NOT start without explicit re-approval. Tracked items:
- Delete `ModuleEnforcementMiddleware`.
- Migrate residual `<ModuleGate>` → `<AppAccessGate>`.
- Deprecate `GET /api/runtime/modules/states`.

---

## Production observation
- `PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true` — unchanged.
- `PLATFORM_APP_GATES_ENABLED` — extended with `lightning_builder,clu_bot`.
- No Phase 5 logic was modified.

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
