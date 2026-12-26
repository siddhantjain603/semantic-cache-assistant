# P1: Semantic Cache Assistant. Interview notes

Repo: github.com/siddhantjain603/semantic-cache-assistant. Live: semantic-cache-assistant.streamlit.app

## 30-second pitch
"A support chatbot that does not call the LLM again for a question it has effectively already answered. I embed each question, look for a close one in the cache, and if the cosine distance is under 0.25 I return the stored answer. Otherwise I call Groq and store the new answer. The main work was choosing the threshold with hard negatives, because the wrong cache hit gives a wrong answer."

## How a request flows
1. Embed the question with `all-MiniLM-L6-v2` (384 dimensions, runs locally, free).
2. Find the nearest stored question by cosine distance (1 minus cosine similarity).
3. Distance <= 0.25: HIT. Return the stored answer. No LLM call.
4. Otherwise MISS: call Groq `gpt-oss-120b`, store question + answer + embedding.
5. Record hit/miss, LLM calls and latency for the analytics panel.

## Two deployments, one idea
| Mode | Cache | Why |
|---|---|---|
| Production | FastAPI + Redis Stack (RedisVL `SemanticCache`), TTL 24 h, analytics endpoints | Persistence, many users, real vector index |
| Portfolio | Streamlit + in-memory NumPy (`core/cache.py`) | Runs free on Streamlit Cloud, no Docker |

HuggingFace Spaces was tried first and blocked by a CPU quota (403), so Streamlit Cloud is the live host. If Redis is unavailable the backend falls back to memory automatically.

## The decision to explain: the 0.25 threshold
- Cosine distance: 0 means identical, bigger means less similar. A HIT needs distance <= threshold.
- Evaluated 5 thresholds on 13 queries: 6 true paraphrases, 5 **hard negatives**, 2 easy negatives.
- Hard negative example: "How do I reset my username?" vs the stored "How do I reset my password?". Similar words, different answer.

| Threshold | Precision | Recall | F1 |
|---|---|---|---|
| 0.15 | 1.00 | 0.67 | 0.80 |
| **0.25** | 0.83 | 0.83 | **0.83** |
| 0.30 | 0.62 | 0.83 | 0.71 |
| 0.50 | 0.60 | 1.00 | 0.75 |

- At 0.30 three wrong answers were served. In support, a wrong answer costs more than a missed cache hit, so I picked the F1 peak at 0.25.
- Lesson: with only easy negatives every threshold from 0.25 to 0.50 looked perfect. Hard negatives showed the real trade-off.
- The slider in the UI lets a viewer move the threshold and watch the gauge (distance against threshold).

## Numbers (say them with their limits)
- Benchmark, in-memory cache: lookup latency stays about 50 to 58 ms from 10 to 100 entries. HIT rate grows from 10% to 65% as the cache fills.
- Honest limit: the threshold set is **13 queries and 3 seeded entries**. It shows the method, not a production-grade number. Intervals would be wide.

## Engineering points worth mentioning
- Failure handling: if the cache search or store fails, `ChatService` logs and falls back to the LLM. The cache is an optimisation, never a point of failure.
- Tests: pytest for chat service, cache, analytics, LLM wrapper, health, with fakes (no network).
- Streamlit UI: background model loading with a progress card so the first visit is not a blank page.
- Secrets only in env or Streamlit Secrets.

## Weaknesses I know about (say these before they ask)
1. **Linear scan** in portfolio mode: O(n) distance per query. Fine for hundreds of entries, wrong for millions. Redis uses an index.
   - Hit or miss, the scan always compares against every stored vector (no early exit), because finding the nearest needs all of them.
   - Measured with `nearest()` on random 384-dimension vectors (one sandbox run, so the absolute numbers will differ on another machine): about 0.8 ms at 100 entries, 3 ms at 1,000, 23 ms at 10,000 and 250 ms at 100,000. A NumPy matrix version was about 1 to 3 times faster but is still O(n).
   - So at 100 entries the search is about 1 ms and the 50 to 58 ms lookup is mostly the embedding call. This split is my inference; the benchmark did not time them separately.
   - Fix when the cache grows past a few thousand entries: a vector index (HNSW in Redis Stack, already used in production mode), plus a size limit with eviction.
2. **Cache key is the question only.** No user, product or language in the key. Two users asking the same words with different context get the same answer.
3. **Stale answers.** The portfolio cache has no TTL. The Redis cache has a 24 h TTL.
4. **Logic was duplicated** in `core/cache.py` and the backend fallback. I moved the nearest-match code into `core/similarity.py`, used by both, so a change is made once. The Redis path (RedisVL) still has its own search.
5. **Bug found and fixed (PR for `fix-memory-distance`):** `ChatService.ask` reads `result["vector_distance"]`, but the in-memory fallback returned `distance`. Without Redis a cache HIT through FastAPI raised `KeyError`. The live Streamlit app uses `core/cache.py`, so it was never affected. Found by reading the code while writing these notes; a regression test now covers it. Good story: tests existed for the Redis path only.
6. Embedding model is small. Paraphrases in other languages or long questions work worse.

## Likely questions
**Why cosine and not dot product or Euclidean?** Embeddings are about direction. Cosine ignores vector length. For normalised vectors they rank the same.

**Why not exact-match caching?** "Reset my password" and "How can I change my password" never match as strings. Semantic caching catches paraphrases.

**What is the risk?** A false positive: serving an answer to a different question. That is why precision matters more than recall here and why I used hard negatives.

**How would you scale it?** Redis vector index (HNSW), cache per tenant, TTL, eviction, and re-check borderline matches (distance between 0.2 and 0.3) with a cheap verifier.

**How do you know the savings?** The analytics panel counts hits against LLM calls. Savings are calls avoided times cost per call, minus embedding cost (zero here, local).

**How would you improve the threshold?** A larger labelled set of real support questions, per-category thresholds, and a bootstrap interval on F1.

## Terms
Embedding, cosine distance, threshold, TTL, vector index, hard negative, precision, recall, F1, fallback.
