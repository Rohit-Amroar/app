"""
Chatbot Audit Log — Phase 1 minimal write helper.

Writes to `chatbot_audit_logs`. Schema:
    tenant_id, bot_id, action_type, actor_id, metadata, created_at
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Phase 1 audit action vocabulary
AUDIT_CREATE = "create"
AUDIT_UPDATE = "update"
AUDIT_DELETE = "delete"
AUDIT_PUBLISH = "publish"
AUDIT_PAUSE = "pause"
AUDIT_ARCHIVE = "archive"
AUDIT_DUPLICATE = "duplicate"


async def log_chatbot_action(
    db,
    *,
    tenant_id: str,
    bot_id: str,
    action_type: str,
    actor_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """Insert one chatbot audit log row. Never raises (best-effort)."""
    try:
        await db.chatbot_audit_logs.insert_one({
            "id": str(uuid.uuid4()),
            "tenant_id": tenant_id,
            "bot_id": bot_id,
            "action_type": action_type,
            "actor_id": actor_id,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc),
        })
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "[chatbot_audit] failed to log action=%s bot=%s err=%s",
            action_type, bot_id, exc,
        )
