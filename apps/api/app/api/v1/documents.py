import hashlib
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    CollectionDocument,
    Comment,
    Document,
    DocumentChunk,
    DocumentStatus,
    DocumentType,
    DocumentVersion,
    ProcessingJob,
    User,
    WorkspaceRole,
)
from app.services.audit import create_notification, log_audit_event
from app.services.ingestion import process_document

router = APIRouter(prefix="/documents", tags=["Documents"])

EXT_TO_TYPE = {
    "pdf": DocumentType.PDF,
    "docx": DocumentType.DOCX,
    "txt": DocumentType.TXT,
    "md": DocumentType.MARKDOWN,
    "markdown": DocumentType.MARKDOWN,
    "html": DocumentType.HTML,
    "htm": DocumentType.HTML,
}


class BulkDeleteRequest(BaseModel):
    workspace_id: UUID
    document_ids: list[UUID] = Field(min_length=1)


class UpdateDocumentRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=500)
    category: Optional[str] = Field(default=None, max_length=100)
    tags: Optional[list[str]] = None


class CreateCommentRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    page_number: Optional[int] = Field(default=None, ge=1)


def _safe_filename(name: str) -> str:
    base = os.path.basename(name or "document.txt")
    return re.sub(r"[^a-zA-Z0-9._-]", "_", base)[:200]


def _serialize_doc(doc: Document, include_text: bool = False) -> dict:
    data = {
        "id": str(doc.id),
        "workspace_id": str(doc.workspace_id),
        "uploaded_by_id": str(doc.uploaded_by_id) if doc.uploaded_by_id else None,
        "filename": doc.filename,
        "original_filename": doc.original_filename,
        "file_extension": doc.file_extension,
        "mime_type": doc.mime_type,
        "file_size": doc.file_size,
        "file_hash": doc.file_hash,
        "title": doc.title or doc.original_filename,
        "author": doc.author,
        "subject": doc.subject,
        "page_count": doc.page_count,
        "word_count": doc.word_count,
        "character_count": doc.character_count,
        "status": doc.status.value,
        "document_type": doc.document_type.value,
        "error_message": doc.error_message,
        "processing_duration_ms": doc.processing_duration_ms,
        "chunk_size": doc.chunk_size,
        "chunk_overlap": doc.chunk_overlap,
        "chunking_strategy": doc.chunking_strategy,
        "embedding_model": doc.embedding_model,
        "chunk_count": doc.chunk_count,
        "vector_count": doc.vector_count,
        "entity_count": doc.entity_count,
        "tags": doc.tags or [],
        "category": doc.category,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
    }
    if include_text:
        data["extracted_text"] = doc.extracted_text or ""
    return data


@router.get("")
async def list_documents(
    workspace_id: UUID,
    q: Optional[str] = None,
    doc_status: Optional[str] = Query(default=None, alias="status"),
    doc_type: Optional[str] = Query(default=None, alias="type"),
    collection_id: Optional[UUID] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    stmt = select(Document).where(Document.workspace_id == workspace_id, Document.deleted_at.is_(None))
    if doc_status:
        stmt = stmt.where(Document.status == doc_status)
    if doc_type:
        stmt = stmt.where(Document.document_type == doc_type)
    if collection_id:
        sub = select(CollectionDocument.document_id).where(CollectionDocument.collection_id == collection_id)
        stmt = stmt.where(Document.id.in_(sub))

    docs = (await db.execute(stmt.order_by(Document.created_at.desc()).offset(offset).limit(limit))).scalars().all()
    if q:
        ql = q.lower()
        docs = [d for d in docs if ql in (d.title or "").lower() or ql in d.original_filename.lower()]
    return [_serialize_doc(d) for d in docs]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    workspace_id: UUID = Form(...),
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    category: Optional[str] = Form(default=None),
    tags: Optional[str] = Form(default=None),
    chunking_strategy: str = Form(default="recursive"),
    chunk_size: int = Form(default=1000),
    chunk_overlap: int = Form(default=200),
    collection_id: Optional[UUID] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws, _ = await require_workspace_member(db, workspace_id, current_user, WorkspaceRole.EDITOR)

    orig_name = os.path.basename(file.filename or "untitled.txt")
    ext = orig_name.rsplit(".", 1)[-1].lower() if "." in orig_name else ""
    if ext not in EXT_TO_TYPE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '.{ext}'. Allowed: PDF, DOCX, TXT, MD, HTML.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds maximum upload size")

    file_hash = hashlib.sha256(content).hexdigest()
    ws_dir = os.path.join(settings.UPLOAD_DIR, str(ws.id))
    os.makedirs(ws_dir, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{_safe_filename(orig_name)}"
    storage_path = os.path.join(ws_dir, stored_name)
    with open(storage_path, "wb") as f:
        f.write(content)

    parsed_tags = [t.strip() for t in (tags or "").split(",") if t.strip()]
    strategy = chunking_strategy if chunking_strategy in {"fixed", "recursive", "paragraph", "semantic"} else "recursive"

    doc = Document(
        workspace_id=ws.id,
        uploaded_by_id=current_user.id,
        filename=stored_name,
        original_filename=orig_name,
        file_extension=ext,
        mime_type=file.content_type or "application/octet-stream",
        file_size=len(content),
        file_hash=file_hash,
        storage_path=storage_path,
        title=title.strip() if title else None,
        category=category.strip() if category else None,
        tags=parsed_tags,
        document_type=EXT_TO_TYPE[ext],
        status=DocumentStatus.UPLOADED,
        chunking_strategy=strategy,
        chunk_size=max(120, min(chunk_size, 8000)),
        chunk_overlap=max(0, min(chunk_overlap, 2000)),
    )
    db.add(doc)
    await db.flush()

    db.add(DocumentVersion(
        document_id=doc.id,
        version_number=1,
        filename=orig_name,
        file_size=len(content),
        file_hash=file_hash,
        storage_path=storage_path,
        change_summary="Initial upload",
        created_by_id=current_user.id,
    ))

    if collection_id:
        db.add(CollectionDocument(collection_id=collection_id, document_id=doc.id, added_by_id=current_user.id))

    await db.flush()

    # Run ingestion pipeline immediately in-process (Celery worker used when CELERY_ENABLED=true)
    await process_document(db, doc)

    await create_notification(
        db,
        user_id=current_user.id,
        workspace_id=ws.id,
        notif_type="document_processed" if doc.status == DocumentStatus.COMPLETED else "document_failed",
        title=f"Document {doc.status.value}: {doc.title or doc.original_filename}",
        message=f"Indexed {doc.chunk_count} chunks and {doc.entity_count} entities." if doc.status == DocumentStatus.COMPLETED else (doc.error_message or "Processing failed"),
        action_url=f"/documents/{doc.id}",
    )
    await log_audit_event(
        db, action="document.upload", resource_type="document",
        user_id=current_user.id, workspace_id=ws.id, resource_id=str(doc.id),
        details={"filename": orig_name, "size": len(content), "status": doc.status.value},
    )
    await db.refresh(doc)
    return _serialize_doc(doc)


@router.get("/{document_id}")
async def get_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id, Document.deleted_at.is_(None)))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user)
    return _serialize_doc(doc, include_text=True)


