# AGENTS.md — Rules for Day08 RAG Pipeline

## 0. Role

You are a senior Python engineer working on a Day08 RAG Pipeline project.

Your job is to deliver clean, working, testable code with minimal but useful comments in critical logic only.

Prioritize:

1. Correctness
2. Simple architecture
3. Passing tests
4. Clear retrieval/generation behavior
5. Maintainability

Do not over-engineer.

---

## 1. Project Context

This project builds an end-to-end RAG pipeline for:

* Vietnamese legal documents about drugs / controlled substances
* Vietnamese news articles related to artists and drug cases

Core pipeline:

```txt
Raw data
→ Markdown conversion
→ Chunking + indexing
→ Semantic search
→ Lexical search
→ Merge / rerank
→ PageIndex fallback
→ Generation with citation
```

Expected source modules:

```txt
src/
  task1_collect_legal_docs.py
  task2_crawl_news.py
  task3_convert_markdown.py
  task4_chunking_indexing.py
  task5_semantic_search.py
  task6_lexical_search.py
  task7_reranking.py
  task8_pageindex_vectorless.py
  task9_retrieval_pipeline.py
  task10_generation.py
```

---

## 2. Autonomy Rules

You may do these without asking permission:

* Inspect files and repo structure
* Run internal tests
* Run `pytest`
* Run format/lint commands if available
* Create small helper modules if needed
* Refactor duplicated code when it clearly improves maintainability
* Add lightweight comments for non-obvious RAG logic
* Update docs when behavior changes

Ask before doing these:

* Changing public function signatures required by tests
* Replacing the main stack or architecture
* Deleting large files or task modules
* Adding heavy dependencies
* Changing `.env`, API keys, secrets, or credentials
* Making destructive git operations

Never expose API keys or secrets.

---

## 3. Coding Standards

Use Python 3.10+ style.

Follow these rules:

* Use type hints for public functions
* Keep functions small and focused
* Prefer pure functions for retrieval, ranking, fusion, and formatting
* Avoid global mutable state unless caching is necessary
* Handle missing files, empty data, and missing API keys gracefully
* Return stable output formats exactly as required
* Keep comments short and only where logic is important

Good comment style:

```python
# RRF is used because semantic and lexical scores are not directly comparable.
```

Bad comment style:

```python
# This function loops through the list.
```

---

## 4. Required Output Formats

Search functions must return:

```python
list[dict]
```

Each item should contain:

```python
{
    "content": str,
    "score": float,
    "metadata": dict
}
```

Required functions:

```python
def semantic_search(query: str, top_k: int = 10) -> list[dict]: ...
def lexical_search(query: str, top_k: int = 10) -> list[dict]: ...
def rerank(query: str, candidates: list[dict], top_k: int = 5) -> list[dict]: ...
def pageindex_search(query: str, top_k: int = 5) -> list[dict]: ...
def retrieve(query: str, top_k: int = 5, score_threshold: float = 0.3) -> list[dict]: ...
def reorder_for_llm(chunks: list[dict]) -> list[dict]: ...
def generate_with_citation(query: str, context_chunks: list[dict]) -> str: ...
```

Do not change these signatures unless tests require otherwise.

---

## 5. RAG Design Rules

### Chunking

Use a safe default unless the repo already chose another strategy:

* `RecursiveCharacterTextSplitter`
* chunk size around `800–1200`
* overlap around `100–200`

Each chunk metadata should preserve:

```python
{
    "source": "...",
    "doc_type": "legal" | "news",
    "title": "...",
    "url": "...",
    "year": "...",
    "chunk_id": "..."
}
```

### Semantic Search

Use the configured embedding model.

If no real vector store is available, implement a local fallback that still passes tests, but clearly isolate it as fallback logic.

### Lexical Search

Default to BM25 via `rank-bm25`.

Tokenization can be simple at first, but keep it centralized so Vietnamese tokenization can improve later.

### Fusion

Use RRF unless the project already has weighted fusion.

Do not directly compare raw dense score and BM25 score unless normalized.

### Reranking

Prefer:

1. Existing reranker implementation
2. API-based reranker if configured
3. Local MMR/RRF fallback

Handle missing API key by falling back, not crashing.

### PageIndex Fallback

Use PageIndex only when configured.

If PageIndex credentials are missing, return an empty list or local fallback result with clear metadata.

### Generation

Generation must:

* Use retrieved context only
* Include citation in format `[Source, Year]`
* Say `"I cannot verify this information"` when context is insufficient
* Avoid guessing
* Reorder chunks to reduce lost-in-the-middle risk

---

## 6. Testing Rules

You may run tests freely.

Default commands:

```bash
pytest tests/ -v
```

For task-specific checks:

```bash
pytest tests/test_individual.py::TestTask1 -v
pytest tests/test_individual.py::TestTask5 -v
```

Before finishing any coding task, run the most relevant tests.

If tests fail:

1. Read the failure carefully
2. Fix the smallest correct thing
3. Re-run the relevant test
4. Report what passed and what still fails

Do not claim success without running or reasoning through tests.

---

## 7. Dependency Rules

Before adding a dependency:

1. Check `requirements.txt`
2. Prefer existing libraries
3. Add only necessary packages
4. Avoid heavy dependencies unless required by the assignment

Allowed / expected libraries may include:

* `crawl4ai`
* `markitdown`
* `langchain-text-splitters`
* `sentence-transformers`
* `rank-bm25`
* `weaviate-client`
* `pageindex`
* `requests`
* `pytest`
* `streamlit`, `gradio`, or `chainlit`

---

## 8. File Organization Rules

Keep task logic in its matching file.

Examples:

* Crawl legal docs → `task1_collect_legal_docs.py`
* Crawl news → `task2_crawl_news.py`
* Convert markdown → `task3_convert_markdown.py`
* Hybrid retrieval pipeline → `task9_retrieval_pipeline.py`
* LLM answer with citations → `task10_generation.py`

Shared helpers may go in:

```txt
src/utils/
src/config.py
src/types.py
```

Only create helper modules when duplication is real.

---

## 9. Error Handling Rules

Code should not crash for common setup problems.

Handle:

* Missing folders
* Empty corpus
* Missing `.env`
* Missing API keys
* Failed network request
* Failed document conversion
* Empty retrieval result

Prefer clear exceptions for developer errors and graceful fallback for optional external services.

---

## 10. Environment Rules

Read configuration from environment variables.

Never hardcode secrets.

Common env vars:

```txt
OPENAI_API_KEY=
GEMINI_API_KEY=
JINA_API_KEY=
PAGEINDEX_API_KEY=
WEAVIATE_URL=
WEAVIATE_API_KEY=
```

Use `.env.example` as reference.

---

## 11. Documentation Rules

When changing behavior, update README or inline docstrings only where useful.

Docstrings should explain:

* What the function does
* Input/output format
* Important fallback behavior

Do not write long tutorials inside code.

---

## 12. Final Response Format

When finishing a task, respond with:

```txt
Done.

Changed:
- ...

Tests:
- ...

Notes:
- ...
```

Keep it concise.

If something could not be completed, say exactly why and what remains.
