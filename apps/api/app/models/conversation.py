from sqlalchemy import Column, String, DateTime, Boolean, Enum as SQLEnum, Text, ForeignKey, Index, UniqueConstraint, Integer, BigInteger
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum
from datetime import datetime
from typing import Optional, List

from app.db.session import Base


class CollectionDocument(Base):
    """Many-to-many relationship between documents and collections."""
    __tablename__ = "collection_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_id = Column(UUID(as_uuid=True), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    added_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    collection = relationship("Collection", back_populates="documents")
    document = relationship("Document", back_populates="collection_links")
    added_by = relationship("User", foreign_keys=[added_by_id])

    __table_args__ = (
        UniqueConstraint("collection_id", "document_id", name="uq_collection_document"),
        Index("ix_collection_documents_collection_created", "collection_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<CollectionDocument(collection={self.collection_id}, document={self.document_id})>"


class Tag(Base):
    """Tags for document categorization."""
    __tablename__ = "tags"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Tag info
    name = Column(String(100), nullable=False)
    color = Column(String(7), default="#64748b", nullable=False)
    description = Column(Text, nullable=True)
    
    # Stats
    usage_count = Column(Integer, default=0, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("workspace_id", "name", name="uq_tag_workspace_name"),
        Index("ix_tags_workspace_usage", "workspace_id", "usage_count"),
    )

    def __repr__(self) -> str:
        return f"<Tag(id={self.id}, name={self.name}, workspace={self.workspace_id})>"


class Conversation(Base):
    """Conversations for the research assistant."""
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=True)
    
    # Context
    system_prompt = Column(Text, nullable=True)  # System prompt for the conversation
    temperature = Column(Float, default=0.7, nullable=False)
    max_tokens = Column(Integer, default=4096, nullable=False)
    model = Column(String(255), default="llama3.2:3b", nullable=False)
    
    # Stats
    message_count = Column(Integer, default=0, nullable=False)
    last_activity_at = Column(DateTime(timezone=True), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Relationships
    workspace = relationship("Workspace", back_populates="conversations")
    document = relationship("Document", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_conversations_workspace_deleted", "workspace_id", "deleted_at"),
        Index("ix_conversations_last_activity", "last_activity_at"),
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, workspace={self.workspace_id}, title={self.title})>"