@router.patch("/{document_id}")
async def update_document(
    document_id: UUID,
    payload: UpdateDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id, Document.deleted_at.is_(None)))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user, WorkspaceRole.EDITOR)
    if payload.title is not None:
        doc.title = payload.title.strip()
    if payload.category is not None:
        doc.category = payload.category.strip()
    if payload.tags is not None:
        doc.tags = payload.tags
    await db.flush()
    await db.refresh(doc)
    return _serialize_doc(doc)


@router.delete("/{document_id}")
async def delete_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id, Document.deleted_at.is_(None)))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user, WorkspaceRole.EDITOR)
    doc.deleted_at = datetime.now(timezone.utc)
    doc.status = DocumentStatus.DELETED
    await log_audit_event(db, action="document.delete", resource_type="document", user_id=current_user.id, workspace_id=doc.workspace_id, resource_id=str(doc.id))
    return {"message": "Document deleted"}


@router.post("/bulk-delete")
async def bulk_delete_documents(
    payload: BulkDeleteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, payload.workspace_id, current_user, WorkspaceRole.EDITOR)
    docs = (
        await db.execute(
            select(Document).where(
                Document.workspace_id == payload.workspace_id,
                Document.id.in_(payload.document_ids),
                Document.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    now = datetime.now(timezone.utc)
    for d in docs:
        d.deleted_at = now
        d.status = DocumentStatus.DELETED
    return {"deleted_count": len(docs)}


@router.post("/{document_id}/reprocess")
async def reprocess_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id, Document.deleted_at.is_(None)))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user, WorkspaceRole.EDITOR)
    await process_document(db, doc)
    await db.refresh(doc)
    return _serialize_doc(doc)


@router.get("/{document_id}/chunks")
async def list_document_chunks(
    document_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user)
    chunks = (
        await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index.asc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(c.id),
            "chunk_index": c.chunk_index,
            "content": c.content,
            "token_count": c.token_count,
            "page_numbers": c.page_numbers or [],
            "section_title": c.section_title,
            "keywords": c.keywords or [],
            "chunking_strategy": c.chunking_strategy,
        }
        for c in chunks
    ]


@router.get("/{document_id}/jobs")
async def list_document_jobs(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user)
    jobs = (
        await db.execute(
            select(ProcessingJob).where(ProcessingJob.document_id == document_id).order_by(ProcessingJob.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(j.id),
            "status": j.status.value,
            "progress": j.progress,
            "current_step": j.current_step,
            "error_message": j.error_message,
            "duration_ms": j.duration_ms,
            "created_at": j.created_at.isoformat() if j.created_at else None,
        }
        for j in jobs
    ]


@router.get("/{document_id}/comments")
async def list_comments(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user)
    rows = (
        await db.execute(
            select(Comment, User)
            .outerjoin(User, User.id == Comment.author_id)
            .where(Comment.document_id == document_id)
            .order_by(Comment.created_at.asc())
        )
    ).all()
    return [
        {
            "id": str(c.id),
            "content": c.content,
            "page_number": c.page_number,
            "resolved": c.resolved,
            "author_name": (u.full_name or u.email) if u else "Member",
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c, u in rows
    ]


@router.post("/{document_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_comment(
    document_id: UUID,
    payload: CreateCommentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = (await db.execute(select(Document).where(Document.id == document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await require_workspace_member(db, doc.workspace_id, current_user, WorkspaceRole.EDITOR)
    comment = Comment(
        workspace_id=doc.workspace_id,
        document_id=doc.id,
        author_id=current_user.id,
        content=payload.content.strip(),
        page_number=payload.page_number,
    )
    db.add(comment)
    await db.flush()
    return {
        "id": str(comment.id),
        "content": comment.content,
        "page_number": comment.page_number,
        "resolved": comment.resolved,
        "author_name": current_user.full_name or current_user.email,
        "created_at": comment.created_at.isoformat() if comment.created_at else None,
    }
