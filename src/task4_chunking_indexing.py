from __future__ import annotations

import json
import os
from pathlib import Path

import weaviate
from dotenv import load_dotenv
from weaviate.classes.init import Auth

from .rag_utils import CHUNKS_PATH, INDEX_DIR, STANDARDIZED_DIR, infer_year

# Load environment variables from .env file
load_dotenv()

# Chunking strategy: RecursiveCharacterTextSplitter (safe default for mixed legal/news markdown)
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
CHUNKING_METHOD = "recursive"

# Embedding model: all-MiniLM-L6-v2 (lightweight, fast, suitable for semantic search)
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384

# Vector store: Weaviate (supports hybrid search, scalable)
VECTOR_STORE = "weaviate"
WEAVIATE_COLLECTION = "RAGChunks"


def _get_weaviate_client() -> weaviate.WeaviateClient:
    """
    Connect to Weaviate Cloud using environment variables.
    Credentials should be stored in .env: WEAVIATE_URL, WEAVIATE_API_KEY
    """
    weaviate_url = os.environ.get("WEAVIATE_URL")
    weaviate_api_key = os.environ.get("WEAVIATE_API_KEY")

    if not weaviate_url or not weaviate_api_key:
        raise ValueError(
            "WEAVIATE_URL and WEAVIATE_API_KEY must be set in environment. "
            "See .env.example for details."
        )

    client = weaviate.connect_to_weaviate_cloud(
        cluster_url=weaviate_url,
        auth_credentials=Auth.api_key(weaviate_api_key),
    )

    if not client.is_ready():
        raise ConnectionError("Failed to connect to Weaviate. Check your credentials.")

    return client


def _get_embedding_model():
    """Initialize sentence-transformers embedding model."""
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(EMBEDDING_MODEL)
    except Exception as e:
        raise ImportError(f"Failed to load embedding model {EMBEDDING_MODEL}: {e}")


def load_documents() -> list[dict]:
    """
    Read markdown documents from data/standardized.

    Returns a list of {'content': str, 'metadata': dict}.
    """
    documents: list[dict] = []
    if not STANDARDIZED_DIR.exists():
        return documents

    for path in sorted(STANDARDIZED_DIR.rglob("*.md")):
        content = path.read_text(encoding="utf-8")
        if not content.strip():
            continue
        doc_type = "legal" if "legal" in path.parts else "news" if "news" in path.parts else "unknown"
        documents.append(
            {
                "content": content,
                "metadata": {
                    "source": path.name,
                    "doc_type": doc_type,
                    "type": doc_type,
                    "title": path.stem.replace("-", " "),
                    "url": "",
                    "year": infer_year(content, infer_year(path.name)),
                },
            }
        )
    return documents


def _split_text(text: str) -> list[str]:
    """
    Split text into chunks using RecursiveCharacterTextSplitter.
    Falls back to simple sliding window if langchain is not available.
    """
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        return splitter.split_text(text)
    except Exception:
        chunks: list[str] = []
        step = CHUNK_SIZE - CHUNK_OVERLAP
        for start in range(0, len(text), step):
            chunk = text[start : start + CHUNK_SIZE].strip()
            if chunk:
                chunks.append(chunk)
        return chunks


def chunk_documents(documents: list[dict]) -> list[dict]:
    """
    Split documents into RAG chunks while preserving source metadata.
    """
    chunks: list[dict] = []
    for doc_index, document in enumerate(documents):
        metadata = dict(document.get("metadata", {}))
        for chunk_index, chunk_text in enumerate(_split_text(document.get("content", ""))):
            chunk_metadata = {
                **metadata,
                "chunk_index": chunk_index,
                "chunk_id": f"{metadata.get('source', doc_index)}::{chunk_index}",
            }
            chunks.append({"content": chunk_text, "metadata": chunk_metadata})
    return chunks


