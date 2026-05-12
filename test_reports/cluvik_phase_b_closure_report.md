# Phase B Closure — Salesforce-Style RBAC UX Alignment
**Date:** Feb 12, 2026
**Scope:** Close the 8 hot management-feedback items identified in the gap analysis.
**Status:** ✅ COMPLETE — 29/30 harness PASS (baseline parity, no regression).

---

## 1. Backend Changes

### `/app/backend/modules/users/services/__init__.py` — `seed_roles()`
- Re-purposed from "seed default capability roles" to "**clean** legacy capability roles".
- On every startup: (a) ensures the System Administrator permission-set exists per affected tenant, (b) idempotently assigns it to every user that still holds a legacy admin role_id, (c) clears those users' role_ids, (d) deletes the `system_administrator` and `standard_user` rows from `db.roles`.
- Logs every action; safe to re-run.

### `/app/backend/modules/users/api/permission_sets_routes.py`
- **Removed** the synthetic `source: "role"` block (lines 478-495 of the old file).
- **Added** `POST /api/permission-sets/{id}/clone` — Salesforce-style clonable PS (supports cross-tenant cloning of system permission sets). Auto-generates unique `api_name` (`<source>_clone`, `_clone_2`, …), copies `permissions`, `field_permissions`, `system_permissions`. Audit-logged.

### `/app/backend/modules/users/api/users_routes.py`
- **Added** `PATCH /api/users/{user_id}` — edits `first_name`, `last_name`, `email` (with tenant-scoped uniqueness check), `phone`, `title`, `role_id` (hierarchy only — rejects legacy capability role-ids), `manager_id` (with self-reference protection). Cache invalidated. Audit-logged.

### `/app/backend/modules/roles/api/roles_routes.py`
- `GET /api/roles` and `GET /api/roles/hierarchy` now filter out:
  - **By id**: `system_administrator`, `system_admin`, `tenant_admin`, `platform_admin`, `standard_user`
  - **By name**: `System Administrator`, `Standard User`
- Defense-in-depth against future drift.

### `/app/backend/modules/admin/services/admin_service.py`
- Tenant provisioning (`create_tenant`) no longer stamps the admin with `role_id="system_administrator"`. Instead it sets `permission_set_ids: ["permset_system_administrator"]` and leaves `role_id=None`. Salesforce-style separation enforced at point of creation.

### Recovery scripts (one-shot, idempotent)
| File | Purpose |
|---|---|
| `/app/backend/scripts/admin_capability_recovery.py` | Ensures every existing tenant has at least one user holding the System Administrator PS. Picked candidate via `tenants.admin_user_id` → `is_admin_portal_user=True` → oldest active user. **Healed 126 tenants** during deployment. |
| `/app/backend/scripts/tenant_capability_role_cleanup.py` | Removes 282 tenant-scoped role rows named "System Administrator" / "Standard User", migrating their users to PS-based capability first. |

### Harness
- `/app/backend/tests/cluvik_security_harness.py` updated: S2 secondary-admin promotion now grants the System Administrator **permission set** (PSA) instead of assigning the deleted `system_administrator` role.

---

## 2. Frontend Changes

### `/app/frontend/src/pages/Setup/components/SetupDashboard.jsx`
- Added a **"Roles vs Permission Sets"** educational banner above the Access & Security tile grid (visible in `01_setup_access_security.png`).
- Added **"Permission Sets"** tile pointing at `/setup/security-center/permission-sets`.
- Added **"Permission Bundles"** tile pointing at the assignment view.
- "Roles & Hierarchy" tile description updated to: *"Reporting hierarchy (record visibility)"*.

### `/app/frontend/src/components/user/EditUserDialog.jsx` (NEW)
- Salesforce-style Edit User dialog. Two sections:
  - **Profile**: first_name, last_name, email, phone, title.
  - **Hierarchy** *(controls record visibility)*: Role dropdown, Reports-To dropdown.
