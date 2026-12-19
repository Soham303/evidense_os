from collections import Counter
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models import (
    Collection,
    Conversation,
    Document,
    DocumentChunk,
    DocumentStatus,
    Entity,
    EntityRelationship,
    Message,
    SearchHistory,
    User,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("")
async def get_workspace_analytics(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)

    docs = (
        await db.execute(
            select(Document).where(Document.workspace_id == workspace_id, Document.deleted_at.is_(None))
        )
    ).scalars().all()

    total_docs = len(docs)
    processed_docs = sum(1 for d in docs if d.status == DocumentStatus.COMPLETED)
    failed_docs = sum(1 for d in docs if d.status == DocumentStatus.FAILED)
    total_pages = sum(int(d.page_count or 0) for d in docs)
    total_words = sum(int(d.word_count or 0) for d in docs)
    total_chunks = (
        await db.execute(select(func.count(DocumentChunk.id)).where(DocumentChunk.workspace_id == workspace_id))
    ).scalar() or 0

    durations = [int(d.processing_duration_ms) for d in docs if d.processing_duration_ms is not None]
    avg_processing_ms = round(sum(durations) / len(durations), 2) if durations else 0.0

    type_breakdown = dict(Counter(d.document_type.value for d in docs))
    status_breakdown = dict(Counter(d.status.value for d in docs))

    collections = (
        await db.execute(select(Collection).where(Collection.workspace_id == workspace_id))
    ).scalars().all()

    searches = (
        await db.execute(
            select(SearchHistory).where(SearchHistory.workspace_id == workspace_id).order_by(SearchHistory.created_at.desc()).limit(100)
        )
    ).scalars().all()
    avg_search_latency = round(sum(float(s.latency_ms or 0) for s in searches) / len(searches), 2) if searches else 0.0
    search_modes = dict(Counter(s.mode for s in searches))

    convs = (
        await db.execute(select(Conversation).where(Conversation.workspace_id == workspace_id))
    ).scalars().all()
    conv_ids = [c.id for c in convs]
    total_messages = (
        await db.execute(select(func.count(Message.id)).where(Message.conversation_id.in_(conv_ids)))
    ).scalar() or 0 if conv_ids else 0

    entities = (
        await db.execute(
            select(Entity).where(Entity.workspace_id == workspace_id).order_by(Entity.mention_count.desc()).limit(10)
        )
    ).scalars().all()
    total_entities = (
        await db.execute(select(func.count(Entity.id)).where(Entity.workspace_id == workspace_id))
    ).scalar() or 0
    total_rels = (
        await db.execute(select(func.count(EntityRelationship.id)).where(EntityRelationship.workspace_id == workspace_id))
    ).scalar() or 0

    # Activity over days (real DB dates)
    day_buckets: Counter[str] = Counter()
    for d in docs:
        if d.created_at:
            day_buckets[d.created_at.strftime("%Y-%m-%d")] += 1
    search_day_buckets: Counter[str] = Counter()
    for s in searches:
        if s.created_at:
            search_day_buckets[s.created_at.strftime("%Y-%m-%d")] += 1
    all_days = sorted(set(day_buckets.keys()) | set(search_day_buckets.keys()))[-14:]
    timeline = [
        {"date": day, "documents": day_buckets.get(day, 0), "searches": search_day_buckets.get(day, 0)}
        for day in all_days
    ]

    return {
        "summary": {
            "total_documents": total_docs,
            "processed_documents": processed_docs,
            "failed_documents": failed_docs,
            "total_pages": total_pages,
            "total_words": total_words,
            "total_chunks": total_chunks,
            "total_collections": len(collections),
            "total_conversations": len(convs),
            "total_messages": total_messages,
            "total_searches": len(searches),
            "total_entities": total_entities,
            "total_relationships": total_rels,
            "avg_processing_ms": avg_processing_ms,
            "avg_search_latency_ms": avg_search_latency,
        },
        "document_types": [{"name": k.upper(), "value": v} for k, v in type_breakdown.items()],
        "document_statuses": [{"name": k, "value": v} for k, v in status_breakdown.items()],
        "search_modes": [{"name": k, "value": v} for k, v in search_modes.items()],
        "popular_topics": [
            {"name": e.name, "type": e.entity_type, "mentions": e.mention_count}
            for e in entities
        ],
        "timeline": timeline,
    }
