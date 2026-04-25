# P1 Security Hardening — Tenant-ID Trust Boundary Audit

## Status
✅ **A + C CLOSED** (Feb 26, 2026) — see `/app/memory/ROUND1_COMPLETION.md`.
🔴 ~~Open~~ — superseded. 31 query-param endpoints migrated; 195/195 tests
pass. Cross-tenant attacks now blocked with 403 at the dependency layer.

Remaining intentionally-deferred surface (NOT a regression):
- `admin/api/admin_routes.py` (2 hits) — legitimate cross-tenant admin
  filtering behind `require_admin_auth`; switch to
  `get_admin_authoritative_tenant_id` in a follow-up if explicit tagging
  is desired.
- `docflow/api/template_public_routes.py` (1 hit) — public unauth API;
  needs API-key auth refactor first.
- Pydantic body-model `tenant_id` fields on POST handlers (handful across
  CRM Platform / Email Templates / Task Manager). Audit regex currently
  targets `Query/Body/Form` keyword syntax only; follow-up batch will
  extend the scan to body models.

## Problem statement
Many CRM/Platform endpoints accept `tenant_id` as a **query parameter** or
request-body field instead of deriving it from the authenticated user's JWT.
Discovered while inventorying endpoints during Phase 5 Stage 2.

A user from Tenant A could in principle query Tenant B's data by passing
`?tenant_id=<B>`, because:
- The handler trusts the query parameter as authoritative.
- There is no per-request check that `query.tenant_id == jwt.tenant_id`.
- Phase 5 app-access gates use the JWT tenant_id (correct), but the
  underlying business logic still keys off the user-supplied value.

This is **independent of the app-access gate**. Even with strict Phase 5
enforcement on, a non-admin user holding any valid token could pass a
foreign tenant_id and the handler would happily query/serve that tenant's
records. The gate only checks "does THIS user's tenant have access to app X?"
— it does not enforce that the request's tenant_id matches the user's.

## Initial inventory (sample, non-exhaustive)

Endpoints flagged during Stage 2 inventory:

### CRM Platform module (`/app/backend/modules/crm_platform/api/`)
- `GET /api/crm-platform/object-types` — `tenant_id: str = Query(...)`
- `GET /api/crm-platform/object-types/{object_type_id}` — query param
- `POST /api/crm-platform/initialize` — body
- `GET /api/crm-platform/records/{object_type}` — query param
- `GET /api/crm-platform/records/{object_type}/{record_id}` — query param
- `GET /api/crm-platform/resolve/{public_id}` — query param
- `POST /api/crm-platform/global-id` — body
- `GET /api/console/objects` — query param
- `GET /api/console/list-view/{object_api_name}` — query param
- `GET /api/console/object-metadata/{object_api_name}` — query param
- `GET /api/console/record/{public_id}` — query param
- `GET /api/crm-platform/activities/summary` — query param
- `PATCH /api/crm-platform/activities/{activity_id}` — body
- `DELETE /api/crm-platform/activities/{activity_id}` — query param
- `GET /api/crm-platform/files/download/{file_id}` — query param
- `POST /api/crm-platform/files/simple-upload` — body / form
- `POST /api/crm-platform/files/upload` — body / form
- `DELETE /api/crm-platform/files/{file_id}` — query param
- `GET /api/crm-platform/layouts/default` — query param
- `GET /api/crm-platform/layouts/{layout_id}` — query param
- `PATCH /api/crm-platform/layouts/{layout_id}` — body
- `POST /api/crm-platform/layouts/{layout_id}/set-default` — body
- `DELETE /api/crm-platform/layouts/{layout_id}` — query param
- `POST /api/crm-platform/config/field` — body
- `POST /api/crm-platform/config/validation-rule` — body
- `GET /api/crm/{object_type}` (and POST/PATCH/DELETE/bulk) — query param
- `POST /api/crm-platform/workspace/*` — body
- `POST /api/leads/{lead_id}/convert` — body
- `GET /api/accounts/search` — query param
- `GET /api/contacts/search` — query param

### Other modules likely affected (need a separate sweep)
- File Manager
- Email Templates (`/api/email-templates/...` with `tenant_id` body)
- Task Manager
- Field Service
- Booking
- Reporting / Form Builder / Survey Builder

The full list is expected to be **dozens to a hundred** endpoints.

## Recommended fix pattern

For every flagged endpoint, replace user-supplied tenant_id with
JWT-derived tenant_id, and refuse mismatched values.

### Before (vulnerable)
```python
@router.get("/object-types")
async def list_object_types(tenant_id: str = Query(...)):
    return await service.list(tenant_id)
```

### After (safe)
```python
@router.get("/object-types")
async def list_object_types(
    current_user: dict = Depends(get_current_user),
    tenant_id: Optional[str] = Query(None),  # accepted but verified
):
    user_tenant = current_user["tenant_id"]
    if tenant_id and tenant_id != user_tenant:
        # Cluvik super-admin cross-tenant access requires explicit permission;
        # everyone else gets 403.
        if not await is_cluvik_super_admin(current_user):
            raise HTTPException(403, "Tenant scope mismatch")
    return await service.list(user_tenant)
```

### Helper (recommended)
Create a single dependency `Depends(get_authoritative_tenant_id)` that:
- Reads JWT tenant_id.
- Optionally accepts an override query param.
- Validates the override against Cluvik super-admin permissions only.
- Returns the canonical tenant_id to use.

This collapses the per-endpoint mitigation into one line:
```python
tenant_id: str = Depends(get_authoritative_tenant_id)
```

## Test plan (regression-safe)
1. Add per-endpoint pytest cases asserting:
   - With matching JWT and query → 200.
   - With mismatching → 403.
   - Without query (use JWT) → 200.
2. Build an audit script that scans handlers for `tenant_id: str = Query`
   patterns and reports remaining occurrences.
3. Run testing-agent end-to-end with a non-admin user from Tenant A
   attempting cross-tenant access.

## Priority
**P1 (Security — Tenant Isolation)** — blocks any compliance audit. Suggest a
dedicated phase after Phase 5 cutover and before Phase 6 cleanup.

## Related
- Phase 5 canary runbook: `/app/memory/PHASE5_CANARY_RUNBOOK.md`
- The Phase 5 gate uses JWT tenant_id correctly — this issue is purely about
  the handler-level trust on user-supplied tenant_id.
