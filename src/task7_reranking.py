from __future__ import annotations

import os

from .rag_utils import cosine_similarity, stable_result, term_vector, tokenize


def rerank_cross_encoder(query: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
    """
    Try Jina reranking if configured; otherwise use local lexical overlap.
    """
    api_key = os.getenv("JINA_API_KEY", "")
    if api_key:
        try:
            import requests

            response = requests.post(
                "https://api.jina.ai/v1/rerank",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "jina-reranker-v2-base-multilingual",
                    "query": query,
                    "documents": [c.get("content", "") for c in candidates],
                    "top_n": top_k,
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json().get("results", [])
            return [
                stable_result(
                    candidates[item["index"]].get("content", ""),
                    float(item.get("relevance_score", 0.0)),
                    candidates[item["index"]].get("metadata", {}),
                    candidates[item["index"]].get("source"),
                )
                for item in payload
            ]
        except Exception:
            pass
    return _rerank_local(query, candidates, top_k)


def _rerank_local(query: str, candidates: list[dict], top_k: int) -> list[dict]:
    query_vec = term_vector(tokenize(query))
    rescored: list[dict] = []
    for rank, candidate in enumerate(candidates):
        content = candidate.get("content", "")
        relevance = cosine_similarity(query_vec, term_vector(tokenize(content)))
        prior = float(candidate.get("score", 0.0))
        score = 0.75 * relevance + 0.25 * prior
        rescored.append(stable_result(content, score, candidate.get("metadata", {}), candidate.get("source")))
    rescored.sort(key=lambda item: item["score"], reverse=True)
    return rescored[:top_k]


def rerank_mmr(query_embedding: list[float], candidates: list[dict], top_k: int = 5, lambda_param: float = 0.7) -> list[dict]:
    return sorted(candidates, key=lambda item: float(item.get("score", 0.0)), reverse=True)[:top_k]


def rerank_rrf(ranked_lists: list[list[dict]], top_k: int = 5, k: int = 60) -> list[dict]:
    """
    RRF is used because semantic and lexical scores are not directly comparable.
    """
    scores: dict[str, float] = {}
    items: dict[str, dict] = {}
    for ranked_list in ranked_lists:
        for rank, item in enumerate(ranked_list, 1):
            key = item.get("metadata", {}).get("chunk_id") or item.get("content", "")
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
            items[key] = item

    results: list[dict] = []
    for key, score in sorted(scores.items(), key=lambda pair: pair[1], reverse=True)[:top_k]:
        item = items[key]
        results.append(stable_result(item.get("content", ""), score, item.get("metadata", {}), item.get("source")))
    return results


def rerank(query: str, candidates: list[dict], top_k: int = 5, method: str = "cross_encoder") -> list[dict]:
    if top_k <= 0 or not candidates:
        return []
    if method == "rrf":
        return rerank_rrf([candidates], top_k=top_k)
    return rerank_cross_encoder(query, candidates, top_k)


if __name__ == "__main__":
    sample = [{"content": "Tội tàng trữ ma túy", "score": 0.5, "metadata": {}}]
    print(rerank("hình phạt ma túy", sample))
