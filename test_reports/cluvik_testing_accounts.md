# Cluvik CRM — Live Testing Credentials Table (Phase B++ refreshed)

**Tenant**: `Cluvik Security Audit clusec42978c`
**Tenant ID**: `b933ddef-fbc0-4571-b6ed-02dd9736a777`
**Provisioned**: 2026-05-12 11:55 UTC (latest harness run)
**Login URL**: `https://docflow-access-1.preview.emergentagent.com/auth`
**Status**: All 7 personas Active, hierarchy provisioned, Standard User PS / Admin PS assigned per Phase B model.

> ⚠️ **Single shared password for all 7 personas**: `Cluvik#2026Sec`
> Test environment secret — do not reuse in production.

---

## Active Testing Accounts

| Persona | Email | Password | Hierarchy Role | Level | Capability (Permission Set) | Expected Access |
|---|---|---|---|---|---|---|
| **Aarav Admin**       | `aarav-clusec42978c@example.com`  | `Cluvik#2026Sec` | *(none — admin)*       | L1 | `permset_system_administrator` (direct) | Full tenant control: CRUD on all objects, all setup pages, every record visible |
| **Neha Admin**        | `neha-clusec42978c@example.com`   | `Cluvik#2026Sec` | *(none — admin)*       | L1 | `permset_system_administrator` (direct) | Admin parity with Aarav |
| **Rohan SalesMgr**    | `rohan-clusec42978c@example.com`  | `Cluvik#2026Sec` | Sales Manager (→ CEO)  | L2 | Standard User                            | R/W own + Priya + Kunal records. 403 on every setup page |
| **Priya SalesRep**    | `priya-clusec42978c@example.com`  | `Cluvik#2026Sec` | Sales Rep (→ Sales Mgr)| L3 | Standard User                            | R/W own records only. No peer/admin visibility. 403 on setup pages |
| **Kunal SalesRep**    | `kunal-clusec42978c@example.com`  | `Cluvik#2026Sec` | Sales Rep (→ Sales Mgr)| L3 | Standard User                            | R/W own records only (peer-isolated from Priya). 403 on setup pages |
| **Vikram MktgMgr**    | `vikram-clusec42978c@example.com` | `Cluvik#2026Sec` | Marketing Manager (→ CEO) | L2 | Standard User                         | R/W own + Meera records. Read-only via owner-based sharing rule on Sales-Rep Leads. 403 on setup pages |
| **Meera Marketing**   | `meera-clusec42978c@example.com`  | `Cluvik#2026Sec` | Marketing (→ Mktg Mgr) | L3 | Standard User + Marketing FLS PS         | R/W own records only. Criteria-rule read-only to Leads where `lead_source_detail=Campaign`. `internal_priority` hidden on Opportunity. 403 on setup pages |

## Quick-Login Cheat Sheet

```
URL: https://docflow-access-1.preview.emergentagent.com/auth
Password: Cluvik#2026Sec   (all 7 personas)

Admins (L1)    Aarav, Neha
Managers (L2)  Rohan (Sales), Vikram (Marketing)
ICs (L3)       Priya & Kunal (Sales Rep peers), Meera (Marketing)
```

## Role Hierarchy

```
                       CEO
                        │
              ┌─────────┴─────────┐
              │                   │
        Sales Manager       Marketing Manager
           (Rohan)              (Vikram)
              │                   │
          Sales Rep            Marketing
       (Priya, Kunal)            (Meera)
```

L1 admins (Aarav, Neha) sit OUTSIDE the role hierarchy — capability flows through the System Administrator permission set per Phase B Salesforce-style separation.

---

## Backward Compatibility — Legacy Tenant

The Cluvik harness re-provisions a fresh tenant on every run. The previous tenant `Cluvik Security Audit clusec10961c` (a8e0a67d-...) still exists and is also functional with the same `Cluvik#2026Sec` password but should be considered a backup. **Always prefer the most recent tenant id for QA.**

---

**Last updated:** 2026-05-12 — generated directly from the harness run.
