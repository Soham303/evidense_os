import json
import time
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models import Citation, Conversation, Message, User, WorkspaceRole
from app.services.providers import get_llm_provider
from app.services.retrieval import hybrid_search

router = APIRouter(prefix="/conversations", tags=["Research Assistant"])


class ConversationCreate(BaseModel):
    workspace_id: UUID
    title: Optional[str] = Field(default="New Research Thread", max_length=255)
    scope: str = Field(default="workspace")  # workspace | collection | document
    collection_id: Optional[UUID] = None
    document_id: Optional[UUID] = None
    is_shared: bool = False


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=6, ge=1, le=20)
    mode: str = Field(default="hybrid")


def _serialize_message(m: Message, citations: list[Citation]) -> dict:
    return {
        "id": str(m.id),
        "conversation_id": str(m.conversation_id),
        "role": m.role,
        "content": m.content,
        "grounded": m.grounded,
        "insufficient_evidence": m.insufficient_evidence,
        "model": m.model,
        "latency_ms": m.latency_ms,
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "citations": [
            {
                "id": str(c.id),
                "citation_index": c.citation_index,
                "document_id": str(c.document_id) if c.document_id else None,
                "chunk_id": str(c.chunk_id) if c.chunk_id else None,
                "document_title": c.document_title,
                "page_numbers": c.page_numbers or [],
                "excerpt": c.excerpt,
                "relevance_score": round(float(c.relevance_score), 4),
                "verified": c.verified,
            }
            for c in citations
        ],
    }


@router.get("")
async def list_conversations(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    convs = (
        await db.execute(
            select(Conversation)
            .where(Conversation.workspace_id == workspace_id)
            .order_by(Conversation.last_activity_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(c.id),
            "workspace_id": str(c.workspace_id),
            "title": c.title,
            "scope": c.scope,
            "collection_id": str(c.collection_id) if c.collection_id else None,
            "document_id": str(c.document_id) if c.document_id else None,
            "is_shared": c.is_shared,
            "model": c.model,
            "message_count": c.message_count,
            "last_activity_at": c.last_activity_at.isoformat() if c.last_activity_at else None,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in convs
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, payload.workspace_id, current_user)
    conv = Conversation(
        workspace_id=payload.workspace_id,
        created_by_id=current_user.id,
        title=(payload.title or "New Research Thread").strip(),
        scope=payload.scope,
        collection_id=payload.collection_id,
        document_id=payload.document_id,
        is_shared=payload.is_shared,
    )
    db.add(conv)
    await db.flush()
    return {
        "id": str(conv.id),
        "workspace_id": str(conv.workspace_id),
        "title": conv.title,
        "scope": conv.scope,
        "message_count": 0,
        "messages": [],
    }


@router.get("/{conversation_id}")
async def get_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = (await db.execute(select(Conversation).where(Conversation.id == conversation_id))).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    await require_workspace_member(db, conv.workspace_id, current_user)
    messages = (
        await db.execute(select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at.asc()))
    ).scalars().all()

    serialized = []
    for m in messages:
        cits = (
            await db.execute(select(Citation).where(Citation.message_id == m.id).order_by(Citation.citation_index.asc()))
        ).scalars().all()
        serialized.append(_serialize_message(m, cits))

    return {
        "id": str(conv.id),
        "workspace_id": str(conv.workspace_id),
        "title": conv.title,
        "scope": conv.scope,
        "collection_id": str(conv.collection_id) if conv.collection_id else None,
        "document_id": str(conv.document_id) if conv.document_id else None,
        "is_shared": conv.is_shared,
        "model": conv.model,
        "message_count": conv.message_count,
        "messages": serialized,
    }


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = (await db.execute(select(Conversation).where(Conversation.id == conversation_id))).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    await require_workspace_member(db, conv.workspace_id, current_user, WorkspaceRole.EDITOR)
    await db.delete(conv)
    return {"message": "Conversation deleted"}


@router.post("/{conversation_id}/messages")
async def ask_question(
    conversation_id: UUID,
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.perf_counter()
    conv = (await db.execute(select(Conversation).where(Conversation.id == conversation_id))).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    await require_workspace_member(db, conv.workspace_id, current_user)

    user_msg = Message(conversation_id=conv.id, role="user", content=payload.question.strip())
    db.add(user_msg)
    await db.flush()

    if conv.message_count == 0:
        conv.title = payload.question.strip()[:60]

    retrieved, retrieval_ms = await hybrid_search(
        db=db,
        workspace_id=conv.workspace_id,
        query=payload.question,
        mode=payload.mode,
        top_k=payload.top_k,
        collection_id=conv.collection_id,
        document_id=conv.document_id,
    )

    evidence = [
        {
            "chunk_id": r.chunk_id,
            "document_id": r.document_id,
            "document_title": r.document_title,
            "content": r.content,
            "page_numbers": r.page_numbers,
            "score": r.score,
        }
        for r in retrieved
    ]

    llm = get_llm_provider()
    gen = await llm.generate_grounded_answer(payload.question, evidence)
    total_ms = int((time.perf_counter() - t0) * 1000)

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=gen["answer"],
        grounded=not gen["insufficient_evidence"],
        insufficient_evidence=gen["insufficient_evidence"],
        model=gen["model"],
        latency_ms=total_ms,
        retrieval_metadata={"mode": payload.mode, "retrieval_ms": retrieval_ms, "chunks_retrieved": len(retrieved)},
    )
    db.add(assistant_msg)
    await db.flush()

    citations: list[Citation] = []
    for idx, r in enumerate(retrieved, start=1):
        cit = Citation(
            message_id=assistant_msg.id,
            document_id=UUID(r.document_id),
            chunk_id=UUID(r.chunk_id),
            citation_index=idx,
            document_title=r.document_title,
            page_numbers=r.page_numbers,
            excerpt=r.content[:420],
            relevance_score=r.score,
            verified=True,
        )
        db.add(cit)
        citations.append(cit)

    conv.message_count = (conv.message_count or 0) + 2
    conv.last_activity_at = datetime.now(timezone.utc)
    conv.model = gen["model"]
    await db.flush()

    return {
        "user_message": _serialize_message(user_msg, []),
        "assistant_message": _serialize_message(assistant_msg, citations),
    }


@router.get("/{conversation_id}/export")
async def export_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await get_conversation(conversation_id, current_user, db)
    lines = [f"# {data['title']}\n"]
    for m in data["messages"]:
        role = "Question" if m["role"] == "user" else "EvidenceOS Assistant"
        lines.append(f"## {role}\n\n{m['content']}\n")
        if m["citations"]:
            lines.append("### Sources\n")
            for c in m["citations"]:
                pages = ", ".join(map(str, c["page_numbers"])) if c["page_numbers"] else "n/a"
                lines.append(f"- [{c['citation_index']}] **{c['document_title']}** (p. {pages}): {c['excerpt'][:180]}...")
            lines.append("")
    md = "\n".join(lines)
    return StreamingResponse(
        iter([md]),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="evidenceos-thread-{str(conversation_id)[:8]}.md"'},
    )
