# QA Testing Handoff — Round 2 Complete (May 1, 2026)
> **Goal:** verify every feature shipped through Round 2 / Batches A → D in a single pass.
> **Backend base URL:** `https://docflow-access-1.preview.emergentagent.com`
> **All endpoints prefixed `/api`.** Auth header: `Authorization: Bearer <access_token>` from `POST /api/auth/login`.

---

## 1. Test Credentials

### 1.1 Super Admin Portal (separate authentication system)
| Email | Password | Tenant | Access Level |
|---|---|---|---|
| `superadmin@example.com` | `admin123` | (Platform-wide) | **Platform Super-Admin** — manages all tenants, plans, modules. Login at `/admin/login`. |

### 1.2 Application logins (`/auth`)
| Email | Password | Tenant | Tenant Type | Access Level |
|---|---|---|---|---|
| `testuser@emergent.com` | `Test123!` | DanSoft (`69f7f663-…`) | Full CRM (Enterprise plan) | **Tenant Super-Admin** (`is_super_admin=true`) — bypasses every gate. Lands on `/crm-platform`. |
| `keppouttitteya-1869@yopmail.com` | `test123` | (Shivam) | Full CRM | **Tenant Super-Admin** — alternative full-access account. Lands on `/crm-platform`. |
| `admin@democorp.com` | `DemoPass123!` | Demo Corp (`29f1108a-…`) | DocFlow-only | **Tenant Admin** — DocFlow + Connections only. Lands on `/setup`. |
| `docflow@test.com` | `DocFlow123!` | DocFlow Test Org | DocFlow-only | **Tenant Admin** (DocFlow + Connections). |
| `test@gmail.com` | `test123` | Amroar Technology | Hybrid (most modules, no CRM) | **Tenant Admin**. |
| `employee@democorp.com` | `Employee123!` | Demo Corp (`29f1108a-…`) | DocFlow-only | **Non-admin / standard_user** — `is_super_admin=false`, no permission groups. Critical for permission-gating tests. |

### 1.3 Use-case mapping
- **All-positive (no 403)** → `testuser@emergent.com`
- **Permission denial (403 + `X-Permission-Required`)** → `employee@democorp.com`
- **Tenant-isolation cross-checks** → testuser (tenant A) vs employee (tenant B)
- **DocFlow-only branding/launcher tests** → `admin@democorp.com`

---

## 2. Complete Feature List (Round 1 + Round 2)

### Platform Architecture
- Phase 1: Canonical `app_registry` (20 apps), `permission_catalog` (59 codes), `permission_groups` (8 system groups).
- Phase 2: Backfill 170 tenants → `tenant_app_assignments` + 212 super-admin assignments.
- Phase 3: `/api/runtime/shell` (canonical source), `authorization_service` 3-tier evaluator, dual-write helpers, drift reconcile job, `@require_app_access` decorator.
- Phase 4: Canonical `<AppAccessGate>` + `ShellContext` (replaces `<ModuleGate>` for new routes).
- Phase 5: `PLATFORM_ACCESS_ENFORCEMENT_ENABLED=true` global. Strict denies live.
- Phase 6: `ModuleEnforcementMiddleware` deprecated, frontend migrated, `/api/runtime/modules/states` marked Sunset.
- Round 1 / Workstream A: Tenant-isolation hardening — JWT-derived tenant_id is authoritative on 31 query-param + 6 body-model endpoints.

### Permissions (Batch A)
- 59-code feature-level catalog (12 app_access / 18 setup_access / 29 feature codes).
- 8 system permission groups (`cluvik_super_admin`, `tenant_admin`, `standard_user`, `read_only_user`, 3× `app_user_*`, `pending_access_user`).
- `require_permission(code)` FastAPI dependency — 403 + `X-Permission-Required` header on deny.
- Read-only catalog/group endpoints + assignment lifecycle endpoints.

### User Management (Batch A)
- New tenant-admin pages: User Management (search + group badges + slide-in assignment drawer), Permission Manager (catalog browser + group inspector).
- Legacy `/setup/users` untouched.

### App Manager (Batch B + Batch D)
- **Batch B**: Per-user app preferences — pin, label override, icon override, sort order, default landing app. Layered into `/api/runtime/shell` `launcherItems` + `defaultLandingApp`.
- **Batch D**: Page Versions (snapshot, list, restore-with-auto-snapshot, delete) per Sales Console page; Navigation Manager full-edit UI.

