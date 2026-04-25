# Phase 5 — Production Observation Cheatsheet (7–14 day window)

**Goal**: validate global enforcement under real traffic before Phase 6 cleanup.
**State**: enforcement is **GLOBAL**, gates are active for 15 apps, public-route bypasses verified at cutover.

---

## 1. One-shot health snapshot

```bash
# scope sanity (run anytime)
ADMIN_T=$(curl -s -X POST "$REACT_APP_BACKEND_URL/api/admin/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"superadmin@example.com","password":"admin123"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s "$REACT_APP_BACKEND_URL/api/admin/platform-enforcement-status" \
  -H "Authorization: Bearer $ADMIN_T" | python3 -m json.tool
# expect: scope = "global"
```

```bash
# drift sanity — should stay 0 throughout the window
curl -s "$REACT_APP_BACKEND_URL/api/admin/drift" \
  -H "Authorization: Bearer $ADMIN_T" | python3 -m json.tool
```

---

## 2. AUTHZ log monitoring

Every gated request emits a structured line.

### Allowed vs denied counts (last hour)
```bash
HOUR_TAG=$(date +'%Y-%m-%d %H')
echo "allowed=$(grep 'AUTHZ:dep' /var/log/supervisor/backend.err.log \
  | grep "$HOUR_TAG" | grep -c 'allowed=True') \
denied=$(grep 'AUTHZ:dep' /var/log/supervisor/backend.err.log \
  | grep "$HOUR_TAG" | grep -c 'allowed=False')"
```

### Top denied apps (last 24h)
```bash
DAY_TAG=$(date +'%Y-%m-%d')
grep "AUTHZ:dep" /var/log/supervisor/backend.err.log \
  | grep "$DAY_TAG" | grep "allowed=False" \
  | sed -E 's/.*app=([a-z_]+).*/\1/' | sort | uniq -c | sort -rn
```

### Top deny reasons (last 24h)
```bash
DAY_TAG=$(date +'%Y-%m-%d')
grep "AUTHZ:dep" /var/log/supervisor/backend.err.log \
  | grep "$DAY_TAG" | grep "allowed=False" \
  | sed -E 's/.*reason=([a-z_]+).*/\1/' | sort | uniq -c | sort -rn
```

### Top denying tenants (anomaly hunt)
```bash
DAY_TAG=$(date +'%Y-%m-%d')
grep "AUTHZ:dep" /var/log/supervisor/backend.err.log \
  | grep "$DAY_TAG" | grep "allowed=False" \
  | sed -E 's/.*tenant=([a-f0-9-]+).*/\1/' | sort | uniq -c | sort -rn | head
```

### Live tail (during incident)
```bash
tail -F /var/log/supervisor/backend.err.log | grep --line-buffered "AUTHZ:dep"
```

---

## 3. Public endpoint stability checks (run weekly)

These are the seven public categories preserved through Phase 5:
```bash
API="$REACT_APP_BACKEND_URL"
for url in \
  "$API/api/docflow/documents/public/health-fake" \
  "$API/api/docflow/packages/public/health-fake/status" \
  "$API/api/booking/public/services/69f7f663-a2ba-4dd6-8cc7-97b235781dc9" \
  "$API/api/files/public/health-fake" \
  "$API/api/connections/salesforce/callback?code=x&state=y"; do
  echo "$url → $(curl -s -o /dev/null -w '%{http_code}' "$url")"
done

# webhooks (POST)
curl -s -o /dev/null -w "github webhook → %{http_code}\n" \
  -X POST "$API/api/task-manager/integrations/github/webhook/health-fake" \
  -H "Content-Type: application/json" -d '{}'
curl -s -o /dev/null -w "docflow webhook → %{http_code}\n" \
  -X POST "$API/api/docflow/webhook/crm-update" \
  -H "Content-Type: application/json" \
  -d '{"object_type":"x","object_id":"x","tenant_id":"x"}'
curl -s -o /dev/null -w "web-to-lead → %{http_code}\n" \
  -X POST "$API/api/web-to-lead/submit" \
  -H "Content-Type: application/json" -d '{"first_name":"x"}'
```
Any 401 / 403 here is an anomaly — escalate.

---

## 4. Backend error spot-checks
```bash
# Recent ERROR lines across the last hour
HOUR_TAG=$(date +'%Y-%m-%d %H')
grep -E "ERROR|Traceback" /var/log/supervisor/backend.err.log | grep "$HOUR_TAG" | tail -20

# Specifically look for unexpected 5xx on gated routes
grep -E "Internal Server Error|500" /var/log/supervisor/backend.err.log | grep "$HOUR_TAG" | tail -10
```

---

## 5. Anomaly thresholds (rule of thumb)

| Signal | Healthy | Investigate |
|---|---|---|
| `denied / total` ratio (per hour) | < 5% | > 15% |
| Single tenant generating > 50 denies/hour | normal | needs admin call |
| `reason=tenant_inactive` spikes | 0 | any sustained > 0 |
| `reason=no_canonical_access_strict_mode` | small, steady | sudden spike → check tenant_app_assignments |
| Public routes returning 401/403 | never | immediate rollback |

---

## 6. Rollback (still hot — runs in <30s)

### Disable global enforcement, return to canary observation
```bash
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_ENABLED=/d' /app/backend/.env
sudo supervisorctl restart backend
# → scope becomes "canary" (Demo Corp only); legacy Tier-3 fallback restored everywhere else
```

### Disable a specific app's gate (e.g. revert chatbot only)
```bash
# remove "chatbot" from the CSV
sed -i 's|^PLATFORM_APP_GATES_ENABLED=.*|PLATFORM_APP_GATES_ENABLED=docflow,sales_console,form_builder,flow_builder,schema_builder,survey_builder,import_builder,field_service,file_manager,booking,connections,email_templates,task_manager,app_manager|' /app/backend/.env
sudo supervisorctl restart backend
```

### Full rollback (back to Phase 3 silent shadow)
```bash
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_ENABLED=/d' /app/backend/.env
sed -i '/^PLATFORM_APP_GATES_ENABLED=/d' /app/backend/.env
sed -i '/^PLATFORM_ACCESS_ENFORCEMENT_TENANTS=/d' /app/backend/.env
sudo supervisorctl restart backend
```

---

## 7. What to NOT do during the window
- ❌ Do not change `app_registry`, `tenant_app_assignments`, or `permission_groups` in bulk.
- ❌ Do not delete `tenant_modules` (legacy fallback table — Phase 6 territory).
- ❌ Do not start Phase 6 cleanup work (decoupling middleware, removing ModuleGate, etc.).
- ✅ Per-tenant fixes (manual entitlement adjustments) are fine if a real customer issue arises.
- ✅ Bug fixes for unrelated app behavior are fine.

---

## 8. Window completion checklist (before Phase 6 kickoff)

- [ ] Drift count stayed at 0 throughout
- [ ] No public-route regressions reported
- [ ] No backend ERROR/Traceback spike attributable to gating
- [ ] Allowed/denied ratio stable per hour
- [ ] All known tenants logged at least one allowed AUTHZ:dep entry (proving they hit the gate)
- [ ] No support tickets indicating "I lost access"
- [ ] Rollback path tested at least once (recommended dry-run)

When all 7 are checked, ping me and we'll plan **Phase 6** + the **P1 tenant-isolation audit**.
