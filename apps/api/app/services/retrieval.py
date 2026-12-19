"""Hybrid search and retrieval engine combining BM25 keyword search,
vector cosine similarity, Reciprocal Rank Fusion (RRF), and lightweight reranking.
"""

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CollectionDocument, Document, DocumentChunk, DocumentStatus
from app.services.providers import cosine_similarity, get_embedding_provider, tokenize


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    original_filename: str
    content: str
    page_numbers: list[int]
    section_title: Optional[str]
    chunk_index: int
    score: float
    bm25_score: float = 0.0
    vector_score: float = 0.0
    rerank_score: float = 0.0
    tags: list[str] = None


def _rrf_score(rank: int, k: int = 60) -> float:
    return 1.0 / (k + rank)


def _normalize_scores(scores: list[float]) -> list[float]:
    if not scores:
        return []
    mx = max(scores)
    if mx <= 0:
        return [0.0 for _ in scores]
    return [s / mx for s in scores]


async def hybrid_search(
    db: AsyncSession,
    workspace_id: UUID,
    query: str,
    mode: str = "hybrid",  # keyword | semantic | hybrid
    top_k: int = 8,
    collection_id: Optional[UUID] = None,
    document_id: Optional[UUID] = None,
    tags: Optional[list[str]] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    keyword_weight: float = 0.45,
    vector_weight: float = 0.55,
    use_rerank: bool = True,
) -> tuple[list[RetrievedChunk], float]:
    """Run workspace-isolated retrieval and return (results, latency_ms)."""
    t0 = time.perf_counter()
    query = query.strip()
    if not query:
        return [], 0.0

    stmt = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.workspace_id == workspace_id,
            Document.workspace_id == workspace_id,
            Document.status == DocumentStatus.COMPLETED,
            Document.deleted_at.is_(None),
        )
    )

    if document_id:
        stmt = stmt.where(Document.id == document_id)
    if collection_id:
        sub = select(CollectionDocument.document_id).where(CollectionDocument.collection_id == collection_id)
        stmt = stmt.where(Document.id.in_(sub))
    if date_from:
        stmt = stmt.where(Document.created_at >= date_from)
    if date_to:
        stmt = stmt.where(Document.created_at <= date_to)

    rows = (await db.execute(stmt)).all()

    # Tag filtering in Python for SQLite/Postgres portability
    if tags:
        wanted = {t.lower() for t in tags}
        rows = [
            (c, d) for c, d in rows
            if wanted & {str(t).lower() for t in (d.tags or [])}
        ]

    if not rows:
        return [], round((time.perf_counter() - t0) * 1000, 2)

    query_tokens = tokenize(query)
    corpus_tokens = [tokenize(c.content) for c, _ in rows]

    # BM25 keyword scores (using positive-IDF floor so small 1-2 chunk corpora still score exact matches)
    bm25_raw: list[float] = [0.0] * len(rows)
    if mode in ("keyword", "hybrid") and query_tokens:
        safe_corpus = [toks if toks else ["__empty__"] for toks in corpus_tokens]
        bm25 = BM25Okapi(safe_corpus)
        raw_scores = [float(s) for s in bm25.get_scores(query_tokens)]
        if max(raw_scores, default=0.0) <= 0.0:
            q_set = set(query_tokens)
            raw_scores = [
                sum(1.0 for t in toks if t in q_set) / max(len(toks), 1)
                for toks in corpus_tokens
            ]
        bm25_raw = raw_scores
    bm25_norm = _normalize_scores(bm25_raw)

    # Vector semantic scores
    vec_raw: list[float] = [0.0] * len(rows)
    if mode in ("semantic", "hybrid"):
        embedder = get_embedding_provider()
        q_vec = await embedder.embed_query(query)
        vec_raw = [
            max(0.0, cosine_similarity(q_vec, c.embedding or []))
            for c, _ in rows
        ]
    vec_norm = _normalize_scores(vec_raw)

    # Fusion (Reciprocal Rank Fusion + normalized score blend)
    bm25_ranks = {
        idx: rank for rank, idx in enumerate(sorted(range(len(rows)), key=lambda i: bm25_raw[i], reverse=True), start=1)
    }
    vec_ranks = {
        idx: rank for rank, idx in enumerate(sorted(range(len(rows)), key=lambda i: vec_raw[i], reverse=True), start=1)
    }

    fused: list[RetrievedChunk] = []
    q_token_set = set(query_tokens)
    q_lower = query.lower()

    for i, (chunk, doc) in enumerate(rows):
        if mode == "keyword":
            score = bm25_norm[i]
        elif mode == "semantic":
            score = vec_norm[i]
        else:
            rrf = keyword_weight * _rrf_score(bm25_ranks[i]) + vector_weight * _rrf_score(vec_ranks[i])
            blend = keyword_weight * bm25_norm[i] + vector_weight * vec_norm[i]
            score = 0.5 * (rrf * 60.0) + 0.5 * blend

        rerank_score = score
        if use_rerank and q_token_set:
            c_tokens = set(corpus_tokens[i])
            coverage = len(q_token_set & c_tokens) / max(len(q_token_set), 1)
            phrase_bonus = 0.25 if q_lower in chunk.content.lower() else 0.0
            rerank_score = score * 0.65 + coverage * 0.35 + phrase_bonus

        fused.append(
            RetrievedChunk(
                chunk_id=str(chunk.id),
                document_id=str(doc.id),
                document_title=doc.title or doc.original_filename,
                original_filename=doc.original_filename,
                content=chunk.content,
                page_numbers=list(chunk.page_numbers or []),
                section_title=chunk.section_title,
                chunk_index=chunk.chunk_index,
                score=round(float(rerank_score if use_rerank else score), 4),
                bm25_score=round(float(bm25_norm[i]), 4),
                vector_score=round(float(vec_norm[i]), 4),
                rerank_score=round(float(rerank_score), 4),
                tags=list(doc.tags or []),
            )
        )

    fused.sort(key=lambda r: r.score, reverse=True)
    # In strict keyword mode drop zero-scoring misses
    if mode == "keyword":
        fused = [r for r in fused if r.bm25_score > 0]

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    return fused[:top_k], latency_ms
