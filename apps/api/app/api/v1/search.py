from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models import Entity, SearchHistory, User
from app.services.retrieval import hybrid_search

router = APIRouter(prefix="/search", tags=["Search"])


class SearchRequest(BaseModel):
    workspace_id: UUID
    query: str = Field(min_length=1, max_length=500)
    mode: str = Field(default="hybrid")  # keyword | semantic | hybrid
    top_k: int = Field(default=10, ge=1, le=50)
    collection_id: Optional[UUID] = None
    document_id: Optional[UUID] = None
    tags: Optional[list[str]] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    keyword_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    vector_weight: float = Field(default=0.55, ge=0.0, le=1.0)
    use_rerank: bool = True


@router.post("")
async def search_documents(
    payload: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, payload.workspace_id, current_user)
    results, latency_ms = await hybrid_search(
        db=db,
        workspace_id=payload.workspace_id,
        query=payload.query,
        mode=payload.mode,
        top_k=payload.top_k,
        collection_id=payload.collection_id,
        document_id=payload.document_id,
        tags=payload.tags,
        date_from=payload.date_from,
        date_to=payload.date_to,
        keyword_weight=payload.keyword_weight,
        vector_weight=payload.vector_weight,
        use_rerank=payload.use_rerank,
    )

    db.add(SearchHistory(
        workspace_id=payload.workspace_id,
        user_id=current_user.id,
        query=payload.query.strip(),
        mode=payload.mode,
        result_count=len(results),
        latency_ms=latency_ms,
        filters={"tags": payload.tags or [], "collection_id": str(payload.collection_id) if payload.collection_id else None},
    ))
    await db.flush()

    return {
        "query": payload.query,
        "mode": payload.mode,
        "latency_ms": latency_ms,
        "total": len(results),
        "results": [
            {
                "chunk_id": r.chunk_id,
                "document_id": r.document_id,
                "document_title": r.document_title,
                "original_filename": r.original_filename,
                "content": r.content,
                "page_numbers": r.page_numbers,
                "section_title": r.section_title,
                "chunk_index": r.chunk_index,
                "score": r.score,
                "bm25_score": r.bm25_score,
                "vector_score": r.vector_score,
                "rerank_score": r.rerank_score,
                "tags": r.tags or [],
            }
            for r in results
        ],
    }


@router.get("/history")
async def get_search_history(
    workspace_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    rows = (
        await db.execute(
            select(SearchHistory)
            .where(SearchHistory.workspace_id == workspace_id)
            .order_by(SearchHistory.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "query": r.query,
            "mode": r.mode,
            "result_count": r.result_count,
            "latency_ms": r.latency_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/suggestions")
async def get_search_suggestions(
    workspace_id: UUID,
    q: str = "",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    entities = (
        await db.execute(
            select(Entity)
            .where(Entity.workspace_id == workspace_id)
            .order_by(Entity.mention_count.desc())
            .limit(20)
        )
    ).scalars().all()
    ql = q.lower().strip()
    suggestions = [e.name for e in entities if not ql or ql in e.name.lower()]
    return {"suggestions": suggestions[:8]}
