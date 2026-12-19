from sqlalchemy import Column, String, DateTime, Boolean, Enum as SQLEnum, Text, ForeignKey, Index, UniqueConstraint, Integer, BigInteger
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum
from datetime import datetime
from typing import Optional, List

from app.db.session import Base


class Collection(Base):
    """Collections for organizing documents."""
    __tablename__ = "collections"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Collection info
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    color = Column(String(7), default="#6366f1", nullable=False)  # Hex color
    icon = Column(String(50), nullable=True)  # Lucide icon name
    
    # Settings
    is_public = Column(Boolean, default=False, nullable=False)  # Visible to all workspace members
    is_system = Column(Boolean, default=False, nullable=False)  # System-created collections
    
    # Stats
    document_count = Column(Integer, default=0, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Relationships
    workspace = relationship("Workspace", back_populates="collections")
    creator = relationship("User", foreign_keys=[created_by_id])
    documents = relationship("CollectionDocument", back_populates="collection", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_collections_workspace_public", "workspace_id", "is_public"),
        Index("ix_collections_workspace_created", "workspace_id", "created_at"),
        Index("ix_collections_deleted_at", "deleted_at"),
        UniqueConstraint("workspace_id", "name", name="uq_collection_workspace_name"),
    )

    def __repr__(self) -> str:
        return f"<Collection(id={self.id}, name={self.name}, workspace={self.workspace_id})>"


class CollectionDocument(Base):
    """Many-to-many relationship between collections and documents."""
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
        Index("ix_collection_documents_document_created", "document_id", "created_at"),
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
    color = Column(String(7), default="#64748b", nullable=False)  # Hex color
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