### App Launcher (Batch B)
- New global header (`<GlobalHeader>`) with App Launcher popover.
- Suppressed on `/auth`, `/login`, `/admin/*`, `/access-pending`, `/form/*`, `/p/*`.
- Default app badge, custom icon/label respected.

### Quotas (Batch C)
- 7-quota catalog: `docflow.documents_sent_monthly`, `docflow.templates_total`, `docflow.recipients_per_send`, `api.requests_daily`, `webhook.deliveries_daily`, `storage.bytes_total`, `users.active_seats`.
- Period-aware rollover (daily/monthly/total). Atomic `$inc` + revert-on-overshoot.
- `enforce_quota(key)` dependency — 429 + `X-Quota-Key/Limit/Usage/Period` headers when over limit (gated by `PLATFORM_QUOTA_ENFORCEMENT_ENABLED`, default off).

### Security Center (Batch C)
- Existing: Audit Logs, Permissions Overview, Permission Sets, Effective Access.
- **New**: IP Policy section + Password Policy section (both feature-flagged).

### IP Policies (Batch C)
- CIDR allow/deny rules (IPv4 + IPv6).
- Deterministic evaluator: deny-match always wins; default-deny only when allow rules exist.
- `PLATFORM_IP_POLICY_ENFORCEMENT_ENABLED=false` by default → logged-only mode.

### Password Policy (Batch C)
- Per-tenant strength rules (min length 6–128, upper/lower/digit/special, max age, history count 0–24).
- Service-side clamping for out-of-range values (200 + clamped value, not 422).
- Live validator endpoint — returns specific failure reasons per rule.

### Sales Console Page Versions (Batch D)
- `crm_page_versions` collection, append-only.
- 5 endpoints under `/api/app-manager/pages/{page_id}/versions[...]`.
- Restore auto-snapshots current state first → every restore is reversible.

### Navigation Manager (Batch D)
- Full-edit UI for the existing `/api/app-manager/apps/{app_id}/navigation` endpoints — add, reorder, toggle visibility, delete, save.
- Drives existing backend; zero new server code.

### Data Operations Hub (Batch D)
- New `/setup/data-operations` landing page with 3 action tiles, 4 summary cards, recent-jobs table.
- Existing wizards at `/setup/import-builder`, `/setup/export-builder`, `/setup/jobs` unchanged.

### DocFlow Polish (carry-over from prior sessions)
- DocuSign-style inline signing fields, Verification IDs on PDFs, Voice/Unvoid recipient with 10s polling, mobile-responsive signing page, dynamic email templates, role-based signing flow (signer/approver/reviewer/receive_copy), apply-signature-to-all-fields, rejection comments, completion emails.

---

## 3. Testing Routes / URLs

### Platform admin portal (separate)
| URL | Page |
|---|---|
| `/admin/login` | Super-admin login |
| `/admin/tenants` | Tenant list + create-tenant flow |
| `/admin/modules` | Module catalog |
| `/admin/platform-drift` | Phase-3 drift dashboard |

### Tenant application
| URL | Page | Batch |
|---|---|---|
| `/auth` `/login` | Tenant login | — |
| `/access-pending` | Empty-state for users with zero apps | Phase 4 |
| `/setup` | Setup landing | — |
| `/crm-platform` | CRM home (Sales Console launcher) | — |
| `/docflow` | Top-level DocFlow route | Phase 4 |
| `/setup/users` | Legacy users list | — |
| **`/setup/user-management`** | **Tenant user list + group assignment drawer** | **Batch A** |
| **`/setup/permission-manager`** | **Catalog browser + system groups inspector** | **Batch A** |
| **`/setup/app-manager`** (no id) | **Per-user App Manager — pin / default / customize** | **Batch B** |
| `/setup/app-manager/{appId}` | App detail (Pages / Navigation / **Versions** tabs) | Batch D |
| **`/setup/quotas`** | **Quota dashboard + edit/reset** | **Batch C** |
| `/setup/security-center/audit-logs` | Audit logs | existing |
| `/setup/security-center/permissions` | Permissions overview | existing |
| `/setup/security-center/permission-sets` | Permission sets list | existing |
| `/setup/security-center/effective-access` | Effective access viewer | existing |
| **`/setup/security-center/ip-policy`** | **IP allow/deny rules** | **Batch C** |
| **`/setup/security-center/password-policy`** | **Password policy + live validator** | **Batch C** |
| **`/setup/data-operations`** | **Data Ops hub (Import / Export / Jobs)** | **Batch D** |
| `/setup/import-builder` | Existing import wizard | — |
| `/setup/export-builder` | Existing export wizard | — |
| `/setup/jobs` | Existing jobs list | — |

