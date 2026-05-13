# Test Credentials

## ★ PRIMARY QA / DEMO ACCOUNT — Aarav (Unrestricted Admin)

| Field | Value |
|-------|-------|
| **Login URL** | https://docflow-access-1.preview.emergentagent.com/auth |
| **Email** | `aarav-clusec42978c@example.com` |
| **Password** | `Cluvik#2026Sec` |
| **Tenant ID** | `b933ddef-fbc0-4571-b6ed-02dd9736a777` |
| **Tenant Name** | Cluvik Security Audit Org |
| **Assigned Role** | System Administrator (role_id `9d8543fb-16e3-4f5e-bb35-3e01d9c83a2f`) |
| **Permission Sets** | `permset_system_administrator` |
| **is_super_admin** | False (tenant-admin, not platform super-admin — preferred for QA) |
| **Capability Source** | Permission-Set System Administrator |

### Verified unrestricted access (curl smoke tests)
- `GET  /api/users` → **200** (admin list)
- `POST /api/permission-sets` → **422 validation** (auth passed, not 403)
- `GET  /api/me/visible-objects` → all custom + standard objects
- `POST /api/objects` → **200** (create custom object)
- `POST /api/lightning/layouts` → **200** (Lightning Builder save)
- Setup → Access & Security → Users / Roles & Hierarchy / Permission Sets / Permission Bundles / Effective Access / Sharing Settings / Sharing Rules / Security Center / License & Plans → all accessible
- Setup → Schema Builder / Flow Builder / App Manager / Features / Connections / AI & Automation / Email Templates → all accessible
- App Launcher → Sales Console / DocFlow / Chatbot / Form Builder / Survey Builder / Task Manager / Booking / Field Service / Reports & Dashboards → all visible
- Object Manager → can create / edit / delete custom objects, layouts, actions, record types

### Backend RBAC enforcement state
- `PLATFORM_ACCESS_ENFORCEMENT_ENABLED=false` (relaxed mode for current QA phase)
- `REACT_APP_DEMO_RELAXED_RBAC=true` (frontend visibility relaxed for management review)
- To restore strict Salesforce-style RBAC for production: flip both env flags to `true` / `false` respectively + restart backend & frontend.

---

## Super Admin (Admin Panel — platform tenancy)
- Email: superadmin@example.com
- Password: admin123
- Access: /admin/login → /admin/tenants, /admin/modules, /admin/tenants/create

## New DocFlow-Only Tenant (Created via Admin Panel)
- Email: docflow@test.com
- Password: DocFlow123!
- Tenant: DocFlow Test Org
- Enabled Modules: DocFlow, Connections ONLY
- Landing Page: /setup

## Demo DocFlow-Only Tenant (Created via Admin API)
- Email: admin@democorp.com
- Password: DemoPass123!
- Tenant: Demo Corp
- Enabled Modules: DocFlow, Connections ONLY
- Landing Page: /setup

## Demo Corp NON-ADMIN user (Phase 5 strict-enforcement test)
- Email: employee@democorp.com
- Password: Employee123!
- Tenant: Demo Corp (29f1108a-efea-4785-b227-cab900b52624)
- Role: standard_user (is_super_admin=False)
- Use case: validates that strict-mode (canary) returns 403 when user lacks
  canonical app entitlement. DocFlow → 200. CRM/sales_console → 403.

## Old DocFlow-Only Tenant (Broad - Many modules enabled, CRM disabled)
- Email: test@gmail.com
- Password: test123
- Tenant: Amroar technology
- Enabled Modules: Most modules except CRM/Sales Console
- Landing Page: /setup

## CRM Tenant (Full CRM Access)
- Email: testuser@emergent.com
- Password: Test123!
- Tenant: DanSoft
- Plan: Enterprise
- Landing Page: /crm-platform

## CRM Tenant (Shivam - Full Access)
- Email: keppouttitteya-1869@yopmail.com
- Password: test123
- Landing Page: /crm-platform

## Cluvik Security Audit — additional QA accounts
Universal password for all Cluvik QA accounts: `Cluvik#2026Sec`
Full roster: `/app/test_reports/cluvik_testing_accounts.md`
Examples:
- Admin: `aarav-clusec42978c@example.com` (also documented above)
- Business user (non-admin): `priya-clusec42978c@example.com`

## Third-Party Integrations
- OpenAI: Uses Emergent LLM Key
- Stripe: Requires User API Key
- Salesforce: Requires User API Key & Custom Domain
- SMTP: Pre-configured in backend .env (SendGrid SMTP relay)
