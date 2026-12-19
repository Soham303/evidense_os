from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models import Collection, CollectionDocument, Document, Tag, User, WorkspaceRole

router = APIRouter(prefix="/collections", tags=["Collections"])


class CollectionCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    color: str = Field(default="#6366f1")
    is_shared: bool = True


class CollectionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    color: Optional[str] = None
    is_shared: Optional[bool] = None


class CollectionDocRequest(BaseModel):
    document_id: UUID


@router.get("")
async def list_collections(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    cols = (
        await db.execute(
            select(Collection).where(Collection.workspace_id == workspace_id).order_by(Collection.created_at.desc())
        )
    ).scalars().all()
    results = []
    for c in cols:
        cnt = (
            await db.execute(
                select(func.count(CollectionDocument.id)).where(CollectionDocument.collection_id == c.id)
            )
        ).scalar() or 0
        results.append({
            "id": str(c.id),
            "workspace_id": str(c.workspace_id),
            "name": c.name,
            "description": c.description,
            "color": c.color,
            "is_shared": c.is_shared,
            "document_count": cnt,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })
    return results


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_collection(
    payload: CollectionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, payload.workspace_id, current_user, WorkspaceRole.EDITOR)
    existing = (
        await db.execute(
            select(Collection).where(Collection.workspace_id == payload.workspace_id, Collection.name == payload.name.strip())
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A collection with this name already exists")
    col = Collection(
        workspace_id=payload.workspace_id,
        created_by_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description,
        color=payload.color,
        is_shared=payload.is_shared,
    )
    db.add(col)
    await db.flush()
    return {
        "id": str(col.id),
        "workspace_id": str(col.workspace_id),
        "name": col.name,
        "description": col.description,
        "color": col.color,
        "is_shared": col.is_shared,
        "document_count": 0,
        "created_at": col.created_at.isoformat() if col.created_at else None,
    }


@router.patch("/{collection_id}")
async def update_collection(
    collection_id: UUID,
    payload: CollectionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    col = (await db.execute(select(Collection).where(Collection.id == collection_id))).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    await require_workspace_member(db, col.workspace_id, current_user, WorkspaceRole.EDITOR)
    if payload.name is not None:
        col.name = payload.name.strip()
    if payload.description is not None:
        col.description = payload.description
    if payload.color is not None:
        col.color = payload.color
    if payload.is_shared is not None:
        col.is_shared = payload.is_shared
    return {"id": str(col.id), "name": col.name, "description": col.description, "color": col.color, "is_shared": col.is_shared}


@router.delete("/{collection_id}")
async def delete_collection(
    collection_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    col = (await db.execute(select(Collection).where(Collection.id == collection_id))).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    await require_workspace_member(db, col.workspace_id, current_user, WorkspaceRole.EDITOR)
    await db.delete(col)
    return {"message": "Collection deleted"}


@router.post("/{collection_id}/documents", status_code=status.HTTP_201_CREATED)
async def add_document_to_collection(
    collection_id: UUID,
    payload: CollectionDocRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    col = (await db.execute(select(Collection).where(Collection.id == collection_id))).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    await require_workspace_member(db, col.workspace_id, current_user, WorkspaceRole.EDITOR)
    doc = (await db.execute(select(Document).where(Document.id == payload.document_id, Document.workspace_id == col.workspace_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found in workspace")
    existing = (
        await db.execute(
            select(CollectionDocument).where(
                CollectionDocument.collection_id == collection_id,
                CollectionDocument.document_id == payload.document_id,
            )
        )
    ).scalar_one_or_none()
    if not existing:
        db.add(CollectionDocument(collection_id=collection_id, document_id=payload.document_id, added_by_id=current_user.id))
    return {"message": "Document added to collection"}


@router.delete("/{collection_id}/documents/{document_id}")
async def remove_document_from_collection(
    collection_id: UUID,
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    col = (await db.execute(select(Collection).where(Collection.id == collection_id))).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    await require_workspace_member(db, col.workspace_id, current_user, WorkspaceRole.EDITOR)
    link = (
        await db.execute(
            select(CollectionDocument).where(
                CollectionDocument.collection_id == collection_id,
                CollectionDocument.document_id == document_id,
            )
        )
    ).scalar_one_or_none()
    if link:
        await db.delete(link)
    return {"message": "Document removed from collection"}
