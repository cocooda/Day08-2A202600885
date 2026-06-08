from __future__ import annotations

import math

from .rag_utils import load_chunks, stable_result, tokenize


def build_bm25_index(corpus: list[dict]):
    tokenized = [tokenize(item.get("content", "")) for item in corpus]
    try:
        from rank_bm25 import BM25Okapi

        return BM25Okapi(tokenized)
    except Exception:
        return _SimpleBM25(tokenized)


class _SimpleBM25:
    def __init__(self, tokenized_corpus: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.corpus = tokenized_corpus
        self.k1 = k1
        self.b = b
        self.avgdl = sum(len(doc) for doc in tokenized_corpus) / max(len(tokenized_corpus), 1)
        self.df: dict[str, int] = {}
        for doc in tokenized_corpus:
            for token in set(doc):
                self.df[token] = self.df.get(token, 0) + 1

    def get_scores(self, query_tokens: list[str]) -> list[float]:
        scores: list[float] = []
        total_docs = len(self.corpus)
        for doc in self.corpus:
            counts: dict[str, int] = {}
            for token in doc:
                counts[token] = counts.get(token, 0) + 1
            score = 0.0
            for token in query_tokens:
                tf = counts.get(token, 0)
                if tf == 0:
                    continue
                idf = math.log(1 + (total_docs - self.df.get(token, 0) + 0.5) / (self.df.get(token, 0) + 0.5))
                denom = tf + self.k1 * (1 - self.b + self.b * len(doc) / max(self.avgdl, 1))
                score += idf * (tf * (self.k1 + 1)) / denom
            scores.append(score)
        return scores


def lexical_search(query: str, top_k: int = 10) -> list[dict]:
    """
    Return chunks ranked by BM25 keyword relevance.
    """
    if top_k <= 0 or not query.strip():
        return []
    corpus = load_chunks()
    if not corpus:
        return []

    bm25 = build_bm25_index(corpus)
    scores = bm25.get_scores(tokenize(query))
    ranked = sorted(enumerate(scores), key=lambda item: float(item[1]), reverse=True)
    results = [
        stable_result(corpus[index].get("content", ""), float(score), corpus[index].get("metadata", {}))
        for index, score in ranked
        if float(score) > 0
    ]
    return results[:top_k]


if __name__ == "__main__":
    for result in lexical_search("ma túy", top_k=5):
        print(result["score"], result["metadata"].get("source"))
