"""
Phase 2 — Semantic retrieval over `chatbot_source_chunks`.

Given a user query and a bot, return the top-K chunks ranked by cosine
similarity against the query embedding. Falls back to None (so the caller
keeps using the legacy keyword path) when:

  * Gemini API key missing (no embeddings)
  * Bot has zero embedded chunks
  * Embedding generation for the query fails after retries
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .embedding_service import (
    embed_query,
    embeddings_available,
    cosine_similarity,
)
from .source_indexer_service import CHUNKS_COLLECTION

logger = logging.getLogger(__name__)

DEFAULT_TOP_K = 4
MIN_SIMILARITY = 0.45


async def semantic_retrieve(
    db,
    *,
    tenant_id: str,
    bot_id: str,
    query: str,
    top_k: int = DEFAULT_TOP_K,
    min_score: float = MIN_SIMILARITY,
    allowed_source_ids: Optional[List[str]] = None,
) -> Optional[List[Dict[str, Any]]]:
    """Return ranked chunks or None if semantic retrieval cannot run.

    Each returned dict shape (compatible with the existing
    knowledge_retrieval consumer):
      { source_name, source_type, content, score, source_id, chunk_index }

    If `allowed_source_ids` is provided and non-empty, only chunks whose
    source_id is in that list are scanned (per-intent filter, Phase 6).
    """
    if not embeddings_available():
        return None
    if not query or not query.strip():
        return []

    qvec = await embed_query(query)
    if not qvec:
        return None

    mongo_filter = {
        "tenant_id": tenant_id,
        "bot_id": bot_id,
        "embedding": {"$ne": None},
    }
    if allowed_source_ids:
        mongo_filter["source_id"] = {"$in": list(allowed_source_ids)}

    cursor = db[CHUNKS_COLLECTION].find(
        mongo_filter,
        {
            "_id": 0,
            "id": 1, "source_id": 1, "source_type": 1,
            "content": 1, "chunk_index": 1, "metadata": 1, "embedding": 1,
        },
    )
    chunks: List[Dict[str, Any]] = await cursor.to_list(length=2000)
    if not chunks:
        return None  # no embedded chunks → caller falls back to keyword

    scored: List[Dict[str, Any]] = []
    for c in chunks:
        score = cosine_similarity(qvec, c.get("embedding") or [])
        if score < min_score:
            continue
        scored.append({
            "source_name": (c.get("metadata") or {}).get("source_name"),
            "source_type": c.get("source_type"),
            "content": c.get("content"),
            "score": round(float(score), 4),
            "source_id": c.get("source_id"),
            "chunk_index": c.get("chunk_index"),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
