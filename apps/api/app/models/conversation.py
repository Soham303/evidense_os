import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base
from app.db.types import GUID, JSONType


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id = Column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    collection_id = Column(GUID(), ForeignKey("collections.id", ondelete="SET NULL"), nullable=True)
    document_id = Column(GUID(), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)

    title = Column(String(255), nullable=False, default="New Research Thread")
    scope = Column(String(30), nullable=False, default="workspace")  # workspace, collection, document
    is_shared = Column(Boolean, default=False, nullable=False)
    model = Column(String(255), default="local-extractive", nullable=False)
    message_count = Column(Integer, default=0, nullable=False)
    last_activity_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace = relationship("Workspace", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "messages"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(GUID(), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    grounded = Column(Boolean, default=True, nullable=False)
    insufficient_evidence = Column(Boolean, default=False, nullable=False)
    model = Column(String(255), nullable=True)
    latency_ms = Column(Integer, nullable=True)
    retrieval_metadata = Column(JSONType(), default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    conversation = relationship("Conversation", back_populates="messages")
    citations = relationship("Citation", back_populates="message", cascade="all, delete-orphan")


class Citation(Base):
    __tablename__ = "citations"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    message_id = Column(GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(GUID(), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    chunk_id = Column(GUID(), ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True)
    citation_index = Column(Integer, nullable=False)
    document_title = Column(String(500), nullable=False)
    page_numbers = Column(JSONType(), default=list, nullable=False)
    excerpt = Column(Text, nullable=False)
    relevance_score = Column(Float, default=0.0, nullable=False)
    verified = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    message = relationship("Message", back_populates="citations")


class Entity(Base):
    __tablename__ = "entities"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    canonical_name = Column(String(255), nullable=False, index=True)
    entity_type = Column(String(50), nullable=False, default="concept")  # person, organization, concept, technology, topic
    description = Column(Text, nullable=True)
    mention_count = Column(Integer, default=1, nullable=False)
    prominence_score = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace = relationship("Workspace", back_populates="entities")
    document_links = relationship("DocumentEntity", back_populates="entity", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("workspace_id", "canonical_name", "entity_type", name="uq_entity_workspace_canonical_type"),
        Index("ix_entities_workspace_type", "workspace_id", "entity_type"),
    )


class DocumentEntity(Base):
    __tablename__ = "document_entities"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    document_id = Column(GUID(), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_id = Column(GUID(), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True)
    mention_count = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    document = relationship("Document", back_populates="entity_links")
    entity = relationship("Entity", back_populates="document_links")

    __table_args__ = (UniqueConstraint("document_id", "entity_id", name="uq_document_entity"),)


class EntityRelationship(Base):
    __tablename__ = "entity_relationships"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    source_entity_id = Column(GUID(), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True)
    target_entity_id = Column(GUID(), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type = Column(String(100), nullable=False, default="co_occurs_with")
    weight = Column(Float, default=1.0, nullable=False)
    confidence = Column(Float, default=0.8, nullable=False)
    source_document_id = Column(GUID(), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    evidence_excerpt = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("workspace_id", "source_entity_id", "target_entity_id", "relationship_type", name="uq_entity_rel"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_rel_confidence"),
    )
