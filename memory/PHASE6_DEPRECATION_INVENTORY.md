# Phase 6 Deprecation Inventory

**Date**: Apr 27, 2026
**Status**: ✅ **CLOSED** — Workstream B complete. See iteration_29.json (232/232 pass).

## Goals
Remove the legacy module-enforcement layer now that Phase 5 canonical
authorization (`require_app_access_dep` + `app_registry` +
`tenant_app_assignments`) has been live and stable in production with
`PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true`.

## Items completed

### B2: ModuleEnforcementMiddleware — DEPRECATED (default off, reversible)
- `server.py` L327-355: middleware registration now gated behind
  `LEGACY_MODULE_ENFORCEMENT_MIDDLEWARE_ENABLED` (default **false**).
- File `enforcement_middleware.py` is **kept intact** for instant
  rollback (no dead-code deletion).
- Reversibility verified: setting the env to `true` and restarting brings
  the middleware back online (logged at WARNING level). Default-off
  startup logged at INFO.

### B3: `<ModuleGate>` → `<AppAccessGate>` — MIGRATED
- `routes/AppRoutes.jsx`: 42 `<ModuleGate moduleCode="…">` JSX tags
  replaced with `<AppAccessGate appCode="<canonical>" legacyModuleCode="<legacy>">`.
  `ModuleGate` import removed from this file.
- `pages/Setup/SetupPage.jsx`: untouched. Its `<ModuleMenuButton moduleCode="…">`
  usages render sidebar links (not gates) and are out of Phase 6 scope.
- `AppAccessGate` already had silent fallback to `ModuleGate` when the
  canonical shell hasn't hydrated — verified live via console warnings.

### B4: `/api/runtime/modules/states` — DEPRECATED (functional)
- `runtime_api.py` L145-186: emits RFC 8594 headers
  `Deprecation: true`, `Sunset: Wed, 31 Dec 2026 00:00:00 GMT`,
  `Link: </api/runtime/shell>; rel="successor-version"`.
- Per-call WARN log: `[phase6:deprecated] /api/runtime/modules/states called user=… tenant=… — migrate to /api/runtime/shell`.
- Body shape unchanged → frontend `ModuleContext` and
  `useModuleEntitlements` continue to work without modification.

## Verification
- Backend regression: **232/232 pass** (221 prior + 11 new
  `tests/test_phase6_deprecation.py`).
- Frontend e2e: 3/3 smoke flows pass — CRM `/crm-platform` loads
  (Sales Console + Object Manager shell), DocFlow `/docflow` loads
  (DocFlow dashboard), DocFlow `/chatbot` correctly gated with
  "Upgrade Required".

## Reversibility checklist
- B2: `echo "LEGACY_MODULE_ENFORCEMENT_MIDDLEWARE_ENABLED=true" >> /app/backend/.env && sudo supervisorctl restart backend`.
- B3: `git revert <commit>` brings legacy `<ModuleGate>` JSX back; AppAccessGate silent fallback would also handle outage.
- B4: remove the 3 header lines in `runtime_api.py` and the warning
  log; one-line change.

## Out-of-scope items (kept intact)
- `enforcement_middleware.py` file — kept for rollback.
- `pages/Setup/SetupPage.jsx` `<ModuleMenuButton>` — sidebar render concern, not a route gate.
- `components/ModuleGate.jsx` — still used internally as fallback by AppAccessGate.
- Pre-existing `ActivityService` `_id`/`ObjectId` JSON-encoding 500 — separate ticket.

## Items in scope
1. `ModuleEnforcementMiddleware` — backend HTTP middleware that maps URL
   prefixes to legacy module codes and 403s on disabled modules. Phase 5
   router-level dependency now covers the same surface.
2. `<ModuleGate moduleCode="…">` — frontend gate component. Replaced by
   `<AppAccessGate appCode="…">` which already silently falls back to
   `ModuleGate` when the canonical shell is unavailable.
3. `GET /api/runtime/modules/states` — legacy frontend payload. Now
   superseded by `GET /api/runtime/shell` (canonical).

## Backend usages

### `ModuleEnforcementMiddleware`
- `backend/server.py` L334-340 — registration site.
- `backend/shared/services/enforcement_middleware.py` L129-205 — class def.
- `backend/shared/services/__init__.py` L69, L132 — re-exports.

### `/api/runtime/modules/states`
- `backend/shared/services/runtime_api.py` L145 — handler.
- `backend/modules/admin/services/stripe_billing_service.py` L454 — comment only.

## Frontend usages

### `<ModuleGate moduleCode="…">`
- `frontend/src/routes/AppRoutes.jsx` — **37 occurrences** (form_builder,
  flow_builder, schema_builder, survey_builder, task_manager,
  import_builder, export_builder, chatbot_manager, file_manager, booking,
  field_service, app_manager).
- `frontend/src/pages/Setup/SetupPage.jsx` — **13 occurrences** (same
  module codes plus `email_templates`, `docflow`).

### `/api/runtime/modules/states` direct fetch
- `frontend/src/context/ModuleContext.jsx` L108 — main legacy context.
- `frontend/src/components/ModuleGate.jsx` L62 — fallback path inside the
  component.
- `frontend/src/hooks/useModuleEntitlements.js` L233 — legacy hook.
- `frontend/src/pages/Setup/BillingPage.jsx` L117 — refresh after plan
  change.

## Mapping legacy `moduleCode` → canonical `appCode`

| moduleCode (legacy) | appCode (canonical) |
|---|---|
| `crm` | `sales_console` |
| `chatbot_manager` | `chatbot` |
| `docflow` | `docflow` |
| `flow_builder` | `flow_builder` |
| `form_builder` | `form_builder` |
| `survey_builder` | `survey_builder` |
| `schema_builder` | `schema_builder` |
| `task_manager` | `task_manager` |
| `import_builder` | `import_builder` |
| `export_builder` | `export_builder` |
| `file_manager` | `file_manager` |
| `booking` | `booking` |
| `email_templates` | `email_templates` |
| `app_manager` | `app_manager` |
| `field_service` | `field_service` |

All mappings are 1:1 except `crm → sales_console` and
`chatbot_manager → chatbot`. `AppAccessGate` already supports
`legacyModuleCode` to keep the fallback path intact.

## Strategy (safe & reversible)

### B2: ModuleEnforcementMiddleware
- Wrap the registration call with a feature flag
  `LEGACY_MODULE_ENFORCEMENT_MIDDLEWARE_ENABLED` (default **false**).
- Keep the file in place. Reversible via env flip.
- Phase 5 router-level deps already cover the same surface.

### B3: Frontend `<ModuleGate>` → `<AppAccessGate>`
- Mechanical replacement: `<ModuleGate moduleCode="X">` →
  `<AppAccessGate appCode="<canonical>" legacyModuleCode="X">`.
- `AppAccessGate` already falls back to `ModuleGate` when the canonical
  shell is unavailable, so no behavior changes.

### B4: `/api/runtime/modules/states`
- Mark with `Deprecation: true` + `Sunset` HTTP headers (RFC 8594).
- Log WARNING once per session.
- Keep functionality working — frontend `ModuleContext` /
  `useModuleEntitlements` still depend on it.

## Reversibility checklist
- B2 env flip: `LEGACY_MODULE_ENFORCEMENT_MIDDLEWARE_ENABLED=true` →
  middleware re-registered on next backend restart.
- B3: `git revert` brings ModuleGate back; AppAccessGate fallback would
  also handle outage.
- B4: headers are advisory; removing them is a one-line change.
