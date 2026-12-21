# core/similarity.py - the one place that decides "which stored question is closest".
# Used by core/cache.py (live app) and backend/app/services/semantic_cache.py
# (in-memory fallback), so the two can no longer drift apart.

import numpy as np


def cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine distance = 1 - cosine similarity. 0 = identical, 2 = opposite."""
    denom = float(np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    return float(1.0 - float(np.dot(a, b)) / denom)


def nearest(query: np.ndarray, stored: list[np.ndarray]) -> tuple[int, float] | None:
    """Index and distance of the closest stored vector, or None if nothing is stored."""
    if not stored:
        return None
    distances = [cosine_distance(query, v) for v in stored]
    best = int(np.argmin(distances))
    return best, distances[best]
