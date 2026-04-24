"""
Standalone validator for Phase 1 seed data.

Run from repo root:
    cd /app/backend && python -m modules.platform.data._validate_seed

Exits 0 on success; prints issues and exits 1 on failure. No DB access.
"""
from .app_registry_seed import APP_REGISTRY_DATA
from .permission_catalog_seed import PERMISSION_CATALOG_DATA
from .permission_groups_seed import (
    PERMISSION_GROUPS_DATA,
    SUPER_ADMIN_PERMISSIONS_SENTINEL,
)

ALLOWED_CATEGORIES = {"business_app", "setup_utility", "admin_only"}
ALLOWED_APP_TYPES = {"editable", "packaged", "system"}
ALLOWED_PERM_CATEGORIES = {
    "app_access",
    "feature_access",
    "setup_access",
    "security_access",
    "quota_admin",
    "crm_role_related",
}
ALLOWED_SCOPE_TYPES = {"tenant", "user", "page", "object", "feature"}

# Must exactly match ALL_MODULES keys in runtime_api.py (Phase 1 parity)
CURRENT_ALL_MODULES = {
    "crm",
    "sales_console",
    "schema_builder",
    "app_manager",
    "form_builder",
    "flow_builder",
    "task_manager",
    "import_builder",
    "export_builder",
    "file_manager",
    "survey_builder",
    "email_templates",
    "booking",
    "chatbot_manager",
    "ai_features",
    "docflow",
    "field_service",
    "reporting",
    "features",
    "connections",
}


def validate_app_registry():
    codes = set()
    legacy_seen = set()
    errors = []

    for entry in APP_REGISTRY_DATA:
        if entry["app_code"] in codes:
            errors.append(f"Duplicate app_code: {entry['app_code']}")
        codes.add(entry["app_code"])

        for f in (
            "app_code",
            "api_name",
            "label",
            "category",
            "app_type",
            "default_route",
            "legacy_module_codes",
        ):
            if f not in entry:
                errors.append(f"{entry.get('app_code','?')}: missing {f}")

        if entry.get("category") not in ALLOWED_CATEGORIES:
            errors.append(
                f"{entry['app_code']}: bad category {entry.get('category')}"
            )
        if entry.get("app_type") not in ALLOWED_APP_TYPES:
            errors.append(
                f"{entry['app_code']}: bad app_type {entry.get('app_type')}"
            )

        legacy_seen.update(entry.get("legacy_module_codes", []))

    missing = CURRENT_ALL_MODULES - legacy_seen
    if missing:
        errors.append(
            f"Current modules not mapped to any app: {sorted(missing)}"
        )

    extra = legacy_seen - CURRENT_ALL_MODULES
    if extra:
        errors.append(
            f"legacy_module_codes references unknown modules: {sorted(extra)}"
        )

    return errors


def validate_permission_catalog():
    codes = set()
    errors = []
    app_codes_in_registry = {e["app_code"] for e in APP_REGISTRY_DATA}

    for entry in PERMISSION_CATALOG_DATA:
        if entry["permission_code"] in codes:
            errors.append(
                f"Duplicate permission_code: {entry['permission_code']}"
            )
        codes.add(entry["permission_code"])

        if entry.get("category") not in ALLOWED_PERM_CATEGORIES:
            errors.append(f"{entry['permission_code']}: bad category")
        if entry.get("scope_type") not in ALLOWED_SCOPE_TYPES:
            errors.append(f"{entry['permission_code']}: bad scope_type")

        app = entry.get("app_code")
        if app is not None and app not in app_codes_in_registry:
            errors.append(
                f"{entry['permission_code']}: app_code '{app}' not in app_registry"
            )

    launcher_apps = [
        e["app_code"] for e in APP_REGISTRY_DATA if e["show_in_launcher"]
    ]
    for app in launcher_apps:
        if f"access_{app}" not in codes:
            errors.append(
                f"Launcher app '{app}' has no access_{app} permission"
            )

    return errors


def validate_permission_groups():
    keys = set()
    errors = []
    perm_codes = {e["permission_code"] for e in PERMISSION_CATALOG_DATA}

    for g in PERMISSION_GROUPS_DATA:
        key = g["system_key"]
        if key in keys:
            errors.append(f"Duplicate system_key: {key}")
        keys.add(key)

        pc = g["permission_codes"]
        if pc == SUPER_ADMIN_PERMISSIONS_SENTINEL:
            continue
        if not isinstance(pc, list):
            errors.append(f"{key}: permission_codes must be list")
            continue
        for code in pc:
            if code not in perm_codes:
                errors.append(
                    f"{key}: references unknown permission_code '{code}'"
                )

    return errors


def main() -> int:
    all_errors = []
    all_errors += validate_app_registry()
    all_errors += validate_permission_catalog()
    all_errors += validate_permission_groups()

    print(f"app_registry:        {len(APP_REGISTRY_DATA)} entries")
    print(f"permission_catalog:  {len(PERMISSION_CATALOG_DATA)} entries")
    print(f"permission_groups:   {len(PERMISSION_GROUPS_DATA)} entries")
    print()

    if all_errors:
        print("VALIDATION FAILED")
        for e in all_errors:
            print(f"  - {e}")
        return 1

    print("VALIDATION PASSED")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
