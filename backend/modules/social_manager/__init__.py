"""Cluvik Social Manager — isolated CRM module.

Phase 1 (MVP / Demo): in-memory seeded mock data, no DB writes, no real
OAuth. Designed so the routes + service signatures match what production
will look like once the connector layer is wired to real providers.
"""
from .api.social_routes import router as social_manager_router

__all__ = ["social_manager_router"]
