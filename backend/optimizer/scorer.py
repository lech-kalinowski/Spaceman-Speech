"""Token counting and semantic similarity scoring."""

from __future__ import annotations

import tiktoken
import numpy as np


def count_tokens(text: str, encoding_name: str = "cl100k_base") -> int:
    """Count tokens using tiktoken."""
    enc = tiktoken.get_encoding(encoding_name)
    return len(enc.encode(text))


def compute_similarity(original: str, compressed: str, embed_model) -> float:
    """Compute cosine similarity between original and compressed text.

    Uses sentence-transformers model if available, falls back to 0.85 placeholder.
    """
    if embed_model is None:
        return 0.85  # Neutral fallback when no model available

    embeddings = embed_model.encode([original, compressed])
    a, b = embeddings[0], embeddings[1]
    cosine = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))
    return max(0.0, min(1.0, cosine))
