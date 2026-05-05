"""
Phase 2 — Source chunking.

Splits raw source text into overlapping windows that fit in a single
embedding request. Keeps things simple and deterministic — we are NOT
trying to be "smart" here. A modest fixed window with a small overlap is
the right default for FAQ + website + file content.
"""
from __future__ import annotations

import re
from typing import List

# Char-based windows (≈350 tokens at 4 chars/token average)
_CHUNK_SIZE = 1500
_CHUNK_OVERLAP = 150
_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")


def _normalise(text: str) -> str:
    """Trim, collapse whitespace, drop the absurd."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse runs of >2 newlines into double newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    *,
    chunk_size: int = _CHUNK_SIZE,
    overlap: int = _CHUNK_OVERLAP,
) -> List[str]:
    """Split `text` into ordered chunks of approx `chunk_size` chars with
    `overlap`-char overlap between adjacent chunks. Empty input yields []."""
    text = _normalise(text)
    if not text:
        return []

    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        # Try to break on a paragraph boundary near the end if possible
        if end < n:
            window = text[start:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "))
            # Require the cut point to be reasonably late in the window so
            # we don't produce tiny chunks
            if cut > chunk_size // 2:
                end = start + cut + 1
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


def chunk_faq_pairs(faqs: List[dict]) -> List[str]:
    """FAQ chunks are kept as Q+A units (one chunk per pair) so retrieval
    can return atomic answers without splitting Q from A."""
    out: List[str] = []
    for f in faqs or []:
        q = (f.get("q") or f.get("question") or "").strip()
        a = (f.get("a") or f.get("answer") or "").strip()
        if not q and not a:
            continue
        out.append(f"Q: {q}\nA: {a}")
    return out


def parse_faq_text(content: str) -> List[str]:
    """Parse a free-text FAQ blob into Q/A chunks.

    Accepts patterns like:
        Q: ...?
        A: ...
        Q: ...
        A: ...
    Falls back to generic text chunking when no Q/A markers are detected,
    so customers who paste a knowledge dump don't lose data.
    """
    import re
    if not content or not content.strip():
        return []
    text = content.strip()
    # Find Q/A blocks (case-insensitive markers).
    pattern = re.compile(
        r"(?im)^\s*Q[\.\:\)]\s*(.+?)(?:\n+\s*A[\.\:\)]\s*(.+?))?(?=\n\s*Q[\.\:\)]|\Z)",
        re.S,
    )
    matches = pattern.findall(text)
    pairs: List[str] = []
    for q, a in matches:
        q_clean = (q or "").strip()
        a_clean = (a or "").strip()
        if q_clean or a_clean:
            pairs.append(f"Q: {q_clean}\nA: {a_clean}")
    if pairs:
        return pairs
    # No Q/A markers — chunk as free text so retrieval still works.
    return chunk_text(text)
