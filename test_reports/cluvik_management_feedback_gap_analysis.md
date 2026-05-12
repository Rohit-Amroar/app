# Salesforce-Style RBAC — Management Feedback Gap Analysis
**Date:** Feb 12, 2026
**Author:** E1 (validation against the post-management-review feedback)
**Scope:** Verify the 12 explicit pain-points raised in the management review against the *actually shipped* code.

> Verdict legend
> - ✅ **Fully done** — matches Salesforce semantics
> - 🟨 **Partial** — backend logic done but UI / discoverability still inconsistent
> - ❌ **Still pending** — clearly does not match the requested behaviour
> - 🛈 **Intentional difference** — diverges on purpose, documented

---

## 1. Point-by-Point Comparison

### F-1. "I have no option to **Edit** a user (change email, name, etc.)"
| Aspect | Status | Evidence |
|---|---|---|
| Edit button on `UserDetailPage` | ❌ Pending | `/app/frontend/src/pages/UserDetailPage.jsx` lines 358-405 — header only shows *Back / Refresh / Status badge*. No Edit. |
| `PATCH /api/users/{id}` backend endpoint | 🟨 Exists for limited fields (role_id, status) but **email / first_name / last_name are not exposed** as editable. |
| Salesforce parity | ❌ — SF user record always has an inline Edit form. |

**Recommended fix:** Add an "Edit User" dialog on `UserDetailPage` (first_name, last_name, email, phone, time-zone, locale, manager/role_id). Backend: extend the existing user PATCH to accept these fields with email-uniqueness check.

**Effort:** ~3 hrs (1 hr backend, 2 hrs UI).

---

### F-2. **"Why does it say *System Admin* as a Role? System Admin is a permission, not a role."**
| Aspect | Status | Evidence |
|---|---|---|
| Backend still seeds System Administrator as a `roles` row | ❌ Pending | `/app/backend/modules/users/services/__init__.py` lines 180-197 — `seed_roles()` inserts `id="system_administrator", name="System Administrator", is_system_role=True`. |
| Roles API returns it to FE | ❌ | `GET /api/roles` lists it → `RolesHierarchyPage` shows it under the role tree. |
| User Detail "Role" badge | ❌ | `UserDetailPage.jsx` line 471-475 — `<Badge>System Administrator</Badge>` rendered as the user's "Role". |
| Salesforce parity | ❌ — SF *never* shows System Administrator inside Roles UI; only inside Profiles/Permission Sets. |

**Recommended fix (3 parts):**
1. `seed_roles()` should seed ONLY hierarchical positions (e.g. CEO / VP Sales / Sales Manager / Sales Rep). System Administrator entry must be **removed** from the `roles` collection.
2. Migration: rewrite existing `users.role_id == 'system_administrator'` to `None` (or assign them to a hierarchy role like "Executive") and **ensure they hold the System Administrator permission set** in `user_permission_sets` (which the R1 migration already does, but we should make it idempotent).
3. UserDetailPage Overview "Role" field must show the **hierarchy role** only; the System Admin badge must come from a separate "Permission Sets" chip row.

**Effort:** ~5 hrs (migration script + UI cleanup + harness re-run).

---

### F-3. **"In Permission Set tab, why does the Source say `role`? It should say `Assigned`."**
| Aspect | Status | Evidence |
|---|---|---|
| `GET /api/users/{id}/permission-sets` returns `source: "role"` | ❌ Pending | `/app/backend/modules/users/api/permission_sets_routes.py` lines 478-495 — synthesises a fake row with `source: "role"` for backward compat. |
| Rendered as a grey "role" badge | ❌ | `UserDetailPage.jsx` line 724-727. |
| Salesforce parity | ❌ — SF only shows directly-assigned permission sets in this list. |

**Recommended fix:** Delete the "role-derived" synthetic permission-set row (lines 478-495). After F-2 migration users will have the System Administrator PS as a **direct** assignment in `user_permission_sets`, so the tab will naturally show `Source: direct` → relabel that badge to "Assigned".

**Effort:** ~1 hr.

---

