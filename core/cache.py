# core/cache.py - Portfolio version (Hugging Face Spaces - 100% Free)
# Same matching as backend/app/services/semantic_cache.py (core/similarity.py), but no FastAPI / no Redis.
# Uses in-memory NumPy search so it runs on HF Spaces Free Tier.
# Threshold default 0.25 - proven by scripts/evaluate_threshold.py (F1 0.83)

import numpy as np
from sentence_transformers import SentenceTransformer

from core.similarity import nearest


class PortfolioSemanticCache:
    def __init__(self, threshold: float = 0.25):
        self.threshold = threshold
        self.questions: list[str] = []
        self.answers: list[str] = []
        self.embeddings: list[np.ndarray] = []
        self.hits = 0
        self.misses = 0
        self.llm_calls = 0
        print("Loading embedding model...")
        self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        print("Portfolio cache initialized (in-memory).")

    def lookup(self, question: str):
        """Returns (answer, matched_question, distance, cache_hit)."""
        emb = self.model.encode([question])[0]
        found = nearest(emb, self.embeddings)
        if found is None:
            return None, None, None, False
        best_idx, best_dist = found
        if best_dist <= self.threshold:
            self.hits += 1
            return self.answers[best_idx], self.questions[best_idx], best_dist, True
        self.misses += 1
        return None, None, best_dist, False

    def store(self, question: str, answer: str):
        emb = self.model.encode([question])[0]
        self.questions.append(question)
        self.answers.append(answer)
        self.embeddings.append(emb)

    def clear(self):
        self.questions.clear()
        self.answers.clear()
        self.embeddings.clear()
        self.hits = 0
        self.misses = 0
        self.llm_calls = 0

    @property
    def stats(self):
        total = self.hits + self.misses
        hit_rate = (self.hits / total * 100) if total else 0.0
        return {
            "total_requests": total,
            "cache_hits": self.hits,
            "cache_misses": self.misses,
            "llm_calls": self.llm_calls,
            "hit_rate": round(hit_rate, 1),
            "entries": len(self.questions),
        }
