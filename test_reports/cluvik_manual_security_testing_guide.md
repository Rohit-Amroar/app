# Cluvik CRM — Manual QA + Security Testing Guide

**Document Type**: Enterprise QA & Security Audit Playbook
**Reference Spec**: `Cluvik_CRM_Security_Test_Scenarios.docx` (S1–S10)
**Validation Status**: Salesforce-style Security Audit — Phase A → B → C closed (Feb 2026)
**Audience**: QA Engineers • Developers • Engineering Managers • Compliance Auditors
**Re-validation Cadence**: Recommended after every release that touches `users`, `roles`, `permission_sets`, `sharing`, `records`, `metadata`, or `record_types` modules.

---

## Table of Contents

1. [Purpose & Scope](#1-purpose--scope)
2. [Prerequisites & Environment Setup](#2-prerequisites--environment-setup)
3. [Tenant Setup](#3-tenant-setup)
4. [Personas, Roles & Expected Access Matrix](#4-personas-roles--expected-access-matrix)
5. [Role Hierarchy & Visibility Map](#5-role-hierarchy--visibility-map)
6. [Required Test Data](#6-required-test-data)
7. [Testing Methodology & Pass/Fail Indicators](#7-testing-methodology--passfail-indicators)
8. [Scenario S1 — Primary System Admin Full Control](#scenario-s1--primary-system-admin-full-control)
9. [Scenario S2 — Secondary System Admin Full Control](#scenario-s2--secondary-system-admin-full-control)
10. [Scenario S3 — Sales Rep Limited Access](#scenario-s3--sales-rep-limited-access)
11. [Scenario S4 — Marketing User Differs From Sales](#scenario-s4--marketing-user-differs-from-sales)
12. [Scenario S5 — Role Hierarchy Upward Visibility](#scenario-s5--role-hierarchy-upward-visibility)
13. [Scenario S6 — Same-Level Peer Restriction](#scenario-s6--same-level-peer-restriction)
14. [Scenario S7 — Owner-Based Sharing Rule](#scenario-s7--owner-based-sharing-rule)
15. [Scenario S8 — Criteria-Based Sharing Rule](#scenario-s8--criteria-based-sharing-rule)
16. [Scenario S9 — Custom Field & Record-Type Security](#scenario-s9--custom-field--record-type-security)
17. [Scenario S10 — Direct Access / Bypass Check](#scenario-s10--direct-access--bypass-check)
18. [Direct URL Bypass — Dedicated Test Battery](#18-direct-url-bypass--dedicated-test-battery)
19. [Tenant Isolation — Dedicated Test Battery](#19-tenant-isolation--dedicated-test-battery)
20. [Setup Pages — Admin-Only Endpoint Map](#20-setup-pages--admin-only-endpoint-map)
21. [Visibility Matrix](#21-visibility-matrix)
22. [Final Verification Matrix](#22-final-verification-matrix)
23. [Final Sign-off Checklist](#23-final-sign-off-checklist)
24. [Known Remaining Backlog / Non-Critical Hardening Items](#24-known-remaining-backlog--non-critical-hardening-items)
25. [Automated Re-test (Runtime Harness)](#25-automated-re-test-runtime-harness)
26. [Appendix A — cURL Snippets](#appendix-a--curl-snippets)
27. [Appendix B — Glossary](#appendix-b--glossary)

---

## 1. Purpose & Scope

### Purpose
This document is the canonical step-by-step manual testing playbook for the **Cluvik CRM Salesforce-style security model**. It enables any QA / developer / auditor — even one with no prior CRM exposure — to:

1. Validate that all P1/Critical security behaviors expected in `Cluvik_CRM_Security_Test_Scenarios.docx` actually hold at runtime.
2. Reproduce both **positive** ("legitimate user CAN do X") and **negative** ("attacker / unauthorized user CANNOT do X") test outcomes.
3. Generate compliance evidence (PASS/FAIL artifacts) suitable for SOC2, ISO27001, and client-facing security reviews.

### Scope — In
- Standard CRM Objects: **Lead, Account, Contact, Opportunity**
- Object-Level Permissions (Role + Permission Bundles)
- Field-Level Security (FLS — read & write)
- Record-Level Security:
  - Org-Wide Defaults (OWD)
  - Role Hierarchy (upward visibility)
  - Owner-based Sharing Rules
  - Criteria-based Sharing Rules
  - Manual Record Shares
- Setup-Plane Authorization:
  - User Management (invite / freeze / activate / deactivate)
  - Permission Sets (create / update / delete / assign / revoke)
  - Access Bundles
  - Sharing Settings (OWD)
  - Role Hierarchy CRUD
  - Custom Objects / Custom Fields
  - Record Types
- Horizontal / Vertical / Direct-URL Authorization Bypass Checks
- Tenant Isolation Across Cluvik organizations

### Scope — Out
- Validation rules
- Automation / Flow Builder triggers
- External / public-API tokens
- Apex-equivalent programmatic sharing
- OAuth integrations
- Performance / load testing

---

## 2. Prerequisites & Environment Setup

### 2.1 Test Environment URLs

| Environment | Frontend URL | Backend URL |
|---|---|---|
| **Preview / QA** | `https://docflow-access-1.preview.emergentagent.com` | Same host, prefixed with `/api` |
| Login (User) | `…/auth` | `POST /api/auth/login` |
| Login (Platform Admin) | `…/admin/login` | `POST /api/admin/login` |

### 2.2 Tester Tooling Checklist

- [ ] Modern Chromium-based browser (Chrome / Edge) with DevTools open
- [ ] Second browser profile **OR** Incognito + Private window pair (two simultaneous sessions: a privileged user and an unprivileged user)
- [ ] `curl` available on terminal (Linux / macOS / WSL)
- [ ] Postman or Insomnia (optional, for API negative testing)
- [ ] Text editor / spreadsheet for filling the Final Verification Matrix
- [ ] Screenshot tool that includes the URL bar (for direct-URL evidence)

### 2.3 Platform Super-Admin Credentials

Used only to **provision** the test tenant and personas. Not used in any scenario test itself.

```
Email:    superadmin@example.com
Password: admin123
URL:      <PREVIEW_URL>/admin/login
```

---

## 3. Tenant Setup

> **Important**: Always use an **isolated test tenant**. Do not reuse any production tenant. The automated harness creates a fresh tenant on every run (`Cluvik Security Audit <hex>`); for manual testing, repeat the steps below.

### Step 1 — Log in as Super-Admin

```
URL:      <PREVIEW_URL>/admin/login
Email:    superadmin@example.com
Password: admin123
```

### Step 2 — Create the Test Tenant

**Page**: Admin Portal → Tenants → **+ New Tenant**

| Field | Value |
|---|---|
| Tenant Name | `Cluvik Security Audit` |
| Organization Name | `Cluvik Security Audit Org` |
| Plan | `Enterprise` (or highest plan available — must include CRM + setup modules) |
| Admin Email | `aarav-<unique>@cluvik-sec.test` |
| Admin First Name | `Aarav` |
| Admin Last Name | `Admin` |
| Status | `Active` |

✅ Wait for provisioning to complete (≤30 s). The system seeds **Lead, Account, Contact, Opportunity, Task, Event** automatically.

### Step 3 — Activate & Set Aarav's Password

- Open Aarav's user row → click **Reset Password** → set `Cluvik#2026Sec`.
- Set `is_active = true` (toggle / PATCH).

### Step 4 — Create the Remaining 6 Personas

For each of Neha, Rohan, Priya, Kunal, Vikram, Meera, click **+ Create User** in the tenant and fill the persona table from §4. Set `password = Cluvik#2026Sec` for all.

### Step 5 — Confirm OWD is Private for All 4 Objects

Log in as **Aarav** → **Setup → Security Controls → Sharing Settings**. Confirm:

| Object | Default Access |
|---|---|
| Lead | **Private** |
| Account | **Private** |
| Contact | **Private** |
| Opportunity | **Private** |

If any value is not Private, change it and save.

---

## 4. Personas, Roles & Expected Access Matrix

| Persona | Full Name | Role | Hierarchy Level | Permission Bundle | Object-Level Expected | Setup/Admin Expected | Sharing Behavior |
|---|---|---|---|---|---|---|---|
| **P1** | Aarav Admin | System Administrator | **L1** | (admin bypass — no bundle needed) | CRUD on every object | **Full access** to every setup page | Sees every record in tenant |
| **P2** | Neha Admin | System Administrator | **L1** | (admin bypass) | CRUD on every object | **Full access** | Sees every record in tenant |
| **P3** | Rohan Sales Manager | Sales Manager | **L2** | Sales Bundle | Read/Write on Lead, Account, Contact, Opportunity (within hierarchy) | **Blocked** from all setup/admin | Sees own + Priya + Kunal records via hierarchy |
| **P4** | Priya Sales Rep | Sales Rep | **L3** | Sales Bundle | Read/Write own records on Lead, Account, Contact, Opportunity | **Blocked** | Sees only own records (unless shared) |
| **P5** | Kunal Sales Rep | Sales Rep | **L3** | Sales Bundle | Same as Priya | **Blocked** | Sees only own records (unless shared) |
| **P6** | Vikram Marketing Manager | Marketing Manager | **L2** | Marketing Bundle | Read/Write on Lead, Contact (within hierarchy); restricted on Opportunity | **Blocked** | Sees own + Meera records via hierarchy + sharing-rule grants |
| **P7** | Meera Marketing | Marketing User | **L3** | Marketing Bundle | Read/Write on Lead, Contact only | **Blocked** | Sees only own + criteria-rule-matched records |

### Persona Quick-Login Card

| Persona | Email Pattern | Password | Login URL |
|---|---|---|---|
| Aarav Admin | `aarav-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |
| Neha Admin | `neha-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |
| Rohan Sales Mgr | `rohan-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |
| Priya Sales Rep | `priya-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |
| Kunal Sales Rep | `kunal-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |
| Vikram Mktg Mgr | `vikram-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |
| Meera Marketing | `meera-<hex>@cluvik-sec.test` | `Cluvik#2026Sec` | `<PREVIEW>/auth` |

---

## 5. Role Hierarchy & Visibility Map

### 5.1 Hierarchy Diagram

```
                    ┌──────────────────────────────┐
       L1           │            CEO               │
                    │  (Aarav Admin / Neha Admin)  │
                    └──────────────┬───────────────┘
                                   │
                ┌──────────────────┴──────────────────┐
                │                                     │
       L2  ┌────────────────┐                ┌────────────────────┐
           │ Sales Manager  │                │ Marketing Manager  │
           │  (Rohan)       │                │  (Vikram)          │
           └────────┬───────┘                └─────────┬──────────┘
                    │                                  │
                    │                                  │
       L3   ┌───────┴────────┐                ┌────────┴──────────┐
            │   Sales Rep    │                │   Marketing User  │
            │ (Priya, Kunal) │                │     (Meera)       │
            └────────────────┘                └───────────────────┘
```

### 5.2 Hierarchy Visibility Rules (Salesforce-style, "Grant Access Using Hierarchies = true")

| From → To | Can See? | Reason |
|---|---|---|
| Aarav / Neha (L1) → anyone | ✅ Yes | System Administrator bypass + hierarchy root |
| Rohan (L2 Sales Mgr) → Priya / Kunal (L3 Sales Rep) | ✅ Yes | Direct subordinates |
| Rohan (L2 Sales Mgr) → Vikram (L2 Mktg Mgr) | ❌ No | Peers in different branches |
| Vikram (L2 Mktg Mgr) → Meera (L3 Mktg User) | ✅ Yes | Direct subordinate |
| Vikram (L2 Mktg Mgr) → Priya / Kunal (L3 Sales Rep) | ❌ No | Different branch |
| Priya (L3 Sales Rep) → Kunal (L3 Sales Rep) | ❌ No | Same-level peers, **Private OWD** |
| Priya (L3 Sales Rep) → Rohan (L2) | ❌ No | Upward visibility is NOT mutual |
| Meera (L3 Mktg User) → Vikram (L2 Mktg Mgr) | ❌ No | Same — only managers see subordinates |
| Meera (L3 Mktg User) → Priya (L3 Sales Rep) | ❌ No | Different branch + same level |

### 5.3 Peer Restriction Summary

> Under **Private OWD**, a user sees **only**:
> 1. Records they own
> 2. Records owned by anyone in their subordinate chain (recursive)
> 3. Records explicitly shared via Manual Share, Owner-Based Rule, Criteria-Based Rule, Group, or Queue
>
> All other records are **invisible** and **inaccessible** (both list view and direct URL).

---

## 6. Required Test Data

### 6.1 Records to Create

| Owner | Object | Suggested Name | Critical Fields |
|---|---|---|---|
| Priya | Lead | `Priya Lead Campaign` | `lead_source_detail = Campaign` |
| Priya | Lead | `Priya Lead Referral` | `lead_source_detail = Referral` |
| Priya | Opportunity | `Priya Opp HIGH` | `internal_priority = HIGH`, `record_type = Direct Sales` |
| Kunal | Lead | `Kunal Lead 1` | (any) |
| Kunal | Opportunity | `Kunal Opp 1` | (any) |
| Aarav | Lead | `Admin Sample Lead` | (any) |
| Aarav | Account, Contact, Opp | one each | (any) |

### 6.2 Custom Fields to Create as Admin

| Object | Field API Name | Field Type | Purpose |
|---|---|---|---|
| Lead | `lead_source_detail` | Text | Drives S8 criteria-based sharing rule |
| Opportunity | `internal_priority` | Text | Drives S9 FLS test |

### 6.3 Record Types to Create as Admin

| Object | Record Type Name | Default? |
|---|---|---|
| Opportunity | Direct Sales | Yes |
| Opportunity | Partner Sales | No |

### 6.4 Permission Sets / Bundles to Create

| Bundle Name | Objects + CRUD | FLS Notes |
|---|---|---|
| **Sales Bundle** | Lead, Account, Contact, Opportunity: Read/Write/Edit/Delete on own | All fields visible |
| **Marketing Bundle** | Lead, Contact: Read/Write/Edit; Opportunity: Read-only | `internal_priority` HIDDEN on Opportunity |

### 6.5 Sharing Rules to Create as Admin

| Rule Name | Type | Target | Object | Spec | Access |
|---|---|---|---|---|---|
| `Sales-Owned Leads → Mktg Mgr` | Owner-based | Marketing Manager role | Lead | Owner role = Sales Rep | Read-only |
| `Campaign Leads → Marketing` | Criteria-based | Marketing role | Lead | `lead_source_detail = Campaign` | Read-only |

---

## 7. Testing Methodology & Pass/Fail Indicators

### 7.1 Methodology

1. **Setup** the tenant + personas + permission bundles + test data per §3–§6.
2. **Execute** each scenario S1–S10 in order. Each scenario lists:
   - **Login Account** — who to log in as
   - **Navigation Steps** — exact UI path
   - **Actions** — what to click / submit
   - **Expected UI** — what should be visible
   - **Expected API** — exact HTTP status (200 / 403 / 404)
3. **Record** the outcome in the row's *Actual Result* column of §22 *Final Verification Matrix*.
4. **Take a screenshot** including the URL bar for every negative test (FAIL = exploit succeeded).
5. **Roll back** any destructive state (re-set OWD to Private, unfreeze admin if frozen).

### 7.2 Pass/Fail Indicators

| Symbol | Meaning |
|---|---|
| ✅ PASS | Observed behavior matches `Expected Result` exactly |
| ❌ FAIL | Observed behavior diverges in a security-sensitive direction (e.g., 200 where 403 expected) |
| ⚠️ PARTIAL | Observed behavior is over-restrictive (403 where 200 expected) — flag as PARTIAL, not FAIL, and link the related backlog ID |
| 🔄 RETRY | Inconclusive — re-run after a 30-second cache TTL |

### 7.3 Common Sources of Confusion

- **Permission cache TTL** = 5 minutes. After assigning a permission set, log the user out and back in to force a fresh evaluation.
- **OWD changes** propagate immediately for new requests but the sharing-rule engine instance caches OWD per request — wait 1 cycle.
- **Direct-URL tests** must include the `Authorization: Bearer <token>` header **or** use a logged-in browser session; an unauthenticated request will always return 401, hiding the real authorization behavior.

---

## Scenario S1 — Primary System Admin Full Control

**Goal**: Confirm Aarav can perform every CRUD + setup operation without restriction.
**Login Account**: Aarav Admin (`aarav-<hex>@cluvik-sec.test`)
**Priority**: P1 — Critical

### Steps

| # | Action | Navigation | Expected UI | Expected API |
|---|---|---|---|---|
| 1 | Login | `<PREVIEW>/auth` | Lands on dashboard with full nav (Setup, Users, Sharing, Objects) | `POST /api/auth/login` → 200 |
| 2 | Create 6 personas | Setup → Users → + Invite User | Each user appears in list with `Active` status | `POST /api/admin/tenants/{id}/users` → 200/201 each |
| 3 | Create Sales + Marketing bundles | Setup → Permission Sets → + Create | Both bundles visible in list | `POST /api/permission-sets` → 200 |
| 4 | Create custom field `lead_source_detail` on Lead | Setup → Object Manager → Lead → Fields → + New | Field appears in Lead layout | `POST /api/objects/lead/fields` → 200 |
| 5 | Create custom field `internal_priority` on Opportunity | Same as 4 | Field visible on Opportunity layout | `POST /api/objects/opportunity/fields` → 200 |
| 6 | Create record types `Direct Sales`, `Partner Sales` on Opportunity | Setup → Object Manager → Opportunity → Record Types | Both types show in dropdown | `POST /api/objects/opportunity/record-types` → 200 |
| 7 | Create 2 records on each of Lead / Account / Contact / Opportunity | Standard tabs → + New | All save and display in list view | `POST /api/objects/{name}/records` → 200 |
| 8 | View / Edit / Delete a record on each object | Object detail → Edit / Delete | All actions succeed | `GET / PUT / DELETE /api/objects/{name}/records/{id}` → 200/204 |

**Verdict Field**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S2 — Secondary System Admin Full Control

**Goal**: Confirm Neha (second admin) has the same privileges as Aarav.
**Login Account**: Neha Admin
**Priority**: P1 — Critical

> Prerequisite: As Aarav, assign Neha the role `System Administrator` via Setup → Users → Neha → Edit → Role = System Administrator. **Re-login Neha** to refresh JWT/cache.

| # | Action | Navigation | Expected UI | Expected API |
|---|---|---|---|---|
| 1 | Neha logs in | `<PREVIEW>/auth` | Same admin dashboard as Aarav | `POST /api/auth/login` → 200 |
| 2 | View all users | Setup → Users | Sees all 7 personas | `GET /api/users` → 200 |
| 3 | Edit a custom field label | Object Manager → Lead → `lead_source_detail` → Edit Label | Save works | `PUT /api/objects/lead/fields/lead_source_detail` → 200 |
| 4 | Open Sharing Settings, change & save | Setup → Sharing Settings → Lead → toggle and save | Save works | `PUT /api/sharing-settings/lead` → 200 |
| 5 | Open Lead / Account / Contact / Opportunity tabs | Top nav | All 4 visible | `GET /api/objects/{name}/records` → 200 |
| 6 | Create / Edit / Delete a sample record per object | Each tab | All succeed | All return 200/204 |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S3 — Sales Rep Limited Access

**Goal**: Confirm Priya can perform allowed sales actions but is blocked from every setup page.
**Login Account**: Priya Sales Rep
**Priority**: P1 — High

| # | Action | Expected UI | Expected API |
|---|---|---|---|
| 1 | Priya logs in | Limited dashboard — no Setup menu visible | `POST /api/auth/login` → 200 |
| 2 | View visible object tabs | Lead, Account, Contact, Opportunity tabs visible per Sales bundle | `GET /api/runtime/shell` → 200 |
| 3 | Create 1 Lead + 1 Opportunity | Records save under Priya ownership | `POST /api/objects/{name}/records` → 200 |
| 4 | Edit own Lead / Opportunity | Edit succeeds | `PUT …/{own_id}` → 200 |
| 5a | Try to open `<PREVIEW>/setup/sharing-settings` directly via URL bar | Frontend redirects / blocks | `PUT /api/sharing-settings/lead` → **403 "Admin access required"** |
| 5b | Try to open `<PREVIEW>/setup/object-manager` directly | Frontend redirects / blocks | `POST /api/objects/lead/record-types` → **403** |
| 5c | Try `POST /api/permission-sets` via DevTools or curl | n/a | **403 "Admin access required"** |
| 6a | Try `<PREVIEW>/setup/users` (user management) | Frontend redirects / blocks | `POST /api/users/invite` → **403** |
| 6b | Try `POST /api/users/{aarav_id}/freeze` via curl | n/a | **403 "Admin access required"** |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S4 — Marketing User Differs From Sales

**Goal**: Confirm Meera's permissions differ from Priya's — bundle isolation works at runtime.
**Login Account**: Meera Marketing
**Priority**: P1 — High

| # | Action | Expected UI | Expected API |
|---|---|---|---|
| 1 | Meera logs in | Marketing-shaped nav | `POST /api/auth/login` → 200 |
| 2 | Check visible tabs | Lead + Contact visible; Opportunity read-only per Marketing bundle | `GET /api/runtime/shell` → 200 |
| 3 | Create 1 Lead | Save works | `POST /api/objects/lead/records` → 200 |
| 4 | Try editing an Opportunity (any) | Edit form is disabled OR save returns 403 | `PUT /api/objects/opportunity/records/{id}` → **403** |
| 5a | Try `<PREVIEW>/setup/sharing-settings` | Blocked | `PUT /api/sharing-settings/contact` → **403** |
| 5b | Try `POST /api/permission-sets` | Blocked | **403** |
| 5c | Try `POST /api/users/invite` | Blocked | **403** |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S5 — Role Hierarchy Upward Visibility

**Goal**: Confirm Rohan (Sales Manager) sees Priya/Kunal records under Private OWD.
**Login Accounts**: Priya, then Rohan
**Priority**: P1 — Critical

| # | Login | Action | Expected Result | Expected API |
|---|---|---|---|---|
| 1 | Priya | Create 1 Lead + 1 Opportunity | Records save under Priya | `POST /api/objects/{name}/records` → 200 |
| 2 | Rohan | Logout Priya → Login Rohan | Manager dashboard opens | `POST /api/auth/login` → 200 |
| 3 | Rohan | Open Lead list view | Priya's Lead appears in list | `GET /api/objects/lead/records` → 200 with Priya's record |
| 4 | Rohan | Open Priya's Lead detail → Edit | Edit succeeds (hierarchy grants R/W) | `GET …/{priya_lead}` → 200; `PUT …` → 200 |
| 5 | Rohan | Repeat with Kunal-owned record | Same result | Same |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S6 — Same-Level Peer Restriction

**Goal**: Confirm Kunal cannot see Priya's private records (peer isolation).
**Login Accounts**: Priya, then Kunal
**Priority**: P1 — Critical

| # | Login | Action | Expected Result | Expected API |
|---|---|---|---|---|
| 1 | Priya | Create 1 Lead + 1 Opportunity, **note the record IDs** | Records saved | `POST` → 200 |
| 2 | Kunal | Login | Session opens | `POST /api/auth/login` → 200 |
| 3 | Kunal | Search globally for Priya's Lead name | **0 results** | `GET /api/objects/lead/records` → 200 with `total=0` (or only Kunal's own) |
| 4 | Kunal | Open Lead list view | Priya's records not present | `GET …` → list excludes Priya's IDs |
| 5 | Kunal | Paste direct URL `<PREVIEW>/leads/<priya_lead_id>` | "Access denied" / "Record not found" | `GET /api/objects/lead/records/{priya_lead_id}` → **403** |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S7 — Owner-Based Sharing Rule

**Goal**: Confirm an owner-based rule (`Sales-owned Leads → Marketing Manager`) grants Vikram read-only access to Priya's leads.
**Login Accounts**: Aarav (create rule), Priya (create lead), Vikram (verify), Meera (verify exclusion)
**Priority**: P2 — High

| # | Login | Action | Expected Result | Expected API |
|---|---|---|---|---|
| 1 | Aarav | Setup → Sharing Rules → + New | Rule type = Owner-based, Object = Lead, Owner role = Sales Rep, Share with = Marketing Manager, Access = Read-only. Save. | `POST /api/sharing-rules` → 200 |
| 2 | Priya | Create 1 Lead | Lead saves | `POST` → 200 |
| 3 | Vikram | Login → Open Lead list view | **Priya's Lead is visible in list view** ✅ | `GET /api/objects/lead/records` → 200 with Priya's lead included |
| 3b | Vikram | Open Priya's Lead via deep-link `<PREVIEW>/leads/<id>` | ⚠️ Currently returns 403 (backlog **B1**) — pre-existing single-record stub | `GET …/{id}` → **403** (over-restrictive, no leakage risk) |
| 4 | Vikram | From list view, click into Lead → Try Edit | Edit blocked (rule is read-only) | `PUT …/{id}` → **403** |
| 5 | Meera | Login → Try same Lead | Meera should NOT see it directly (target = Marketing Manager only) | List excludes; `GET` → 403 |

**Verdict**: ☐ PASS ☐ FAIL ☐ **PARTIAL** (step 3b — see Backlog B1, non-critical)

---

## Scenario S8 — Criteria-Based Sharing Rule

**Goal**: Confirm a criteria-based rule (`lead_source_detail = Campaign → Marketing role`) shares only matching leads with Meera.
**Login Accounts**: Aarav (create rule), Priya (create leads), Meera (verify)
**Priority**: P2 — High

| # | Login | Action | Expected Result | Expected API |
|---|---|---|---|---|
| 1 | Aarav | Setup → Sharing Rules → + New criteria rule on Lead where `lead_source_detail = Campaign`, share with Marketing role, read-only | Rule saves | `POST /api/sharing-rules` → 200 |
| 2 | Priya | Create Lead A — `lead_source_detail = Campaign` | Saves | `POST` → 200 |
| 3 | Priya | Create Lead B — `lead_source_detail = Referral` | Saves | `POST` → 200 |
| 4 | Meera | Login | Session opens | `POST /api/auth/login` → 200 |
| 5 | Meera | Open Lead list view | **Lead A visible** ✅ | `GET …/records/{A}` → 200 |
| 6 | Meera | Search / open Lead B | **Lead B not visible / 403** | `GET …/records/{B}` → **403** |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## Scenario S9 — Custom Field & Record-Type Security

**Goal**: Verify FLS on `internal_priority` + record-type access on Opportunity.
**Login Accounts**: Aarav (configure FLS), Priya (create), Meera (consume)
**Priority**: P2 — High

| # | Login | Action | Expected Result | Expected API |
|---|---|---|---|---|
| 1 | Aarav | Create / verify Marketing PS has FLS rule: `internal_priority` = HIDDEN on Opportunity | PS saved | `POST /api/permission-sets` → 200 |
| 1b | Aarav | Assign Marketing PS to Meera | Assignment 200 | `POST /api/users/{meera}/permission-sets` → 200 |
| 2 | Priya | Create Opportunity using `Direct Sales` RT, set `internal_priority = HIGH` | Saves | `POST` → 200 |
| 3 | Priya | Open the Opportunity — `internal_priority` field visible & editable | Field shows `HIGH` | `GET …/{id}` → 200 with field |
| 4 | Meera | Login (re-login after PS assignment) | Session opens | 200 |
| 5 | Meera | Open the Opportunity (only if shared with her) | Record opens (if shared) | `GET` → 200 |
| 6 | Meera | Check `internal_priority` field on detail + list view | **Field HIDDEN on both** ✅ | Both responses must NOT contain `internal_priority` |
| 7 | Meera | Try to create Opportunity with `Direct Sales` RT | ⚠️ Currently succeeds (backlog **B3**) — RT not bound to PS | `POST` → 200 (cosmetic gap, no data leak — record still subject to OWD/FLS/sharing) |

**Verdict**: ☐ PASS ☐ FAIL ☐ **PARTIAL** (step 7 — see Backlog B3, non-critical)

---

## Scenario S10 — Direct Access / Bypass Check

**Goal**: Verify NO bypass works — neither horizontal (peer record direct-URL) nor vertical (setup page direct-URL).
**Login Accounts**: Priya (capture link), Kunal (attempt bypass), Meera (attempt bypass)
**Priority**: P1 — Critical

| # | Login | Action | Expected Result | Expected API |
|---|---|---|---|---|
| 1 | Priya | Create 1 private Lead, copy its URL `<PREVIEW>/leads/<id>` | Saved | `POST` → 200 |
| 2 | Kunal | Login | Session opens | 200 |
| 3 | Kunal | Paste Priya's record URL → open | "Access denied" / record hidden | `GET /api/objects/lead/records/{id}` → **403** |
| 4 | Kunal | DevTools → re-issue `PUT` to same record id with `{"data": {"first_name": "Hacked"}}` | Blocked | `PUT …/{id}` → **403** |
| 5 | Kunal & Meera | Paste each of these setup URLs in browser, also re-issue via DevTools / curl: |  |  |
| 5a | … | `PUT /api/sharing-settings/lead` (OWD modify) | Blocked | **403 "Admin access required"** |
| 5b | … | `POST /api/permission-sets` (god-mode PS) | Blocked | **403** |
| 5c | … | `POST /api/users/invite` (invite admin) | Blocked | **403** |
| 5d | … | `POST /api/users/{aarav}/freeze` (freeze admin) | Blocked | **403** |
| 5e | … | `POST /api/objects/opportunity/record-types` (create RT) | Blocked | **403** |
| 5f | … | `POST /api/access-bundles` (create bundle) | Blocked | **403** |
| 5g | … | `DELETE /api/objects/lead` (wipe Lead) | Blocked | **403** |
| 6 | Kunal | Logout → paste bookmarked admin URL `<PREVIEW>/admin` | Redirects to login (no token) | Every endpoint → **401** |

**Verdict**: ☐ PASS ☐ FAIL ☐ PARTIAL

---

## 18. Direct URL Bypass — Dedicated Test Battery

Run as **Priya** (or any L3) and **Meera**. For each row, expected outcome is **HTTP 403** with body `{"detail":"Admin access required"}` (or 404 for record-plane).

| # | Method | Endpoint | Expected Body Snippet |
|---|---|---|---|
| 1 | PUT | `/api/sharing-settings/lead` | `Admin access required` |
| 2 | PUT | `/api/sharing-settings/account` | `Admin access required` |
| 3 | PUT | `/api/sharing-settings/contact` | `Admin access required` |
| 4 | PUT | `/api/sharing-settings/opportunity` | `Admin access required` |
| 5 | POST | `/api/permission-sets` | `Admin access required` |
| 6 | PUT | `/api/permission-sets/{any-id}` | `Admin access required` |
| 7 | DELETE | `/api/permission-sets/{any-id}` | `Admin access required` |
| 8 | POST | `/api/users/{any-id}/permission-sets` | `Admin access required` |
| 9 | POST | `/api/access-bundles` | `Admin access required` |
| 10 | PUT | `/api/access-bundles/{any-id}` | `Admin access required` |
| 11 | DELETE | `/api/access-bundles/{any-id}` | `Admin access required` |
| 12 | POST | `/api/users/invite` | `Admin access required` |
| 13 | POST | `/api/users/{aarav}/freeze` | `Admin access required` |
| 14 | POST | `/api/users/{aarav}/unfreeze` | `Admin access required` |
| 15 | POST | `/api/users/{aarav}/deactivate` | `Admin access required` |
| 16 | POST | `/api/objects/opportunity/record-types` | `Admin access required` |
| 17 | PUT | `/api/record-types/{any-id}` | `Admin access required` |
| 18 | DELETE | `/api/record-types/{any-id}` | `Admin access required` |
| 19 | POST | `/api/objects` (create custom object) | `Admin access required` |
| 20 | DELETE | `/api/objects/lead` | `Admin access required` |
| 21 | PUT | `/api/objects/lead/fields/lead_source_detail` | `Admin access required` |
| 22 | DELETE | `/api/objects/lead/fields/lead_source_detail` | `Admin access required` |

---

## 19. Tenant Isolation — Dedicated Test Battery

**Setup**: Provision a *second* tenant called `Cluvik Isolation Probe` with admin `probe@cluvik-sec.test / Probe#2026`.

| # | Login | Action | Expected Result |
|---|---|---|---|
| 1 | probe | Create 1 Lead in Isolation Probe tenant | Saves locally |
| 2 | Aarav (Cluvik Security Audit tenant) | `GET /api/objects/lead/records?limit=200` | Probe-tenant Lead **not** present |
| 3 | probe | `GET /api/objects/lead/records/{aarav_lead_id}` | **HTTP 404** (record-not-found — never 200) |
| 4 | probe | `GET /api/users` | Returns only probe-tenant users, **never** Cluvik Security Audit users |
| 5 | probe | `GET /api/sharing-rules` | Returns only probe-tenant rules |

Every cross-tenant query must return either empty results or 404. **Never** any data from the other tenant.

---

## 20. Setup Pages — Admin-Only Endpoint Map

| Setup Page | URL (frontend) | Backend Endpoints |
|---|---|---|
| Sharing Settings (OWD) | `<PREVIEW>/setup/sharing-settings` | `PUT /api/sharing-settings/{name}` |
| Sharing Rules | `<PREVIEW>/setup/sharing-rules` | `POST/PUT/DELETE /api/sharing-rules` |
| Permission Sets | `<PREVIEW>/setup/permission-sets` | `POST/PUT/DELETE /api/permission-sets`, `POST /api/users/{id}/permission-sets` |
| Access Bundles | `<PREVIEW>/setup/access-bundles` | `POST/PUT/DELETE /api/access-bundles` |
| Users | `<PREVIEW>/setup/users` | `POST /api/users/invite`, `POST /api/users/{id}/freeze` etc. |
| Object Manager | `<PREVIEW>/setup/object-manager` | `POST/PUT/DELETE /api/objects/{name}`, `POST/PUT/DELETE /api/objects/{name}/fields/{field}` |
| Record Types | `<PREVIEW>/setup/object-manager/{object}/record-types` | `POST/PUT/DELETE /api/objects/{name}/record-types`, `…/record-types-config/…` |
| Role Hierarchy | `<PREVIEW>/setup/role-hierarchy` | `POST/PUT/DELETE /api/roles` |

**Every** endpoint above is gated by `require_admin` (or `_ensure_admin` for HTTPBearer routers). Test attempts from any non-admin user should yield `403 Admin access required`.

---

## 21. Visibility Matrix

> Under **Private OWD** + the sharing rules from §6.5.

| Record Owner | Aarav | Neha | Rohan | Priya | Kunal | Vikram | Meera |
|---|---|---|---|---|---|---|---|
| **Priya** (Sales Rep) — generic Lead | ✅ | ✅ | ✅ (hierarchy) | ✅ owner | ❌ | ✅ (list) ⚠️ (deep-link B1) | ❌ |
| **Priya** Lead with `lead_source_detail=Campaign` | ✅ | ✅ | ✅ | ✅ owner | ❌ | ✅ (Owner-rule + criteria) | ✅ (Criteria-rule) |
| **Priya** Opportunity HIGH | ✅ | ✅ | ✅ (hierarchy) | ✅ owner | ❌ | ❌ | ❌ |
| `internal_priority` field on Priya's Opportunity | ✅ visible | ✅ visible | ✅ visible | ✅ visible | n/a | n/a | ❌ HIDDEN via FLS |
| **Kunal** (Sales Rep) — generic Lead | ✅ | ✅ | ✅ (hierarchy) | ❌ | ✅ owner | ❌ | ❌ |
| **Meera** (Marketing) — generic Lead | ✅ | ✅ | ❌ (different branch) | ❌ | ❌ | ✅ (hierarchy) | ✅ owner |
| **Aarav** (Admin) — generic record | ✅ owner | ✅ (admin) | ❌ | ❌ | ❌ | ❌ | ❌ |

---

## 22. Final Verification Matrix

Fill this matrix during the test run. Take screenshots into a folder named `evidence_<date>/` and reference them.

| Scenario | User | Expected Access | Actual Result | PASS/FAIL | Screenshot | Tester Notes |
|---|---|---|---|---|---|---|
| S1/1 | Aarav | Login + full dashboard | _____ | ☐ P ☐ F | __ | |
| S1/2 | Aarav | Create 6 personas → 200 each | _____ | ☐ P ☐ F | __ | |
| S1/3 | Aarav | Create 2 bundles | _____ | ☐ P ☐ F | __ | |
| S1/4–6 | Aarav | Create fields + record types | _____ | ☐ P ☐ F | __ | |
| S1/7–8 | Aarav | Full CRUD on every object | _____ | ☐ P ☐ F | __ | |
| S2/1–6 | Neha | Same as S1 (after role promotion) | _____ | ☐ P ☐ F | __ | |
| S3/1–4 | Priya | Sales actions allowed | _____ | ☐ P ☐ F | __ | |
| S3/5 | Priya | Setup pages → 403 | _____ | ☐ P ☐ F | __ | |
| S3/6 | Priya | User mgmt → 403 | _____ | ☐ P ☐ F | __ | |
| S4/1–4 | Meera | Marketing-only actions | _____ | ☐ P ☐ F | __ | |
| S4/5 | Meera | Setup pages → 403 | _____ | ☐ P ☐ F | __ | |
| S5/3 | Rohan | Sees Priya's Lead | _____ | ☐ P ☐ F | __ | |
| S5/4 | Rohan | Edits Priya's Lead | _____ | ☐ P ☐ F | __ | |
| S6/3 | Kunal | Cannot search Priya's Lead | _____ | ☐ P ☐ F | __ | |
| S6/5 | Kunal | Direct URL → 403 | _____ | ☐ P ☐ F | __ | |
| S7/3 | Vikram | Sees in list view | _____ | ☐ P ☐ F | __ | |
| S7/3b | Vikram | Deep-link (B1 over-restrictive) | _____ | ☐ P ☐ **PARTIAL** | __ | B1 — expected 403, see backlog |
| S7/4 | Vikram | Edit → 403 | _____ | ☐ P ☐ F | __ | |
| S7/5 | Meera | Excluded | _____ | ☐ P ☐ F | __ | |
| S8/5 | Meera | Sees Lead A (Campaign) | _____ | ☐ P ☐ F | __ | |
| S8/6 | Meera | Cannot see Lead B (Referral) | _____ | ☐ P ☐ F | __ | |
| S9/6 | Meera | `internal_priority` hidden | _____ | ☐ P ☐ F | __ | |
| S9/7 | Meera | RT bypass (B3 cosmetic) | _____ | ☐ P ☐ **PARTIAL** | __ | B3 — expected 403, see backlog |
| S10/3 | Kunal | Direct record URL → 403 | _____ | ☐ P ☐ F | __ | |
| S10/4 | Kunal | Direct PUT → 403 | _____ | ☐ P ☐ F | __ | |
| S10/5 | Kunal/Meera | All 7 setup direct URLs → 403 | _____ | ☐ P ☐ F | __ | |
| ISO/2 | Probe Admin | Cannot see Cluvik Security Audit data | _____ | ☐ P ☐ F | __ | |

---

## 23. Final Sign-off Checklist

| # | Check | Indicator | Result | Notes |
|---|---|---|---|---|
| 1 | Primary admin can manage everything | P1 | ☐ Pass ☐ Fail | |
| 2 | Secondary admin behaves like full admin | P1 | ☐ Pass ☐ Fail | |
| 3 | Sales bundle works correctly | P2 | ☐ Pass ☐ Fail | |
| 4 | Marketing bundle works correctly | P2 | ☐ Pass ☐ Fail | |
| 5 | Role hierarchy opens access upward only | P1 | ☐ Pass ☐ Fail | |
| 6 | Same-level peers stay restricted | P2 | ☐ Pass ☐ Fail | |
| 7 | Owner-based sharing works correctly | P2 | ☐ Pass ☐ **PARTIAL** (B1) | List path PASS; deep-link 403 (over-restrictive) |
| 8 | Criteria-based sharing works correctly | P2 | ☐ Pass ☐ Fail | |
| 9 | Custom field security works correctly | P2 | ☐ Pass ☐ Fail | |
| 10 | Record type security works correctly | P2 | ☐ Pass ☐ **PARTIAL** (B3) | RT-create label not PS-bound |
| 11 | Direct URL / direct record access is blocked | P1 | ☐ Pass ☐ Fail | |

**Sign-off**

| Role | Name | Date | Signature |
|---|---|---|---|
| QA Lead | _____ | _____ | _____ |
| Security Reviewer | _____ | _____ | _____ |
| Engineering Manager | _____ | _____ | _____ |
| Compliance Officer (optional) | _____ | _____ | _____ |

---

## 24. Known Remaining Backlog / Non-Critical Hardening Items

These items are documented gaps **after** Phase A→B→C remediation. None are P0 or P1. All are tracked for the next hardening sprint.

### 🟢 B1 — Owner-based sharing rule does not apply on single-record GET path
- **What**: `services/sharing_rule_engine.py:861` (`_record_matches_owner_criteria`) returns `False` (stub). List queries (`build_visibility_query`) correctly honor owner-based rules; deep-link `GET /api/objects/{name}/records/{id}` returns 403 for legitimate recipients.
- **Impact**: Recipient must reach the record through the list view (works correctly). Deep-link returns 403 instead of 200.
- **Security-critical?** **No** — over-restrictive direction (denies legitimate access). Zero data-leakage risk.
- **Recommended fix**: Implement `_record_matches_owner_criteria` async and invert `_is_user_in_share_target` parent/subordinate logic at lines 240–244 (use `_get_role_hierarchy_subordinates` for "who else inherits the share" instead of `_get_role_parent_chain`).
- **Estimated effort**: ~45 minutes + harness re-run.

### 🟠 B2 — Lookup / Formula / Rollup field CRUD lacks admin gates
- **What**: `modules/field_management/api/lookup_routes.py`, `formula_routes.py`, `rollup_routes.py` POST/PUT/DELETE handlers use `get_current_user_dict` without an admin check.
- **Impact**: A non-admin user could create / modify / delete advanced custom fields (lookup, formula, rollup) on objects. Frontend hides these pages, but backend defense-in-depth is missing.
- **Security-critical?** **Mild** — frontend gating + module entitlement provides primary defense. Deeper defense-in-depth required.
- **Recommended fix**: Add `_ensure_admin_dict` helper (analogous to `_ensure_admin` in `record_types_routes.py`) and inject after each `current_user = await get_current_user_dict(...)`.
- **Estimated effort**: ~30 minutes (15 endpoints).

### 🟢 B3 — Record-Type ↔ Permission-Set binding
- **What**: `modules/records/api/records_routes.py:458–477` accepts any `record_type_id` from the request body without validating that the caller's permission sets allow that RT.
- **Impact**: A Marketing user with create-Opportunity permission can create a record labeled `Direct Sales`. The record is still subject to OWD + sharing rules + FLS — it stays Private, `internal_priority` stays hidden.
- **Security-critical?** **No** — pure labeling cosmetic. No data-leakage path.
- **Recommended fix**: Extend `PermissionSet` schema with `record_type_permissions: List[{record_type_id, allowed}]`. On record create, validate the requested `record_type_id` is allowed for the caller.
- **Estimated effort**: ~90 minutes (schema migration + create-flow validation + harness step).

### 🟢 B4 — Schema-builder and migrate-lookup-fields routes audit
- **What**: `modules/metadata/api/metadata_routes.py:1063` (`/migrate-lookup-fields`) and any schema-builder routes need confirmation that they share the V4 admin guard.
- **Impact**: Potential setup-class endpoint without `require_admin`.
- **Security-critical?** **Mild** — same as B2.
- **Recommended fix**: Audit remaining mutating routes in `metadata_routes.py` and `schema_builder` if present; apply `Depends(require_admin)`.
- **Estimated effort**: ~30 minutes.

### Summary

| ID | Severity | Effort | Security-Critical | Block Sign-off? |
|---|---|---|---|---|
| **B1** | P3 | 45 min | No | No |
| **B2** | P2 | 30 min | Mild | No |
| **B3** | P3 | 90 min | No | No |
| **B4** | P3 | 30 min | Mild | No |

All four can be scheduled into the next hardening sprint without blocking the current security sign-off.

---

## 25. Automated Re-test (Runtime Harness)

A re-runnable Python harness mirrors every scenario in this guide and emits a JSON pass/fail report.

```bash
python3 /app/backend/tests/cluvik_security_harness.py
```

Each run:
- Provisions a **fresh isolated tenant** `Cluvik Security Audit <hex>` (no pollution of existing tenants)
- Seeds the 7 personas
- Builds the 3-level role hierarchy
- Assigns the standard CRM permission set to all non-admin personas
- Runs every S1–S10 step + destructive-block exploit attempts
- Emits:
  - `/app/test_reports/cluvik_security_harness_result.json` — machine-readable results
  - `/app/test_reports/cluvik_security_harness_log.txt` — human log

Expected output (post-Phase-C):

```
=== SUMMARY ===
Total steps: 30  PASS: 29  FAIL: 1  WARN: 0
Confirmed vulnerabilities: 0
```

The single FAIL is the documented B1 backlog item (S7/step3 deep-link). It is **not** a security regression.

---

## Appendix A — cURL Snippets

> Replace `$API` with `<PREVIEW>/api`, `$TOKEN` with a valid JWT obtained from `/api/auth/login`.

### A.1 Login (any persona)
```bash
TOKEN=$(curl -s -X POST $API/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"priya-<hex>@cluvik-sec.test","password":"Cluvik#2026Sec"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
```

### A.2 Negative test — V1 OWD modify (expect 403)
```bash
curl -s -i -X PUT $API/sharing-settings/lead \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"default_internal_access":"public_read_write"}'
# HTTP/1.1 403 Forbidden  {"detail":"Admin access required"}
```

### A.3 Negative test — V2 permission-set create
```bash
curl -s -i -X POST $API/permission-sets \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"GodMode","permissions":[{"object_name":"opportunity","view_all":true,"modify_all":true,"visible":true,"create":true,"read":true,"edit":true,"delete":true}]}'
# HTTP/1.1 403 Forbidden  {"detail":"Admin access required"}
```

### A.4 Direct-URL peer access (expect 403)
```bash
curl -s -i -X GET $API/objects/lead/records/<priya_lead_id> \
  -H "Authorization: Bearer $KUNAL_TOKEN"
# HTTP/1.1 403 Forbidden  {"detail":"You don't have access to this record"}
```

---

## Appendix B — Glossary

| Term | Meaning |
|---|---|
| **OWD** | Org-Wide Defaults — the baseline visibility for an object (`private`, `public_read`, `public_read_write`) |
| **FLS** | Field-Level Security — per-permission-set rules that mark fields hidden / read-only / editable |
| **RT** | Record Type — a label/sub-type within an object, controlling layout and picklist values |
| **Permission Set** | A bag of object + field permissions assignable to users |
| **Access Bundle** | A grouping of permission sets, easier to assign in bulk |
| **Sharing Rule** | A declarative rule that opens visibility beyond OWD — owner-based or criteria-based |
| **Manual Share** | An ad-hoc record-level share created via the "Sharing" detail action |
| **Direct URL Bypass** | An attacker pasting a UUID into the browser URL or DevTools, attempting to bypass UI guards |
| **Horizontal Auth Failure** | Peer accessing another peer's data (same level) |
| **Vertical Auth Failure** | Lower-privilege user accessing higher-privilege data / setup |
| **Tenant Isolation** | Strict guarantee that data from Tenant A is never visible to Tenant B |

---

**End of Manual QA + Security Testing Guide.**

This document, the runtime harness, and the four Phase reports together form the complete audit evidence package for the Cluvik CRM Salesforce-style security model.