### F-4. **"I cannot create a new Permission Set."**
| Aspect | Status | Evidence |
|---|---|---|
| Backend `POST /api/permission-sets` exists | ✅ | `permission_sets_routes.py` line 198. |
| Editor page `/setup/security-center/permission-sets/new` exists | ✅ | `PermissionSetEditor.jsx` lines 21-79 — full per-object Visible/Create/Read/Edit/Delete/ViewAll/ModifyAll editor + FLS. |
| **Setup Dashboard has no tile for Permission Sets** | ❌ Pending | `/app/frontend/src/pages/Setup/components/SetupDashboard.jsx` lines 415-450 — Access & Security section only shows: Users / Roles & Hierarchy / Sharing Settings / Security Center / RBAC Migration. **"Permission Sets" tile is missing.** This is exactly why the manager could not find the create button. |
| List page has "+ New Permission Set" button | ✅ | `PermissionSetsList.jsx` line 58-64. |
| Salesforce parity | 🟨 — page exists, but discoverability fails. |

**Recommended fix:** Add a "Permission Sets" tile to the Setup Dashboard Access & Security group, pointing to `/setup/security-center/permission-sets`. Also add a sidebar quick-link inside `SetupPage.jsx`.

**Effort:** ~30 min.

---

### F-5. **"I am assigned System Admin but the Effective Access table shows Update unchecked while ModifyAll is checked. That's wrong."**
| Aspect | Status | Evidence |
|---|---|---|
| New `/api/rbac/users/{id}/effective-access` correctly implies all rights when `modify_all=true` | ✅ Fixed in R1 | `rbac_migration_routes.py` lines 247-255 — *Modify-All ⇒ view_all + read + visible + edit + create + delete*. |
| But UserDetailPage **also still renders** the legacy aggregated table from `/api/users/{id}/effective-access` (no ModifyAll propagation) | ❌ Pending | `UserDetailPage.jsx` lines 1019-1083 — second table titled "Effective Object Permissions" rendered after the R1 table. **This is the table the manager looked at.** |
| Two side-by-side tables with conflicting results | ❌ — clear UX bug. |

**Recommended fix:** Remove the legacy "Effective Object Permissions" card (lines 1019-1083) AND the "Access Sources Summary (legacy view)" card (lines 966-1016). The R1 "Aggregated Object Permissions" table is now the canonical view. Either delete or migrate the legacy `/api/users/{id}/effective-access` endpoint as well.

**Effort:** ~1.5 hrs (delete UI sections + smoke test).

---

### F-6. **"Permission Bundle vs Permission Set is not clear."**
| Aspect | Status | Evidence |
|---|---|---|
| Both concepts exist and CRUD pages exist | ✅ | `access-bundles` + `permission-sets` routes. |
| **No on-page explanation of the relationship** | ❌ | UI shows two tabs side-by-side without explaining that a Bundle = collection of Permission Sets. |
| Salesforce uses Permission Set Group (PSG) ≈ our Permission Bundle | 🛈 Intentional naming, but the manager preferred "Permission Set Group" terminology mentally. |

**Recommended fix:** 
- Add an info banner on both tabs: *"A Permission Bundle (Salesforce Permission Set Group) is a saved combination of Permission Sets that you assign to a user in one click."*
- Optionally rename "Permission Bundle" → "Permission Set Group" everywhere (12 occurrences across FE/BE).

**Effort:** Banner only: 30 min. Full rename: ~3 hrs.

---

### F-7. **"System Administrator must NOT appear in the Roles list."**
Same root cause as F-2. Once `seed_roles()` is cleaned up and existing rows migrated, the Roles UI will only show hierarchy roles (Marketing Manager, Sales Rep, CEO, etc.).

---

### F-8. **"Why is 'Hierarchy and Permissions' shown as the same thing in user assignment?"**
| Aspect | Status | Evidence |
|---|---|---|
| User Detail still has both a "Role" badge (hierarchy) AND "Permission Sets" tab — separated, good | ✅ | `UserDetailPage.jsx`. |
| But the **Effective Access tab** mixes hierarchy + capability resolution in one screen, and the labels don't clearly separate the two | 🟨 Partial | R1 banner (lines 798-809) DOES explain it, but the cards below still mix capability + record-visibility tables. |
| **Edit-user flow does not exist** (see F-1), so we cannot validate the "manager assignment" UX. | ❌ |
| Salesforce parity | 🟨 — concepts separated, but no clean "Edit User → step 1 (Role) / step 2 (Permission Sets)" wizard. |

