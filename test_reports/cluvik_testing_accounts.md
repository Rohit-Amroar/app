# Cluvik CRM — Testing Credentials Table

**Tenant**: `Cluvik Security Audit clusec10961c`
**Tenant ID**: `a8e0a67d-f2dc-49df-a34d-ae609892a1bd`
**Created**: 2026-05-11 12:38:40 UTC
**Login URL**: `https://docflow-access-1.preview.emergentagent.com/auth`
**Status**: All 7 personas Active, password set, role hierarchy provisioned

> ⚠️ **Single shared password for all 7 personas**: `Cluvik#2026Sec`
> Treat as a *test environment* secret. Do not reuse this password in production tenants.

---

## Active Testing Accounts

| Persona | Email | Password | Role (Hierarchy) | Level | Permission Bundle | Expected Access Summary |
|---|---|---|---|---|---|---|
| **Aarav Admin** | `aarav-clusec10961c@example.com` | `Cluvik#2026Sec` | System Administrator | **L1** | Admin bypass (no bundle) | **Full tenant control**: CRUD on all objects, all setup pages (Users, Permission Sets, Sharing Settings, Object Manager, Record Types, Role Hierarchy), sees every record in the tenant |
| **Neha Admin** | `neha-clusec10961c@example.com` | `Cluvik#2026Sec` | System Administrator | **L1** | Admin bypass (no bundle) | **Full tenant control** — admin parity with Aarav. Same as above |
| **Rohan SalesMgr** | `rohan-clusec10961c@example.com` | `Cluvik#2026Sec` | Sales Manager (parent → CEO) | **L2** | Standard User | R/W on Lead/Account/Contact/Opportunity for **own records + records owned by Priya & Kunal** (subordinates). **403** on every setup page |
| **Priya SalesRep** | `priya-clusec10961c@example.com` | `Cluvik#2026Sec` | Sales Rep (parent → Sales Manager) | **L3** | Standard User | R/W on **own records only** for Lead/Account/Contact/Opportunity. Cannot see Kunal's, Vikram's, or Meera's records. **403** on every setup page |
| **Kunal SalesRep** | `kunal-clusec10961c@example.com` | `Cluvik#2026Sec` | Sales Rep (parent → Sales Manager) | **L3** | Standard User | R/W on **own records only**. Same isolation as Priya — peer-level restriction enforced. **403** on every setup page |
| **Vikram MktgMgr** | `vikram-clusec10961c@example.com` | `Cluvik#2026Sec` | Marketing Manager (parent → CEO) | **L2** | Standard User | R/W on Lead/Contact for **own records + records owned by Meera** (subordinate). **Read-only via owner-based sharing rule** to Sales-Rep-owned Leads. **403** on every setup page |
| **Meera Marketing** | `meera-clusec10961c@example.com` | `Cluvik#2026Sec` | Marketing (parent → Marketing Manager) | **L3** | Standard User + Marketing FLS PS (`internal_priority` hidden on Opportunity) | R/W on Lead/Contact for **own records only**. **Read-only via criteria-based rule** to Leads where `lead_source_detail = Campaign`. **403** on every setup page. `internal_priority` field hidden on Opportunity |

---

## Quick-Login Cheat Sheet

```
URL:      https://docflow-access-1.preview.emergentagent.com/auth
Password: Cluvik#2026Sec   (for all 7)

Admins (L1)
  aarav-clusec10961c@example.com
  neha-clusec10961c@example.com

Managers (L2)
  rohan-clusec10961c@example.com    (Sales)
  vikram-clusec10961c@example.com   (Marketing)

Individual Contributors (L3)
  priya-clusec10961c@example.com    (Sales Rep)
  kunal-clusec10961c@example.com    (Sales Rep, peer of Priya)
  meera-clusec10961c@example.com    (Marketing)
```

---

## Role Hierarchy (provisioned)

```
                CEO
       (Aarav & Neha sit at L1 via System Administrator role)
                 │
        ┌────────┴────────┐
        │                 │
   Sales Manager     Marketing Manager
      (Rohan)            (Vikram)
        │                 │
     Sales Rep         Marketing
   (Priya, Kunal)        (Meera)
```

---

## Verification (verified live against MongoDB)

| Check | Verified |
|---|---|
| All 7 personas exist in tenant | ✅ |
| `is_active = True` for all 7 | ✅ |
| Aarav + Neha hold `role_id = system_administrator` | ✅ |
| Rohan → Sales Manager role, parent = CEO | ✅ |
| Vikram → Marketing Manager role, parent = CEO | ✅ |
| Priya + Kunal → Sales Rep role, parent = Sales Manager | ✅ |
| Meera → Marketing role, parent = Marketing Manager | ✅ |
| Standard User permission set assigned to L2/L3 users | ✅ |

---

## Notes for Testers

1. **First login may trigger a permission-cache refresh** (~5 s). Subsequent calls hit warm cache.
2. **Logout and re-login** after any permission-set or role change to refresh the JWT-bound permissions.
3. **The tenant tag `clusec10961c` is unique** to this provisioning run. The automated harness creates a new tenant on every run; this credentials file reflects the *currently most recently provisioned* tenant. Re-run the harness if you need a fresh tenant.
4. **Do not share these credentials externally.** The preview environment is internet-accessible — these are test accounts only.

---

**Last updated**: 2026-02 — directly queried from MongoDB `tenants` + `users` collections.
