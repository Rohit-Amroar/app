# Phase 5 Canary — Rollback Runbook

## Current state
- Canary scope: **1 tenant**
- Tenant: `29f1108a-efea-4785-b227-cab900b52624` (Demo Corp, free plan, ACTIVE)
- Mechanism: env var `PLATFORM_ACCESS_ENFORCEMENT_TENANTS` in `/app/backend/.env`
- Global enforcement: **OFF** (`PLATFORM_ACCESS_ENFORCEMENT_ENABLED` is not set, defaults to false)

## Verify scope at any time
```bash
curl -s "$REACT_APP_BACKEND_URL/api/admin/platform-enforcement-status" \
  -H "Authorization: Bearer <admin_token>" | python3 -m json.tool
```

Expected during canary:
```json
{
  "global_enforcement_enabled": false,
  "canary_tenant_ids": ["29f1108a-efea-4785-b227-cab900b52624"],
  "scope": "canary",
  "canary_tenants": [{"tenant_id": "...", "name": "Demo Corp", "plan": "free", "status": "ACTIVE"}]
}
```

## Rollback (instant, no DB mutation)

Remove the canary line from `/app/backend/.env`, then restart backend:
```bash
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_TENANTS=/d' /app/backend/.env
sudo supervisorctl restart backend
```

Verify rollback (scope should now be `off`):
```bash
curl -s "$REACT_APP_BACKEND_URL/api/admin/platform-enforcement-status" -H "Authorization: Bearer <admin_token>"
# → {"global_enforcement_enabled":false,"canary_tenant_ids":[],"scope":"off",...}
```

## Add another canary tenant
```bash
# CSV append in /app/backend/.env
PLATFORM_ACCESS_ENFORCEMENT_TENANTS=29f1108a-efea-4785-b227-cab900b52624,<new_tenant_id>
sudo supervisorctl restart backend
```

## Global cutover (Phase 5 final)
1. `echo "PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true" >> /app/backend/.env`
2. `sudo supervisorctl restart backend`
3. Verify: `scope` becomes `global`. The canary list is then ignored (global wins).
4. Apply `@require_app_access(<app_code>)` decorator to all module routes (separate code change — not done yet).

## Observability
- Backend log on every authz decision:
  `[AUTHZ] app=<app_code> user=<id> tenant=<id> allowed=<bool> tier=<canonical|legacy_fallback> reason=<reason_code>`
- Audit log of all denied attempts on `/api/admin/setup`: collection `admin_setup_audit` (180-day TTL).
- Drift dashboard remains at `/admin/platform-drift`.

## Reason codes (when denied under canary/global)
| Reason | Meaning |
|---|---|
| `tenant_inactive` | Tenant suspended/terminated/deleted |
| `tenant_not_found` | Hard error (ID unknown) |
| `canonical_admin_disabled` | Tenant explicitly disabled the app |
| `no_canonical_access_strict_mode` | No canonical entitlement; legacy fallback skipped due to enforcement |
| `no_access` | Catch-all (legacy path also denied — only seen with enforcement OFF) |