**Recommended fix:** Inside the upcoming Edit-User dialog (F-1), use two clearly-titled sections:
- **Hierarchy:** Role (dropdown, hierarchical), Manager.
- **Permission Sets:** multi-select chip control with system-admin sentinel.

---

### F-9. **"There should be a default *System Admin permission set* with everything ticked, that the user can clone."**
| Aspect | Status | Evidence |
|---|---|---|
| Backend seeds a System Administrator PS | ✅ | `permset_system_administrator` with all 7 objects view_all+modify_all (`seed_permission_sets()` lines 215-232). |
| But seed is limited to 6 standard objects only — **does not auto-grant rights to custom/new objects added later** | ❌ | Salesforce's System Admin profile is dynamic — covers every object. |
| **Clone button** in `PermissionSetsList` | ❌ Pending | List page has only View / Edit. No Clone action. |
| System PS cannot be edited (correct), but can also NOT be cloned (wrong) | ❌ |

**Recommended fix:**
1. Replace the static 6-object seed with a dynamic resolver: `_grant_all_objects(tenant_id)` that iterates `db.objects` and grants everything. Run on tenant creation + on `objects.insert_one` (event hook).
2. Add **Clone** action to `PermissionSetsList` (button + backend `POST /api/permission-sets/{id}/clone`).
3. Add a `is_admin_capability` flag UI badge on the System Admin PS card.

**Effort:** ~4 hrs.

---

### F-10. **"Records vs Metadata must be controlled separately."**
| Aspect | Status | Evidence |
|---|---|---|
| Record-plane = Roles + Sharing Engine + OWD | ✅ | `sharing_rule_engine.py` (Owner / Hierarchy / Criteria / Group). |
| Metadata/Capability-plane = Permission Sets + FLS | ✅ | `permission_sets_routes.py` with `permissions[]` + `field_permissions{}` + `system_permissions{}`. |
| UI communicates the separation | 🟨 Partial | R1 banner exists, but Setup landing doesn't have a "concept map" — the 5 tiles (Users / Roles / Sharing / Security Center / RBAC Migration) don't tell a story. |
| Salesforce parity | ✅ Conceptually correct. 🟨 Visually unclear. |

**Recommended fix:** Add a top-of-page educational block on the Setup Dashboard's Access & Security section:
> *"**Roles** control what records each user can see (hierarchy + sharing).*
> *"**Permission Sets** control what each user can do (objects, fields, setup pages).*
> *"Most users get **one** Role and **one or more** Permission Sets."*

**Effort:** ~20 min.

---

### F-11. **"I don't need Profile, but I need Permission Set."**
| Aspect | Status |
|---|---|
| We do **not** have a Profile concept at all | ✅ Fully aligned. The handoff explicitly removed Profile in Phase R1 — only Permission Sets exist. |

---

### F-12. **"Object Settings inside a Permission Set should let me pick Record Types, FLS, View All / Modify All."**
| Aspect | Status | Evidence |
|---|---|---|
| Object permission grid (CRUD + view_all + modify_all) | ✅ | `PermissionSetEditor.jsx`. |
| Field-Level Security per field | ✅ | Lines 41-43, `fieldPermissions` state + UI. |
| **Record-Type permissions per object** | ❌ Pending — known limitation **Backlog B3**. | `permission_sets` schema does not have a `record_type_permissions: {object: [recordTypeId,…]}` field. |
| Salesforce parity | 🟨 Partial — CRUD + FLS ok, Record Type binding missing. |

**Recommended fix (B3):** Extend `PermissionSet` model with `record_type_permissions: Dict[str, List[str]]`. Augment editor with a "Record Types" sub-panel per object that lists available record types for that object and lets you tick them. Enforce in `records_routes.py` upon record creation.

