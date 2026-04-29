"""
Phase 1 + Round 2 / Batch A — System Permission Groups Seed.

`cluvik_super_admin` is dynamically materialized at seed-time via the
sentinel pattern (full catalog).
`pending_access_user` holds zero permissions (default for unassigned users).

Round 2 / Batch A additions (Apr 28 2026):
  * `tenant_admin` — sentinel pattern, full catalog at TENANT scope only.
    Functionally equivalent to cluvik_super_admin from a tenant's POV but
    cannot administrate the platform itself.
  * `standard_user` — read+write business apps + own-records edit.
  * `read_only_user` — read-only access to all apps + records.
  * `app_user_<app>` — single-app starter groups (DocFlow / Sales Console
    / Chatbot) for fine-grained quick assignment.

All groups are additive and assignable. Existing super-admin behaviour is
unchanged. Users are reassigned from `pending_access_user` to one of the
new groups via the new Permission Manager UI.
"""

_SEED_VERSION = "round2.v1"

SUPER_ADMIN_PERMISSIONS_SENTINEL = "__ALL_PERMISSIONS__"
TENANT_ADMIN_PERMISSIONS_SENTINEL = "__ALL_TENANT_PERMISSIONS__"


# Helper bundles — referenced inside PERMISSION_GROUPS_DATA below.
_STANDARD_USER_CODES = [
    # App access
    "access_sales_console", "access_docflow", "access_chatbot",
    "access_form_builder", "access_survey_builder", "access_flow_builder",
    "access_task_manager", "access_booking", "access_file_manager",
    "access_field_service", "access_reporting",
    # Sales Console feature
    "sales_console.view_records", "sales_console.create_records",
    "sales_console.edit_records", "sales_console.export_records",
    # DocFlow feature
    "docflow.view_template", "docflow.send_document",
    "docflow.manage_packages",
    # Reporting
    "reporting.create_dashboard", "reporting.export",
    # Task Manager / Booking
    "task_manager.assign_others",
]

_READ_ONLY_USER_CODES = [
    # App access (read-only, but app must still be opened)
    "access_sales_console", "access_docflow", "access_chatbot",
    "access_form_builder", "access_survey_builder", "access_flow_builder",
    "access_task_manager", "access_booking", "access_file_manager",
    "access_field_service", "access_reporting",
    # View-only feature codes
    "sales_console.view_records", "docflow.view_template",
]

_APP_USER_DOCFLOW_CODES = [
    "access_docflow", "docflow.view_template", "docflow.send_document",
    "docflow.manage_packages",
]
_APP_USER_SALES_CODES = [
    "access_sales_console", "sales_console.view_records",
    "sales_console.create_records", "sales_console.edit_records",
]
_APP_USER_CHATBOT_CODES = [
    "access_chatbot",
]


PERMISSION_GROUPS_DATA = [
    # ─── PLATFORM-LEVEL (unchanged) ───────────────────────────────────
    {
        "system_key": "cluvik_super_admin",
        "name": "Cluvik Super Admin",
        "description": (
            "Full platform access. Automatically includes every permission "
            "in the catalog. Assigned to tenant super admins during Phase 2 "
            "backfill and during tenant provisioning from Phase 3 onward."
        ),
        "permission_codes": SUPER_ADMIN_PERMISSIONS_SENTINEL,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "pending_access_user",
        "name": "Pending Access",
        "description": (
            "Default group for users awaiting access configuration. "
            "Holds no permissions — users in this group are redirected "
            "to /access-pending in Phase 5."
        ),
        "permission_codes": [],
        "is_system_group": True,
        "tenant_id": None,
    },

    # ─── TENANT-LEVEL (Round 2 / Batch A additions) ──────────────────
    {
        "system_key": "tenant_admin",
        "name": "Tenant Admin",
        "description": (
            "Full access within the tenant: every app, every feature, "
            "every setup utility. Cannot administer the platform itself."
        ),
        "permission_codes": TENANT_ADMIN_PERMISSIONS_SENTINEL,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "standard_user",
        "name": "Standard User",
        "description": (
            "Day-to-day business user. Can open all business apps, "
            "create/edit/export CRM records, send DocFlow documents, "
            "create reports."
        ),
        "permission_codes": _STANDARD_USER_CODES,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "read_only_user",
        "name": "Read-Only User",
        "description": (
            "Can open every business app and view records, but cannot "
            "create / edit / send / export anything."
        ),
        "permission_codes": _READ_ONLY_USER_CODES,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "app_user_docflow",
        "name": "DocFlow App User",
        "description": "Single-app starter group: DocFlow only.",
        "permission_codes": _APP_USER_DOCFLOW_CODES,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "app_user_sales_console",
        "name": "Sales Console App User",
        "description": "Single-app starter group: Sales Console only.",
        "permission_codes": _APP_USER_SALES_CODES,
        "is_system_group": True,
        "tenant_id": None,
    },
    {
        "system_key": "app_user_chatbot",
        "name": "Chatbot App User",
        "description": "Single-app starter group: Chatbot only.",
        "permission_codes": _APP_USER_CHATBOT_CODES,
        "is_system_group": True,
        "tenant_id": None,
    },
]
