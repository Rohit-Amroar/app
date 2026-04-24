"""
Platform Module — Phase 1 (Schema-Only)
========================================

Introduces canonical collections for the platform architecture:
  • app_registry
  • tenant_app_assignments
  • permission_catalog
  • permission_groups
  • user_permission_assignments

Phase 1 ONLY seeds app_registry, permission_catalog, and permission_groups.
The other two collections receive indexes but no data (filled in Phase 2).

This module is purely additive — no existing code reads from or writes to
these collections until later phases.
"""
