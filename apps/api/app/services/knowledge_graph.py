"""Knowledge graph extraction, deduplication, and NetworkX prominence scoring."""

import re
from collections import Counter
from itertools import combinations
from typing import Optional
from uuid import UUID

import networkx as nx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentEntity, Entity, EntityRelationship

KNOWN_TECHNOLOGIES = {
    "python", "typescript", "javascript", "fastapi", "nextjs", "next.js", "react",
    "postgresql", "postgres", "pgvector", "redis", "celery", "docker", "kubernetes",
    "networkx", "pytorch", "tensorflow", "ollama", "transformer", "transformers",
    "rag", "bm25", "embeddings", "llm", "llms", "nlp", "sql", "graphql", "rest",
    "tailwind", "tailwindcss", "sqlalchemy", "alembic", "vitest", "pytest", "playwright",
}

ORG_SUFFIXES = ("inc", "corp", "corporation", "ltd", "llc", "labs", "laboratory", "university", "institute", "foundation", "group", "systems", "technologies")

IGNORED_PROPER = {
    "the", "this", "that", "these", "those", "however", "therefore", "furthermore",
    "moreover", "additionally", "meanwhile", "consequently", "example", "figure",
    "table", "section", "chapter", "abstract", "introduction", "conclusion",
    "references", "overview", "summary", "note", "notes", "important", "warning",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
}


def _classify_entity(phrase: str) -> str:
    low = phrase.lower()
    if low in KNOWN_TECHNOLOGIES or any(t in low.split() for t in ("api", "sdk", "gpu", "cpu", "vector", "neural", "model")):
        return "technology"
    if any(low.endswith(f" {sfx}") for sfx in ORG_SUFFIXES):
        return "organization"
    words = phrase.split()
    if len(words) == 2 and all(w[0].isupper() and w[1:].islower() for w in words if len(w) > 1):
        if low in {"machine learning", "deep learning", "knowledge graph", "hybrid search", "information retrieval", "natural language"}:
            return "topic"
        return "person"
    if len(words) >= 2:
        return "concept"
    return "topic"


def extract_entities(text: str, max_entities: int = 30) -> list[tuple[str, str, int]]:
    """Return list of (name, entity_type, mention_count) extracted deterministically."""
    if not text:
        return []

    counts: Counter[str] = Counter()
    display_map: dict[str, str] = {}

    # Multi-word capitalized phrases (e.g. "Knowledge Graph", "Stanford University", "John Smith")
    for match in re.finditer(r"\b([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+){1,2})\b", text):
        phrase = match.group(1).strip()
        first = phrase.split()[0].lower()
        if first in IGNORED_PROPER or len(phrase) < 4:
            continue
        key = phrase.lower()
        counts[key] += 1
        display_map.setdefault(key, phrase)

    # Known technologies & acronyms
    for match in re.finditer(r"\b([A-Za-z][A-Za-z0-9.+-]{1,20})\b", text):
        tok = match.group(1)
        low = tok.lower()
        if low in KNOWN_TECHNOLOGIES:
            counts[low] += 1
            display_map.setdefault(low, tok.upper() if len(tok) <= 4 else tok)

    results: list[tuple[str, str, int]] = []
    for key, cnt in counts.most_common(max_entities):
        name = display_map[key]
        etype = _classify_entity(name)
        results.append((name, etype, cnt))
    return results


