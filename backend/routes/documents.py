from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import get_optional_user
from backend.database import get_async_session, User, Document
from backend.models.schemas import DocumentUploadResponse, DocumentInfo
from backend.rag import ingest_document
from backend.config import get_settings

router = APIRouter(prefix="/api/documents", tags=["documents"])
settings = get_settings()


@router.get("/")
async def list_documents(db: AsyncSession = Depends(get_async_session)):
    from sqlalchemy import select
    result = await db.execute(select(Document).order_by(Document.uploaded_at.desc()))
    docs = result.scalars().all()
    return {
        "documents": [
            DocumentInfo(
                id=d.id, filename=d.filename, filetype=d.filetype,
                size_bytes=d.size_bytes, chunk_count=d.chunk_count,
                uploaded_at=d.uploaded_at.isoformat(),
            )
            for d in docs
        ]
    }


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_async_session),
    user: User | None = Depends(get_optional_user),
):
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(exist_ok=True)

    filepath = upload_dir / file.filename
    content = await file.read()

    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")

    filepath.write_bytes(content)
    result = await ingest_document(str(filepath))

    doc = Document(
        filename=result["filename"],
        filetype=Path(result["filename"]).suffix.lower(),
        size_bytes=result.get("size_bytes", len(content)),
        chunk_count=result["chunk_count"],
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    return DocumentUploadResponse(
        id=doc.id, filename=doc.filename,
        chunk_count=doc.chunk_count, message=f"Ingested {result['chunk_count']} chunks",
    )


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, db: AsyncSession = Depends(get_async_session)):
    from sqlalchemy import select
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    await db.delete(doc)
    await db.commit()
    return {"ok": True}
