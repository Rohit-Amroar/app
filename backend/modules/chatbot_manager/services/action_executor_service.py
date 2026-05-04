"""
Phase 3 — Action executor.

Implements the foundation of the chatbot Actions framework. Only the
`webhook` type is fully wired; `create_lead` and `create_ticket` are
returned as structured "not_implemented" placeholders so the rest of the
pipeline (intent → skill → action dispatch) can be exercised end-to-end.

Every execution writes a row to `chatbot_action_logs`.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

ACTION_LOGS_COLLECTION = "chatbot_action_logs"

# Webhook config defaults (overridable via action.config)
DEFAULT_TIMEOUT_S = 8.0
DEFAULT_RETRIES = 2
RETRY_BACKOFF_S = 0.5


async def _log_action_execution(
    db,
    *,
    tenant_id: str,
    bot_id: str,
    action_id: str,
    conversation_id: Optional[str],
    request_payload: Dict[str, Any],
    response_status: Optional[int],
    response_body: Optional[str],
    success: bool,
    attempts: int,
    error: Optional[str] = None,
) -> str:
    """Insert one row into chatbot_action_logs and return its id."""
    log_id = str(uuid.uuid4())
    try:
        await db[ACTION_LOGS_COLLECTION].insert_one({
            "id": log_id,
            "tenant_id": tenant_id,
            "bot_id": bot_id,
            "action_id": action_id,
            "conversation_id": conversation_id,
            "request_payload": request_payload,
            "response_status": response_status,
            "response_body": (response_body or "")[:2000],
            "success": success,
            "attempts": attempts,
            "error": (error or "")[:500] if error else None,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception as e:  # noqa: BLE001
        logger.warning("[chatbot_action_logs] insert failed: %s", e)
    return log_id


async def _execute_webhook(
    *,
    url: str,
    method: str,
    payload: Dict[str, Any],
    headers: Dict[str, str],
    timeout_s: float,
    retries: int,
) -> Dict[str, Any]:
    """Execute the HTTP request with retries. Returns a result dict."""
    last_err: Optional[str] = None
    last_status: Optional[int] = None
    last_body: Optional[str] = None
    attempts = 0

    async with httpx.AsyncClient(timeout=timeout_s) as client:
        for attempt in range(retries + 1):
            attempts = attempt + 1
            try:
                if method.upper() == "GET":
                    resp = await client.get(url, headers=headers, params=payload)
                else:
                    resp = await client.request(
                        method.upper(), url, headers=headers, json=payload,
                    )
                last_status = resp.status_code
                last_body = resp.text
                if 200 <= resp.status_code < 300:
                    return {
                        "success": True,
                        "status": resp.status_code,
                        "body": last_body,
                        "attempts": attempts,
                        "error": None,
                    }
                last_err = f"HTTP {resp.status_code}"
            except Exception as e:  # noqa: BLE001
                last_err = str(e)[:200]
                last_status = None
                last_body = None
            if attempt < retries:
                await asyncio.sleep(RETRY_BACKOFF_S * (2 ** attempt))

    return {
        "success": False,
        "status": last_status,
        "body": last_body,
        "attempts": attempts,
        "error": last_err,
    }


async def execute_action(
    db,
    *,
    action: Dict[str, Any],
    tenant_id: str,
    bot_id: str,
    conversation_id: Optional[str],
    extra_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Dispatch one action. Always writes a log row. Never raises.

    Returns:
        {
          success: bool,
          status: int | None,
          attempts: int,
          error: str | None,
          log_id: str,
          response_summary: str,
          action_type: str,
        }
    """
    action_type = action.get("action_type")
    action_id = action.get("id")
    action_cfg = action.get("config") or {}
    extra_payload = extra_payload or {}

    if not action.get("enabled", True):
        log_id = await _log_action_execution(
            db,
            tenant_id=tenant_id, bot_id=bot_id, action_id=action_id,
            conversation_id=conversation_id,
            request_payload=extra_payload,
            response_status=None, response_body=None,
            success=False, attempts=0, error="action_disabled",
        )
        return {
            "success": False, "status": None, "attempts": 0,
            "error": "action_disabled", "log_id": log_id,
            "response_summary": "Action is disabled",
            "action_type": action_type,
        }

    # Build payload — merge action's static template with runtime payload
    payload = {
        **(action_cfg.get("payload_template") or {}),
        **extra_payload,
        "action_id": action_id,
        "bot_id": bot_id,
        "conversation_id": conversation_id,
        "fired_at": datetime.now(timezone.utc).isoformat(),
    }

    if action_type == "webhook":
        url = action_cfg.get("url")
        if not url:
            log_id = await _log_action_execution(
                db,
                tenant_id=tenant_id, bot_id=bot_id, action_id=action_id,
                conversation_id=conversation_id,
                request_payload=payload,
                response_status=None, response_body=None,
                success=False, attempts=0, error="webhook_url_missing",
            )
            return {
                "success": False, "status": None, "attempts": 0,
                "error": "webhook_url_missing", "log_id": log_id,
                "response_summary": "Webhook misconfigured (no URL)",
                "action_type": action_type,
            }

        method = action_cfg.get("method") or "POST"
        headers = dict(action_cfg.get("headers") or {})
        timeout_s = float(action_cfg.get("timeout_seconds") or DEFAULT_TIMEOUT_S)
        retries = int(action_cfg.get("retries") if action_cfg.get("retries") is not None else DEFAULT_RETRIES)

        result = await _execute_webhook(
            url=url, method=method, payload=payload, headers=headers,
            timeout_s=timeout_s, retries=retries,
        )

        log_id = await _log_action_execution(
            db,
            tenant_id=tenant_id, bot_id=bot_id, action_id=action_id,
            conversation_id=conversation_id,
            request_payload=payload,
            response_status=result["status"],
            response_body=result["body"],
            success=result["success"],
            attempts=result["attempts"],
            error=result["error"],
        )
        return {
            **{k: result[k] for k in ("success", "status", "attempts", "error")},
            "log_id": log_id,
            "response_summary": (
                f"Webhook {result['status']} after {result['attempts']} attempt(s)"
                if result["status"]
                else f"Webhook failed: {result['error']}"
            ),
            "action_type": action_type,
        }

    # Phase 3 placeholders: log a not_implemented event
    if action_type in ("create_lead", "create_ticket", "create_contact",
                       "update_lead", "append_transcript"):
        from .crm_action_handlers import CRM_HANDLERS
        handler = CRM_HANDLERS.get(action_type)
        if handler:
            try:
                result = await handler(
                    db, tenant_id=tenant_id,
                    payload=payload, conversation_id=conversation_id,
                )
            except Exception as e:  # noqa: BLE001
                result = {"success": False, "status": 500,
                          "error": f"crm_handler_exception:{e}",
                          "summary": f"CRM handler crashed: {e}"}
            log_id = await _log_action_execution(
                db,
                tenant_id=tenant_id, bot_id=bot_id, action_id=action_id,
                conversation_id=conversation_id,
                request_payload=payload,
                response_status=result.get("status"),
                response_body=str(result.get("summary") or result.get("error") or "")[:2000],
                success=bool(result.get("success")),
                attempts=1,
                error=(None if result.get("success") else result.get("error")),
            )
            return {
                "success": bool(result.get("success")),
                "status": result.get("status"),
                "attempts": 1,
                "error": result.get("error"),
                "log_id": log_id,
                "response_summary": result.get("summary") or "",
                "action_type": action_type,
                "record_id": result.get("record_id"),
            }

    log_id = await _log_action_execution(
        db,
        tenant_id=tenant_id, bot_id=bot_id, action_id=action_id,
        conversation_id=conversation_id,
        request_payload=payload,
        response_status=None, response_body=None,
        success=False, attempts=0, error=f"unknown_action_type:{action_type}",
    )
    return {
        "success": False, "status": None, "attempts": 0,
        "error": f"unknown_action_type:{action_type}", "log_id": log_id,
        "response_summary": f"Unknown action type {action_type!r}",
        "action_type": action_type,
    }
