import numpy as np

from core.similarity import cosine_distance, nearest


def test_identical_vectors_have_zero_distance():
    v = np.array([1.0, 2.0, 3.0])
    assert abs(cosine_distance(v, v)) < 1e-9


def test_opposite_vectors_have_distance_two():
    v = np.array([1.0, 0.0])
    assert abs(cosine_distance(v, -v) - 2.0) < 1e-9


def test_zero_vector_does_not_divide_by_zero():
    assert cosine_distance(np.zeros(3), np.array([1.0, 0.0, 0.0])) == 1.0


def test_nearest_returns_closest_index_and_distance():
    stored = [np.array([0.0, 1.0]), np.array([1.0, 0.1]), np.array([-1.0, 0.0])]
    idx, dist = nearest(np.array([1.0, 0.0]), stored)
    assert idx == 1
    assert dist < 0.01


def test_nearest_of_empty_store_is_none():
    assert nearest(np.array([1.0, 0.0]), []) is None


def test_live_app_cache_uses_the_shared_match(monkeypatch):
    import core.cache as cache_module

    class FakeModel:
        def encode(self, texts):
            table = {"reset password": [1.0, 0.0], "change password": [0.99, 0.1], "refund": [0.0, 1.0]}
            return [np.array(table[t]) for t in texts]

    monkeypatch.setattr(cache_module, "SentenceTransformer", lambda name: FakeModel())
    cache = cache_module.PortfolioSemanticCache(threshold=0.25)
    cache.store("reset password", "Use the reset link.")

    answer, matched, distance, hit = cache.lookup("change password")
    assert hit and answer == "Use the reset link." and matched == "reset password"
    assert distance < 0.25

    answer, _, distance, hit = cache.lookup("refund")
    assert not hit and answer is None and distance > 0.25
    assert cache.stats["cache_hits"] == 1 and cache.stats["cache_misses"] == 1