def embed_chunks(chunks: list[dict]) -> list[dict]:
    """
    Generate embeddings for chunks using sentence-transformers.
    """
    model = _get_embedding_model()
    texts = [c["content"] for c in chunks]
    embeddings = model.encode(texts, show_progress_bar=True)

    return [
        {**chunk, "embedding": embeddings[i].tolist()}
        for i, chunk in enumerate(chunks)
    ]


def _create_weaviate_schema(client: weaviate.WeaviateClient) -> None:
    """Create the collection schema in Weaviate if it doesn't exist."""
    from weaviate.classes.config import Configure, Property, DataType

    try:
        if client.collections.exists(WEAVIATE_COLLECTION):
            print(f"Collection '{WEAVIATE_COLLECTION}' already exists, skipping schema creation.")
            return

        client.collections.create(
            name=WEAVIATE_COLLECTION,
            properties=[
                Property(
                    name="content",
                    data_type=DataType.TEXT,
                    skip_vectorization=False,
                ),
                Property(
                    name="source",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="doc_type",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="type",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="title",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="url",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="year",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="chunk_id",
                    data_type=DataType.TEXT,
                    skip_vectorization=True,
                ),
                Property(
                    name="chunk_index",
                    data_type=DataType.INT,
                    skip_vectorization=True,
                ),
            ],
            vectorizer_config=Configure.Vectorizer.none(),
        )
        print(f"Collection '{WEAVIATE_COLLECTION}' created successfully.")
    except Exception as e:
        print(f"Warning: Could not create schema: {e}")


def index_to_vectorstore(chunks: list[dict]) -> None:
    """
    Index chunks into Weaviate with embeddings using batch insertion for efficiency.
    Also saves to local JSON as backup.
    """
    client = _get_weaviate_client()
    try:
        _create_weaviate_schema(client)

        collection = client.collections.get(WEAVIATE_COLLECTION)

        # Prepare batch data
        with collection.batch.fixed_size(batch_size=100) as batch:
            for i, chunk in enumerate(chunks):
                try:
                    batch.add_object(
                        properties={
                            "content": chunk["content"],
                            "source": chunk["metadata"].get("source", ""),
                            "doc_type": chunk["metadata"].get("doc_type", ""),
                            "type": chunk["metadata"].get("type", ""),
                            "title": chunk["metadata"].get("title", ""),
                            "url": chunk["metadata"].get("url", ""),
                            "year": str(chunk["metadata"].get("year", "N/A")),
                            "chunk_id": chunk["metadata"].get("chunk_id", ""),
                            "chunk_index": chunk["metadata"].get("chunk_index", 0),
                        },
                        vector=chunk.get("embedding", []),
                    )
                    if (i + 1) % 100 == 0:
                        print(f"Indexed {i + 1}/{len(chunks)} chunks...")
                except Exception as e:
                    print(f"Warning: Failed to insert chunk {chunk['metadata'].get('chunk_id', 'unknown')}: {e}")

        # Also save to local JSON as backup
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        serializable = [{"content": c["content"], "metadata": c.get("metadata", {})} for c in chunks]
        CHUNKS_PATH.write_text(json.dumps(serializable, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Indexed {len(chunks)} chunks to Weaviate and saved backup to {CHUNKS_PATH}")
    finally:
        client.close()


def run_pipeline() -> list[dict]:
    """
    Run the complete chunking and indexing pipeline:
    1. Load markdown documents
    2. Split into chunks
    3. Generate embeddings
    4. Index to Weaviate
    """
    documents = load_documents()
    print(f"Loaded {len(documents)} documents.")

    chunks = chunk_documents(documents)
    print(f"Created {len(chunks)} chunks.")

    chunks_with_embeddings = embed_chunks(chunks)
    print(f"Generated embeddings for {len(chunks_with_embeddings)} chunks.")

    index_to_vectorstore(chunks_with_embeddings)
    return chunks_with_embeddings


if __name__ == "__main__":
    run_pipeline()
