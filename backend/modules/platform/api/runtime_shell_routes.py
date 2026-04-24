"""
GET /api/runtime/shell — Phase 3 additive endpoint.
GET /api/runtime/platform-ping/<app_code> — pilot route for @require_app_access.

Returns canonical app access + default app + setup visibility for the
authenticated user. Additive only; no existing endpoint behavior changes.
"""
import logging
from fastapi import APIRouter, Depends, HTTPException

from shared.auth import get_current_user_dict as get_current_user
from shared.services.authz_decorators import require_app_access
from modules.platform.services.shell_builder import build_shell_payload

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/shell")
async def get_runtime_shell(current_user: dict = Depends(get_current_user)):
    try:
        from server import db  # late import to avoid circular

        payload = await build_shell_payload(db, current_user)
        return payload
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"runtime/shell build failed: {e}")
        raise HTTPException(500, detail={"error": "shell_build_failed"})


@router.get("/platform-ping/{app_code}")
async def platform_ping_dynamic(app_code: str, current_user: dict = Depends(get_current_user)):
    """
    Dynamic pilot endpoint — returns access decision for any app_code.
    Uses authorization_service directly (decorator cannot accept URL params).
    """
    from shared.services.authorization_service import get_authorization_service
    from server import db  # late import

    authz = get_authorization_service(db)
    result = await authz.user_has_app_access(current_user, app_code)
    logger.info(
        f"[AUTHZ pilot] app={app_code} user={current_user.get('id')} "
        f"allowed={result.allowed} tier={result.tier} reason={result.reason}"
    )
    if not result.allowed:
        raise HTTPException(
            403,
            detail={
                "error": "app_access_denied",
                "app_code": app_code,
                "reason": result.reason,
                "tier": result.tier,
            },
        )
    return {
        "ok": True,
        "app_code": app_code,
        "tier": result.tier,
        "reason": result.reason,
    }


@router.get("/platform-ping-docflow")
@require_app_access("docflow")
async def platform_ping_docflow(current_user: dict = Depends(get_current_user)):
    """
    Static pilot demonstrating the @require_app_access decorator applied
    to a concrete app. Returns 200 if user has docflow access, else 403.
    """
    return {"ok": True, "app_code": "docflow", "via": "require_app_access_decorator"}