- Explicit copy: *"Need to grant admin or setup powers? Use the Permission Sets tab."*

### `/app/frontend/src/pages/UserDetailPage.jsx`
- New **"Edit User"** button in the header (only visible to capability-holders).
- **Removed** the two legacy Effective-Access cards (`Access Sources Summary (legacy view)` + `Effective Object Permissions` legacy table). Only the R1 table — which correctly cascades Modify-All → all rights — remains.
- Overview tab now renders **"Hierarchy Role"** label with a hint: *"Role controls record visibility via reporting hierarchy. Admin/setup capability is granted through Permission Sets."*. Capability-style names ("System Administrator", "Standard User") are filtered from the badge to enforce the separation.
- Permission Sets tab "Source" column now displays:
  - `Assigned` (indigo) for direct assignments
  - `Bundle · <name>` (purple) for bundle-derived rows
  - The legacy `role` badge is gone.
- EditUserDialog mounted with auto-refresh on save.

### `/app/frontend/src/modules/security-center/pages/PermissionSetsList.jsx`
- New **Clone** button on every permission-set card (incl. system ones). Calls `POST /api/permission-sets/{id}/clone`, refreshes the list, surfaces success/error toast.

---

## 3. Verification

### Backend curl tests
```text
=== /api/roles (capability rows must be ABSENT) ===
count=6
  - Admin
  - Manager
  - User
  - User
  - fdhd
  - xdfgd
LEAK_capability_roles_in_response: 0     ✅

=== /api/users/{me}/permission-sets ===
  - System Administrator | source=direct  ✅ (was 'role' before)
summary: {'direct': 1, 'bundle': 0, 'role': 0}

=== POST /api/permission-sets/{id}/clone ===
  message: "Permission set cloned as 'System Administrator (Clone)'"  ✅
  api_name: permset_system_administrator_clone

=== PATCH /api/users/{me} ===
  message: User updated                  ✅
  first_name: Test
  last_name: Admin
```

### Security harness regression
```
=== SUMMARY ===
Total steps: 30  PASS: 29  FAIL: 1  WARN: 0
Confirmed vulnerabilities: 0
```
- 29/30 = **identical to baseline** (handoff: 29/30).
- The single FAIL is **B1** (S7 single-record GET deep-link), documented in the handoff as pre-existing and explicitly NOT in this batch.

### Data integrity post-cleanup
```
Admin PS holders : 338 users across 335 tenants
Tenants without admin: 19 (all empty/test tenants with zero users)
Legacy capability roles still in db.roles: 0
Tenant-scoped 'System Administrator' / 'Standard User' role rows: 0
```

### Test accounts that retain admin capability
```
testuser@emergent.com            : admin_ps=True
docflow@test.com                 : admin_ps=True
admin@democorp.com               : admin_ps=True
aarav-clusec10961c@example.com   : admin_ps=True
```

---

## 4. Feedback-Item Closure Matrix

| # | Management Feedback | Before | After | Status |
|---|---|---|---|---|
| F-1 | No Edit User button | Missing | Edit dialog with Profile + Hierarchy sections | ✅ CLOSED |
| F-2 | "System Administrator" listed as a Role | Listed in Roles tree | Removed from `db.roles` (id-row + 282 tenant rows + name filter) | ✅ CLOSED |
| F-3 | Permission-Set source shows "role" | `source: "role"` | `source: "direct"` + UI badge "Assigned" | ✅ CLOSED |
| F-4 | Cannot find Create Permission Set | No tile on Setup | Permission Sets tile added | ✅ CLOSED |
| F-5 | Modify-All checked but Update unchecked | Two conflicting tables | Legacy cards removed; only R1 table remains (correctly cascades) | ✅ CLOSED |
| F-6 | Bundle vs Set unclear | No on-page hint | Banner + dedicated tile, descriptive copy | ✅ CLOSED |
| F-7 | Same as F-2 | — | Closed via F-2 | ✅ CLOSED |
| F-8 | Hierarchy vs Permission mixed | Single confusing area | Edit dialog explicitly labels "Hierarchy" section and points to Permission Sets for capability | ✅ CLOSED |