async def extract_and_store_graph_for_document(
    db: AsyncSession,
    document: Document,
    text: str,
) -> int:
    """Extract entities and co-occurrence relationships, update NetworkX prominence scores."""
    extracted = extract_entities(text, max_entities=25)
    if not extracted:
        return 0

    # Idempotency: clear old links for this document
    await db.execute(delete(DocumentEntity).where(DocumentEntity.document_id == document.id))

    doc_entities: list[Entity] = []
    for name, etype, cnt in extracted:
        canonical = re.sub(r"\s+", " ", name.strip().lower())
        existing = (
            await db.execute(
                select(Entity).where(
                    Entity.workspace_id == document.workspace_id,
                    Entity.canonical_name == canonical,
                    Entity.entity_type == etype,
                )
            )
        ).scalar_one_or_none()

        if existing:
            existing.mention_count = (existing.mention_count or 0) + cnt
            entity = existing
        else:
            entity = Entity(
                workspace_id=document.workspace_id,
                name=name,
                canonical_name=canonical,
                entity_type=etype,
                mention_count=cnt,
            )
            db.add(entity)
            await db.flush()

        db.add(DocumentEntity(document_id=document.id, entity_id=entity.id, mention_count=cnt))
        doc_entities.append(entity)

    # Extract co-occurrence relationships within the same document
    top_entities = doc_entities[:15]
    for e_a, e_b in combinations(top_entities, 2):
        src_id, tgt_id = sorted([e_a.id, e_b.id], key=str)
        existing_rel = (
            await db.execute(
                select(EntityRelationship).where(
                    EntityRelationship.workspace_id == document.workspace_id,
                    EntityRelationship.source_entity_id == src_id,
                    EntityRelationship.target_entity_id == tgt_id,
                    EntityRelationship.relationship_type == "co_occurs_with",
                )
            )
        ).scalar_one_or_none()
        if existing_rel:
            existing_rel.weight = round(float(existing_rel.weight) + 1.0, 2)
            existing_rel.confidence = min(1.0, round(float(existing_rel.confidence) + 0.05, 2))
        else:
            db.add(
                EntityRelationship(
                    workspace_id=document.workspace_id,
                    source_entity_id=src_id,
                    target_entity_id=tgt_id,
                    relationship_type="co_occurs_with",
                    weight=1.0,
                    confidence=0.72,
                    source_document_id=document.id,
                    evidence_excerpt=f"Co-occurred in '{document.title or document.original_filename}'",
                )
            )

    await db.flush()

    # Recompute NetworkX prominence (degree + mention weight)
    all_entities = (
        await db.execute(select(Entity).where(Entity.workspace_id == document.workspace_id))
    ).scalars().all()
    all_rels = (
        await db.execute(select(EntityRelationship).where(EntityRelationship.workspace_id == document.workspace_id))
    ).scalars().all()

    graph = nx.Graph()
    for ent in all_entities:
        graph.add_node(str(ent.id))
    for rel in all_rels:
        graph.add_edge(str(rel.source_entity_id), str(rel.target_entity_id), weight=float(rel.weight))

    if len(graph.nodes) > 0:
        centrality = nx.degree_centrality(graph)
        for ent in all_entities:
            deg_score = centrality.get(str(ent.id), 0.0)
            ent.prominence_score = round(min(1.0, deg_score * 0.7 + min(ent.mention_count / 20.0, 1.0) * 0.3), 4)

    await db.flush()
    return len(doc_entities)


async def get_workspace_graph(
    db: AsyncSession,
    workspace_id: UUID,
    entity_type: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 80,
) -> dict:
    """Return nodes and edges formatted for React Flow visualization."""
    stmt = select(Entity).where(Entity.workspace_id == workspace_id)
    if entity_type and entity_type != "all":
        stmt = stmt.where(Entity.entity_type == entity_type)
    entities = (await db.execute(stmt.order_by(Entity.prominence_score.desc(), Entity.mention_count.desc()).limit(limit))).scalars().all()

    if query:
        q = query.strip().lower()
        entities = [e for e in entities if q in e.name.lower() or q in e.entity_type.lower()]

    entity_ids = {e.id for e in entities}

    doc_links = (
        await db.execute(
            select(DocumentEntity, Document)
            .join(Document, Document.id == DocumentEntity.document_id)
            .where(DocumentEntity.entity_id.in_(entity_ids))
        )
    ).all() if entity_ids else []

    docs_by_entity: dict[str, list[dict]] = {}
    for link, doc in doc_links:
        docs_by_entity.setdefault(str(link.entity_id), []).append({
            "id": str(doc.id),
            "title": doc.title or doc.original_filename,
            "mentions": link.mention_count,
        })

    rels = (
        await db.execute(
            select(EntityRelationship).where(
                EntityRelationship.workspace_id == workspace_id,
                EntityRelationship.source_entity_id.in_(entity_ids),
                EntityRelationship.target_entity_id.in_(entity_ids),
            )
        )
    ).scalars().all() if entity_ids else []

    nodes = [
        {
            "id": str(e.id),
            "name": e.name,
            "type": e.entity_type,
            "mention_count": e.mention_count,
            "prominence_score": round(float(e.prominence_score or 0.0), 4),
            "documents": docs_by_entity.get(str(e.id), []),
        }
        for e in entities
    ]

    edges = [
        {
            "id": str(r.id),
            "source": str(r.source_entity_id),
            "target": str(r.target_entity_id),
            "type": r.relationship_type,
            "weight": float(r.weight),
            "confidence": round(float(r.confidence), 2),
            "evidence_excerpt": r.evidence_excerpt,
        }
        for r in rels
    ]

    type_counts: Counter[str] = Counter(n["type"] for n in nodes)

    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "types": dict(type_counts),
        },
    }