### Backend endpoints to know
- `POST /api/auth/login` — returns `{access_token, default_landing_page, default_app_code, …}`
- `GET /api/runtime/shell` — canonical app launcher payload (after Batch B layers user prefs)
- `GET/PUT/DELETE /api/platform/me/app-preferences[...]` — Batch B
- `GET/PUT /api/platform/quotas[...]` — Batch C
- `GET/POST/PATCH/DELETE /api/platform/security/ip-policies[...]` + `POST /evaluate` — Batch C
- `GET/PUT /api/platform/security/password-policy` + `POST /validate` — Batch C
- `POST/GET/DELETE /api/app-manager/pages/{page_id}/versions[...]` + `/restore` — Batch D

---

## 4. Step-by-Step Testing Checklist

> Login once as `testuser@emergent.com / Test123!` (super-admin) for sections 4.1 – 4.10. Then re-test gating sections as `employee@democorp.com / Employee123!` per the matrix in §5.

### 4.1 Login & Global Header (Batch B)
1. Open `/auth`. Enter testuser credentials. → redirects to `/crm-platform`.
2. Confirm a global top header (`Apps` button + grid icon) is visible.
3. Click `Apps` → popover lists every enabled app with icons; one shows a "Default" badge.
4. Click any app → navigates to that app's route. Header re-appears on the new page.
5. Visit `/access-pending`, `/auth`, `/admin/login` → header is **hidden** on these.

### 4.2 App Manager (Batch B)
1. Go to `/setup/app-manager`.
2. Confirm you see a grid of all enabled apps with Pin, Default, and Customize controls.
3. Click "Set as Default" on any non-default app → toast "Default updated". Refresh the page → that app is now badged "Default".
4. Pin → Unpin a couple of apps; verify state persists across reload.
5. Click "Customize" on one app → drawer opens. Change Label to "My DocFlow", pick a different icon, save. The launcher tile updates immediately.
6. Reset overrides via the drawer → tile returns to canonical label/icon.

### 4.3 User Management & Permission Manager (Batch A)
1. Go to `/setup/user-management`.
2. Search by email; row shows the user's permission group badges.
3. Click a row → slide-in drawer with Grant / Revoke buttons.
4. Grant `standard_user` group → toast "assigned"; reload → badge appears on the row.
5. Revoke the same group → toast "revoked"; reload → badge gone.
6. Go to `/setup/permission-manager`. Browse the catalog tab — should show 59 codes split 12 / 18 / 29 across `app_access` / `setup_access` / `feature` categories.
7. Switch to System Groups tab — 8 groups visible, click `tenant_admin` → shows the sentinel marker `__ALL_TENANT_PERMISSIONS__`.

### 4.4 Quotas (Batch C)
1. Go to `/setup/quotas`. Confirm 7 quota rows in 4 sections (Usage, API, Storage, Identity).
2. Each row shows: label, key (mono), description, status badge (`OK`/`WARNING`/`EXCEEDED`), period, usage / limit, percent, progress bar.
3. Click "Limit" on `docflow.documents_sent_monthly` → modal opens. Enter `999`, click Save → toast "Limit updated", row updates.
4. Click "Reset to default" in the modal → row's limit returns to catalog default (500).
5. Click "Reset" on a row → confirm dialog → usage drops to 0.
6. Click "Refresh" (top-right) → spinner runs, list re-fetches.

### 4.5 Security Center — IP Policy (Batch C)
1. Go to `/setup/security-center/ip-policy`.
2. With 0 rules → empty state visible, copy reads "all IPs are allowed by default".
3. Add rule: mode=`allow`, CIDR=`10.0.0.0/8`, label=`Office VPN`, priority=`100`. Click +. → row appears in table.
4. Try invalid CIDR like `not-a-cidr` → backend returns 400, toast shows error.
5. Toggle `is_active` off → row dims (60% opacity), toggle icon flips.
6. Click trash icon → confirm → row disappears, toast "Rule deleted".

