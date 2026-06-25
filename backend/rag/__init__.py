from __future__ import annotations

import os
import json
import uuid
from typing import AsyncGenerator
from pathlib import Path

from loguru import logger
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.retrievers import BM25Retriever
from langchain.retrievers.ensemble import EnsembleRetriever
from langchain_core.documents import Document as LCDocument

from backend.config import get_settings
from backend.ollama_client import ollama
from backend.database import Document

settings = get_settings()

CHROMA_DIR = settings.chroma_persist_dir


class OllamaEmbeddings:
    def __init__(self, model: str | None = None):
        self.model = model or settings.embed_model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        import asyncio
        return asyncio.run(ollama.embed(self.model, texts))

    def embed_query(self, text: str) -> list[float]:
        import asyncio
        result = asyncio.run(ollama.embed(self.model, [text]))
        return result[0] if result else []


def get_vector_store() -> Chroma:
    embeddings = OllamaEmbeddings()
    return Chroma(
        collection_name="documents",
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )


def get_ensemble_retriever(top_k: int | None = None) -> EnsembleRetriever:
    k = top_k or settings.top_k
    vector_store = get_vector_store()
    vector_retriever = vector_store.as_retriever(search_kwargs={"k": k})

    bm25_retriever = BM25Retriever.from_documents(
        _load_all_documents(), k=k
    )

    weights = [float(w) for w in settings.hybrid_weights.split(",")]
    return EnsembleRetriever(
        retrievers=[vector_retriever, bm25_retriever],
        weights=weights,
    )


def _load_all_documents() -> list[LCDocument]:
    docs = []
    chroma_dir = Path(CHROMA_DIR)
    if chroma_dir.exists():
        try:
            vector_store = get_vector_store()
            all_docs = vector_store.get()
            for i, text in enumerate(all_docs.get("documents", [])):
                meta = {}
                if all_docs.get("metadatas") and i < len(all_docs["metadatas"]):
                    meta = all_docs["metadatas"][i]
                docs.append(LCDocument(page_content=text, metadata=meta))
        except Exception:
            pass
    return docs


async def hybrid_search(query: str, top_k: int | None = None) -> list[dict]:
    k = top_k or settings.top_k
    try:
        retriever = get_ensemble_retriever(k)
        results = retriever.invoke(query)
        return [
            {
                "content": doc.page_content,
                "source": doc.metadata.get("source", "unknown"),
                "score": doc.metadata.get("relevance_score", 0.0),
            }
            for doc in results
        ]
    except Exception as e:
        logger.error(f"Hybrid search failed: {e}")
        return []


def rerank_documents(query: str, documents: list[dict], top_k: int = 4) -> list[dict]:
    try:
        from sentence_transformers import CrossEncoder
        model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
        pairs = [(query, d["content"]) for d in documents]
        scores = model.predict(pairs)
        scored = list(zip(documents, scores))
        scored.sort(key=lambda x: x[1], reverse=True)
        for doc, score in scored[:top_k]:
            doc["relevance_score"] = float(score)
        return [doc for doc, _ in scored[:top_k]]
    except ImportError:
        logger.warning("sentence-transformers not installed, skipping rerank")
        return documents[:top_k]
    except Exception as e:
        logger.warning(f"Reranker error: {e}")
        return documents[:top_k]


async def ingest_document(filepath: str) -> dict:
    path = Path(filepath)
    if not path.exists():
        return {"error": f"File not found: {filepath}"}

    text = _read_file(path)
    if not text.strip():
        return {"error": "Empty file"}

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(text)

    docs = [
        LCDocument(
            page_content=chunk,
            metadata={"source": path.name, "chunk": i, "filepath": str(path)},
        )
        for i, chunk in enumerate(chunks)
    ]

    vector_store = get_vector_store()
    vector_store.add_documents(docs)
    vector_store.persist()

    return {
        "filename": path.name,
        "chunk_count": len(chunks),
        "size_bytes": path.stat().st_size,
    }


def _read_file(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except ImportError:
            return f"[PDF reading unavailable - install pypdf: pip install pypdf]"
    elif ext == ".docx":
        try:
            from docx import Document as DocxDocument
            doc = DocxDocument(str(path))
            return "\n".join(p.text for p in doc.paragraphs)
        except ImportError:
            return f"[DOCX reading unavailable - install python-docx: pip install python-docx]"
    else:
        return path.read_text("utf-8", errors="replace")


async def list_indexed_documents(db_session) -> list[dict]:
    from sqlalchemy import select
    result = await db_session.execute(select(Document).order_by(Document.uploaded_at.desc()))
    docs = result.scalars().all()
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "filetype": d.filetype,
            "size_bytes": d.size_bytes,
            "chunk_count": d.chunk_count,
            "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else "",
        }
        for d in docs
    ]


async def delete_document(doc_id: str, db_session) -> bool:
    from sqlalchemy import select
    result = await db_session.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        return False
    await db_session.delete(doc)
    await db_session.commit()
    return True
