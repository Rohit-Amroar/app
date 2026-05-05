"""
Phase 2 — Source indexer.

Given a (bot, source) pair, this module:
  1. Wipes any existing chunks for that source
  2. Pulls raw text from the source's stored config
  3. Chunks the text
  4. Embeds each chunk
  5. Inserts chunks into `chatbot_source_chunks`
  6. Updates source freshness fields on the parent bot document

It is reindex-safe (idempotent) and retry-safe (per-chunk embedding).
Indexing is invoked from the API as a fire-and-forget background task so
HTTP responses stay snappy.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .chunking_service import chunk_text, chunk_faq_pairs, parse_faq_text
from .embedding_service import embed_text

logger = logging.getLogger(__name__)

CHUNKS_COLLECTION = "chatbot_source_chunks"


# ────────────────────────────────────────────────────────────────────────
# Text extraction per source type
# ────────────────────────────────────────────────────────────────────────

def _texts_for_source(source: Dict[str, Any]) -> List[str]:
    """Return ordered chunk-ready text fragments for a knowledge source.

    For FAQ sources we keep one chunk per Q/A pair.
    For website / file sources we run the generic chunker.
    """
    stype = source.get("type")
    cfg = source.get("config") or {}

    if stype == "faq":
        # Phase-6 fix: support both structured `faqs` list AND free-text
        # `content` blob (which the current FAQ UI sends). Try structured
        # first, fall back to the text parser.
        structured = chunk_faq_pairs(cfg.get("faqs") or [])
        if structured:
            return structured
        return parse_faq_text(cfg.get("content") or "")

    if stype == "website":
        body = (cfg.get("scraped_content") or "").strip()
        if not body:
            return []
        return chunk_text(body)

    if stype == "file":
        body = (cfg.get("parsed_content") or "").strip()
        if not body:
            return []
        return chunk_text(body)

    # CRM / unknown source types are not chunked here — runtime retrieval
    # keeps using its existing dedicated path.
    return []


# ────────────────────────────────────────────────────────────────────────
# Source freshness helpers
# ────────────────────────────────────────────────────────────────────────

async def _set_source_status(
    db,
    *,
    bot_id: str,
    tenant_id: str,
    source_id: str,
    status: str,
    chunk_count: Optional[int] = None,
    last_error: Optional[str] = None,
    mark_reindexed: bool = False,
) -> None:
    now = datetime.now(timezone.utc)
    set_fields: Dict[str, Any] = {
        "knowledge_sources.$.index_status": status,
    }
    if status == "indexed":
        set_fields["knowledge_sources.$.indexed_at"] = now
    if mark_reindexed:
        set_fields["knowledge_sources.$.last_reindexed_at"] = now
    if chunk_count is not None:
        set_fields["knowledge_sources.$.chunk_count"] = chunk_count
        # legacy mirror — many UIs still read document_count
        set_fields["knowledge_sources.$.document_count"] = chunk_count
    set_fields["knowledge_sources.$.last_error"] = last_error
    await db.chatbots.update_one(
        {"id": bot_id, "tenant_id": tenant_id, "knowledge_sources.id": source_id},
        {"$set": set_fields},
    )


# ────────────────────────────────────────────────────────────────────────
# Public indexer entrypoints
# ────────────────────────────────────────────────────────────────────────

async def ensure_chunk_indexes(db) -> None:
    """Create indexes once. Safe to call repeatedly."""
    try:
        await db[CHUNKS_COLLECTION].create_index(
            [("bot_id", 1), ("source_id", 1), ("chunk_index", 1)],
            name="chunks_bot_source_idx",
        )
        await db[CHUNKS_COLLECTION].create_index(
            [("tenant_id", 1)], name="chunks_tenant_idx",
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("[chatbot_chunks] index init failed: %s", e)


async def index_source(
    db,
    *,
    tenant_id: str,
    bot_id: str,
    source_id: str,
    is_reindex: bool = False,
) -> Dict[str, Any]:
    """Chunk + embed a single knowledge source. Returns a small summary dict.

    On any unexpected failure the source is marked `failed` with `last_error`
    populated; the exception is NOT re-raised because indexing runs in a
    background task and we never want to crash the request loop.
    """
    summary: Dict[str, Any] = {
        "bot_id": bot_id, "source_id": source_id,
        "chunk_count": 0, "embedded": 0, "failed_embeddings": 0,
        "status": "failed", "error": None,
    }

    try:
        await ensure_chunk_indexes(db)

        bot = await db.chatbots.find_one(
            {"id": bot_id, "tenant_id": tenant_id},
            {"_id": 0, "knowledge_sources": 1},
        )
        if not bot:
            summary["error"] = "bot_not_found"
            return summary

        source = next(
            (s for s in (bot.get("knowledge_sources") or [])
             if s.get("id") == source_id),
            None,
        )
        if not source:
            summary["error"] = "source_not_found"
            return summary

        await _set_source_status(
            db, bot_id=bot_id, tenant_id=tenant_id, source_id=source_id,
            status="indexing", last_error=None,
        )

        # 1. Drop existing chunks (idempotent reindex)
        await db[CHUNKS_COLLECTION].delete_many({
            "tenant_id": tenant_id, "bot_id": bot_id, "source_id": source_id,
        })

        # 2. Extract text fragments
        fragments = _texts_for_source(source)
        if not fragments:
            await _set_source_status(
                db, bot_id=bot_id, tenant_id=tenant_id, source_id=source_id,
                status="indexed", chunk_count=0, last_error=None,
                mark_reindexed=is_reindex,
            )
            summary["status"] = "indexed"
            return summary

        # 3 + 4 + 5 — embed and store. Chunks where embedding fails are
        # still stored (without `embedding`) so keyword fallback still works.
        now = datetime.now(timezone.utc)
        docs: List[Dict[str, Any]] = []
        embedded = 0
        failed = 0
        for idx, frag in enumerate(fragments):
            vec = await embed_text(frag)
            if vec:
                embedded += 1
            else:
                failed += 1
            docs.append({
                "id": str(uuid.uuid4()),
                "tenant_id": tenant_id,
                "bot_id": bot_id,
                "source_id": source_id,
                "source_type": source.get("type"),
                "content": frag,
                "chunk_index": idx,
                "metadata": {
                    "source_name": source.get("name"),
                },
                "embedding": vec,
                "created_at": now,
                "updated_at": now,
            })

        if docs:
            await db[CHUNKS_COLLECTION].insert_many(docs, ordered=False)

        # 6 — freshness on the parent bot doc
        await _set_source_status(
            db, bot_id=bot_id, tenant_id=tenant_id, source_id=source_id,
            status="indexed", chunk_count=len(docs), last_error=None,
            mark_reindexed=is_reindex,
        )

        summary.update({
            "chunk_count": len(docs),
            "embedded": embedded,
            "failed_embeddings": failed,
            "status": "indexed",
        })
        return summary

    except Exception as e:  # noqa: BLE001
        logger.exception(
            "[chatbot_indexer] failed bot=%s source=%s: %s", bot_id, source_id, e,
        )
        try:
            await _set_source_status(
                db, bot_id=bot_id, tenant_id=tenant_id, source_id=source_id,
                status="failed", last_error=str(e)[:500],
                mark_reindexed=is_reindex,
            )
        except Exception:  # noqa: BLE001
            pass
        summary["error"] = str(e)[:500]
        return summary


async def delete_source_chunks(db, *, tenant_id: str, bot_id: str, source_id: str) -> int:
    """Wipe chunks for a deleted source. Returns deleted count."""
    res = await db[CHUNKS_COLLECTION].delete_many({
        "tenant_id": tenant_id, "bot_id": bot_id, "source_id": source_id,
    })
    return res.deleted_count
