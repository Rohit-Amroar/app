"""
Phase 2 — Embedding generation.

Reuses the `google-generativeai` SDK that the chatbot module already
depends on. Model: `models/text-embedding-004` (768 dims).

The embedding call is wrapped in a small retry loop with exponential
backoff so transient 429/5xx errors do not poison the indexer.
"""
from __future__ import annotations

import asyncio
import logging
import os
from typing import List, Optional

import google.generativeai as genai

logger = logging.getLogger(__name__)

_EMBED_MODEL = "models/gemini-embedding-001"
EMBEDDING_DIM = 3072
_MAX_ATTEMPTS = 3
_BASE_BACKOFF = 0.6  # seconds

# Initialise the SDK once if possible
_GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if _GEMINI_API_KEY:
    try:
        genai.configure(api_key=_GEMINI_API_KEY)
    except Exception:  # noqa: BLE001
        pass


def embeddings_available() -> bool:
    return bool(_GEMINI_API_KEY)


async def embed_text(
    text: str,
    *,
    task_type: str = "retrieval_document",
) -> Optional[List[float]]:
    """Return the embedding vector for `text`, or None on permanent failure.

    `task_type` should be `retrieval_document` when embedding stored chunks
    and `retrieval_query` when embedding the user's query — Gemini uses
    different optimisations per task.
    """
    if not text or not text.strip():
        return None
    if not _GEMINI_API_KEY:
        return None

    last_err: Optional[Exception] = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            # genai.embed_content is sync; offload so we don't block the loop
            resp = await asyncio.to_thread(
                genai.embed_content,
                model=_EMBED_MODEL,
                content=text,
                task_type=task_type,
            )
            vec = resp.get("embedding") if isinstance(resp, dict) else None
            if vec and isinstance(vec, list):
                return [float(x) for x in vec]
            last_err = ValueError(f"Embedding response missing vector: {resp!r}")
        except Exception as e:  # noqa: BLE001
            last_err = e
            logger.info(
                "[chatbot_embeddings] attempt %d/%d failed: %s",
                attempt, _MAX_ATTEMPTS, e,
            )
        if attempt < _MAX_ATTEMPTS:
            await asyncio.sleep(_BASE_BACKOFF * (2 ** (attempt - 1)))

    logger.warning(
        "[chatbot_embeddings] gave up after %d attempts: %s",
        _MAX_ATTEMPTS, last_err,
    )
    return None


async def embed_query(text: str) -> Optional[List[float]]:
    return await embed_text(text, task_type="retrieval_query")


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Compute cosine similarity. Returns 0.0 on shape mismatch / empties."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / ((na ** 0.5) * (nb ** 0.5))
