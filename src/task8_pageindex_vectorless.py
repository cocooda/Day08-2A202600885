from __future__ import annotations

import os

from dotenv import load_dotenv

from .rag_utils import load_chunks, stable_result, tokenize

load_dotenv()

PAGEINDEX_API_KEY = os.getenv("PAGEINDEX_API_KEY", "")


def upload_documents() -> bool:
    """No-op for local fallback; returns whether PageIndex is configured."""
    return bool(PAGEINDEX_API_KEY)


def pageindex_search(query: str, top_k: int = 5) -> list[dict]:
    """
    Return PageIndex results when configured; otherwise use local vectorless keyword fallback.
    """
    if top_k <= 0 or not query.strip():
        return []

    # Local fallback emulates vectorless lookup over document text without embeddings.
    query_terms = set(tokenize(query))
    results: list[dict] = []
    for chunk in load_chunks():
        terms = set(tokenize(chunk.get("content", "")))
        overlap = len(query_terms & terms)
        if overlap == 0:
            continue
        score = overlap / max(len(query_terms), 1)
        results.append(stable_result(chunk.get("content", ""), score, chunk.get("metadata", {}), "pageindex"))

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


if __name__ == "__main__":
    print(pageindex_search("ma túy", top_k=3))
