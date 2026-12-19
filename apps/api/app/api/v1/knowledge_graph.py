from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models import Document, DocumentEntity, Entity, EntityRelationship, User
from app.services.knowledge_graph import get_workspace_graph

router = APIRouter(prefix="/knowledge-graph", tags=["Knowledge Graph"])


@router.get("")
async def get_graph(
    workspace_id: UUID,
    entity_type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=80, ge=1, le=250),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    return await get_workspace_graph(db, workspace_id, entity_type=entity_type, query=q, limit=limit)


@router.get("/entities/{entity_id}")
async def get_entity_details(
    entity_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    entity = (await db.execute(select(Entity).where(Entity.id == entity_id))).scalar_one_or_none()
    if not entity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entity not found")
    await require_workspace_member(db, entity.workspace_id, current_user)

    doc_rows = (
        await db.execute(
            select(DocumentEntity, Document)
            .join(Document, Document.id == DocumentEntity.document_id)
            .where(DocumentEntity.entity_id == entity.id)
        )
    ).all()

    rels = (
        await db.execute(
            select(EntityRelationship).where(
                (EntityRelationship.source_entity_id == entity.id) | (EntityRelationship.target_entity_id == entity.id)
            )
        )
    ).scalars().all()

    neighbor_ids = {
        r.target_entity_id if r.source_entity_id == entity.id else r.source_entity_id
        for r in rels
    }
    neighbors = (
        await db.execute(select(Entity).where(Entity.id.in_(neighbor_ids)))
    ).scalars().all() if neighbor_ids else []
    neighbor_map = {n.id: n for n in neighbors}

    return {
        "id": str(entity.id),
        "name": entity.name,
        "type": entity.entity_type,
        "mention_count": entity.mention_count,
        "prominence_score": round(float(entity.prominence_score or 0.0), 4),
        "documents": [
            {"id": str(d.id), "title": d.title or d.original_filename, "mentions": link.mention_count}
            for link, d in doc_rows
        ],
        "connections": [
            {
                "entity_id": str(nid),
                "name": neighbor_map[nid].name,
                "type": neighbor_map[nid].entity_type,
                "relationship_type": r.relationship_type,
                "weight": float(r.weight),
                "confidence": round(float(r.confidence), 2),
            }
            for r in rels
            if (nid := (r.target_entity_id if r.source_entity_id == entity.id else r.source_entity_id)) in neighbor_map
        ],
    }