### 4.6 Security Center — Password Policy (Batch C)
1. Go to `/setup/security-center/password-policy`.
2. Confirm two columns: "Strength requirements" (min length, 4 toggles) + "Lifecycle" (max age, history count, **Test a password** panel).
3. Type `abc` in test input → click "Test" → red box with errors: "Must be at least 8 characters", "Must contain an uppercase letter", "Must contain a digit".
4. Type `StrongPass1!` → green box "Valid".
5. Set min_length to **3** (out of range) and click Save → toast "Policy saved" and the saved value comes back as **6** (clamped).
6. Set history_count to 999, save → returns clamped to 24.
7. Toggle `require_special=true` and save → re-test `StrongPass1` (no `!`) → invalid with "Must contain a special character".
8. Reset all toggles to defaults and save → reload, `is_default=false` (a row exists; you've explicitly saved).

### 4.7 Sales Console Page Versions (Batch D)
1. Go to `/setup/app-manager` → click into Sales Console (or any app).
2. Confirm three tabs: **Pages**, **Navigation**, **Versions**.
3. Click **Versions**. Page selector defaults to the home page.
4. Type "baseline test" in the comment box → Snapshot. Row `v1` appears with the comment.
5. Snapshot again with empty comment → `v2` appears.
6. Click "Restore" on v1 → confirm modal explains "Your current layout will be auto-snapshotted first".
7. Confirm → toast "Restored to v1". List refreshes; you now see **v3** with the `auto` badge above v2.
8. Click trash on v2 → window confirms → row disappears, toast "Version deleted".
9. Switch the page-selector dropdown → versions list re-loads for the newly selected page.

### 4.8 Navigation Manager (Batch D)
1. From the same App Detail page, click **Navigation** tab.
2. Existing nav items render as rows with: type badge, editable label, target preview, eye toggle, up/down, delete.
3. Add: label=`Test Nav`, type=`External link`, target=`https://example.com`. Click `+`. Toast "Item added"; row appears.
4. Move it up using ↑ → "Unsaved" pill appears.
5. Click "Save Order" → toast "Navigation saved", pill disappears.
6. Toggle the eye on any row → opacity dims to 60%, dirty pill returns; save again.
7. Trash the test row → row disappears; save persists.
8. Reload the page; verify all changes persist.

### 4.9 Data Operations Hub (Batch D)
1. Go to `/setup/data-operations`.
2. Confirm: title "Data Operations", 3 action tiles (Import / Export / All Jobs), 4 summary cards (Recent / Completed / Running / Failed), Recent Jobs table.
3. Click "Open" on Import Data → URL becomes `/setup/import-builder` and the existing wizard loads (regression check).
4. Back to hub → click Export Data → `/setup/export-builder`.
5. Back → click All Jobs → `/setup/jobs`.
6. Click "Refresh" → spinner runs; recent jobs re-fetch.
7. With zero jobs, table shows "No jobs yet — start with an import or export above."

### 4.10 Cross-cutting regression spot-checks
1. `/api/runtime/shell` should respond 200 with `launcherItems` reflecting your Batch B prefs and `defaultLandingApp` matching your default.
2. `POST /api/auth/login` returns `default_landing_page` + `default_app_code` (Phase 3).
3. `GET /api/runtime/modules/states` still 200 but the response carries `Deprecation: true` and `Sunset` headers (Phase 6).
4. DocFlow signing → open any prior public signing link → fields render; voiding mid-session triggers within 10s polling cycle.

---

## 5. Role-Based Testing Matrix

| Capability | `testuser@emergent.com` (Tenant Super-Admin) | Tenant Admin (e.g. `admin@democorp.com`) | `employee@democorp.com` (Non-admin) |
|---|---|---|---|
| Login + GlobalHeader visible | ✅ Lands on `/crm-platform`, full launcher | ✅ Lands on `/setup`, DocFlow-only launcher | ✅ Lands on `/setup`; launcher only shows entitled apps |
| `/setup/app-manager` (Batch B) | ✅ All apps, all controls | ✅ Tenant-entitled apps | ✅ Same as tenant-admin (self-service prefs) |
| `/setup/user-management` (Batch A) — search/list users | ✅ | ✅ | ⚠️ Page loads (read-only); the assign drawer's grant/revoke buttons return **403 + X-Permission-Required: system.assign_permissions** |
| `/setup/permission-manager` (Batch A) | ✅ Catalog + groups visible | ✅ | ✅ Read-only — no mutations on this page anyway |
| `/setup/quotas` (Batch C) — view | ✅ List + usage + super-admin records but never blocks | ✅ List + usage | ✅ List + usage |
| `/setup/quotas` — Set Limit / Reset | ✅ | ✅ (via tenant_admin sentinel) | ❌ **403 + X-Permission-Required: system.assign_permissions** |
| `/setup/security-center/ip-policy` — list | ✅ | ✅ | ✅ |
| `/setup/security-center/ip-policy` — create/patch/delete | ✅ | ✅ | ❌ **403** |
| `/setup/security-center/password-policy` — view + validate test | ✅ | ✅ | ✅ |
| `/setup/security-center/password-policy` — save policy | ✅ | ✅ | ❌ **403** |
| `/setup/app-manager/{appId}` Versions tab — snapshot/restore/delete | ✅ | ✅ | ⚠️ Gated by `app_manager` app-access. If non-admin tenant lacks the app → 403 on all 5 endpoints; otherwise 200. |
| `/setup/app-manager/{appId}` Navigation tab — add/save | ✅ | ✅ (existing API allowed admins) | ⚠️ Same as Versions — gated by `app_manager` access. |
| `/setup/data-operations` (Batch D) | ✅ All tiles + jobs | ✅ | ✅ Renders; backend `/api/data-operations/jobs` enforcement is unchanged. |
| Tenant-isolation: testuser sees employee's data | ❌ should NOT (super-admin is tenant-scoped, not platform-scoped). | ❌ | ❌ |
| Tenant-isolation: employee sees testuser's data | ❌ | ❌ | ❌ — verify via `GET /api/platform/me/app-preferences` (returns 0 rows from other tenant) and `GET /api/platform/security/ip-policies`. |

### Quick 403 sanity checks (run as `employee@democorp.com`)
```
PUT  /api/platform/quotas/docflow.documents_sent_monthly  body {"limit":1}
PUT  /api/platform/security/password-policy               body {"min_length":12}
POST /api/platform/security/ip-policies                   body {"mode":"deny","cidr":"1.2.3.4/32"}
POST /api/platform/users/{any-user-id}/permission-groups  body {"group_id":"any"}
```
All four MUST return **403** with response header `X-Permission-Required: system.assign_permissions`.

### Quick 429 sanity check (toggling enforcement)
```
# As super-admin in a shell:
export PLATFORM_QUOTA_ENFORCEMENT_ENABLED=true   # then restart backend
PUT /api/platform/quotas/docflow.documents_sent_monthly body {"limit":2}
# Use any endpoint wired to enforce_quota("docflow.documents_sent_monthly")
# (none wired in production yet — wire one ad-hoc or use the test in
# /app/backend/tests/test_round2_batchC_quotas_security.py::TestQuotaEnforcementDecorator)
# 3rd call returns 429 with X-Quota-Key/Limit/Usage/Period headers.
```

---

## 6. Pytest one-shot regression
```bash
cd /app/backend && python -m pytest \
  tests/test_tenant_scope.py \
  tests/test_round1_app_gates.py \
  tests/test_tenant_id_body_guard.py \
  tests/test_phase6_deprecation.py \
  tests/test_round2_batchA_permissions.py \
  tests/test_permission_enforcement.py \
  tests/test_round2_batchB_user_prefs.py \
  tests/test_round2_batchC_quotas_security.py \
  tests/test_round2_batchD_page_versions.py \
  -q
```
Expected: **145 passed** (zero failures, zero skipped).

---

## 7. Known Open Items (NOT regressions — backlog)
- Pre-existing `ActivityService.create_activity` 500 (`_id` ObjectId leak) — P2.
- `enforce_quota` decorator shipped but not yet attached to the actual document-send endpoints — P1 follow-up.
- Concurrent-snapshot race window in page-versions (no atomic counter yet) — P2.
- IP-policy priority tie-break within a single mode is first-seen-wins — P3.

---

_Last updated: May 1, 2026 — End of Round 2 (Batches A → D). Total backend coverage: 145 pytest cases across 9 files, all green._
