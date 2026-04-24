"""Platform seeders — exported for startup wiring."""
from .seed_app_registry import seed_app_registry
from .seed_permission_catalog import seed_permission_catalog
from .seed_permission_groups import seed_system_permission_groups

__all__ = [
    "seed_app_registry",
    "seed_permission_catalog",
    "seed_system_permission_groups",
]