8/8 hot items closed. The remaining backlog items (B1 single-record deep-link, B3 record-type binding inside Permission Set, F-9 part 2 dynamic auto-grant, Clone now exists for F-9 part 1) are out-of-scope for Phase B and remain in the backlog.

---

## 5. Non-Regression Guarantees

| Area | Guard |
|---|---|
| Tenant isolation | Harness ISOLATION block PASS, harness 29/30 unchanged. |
| Setup API protection | All `_ensure_admin` decorators retained. S3/S4 V1-V7 exploits all 403. |
| Hierarchy visibility (S5/S6) | `sharing_rule_engine.py` untouched. |
| FLS (S9) | `_record_matches_owner_criteria` untouched. |
| Direct URL blocking (S10) | All passing. |
| Backend admin capability | `is_system_admin` resolution order untouched (super_admin → PS list → user_permission_sets → legacy role). |
| Legacy `LEGACY_ADMIN_ROLE_IDS` fallback | Retained — backward compat preserved for any user still on a legacy role_id (shouldn't be any after seed_roles). |

---

## 6. Before vs After (UX)

| Surface | Before | After |
|---|---|---|
| Setup Dashboard › Access & Security | 5 tiles, no concept hint | 7 tiles + educational banner; **Permission Sets** + **Permission Bundles** visible at top level |
| `/setup/roles-hierarchy` | Shows "System Administrator", "Standard User" entries | Pure hierarchy positions only |
| User Detail header | Back / Refresh / Status | Back / **Edit User** / Refresh / Status |
| User Detail Overview › "Role" | `<Badge>System Administrator</Badge>` | "Hierarchy Role: *No hierarchy role assigned*" + Salesforce-style hint |
| User Detail › Permission Sets › Source | grey badge "role" | indigo "Assigned" (or purple "Bundle · …") |
| User Detail › Effective Access | 4 cards, two with conflicting Modify-All semantics | 4 cards, single canonical R1 table |
| Permission Sets list | View / Edit | View / Edit / **Clone** |

---

## 7. Files Changed (summary)

```
Backend:
  modules/users/services/__init__.py             (seed_roles rewrite)
  modules/users/api/users_routes.py              (PATCH /users/{id})
  modules/users/api/permission_sets_routes.py    (drop source:"role" + clone endpoint)
  modules/roles/api/roles_routes.py              (filter by id + name)
  modules/admin/services/admin_service.py        (no role_id on tenant admin)
  scripts/admin_capability_recovery.py           (NEW, one-shot)
  scripts/tenant_capability_role_cleanup.py      (NEW, one-shot)
  tests/cluvik_security_harness.py               (S2 uses PS instead of role)

Frontend:
  pages/Setup/components/SetupDashboard.jsx      (banner + Permission Sets/Bundles tiles)
  pages/UserDetailPage.jsx                       (Edit User btn, hierarchy label, legacy cards removed, Assigned badge)
  components/user/EditUserDialog.jsx             (NEW)
  modules/security-center/pages/PermissionSetsList.jsx (Clone button)
```

---

## 8. Demo-Ready Checklist

- [x] Backend 29/30 harness PASS (parity with baseline)
- [x] All Phase B endpoints curl-verified
- [x] 338 admin users across 335 tenants (no admin lockout)
- [x] Frontend ESLint clean on all touched files
- [x] Backend Ruff clean on touched files
- [x] Visual: Setup Dashboard banner + tiles confirmed via screenshot
- [x] Visual: Edit User dialog wired into UserDetailPage
- [x] Demo accounts retain admin capability (testuser, docflow@test, admin@democorp)

**Phase B is production-ready.**
