"""
Idempotent seed for the quota_catalog collection (Batch C — Apr 30 2026).
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from config.database import db
from modules.platform.data.quota_catalog_seed import QUOTA_CATALOG

logger = logging.getLogger(__name__)


async def seed_quota_catalog() -> Dict[str, int]:
    """Upsert every row from QUOTA_CATALOG into `quota_catalog`.

    Returns counts of {created, updated, total}.
    """
    coll = db.quota_catalog
    await coll.create_index("key", unique=True)

    created = 0
    updated = 0
    now = datetime.now(timezone.utc)

    for entry in QUOTA_CATALOG:
        key = entry["key"]
        existing = await coll.find_one({"key": key}, {"_id": 0, "id": 1})

        payload: Dict[str, Any] = {
            **entry,
            "updated_at": now,
        }

        if existing is None:
            payload["id"] = str(uuid.uuid4())
            payload["created_at"] = now
            await coll.insert_one(payload)
            created += 1
        else:
            await coll.update_one({"key": key}, {"$set": payload})
            updated += 1

    total = await coll.count_documents({})
    logger.info(
        "[seed:quota_catalog] created=%d updated=%d total=%d",
        created, updated, total,
    )
    return {"created": created, "updated": updated, "total": total}


__all__ = ["seed_quota_catalog"]