**Effort:** ~5 hrs.

---

## 2. Aggregated Status

| Category | ✅ Done | 🟨 Partial | ❌ Pending |
|---|---|---|---|
| User Edit flow | — | — | F-1 |
| "System Admin" as Role | — | — | F-2 / F-7 (single root cause) |
| Permission Set "Source: role" badge | — | — | F-3 |
| Discoverability of Permission Set creation | — | F-4 | — |
| Modify-All ⇒ all-rights propagation | F-5 (backend) | F-5 (UI duplicates legacy table) | — |
| Bundle vs Set clarity | — | F-6 | — |
| Hierarchy / Capability separation | F-11 | F-8 / F-10 (visual) | — |
| System Admin PS as clonable default | F-9 (seed exists) | — | F-9 (clone + dynamic) |
| Records vs Metadata separation | F-10 (logic) | F-10 (UX) | — |
| Record Types in Permission Sets | — | — | F-12 (B3) |

**Headline score:** 8 of 12 feedback items still have user-visible gaps.

---

## 3. Intentional Differences (call-outs)

- **Permission Bundle** is named differently than Salesforce's "Permission Set Group" — this was a conscious naming choice early in Phase R1. We can rename if management prefers the SF term.

---

## 4. Recommended Closure Plan ("Sec phase final")

Order the work so a clean demo can be given to management in **a single sitting**:

| # | Task | Risk | Est. |
|---|---|---|---|
| 1 | F-2 / F-7: Clean `seed_roles()` + migrate existing System Admin users to PS-only assignment + remove `'system_administrator'` row from roles | HIGH (touches every legacy admin user) | 3h |
| 2 | F-3: Drop synthetic `source: "role"` PS row in `GET /users/{id}/permission-sets` | LOW | 30m |
| 3 | F-5: Remove the two legacy Effective-Access cards (lines 966-1083) | LOW | 1h |
| 4 | F-1: Add Edit-User dialog with first_name / last_name / email / role_id / manager | MED | 3h |
| 5 | F-4 + F-10: Add Permission Sets tile to Setup Dashboard + educational banner | LOW | 30m |
| 6 | F-9 part 1: Add **Clone** button + `POST /permission-sets/{id}/clone` | LOW | 1.5h |
| 7 | F-9 part 2: Dynamic all-object seeding for System Administrator PS | MED | 2h |
| 8 | F-12 (B3): Record-Type permissions in Permission Set editor | MED | 5h |
| 9 | Re-run `/app/backend/tests/cluvik_security_harness.py` end-to-end (30/30 required) | — | 30m |
| 10 | Take fresh screenshots and update `cluvik_manual_security_testing_guide.md` | — | 30m |

**Total est.:** ~17h to close everything. Most of the FE items (1, 2, 3, 4, 5, 6) total ~9h and would already give management a clean demo of the 8 hot items.

---

## 5. What Aligns With Salesforce Already (positive notes)

- ✅ Roles → hierarchy + record visibility (`data_visibility: view_own / view_subordinate / view_all`).
- ✅ Permission Sets → CRUD + FLS + system_permissions.
- ✅ Permission Set CRUD UI is functionally complete (Visible / Create / Read / Edit / Delete / View All / Modify All per object).
- ✅ FLS grid per field (hidden / read-only / editable).
- ✅ `is_system_admin` resolution order: super_admin → permission_set → legacy_role (capability source surfaced in UI badge).
- ✅ Profile concept never existed — clean SF-style separation.
- ✅ Backend admin enforcement (`_ensure_admin` / `is_system_admin`) is exclusively capability-based after R1.
- ✅ `cluvik_security_harness.py` keeps S1-S10 at 29/30 green.

---

## 6. Conclusion

The Phase R1 architectural refactor was **correct** at the backend layer (capability vs hierarchy fully decoupled), but the **UI surface and seed data still leak the old role-based concepts** — which is exactly what management noticed.

Closing the 9 hours of FE/seed/migration work above will get every visible "System Admin = role" reference removed and finally make the UX match the SF mental model the team is asking for. After that, only B3 (Record-Type binding in Permission Set) remains as a true backlog item.
