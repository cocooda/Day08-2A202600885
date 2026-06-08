from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Iterable

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
STANDARDIZED_DIR = DATA_DIR / "standardized"
INDEX_DIR = DATA_DIR / "index"
CHUNKS_PATH = INDEX_DIR / "chunks.json"


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text.lower())
    ascii_text = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.findall(r"[a-z0-9_]+", ascii_text)


def stable_result(content: str, score: float, metadata: dict | None = None, source: str | None = None) -> dict:
    result = {
        "content": content,
        "score": float(score),
        "metadata": dict(metadata or {}),
    }
    if source:
        result["source"] = source
    return result


def infer_year(text: str, fallback: str = "N/A") -> str:
    match = re.search(r"\b(20\d{2}|19\d{2})\b", text)
    return match.group(1) if match else fallback


def load_chunks() -> list[dict]:
    if CHUNKS_PATH.exists():
        try:
            return json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    try:
        from src.task4_chunking_indexing import chunk_documents, load_documents
    except ImportError:
        return []

    docs = load_documents()
    return chunk_documents(docs) if docs else []


def cosine_similarity(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    dot = sum(a[key] * b[key] for key in common)
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def term_vector(tokens: Iterable[str]) -> dict[str, float]:
    vector: dict[str, float] = {}
    for token in tokens:
        vector[token] = vector.get(token, 0.0) + 1.0
    return vector
