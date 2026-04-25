"""
Authz Decorators — @require_app_access
======================================

Thin wrapper around authorization_service.user_has_app_access.

Phase 3: decorator exists. Applied to ZERO existing routes. A single pilot
endpoint (/api/platform/ping/<app_code>) demonstrates correct behavior.
Phase 5 (canary): used as a router-level FastAPI Dependency via
`require_app_access_dep` so an entire APIRouter can be gated in one line
without touching each endpoint.
"""
import logging
from functools import wraps
from typing import Callable, Optional
from fastapi import HTTPException, Request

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


def require_app_access_dep(app_code: str, extra_public_patterns: Optional[list] = None):
    """
    FastAPI Dependency-style gate (counterpart to `require_app_access`).

    Designed for router-level enforcement, e.g.:

        from shared.services.authz_decorators import require_app_access_dep
        app.include_router(
            template_router,
            prefix="/api",
            dependencies=[Depends(require_app_access_dep("docflow"))],
        )

    Args:
        app_code: canonical app code (e.g. "docflow", "sales_console").
        extra_public_patterns: list of path patterns that should bypass
            BOTH auth and authz. Pattern syntax:
              - Plain string         → substring match (e.g. "/web-to-lead/")
              - Pattern ending in $  → exact path suffix
                                        (e.g. "/chat$" matches paths ending
                                        in "/chat" but not "/chatbot-manager")
              - Pattern starting ^   → exact path prefix
                                        (e.g. "^/api/foo" matches only paths
                                        starting with "/api/foo")
              - "METHOD:pattern"     → method + pattern (METHOD ∈ GET,POST,
                                        PUT,DELETE,PATCH); the path side may
                                        itself use $ or ^ qualifiers.
                                        (e.g. "POST:/responses$" matches
                                        only POST requests ending in
                                        "/responses", letting the GET on
                                        the same path remain authenticated.)
            The implicit "/public/" + "/public$" patterns are always
            included; this list is additive.

    Per-stage kill-switch (instant rollback, no code change):
        PLATFORM_APP_GATES_ENABLED=docflow,chatbot
        # restart backend → only those apps' router-level gates run
        # any other app_code → dep is a no-op (auth still required, but
        # no authz check)

    Public sub-path bypass: paths containing "/public/" OR any pattern in
    `extra_public_patterns` skip BOTH auth and authz. Handlers themselves
    verify the public token / OTP / API key.

    Behavioral guarantees:
      - Public sub-paths → pass through with no auth check.
      - Otherwise calls `shared.auth.get_current_user_dict` to resolve the
        bearer token. Missing/invalid → 401.
      - When kill-switch enables this app AND user is not entitled
        → 403 with `{error, app_code, reason}`.
      - When kill-switch disables this app (default), the dep just passes
        through after authentication — pure no-op.
      - Emits `[AUTHZ:dep]` log line every request when the gate is on.
    """
    import os
    from shared.auth import get_current_user_dict
    from fastapi import Request as _Req

    # Build the public-path matcher set once at construction time.
    # Patterns:
    #   "...$"            → endsWith
    #   "^..."            → startsWith
    #   "METHOD:pattern"  → method-restricted (METHOD case-insensitive); the
    #                       pattern may itself use $/^ qualifiers
    #   else              → substring
    # Implicit set covers both "/public/" (sub-path) and "/public" suffix
    # (e.g. /api/chatbot-manager/bots/{id}/public has no trailing slash).
    raw_patterns = ["/public/", "/public$"]
    if extra_public_patterns:
        raw_patterns.extend(extra_public_patterns)

    _ALLOWED_METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH"}
    # Normalised form: list of (method_or_None, pattern_kind, pattern_value)
    # where pattern_kind ∈ {"prefix","suffix","contains"}.
    _matchers = []
    for p in raw_patterns:
        method = None
        body = p
        if ":" in p:
            head, sep, tail = p.partition(":")
            if head.upper() in _ALLOWED_METHODS:
                method = head.upper()
                body = tail
        if body.endswith("$"):
            _matchers.append((method, "suffix", body[:-1]))
        elif body.startswith("^"):
            _matchers.append((method, "prefix", body[1:]))
        else:
            _matchers.append((method, "contains", body))

    def _is_public_path(path: str, request_method: str) -> bool:
        rm = (request_method or "").upper()
        for m, kind, val in _matchers:
            if m and m != rm:
                continue
            if kind == "suffix" and path.endswith(val):
                return True
            if kind == "prefix" and path.startswith(val):
                return True
            if kind == "contains" and val in path:
                return True
        return False

    def _gate_active() -> bool:
        csv = os.environ.get("PLATFORM_APP_GATES_ENABLED", "").strip()
        if not csv:
            return False
        enabled = {x.strip().lower() for x in csv.split(",") if x.strip()}
        return app_code.lower() in enabled

    async def _dep(request: _Req) -> Optional[dict]:
        # === Public sub-path bypass — runs BEFORE any auth dependency ===
        # Some routers mix authenticated handlers AND no-auth public
        # handlers. For paths that match any registered public pattern,
        # skip auth entirely. Handlers verify tokens/OTP/API-keys.
        path = request.url.path or ""
        if _is_public_path(path, request.method):
            return None

        # === Auth (manual invocation so the public bypass above wins) ===
        from fastapi.security import HTTPBearer

        bearer = HTTPBearer(auto_error=True)
        creds = await bearer(request)
        current_user = await get_current_user_dict(creds)

        # Normalize: get_current_user_dict returns {user_id, tenant_id} but
        # the authorization service everywhere reads user.get("id").
        if current_user and "id" not in current_user and current_user.get("user_id"):
            current_user = {**current_user, "id": current_user["user_id"]}

        if not _gate_active():
            # Gate is OFF for this app — pass through after auth resolves.
            return current_user

        # Lazy db import to avoid circular imports at module load time.
        from server import db  # type: ignore
        from shared.services.authorization_service import (
            get_authorization_service,
        )

        authz = get_authorization_service(db)
        result = await authz.user_has_app_access(current_user, app_code)

        logger.info(
            f"[AUTHZ:dep] app={app_code} path={request.url.path} "
            f"user={current_user.get('id')} tenant={current_user.get('tenant_id')} "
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
        return current_user

    return _dep

