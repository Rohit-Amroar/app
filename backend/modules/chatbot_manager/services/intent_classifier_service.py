"""
Phase 3 — Embedding-based intent classifier.

Replaces the legacy substring keyword match. Each intent's training
phrases are embedded once at save-time and cached on the intent document.
At runtime we embed the user's message and pick the intent whose phrase
embeddings have the highest mean cosine similarity, gated by the intent's
`confidence_threshold`.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .embedding_service import (
    embed_text,
    embed_query,
    embeddings_available,
    cosine_similarity,
)

logger = logging.getLogger(__name__)

# Default confidence floor when intents have not pinned their own
DEFAULT_THRESHOLD = 0.62


async def index_intent_phrases(intent: Dict[str, Any]) -> Dict[str, Any]:
    """Generate and cache embeddings for an intent's training phrases.

    Mutates and returns the intent dict. Safe to call repeatedly. Phrases
    that fail to embed are skipped (kept text-only, no crash).
    """
    phrases = [p for p in (intent.get("example_phrases") or []) if (p or "").strip()]
    if not phrases or not embeddings_available():
        intent["phrase_embeddings"] = None
        intent["embeddings_indexed_at"] = None
        return intent

    vectors: List[Optional[List[float]]] = []
    for phrase in phrases:
        v = await embed_text(phrase, task_type="retrieval_document")
        vectors.append(v)

    intent["phrase_embeddings"] = [v for v in vectors if v]
    intent["embeddings_indexed_at"] = (
        datetime.now(timezone.utc) if intent["phrase_embeddings"] else None
    )
    return intent


async def classify_intent(
    user_message: str,
    intents: List[Dict[str, Any]],
) -> Tuple[Optional[Dict[str, Any]], float]:
    """Return the best matching intent and its confidence score.

    Returns (None, 0.0) if no intent meets its threshold. The caller is
    responsible for falling back to the default `knowledge_answer` flow.
    """
    if not user_message or not intents:
        return None, 0.0

    enabled = [i for i in intents if i.get("enabled", True)]
    if not enabled:
        return None, 0.0

    qvec = await embed_query(user_message)
    if not qvec:
        # Embedding failed — bail out. Caller falls back to default route.
        return None, 0.0

    best_intent: Optional[Dict[str, Any]] = None
    best_score = 0.0

    for intent in enabled:
        phrase_vectors: List[List[float]] = intent.get("phrase_embeddings") or []
        if not phrase_vectors:
            continue
        scores = [cosine_similarity(qvec, pv) for pv in phrase_vectors if pv]
        if not scores:
            continue
        # Best-of-phrases gives a tighter signal than mean for short prompts
        score = max(scores)
        threshold = float(intent.get("confidence_threshold") or DEFAULT_THRESHOLD)
        if score >= threshold and score > best_score:
            best_score = score
            best_intent = intent

    return best_intent, round(best_score, 4)
