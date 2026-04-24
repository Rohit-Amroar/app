"""
Authz Decorators — @require_app_access
======================================

Thin wrapper around authorization_service.user_has_app_access.

Phase 3: decorator exists. Applied to ZERO existing routes. A single pilot
endpoint (/api/platform/ping/<app_code>) demonstrates correct behavior.
Mass adoption happens in Phase 5.
"""
import logging
from functools import wraps
from typing import Callable
from fastapi import HTTPException

logger = logging.getLogger(__name__)


def _find_user(args: tuple, kwargs: dict) -> dict | None:
    """Locate the current_user dict from route args/kwargs by duck-typing."""
    user = kwargs.get("current_user")
    if user:
        return user if isinstance(user, dict) else getattr(user, "__dict__", None)
    for v in args:
        if isinstance(v, dict) and v.get("id") and v.get("tenant_id"):
            return v
    return None


def _find_db(args: tuple, kwargs: dict):
    db = kwargs.get("db") or kwargs.get("database")
    if db is not None:
        return db
    for v in args:
        cls = type(v).__name__
        if cls in ("AsyncIOMotorDatabase", "Database"):
            return v
    return None


def require_app_access(app_code: str) -> Callable:
    """Decorator requiring the user to have access to the given app_code."""

    def decorator(fn: Callable):
        @wraps(fn)
        async def wrapper(*args, **kwargs):
            user = _find_user(args, kwargs)
            if not user:
                raise HTTPException(401, "Authentication required")

            db = _find_db(args, kwargs)
            if db is None:
                # Lazy-load default db from server module
                from server import db as default_db  # type: ignore

                db = default_db

            from shared.services.authorization_service import get_authorization_service

            authz = get_authorization_service(db)
            result = await authz.user_has_app_access(user, app_code)

            logger.info(
                f"[AUTHZ] app={app_code} user={user.get('id')} tenant={user.get('tenant_id')} "
                f"allowed={result.allowed} tier={result.tier} reason={result.reason}"
            )

            if not result.allowed:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "app_access_denied",
                        "app_code": app_code,
                        "reason": result.reason,
                    },
                )
            return await fn(*args, **kwargs)

        return wrapper

    return decorator
