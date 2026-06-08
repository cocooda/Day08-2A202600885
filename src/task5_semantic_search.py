from __future__ import annotations

import math

from .rag_utils import cosine_similarity, load_chunks, stable_result, term_vector, tokenize


def _idf_weights(chunks: list[dict]) -> dict[str, float]:
    doc_count = len(chunks)
    dfs: dict[str, int] = {}
    for chunk in chunks:
        for token in set(tokenize(chunk.get("content", ""))):
            dfs[token] = dfs.get(token, 0) + 1
    return {token: math.log((doc_count + 1) / (df + 1)) + 1.0 for token, df in dfs.items()}


def _tfidf_vector(text: str, idf: dict[str, float]) -> dict[str, float]:
    vector = term_vector(tokenize(text))
    return {token: value * idf.get(token, 1.0) for token, value in vector.items()}


def semantic_search(query: str, top_k: int = 10) -> list[dict]:
    """
    Return chunks ranked by local TF-IDF cosine similarity.

    This is an isolated semantic-search fallback for offline tests when no
    embedding model or vector database is configured.
    """
    if top_k <= 0 or not query.strip():
        return []
    chunks = load_chunks()
    if not chunks:
        return []

    idf = _idf_weights(chunks)
    query_vector = _tfidf_vector(query, idf)
    results: list[dict] = []
    for chunk in chunks:
        content = chunk.get("content", "")
        score = cosine_similarity(query_vector, _tfidf_vector(content, idf))
        if score > 0:
            results.append(stable_result(content, score, chunk.get("metadata", {})))

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


if __name__ == "__main__":
    for result in semantic_search("hình phạt ma túy", top_k=5):
        print(result["score"], result["metadata"].get("source"))
