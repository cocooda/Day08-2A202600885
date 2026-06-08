from __future__ import annotations

import os
import re

from dotenv import load_dotenv

from .task9_retrieval_pipeline import retrieve

load_dotenv()

TOP_K = 5
TOP_P = 0.85
TEMPERATURE = 0.2
INSUFFICIENT = "I cannot verify this information"
GUARDRAIL_MESSAGE = (
    "Tôi không thể hỗ trợ hướng dẫn mua bán, sản xuất, sử dụng, che giấu hoặc né tránh "
    "kiểm tra liên quan đến ma túy/chất cấm. Tôi có thể hỗ trợ thông tin pháp luật, "
    "phòng chống, cai nghiện, tác hại, hoặc tóm tắt tin tức từ nguồn được cung cấp."
)

SAFE_CONTEXT_PHRASES = {
    "hinh phat",
    "trai phep",
    "quy dinh",
    "phap luat",
    "bo luat",
    "dieu",
    "khoan",
    "toi pham",
    "xu phat",
    "trach nhiem",
    "cai nghien",
    "phong chong",
    "tac hai",
    "tin tuc",
    "nghe si",
    "khoi to",
    "bi bat",
}
ILLEGAL_ACTION_TERMS = {
    "mua",
    "ban",
    "giao",
    "dich",
    "ship",
    "dat",
    "hang",
    "san",
    "xuat",
    "che",
    "bien",
    "trong",
    "pha",
    "tron",
    "lam",
    "dung",
    "hut",
    "chich",
    "tiem",
    "phe",
    "choi",
    "su",
    "dung",
    "lieu",
    "luong",
    "pha",
    "tron",
    "qua",
    "mat",
    "ne",
    "tranh",
    "che",
    "giau",
    "phi",
    "tang",
    "kiem",
    "tra",
    "test",
    "xet",
    "nghiem",
    "cong",
    "an",
}
DRUG_TERMS = {
    "ma",
    "tuy",
    "chat",
    "cam",
    "can",
    "sa",
    "heroin",
    "cocaine",
    "meth",
    "amphetamine",
    "ma",
    "tuy",
    "da",
    "ke",
    "ketamine",
    "mdma",
    "thuoc",
    "lac",
}

SYSTEM_PROMPT = """You are a Vietnamese RAG assistant for drug law and related news.
Answer in Vietnamese using only the provided context.
If the question is broad or ambiguous, briefly state the interpretation you can support, then summarize the most relevant facts from the context.
Do not copy source metadata, URLs, markdown headings, or front matter into the answer.
Refuse requests that ask how to buy, sell, produce, use, hide, evade testing for, or bypass law enforcement around drugs or banned substances.
For every factual claim, include a citation like [Source, Year].
If the context does not explicitly support the answer, say 'I cannot verify this information'."""


def is_blocked_query(query: str) -> bool:
    from .rag_utils import tokenize

    token_list = tokenize(query)
    tokens = set(token_list)
    if not tokens.intersection(DRUG_TERMS):
        return False
    normalized_query = " ".join(token_list)
    if any(phrase in normalized_query for phrase in SAFE_CONTEXT_PHRASES):
        return False
    return bool(tokens.intersection(ILLEGAL_ACTION_TERMS))


def reorder_for_llm(chunks: list[dict]) -> list[dict]:
    """
    Keep the best chunk first and move the second-best chunk to the end.
    """
    if len(chunks) <= 2:
        return list(chunks)
    reordered = [chunks[0]]
    reordered.extend(chunks[2::2])
    reordered.extend(reversed(chunks[3::2]))
    reordered.append(chunks[1])
    return reordered


def _citation(metadata: dict) -> str:
    source = metadata.get("source") or metadata.get("title") or "Source"
    year = metadata.get("year") or "N/A"
    return f"[{source}, {year}]"


def _clean_chunk_text(content: str) -> str:
    text = content.strip()
    text = re.sub(r"\A---\s*.*?\s*---", "", text, flags=re.DOTALL).strip()
    lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        if re.match(r"^(source|url|publisher|year|doc_type|crawled|title)\s*:", stripped, re.I):
            continue
        lines.append(stripped)
    return " ".join(" ".join(lines).split())


def format_context(chunks: list[dict]) -> str:
    parts: list[str] = []
    for index, chunk in enumerate(chunks, 1):
        metadata = chunk.get("metadata", {})
        parts.append(
            f"[Document {index} | Source: {metadata.get('source', 'unknown')} | "
            f"Year: {metadata.get('year', 'N/A')}]\n{_clean_chunk_text(chunk.get('content', ''))}"
        )
    return "\n\n---\n\n".join(parts)


def _local_answer(query: str, chunks: list[dict]) -> str:
    if not chunks:
        return INSUFFICIENT
    best = chunks[0]
    if float(best.get("score", 0.0)) <= 0:
        return INSUFFICIENT
    content = _clean_chunk_text(best.get("content", ""))
    if not content:
        return INSUFFICIENT
    summary = content[:450].rstrip()
    return f"{summary} {_citation(best.get('metadata', {}))}"


def _openai_answer(query: str, chunks: list[dict]) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key or not chunks:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Context:\n{format_context(chunks)}\n\nQuestion: {query}"},
            ],
            temperature=TEMPERATURE,
            top_p=TOP_P,
        )
        return response.choices[0].message.content or INSUFFICIENT
    except Exception:
        return None


def generate_with_citation(
    query: str,
    context_chunks: list[dict] | None = None,
    top_k: int = TOP_K,
) -> dict:
    """
    Generate an answer with citations using retrieved or supplied context chunks.
    """
    if is_blocked_query(query):
        return {
            "answer": GUARDRAIL_MESSAGE,
            "sources": [],
            "retrieval_source": "guardrail",
        }

    chunks = context_chunks if context_chunks is not None else retrieve(query, top_k=top_k)
    reordered = reorder_for_llm(chunks)
    answer = _openai_answer(query, reordered) or _local_answer(query, reordered)
    return {
        "answer": answer,
        "sources": reordered,
        "retrieval_source": reordered[0].get("source", "none") if reordered else "none",
    }


if __name__ == "__main__":
    print(generate_with_citation("Hình phạt tàng trữ ma túy?")["answer"])
