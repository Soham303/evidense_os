from sqlalchemy import Column, String, DateTime, Boolean, Enum as SQLEnum, Text, ForeignKey, Index, UniqueConstraint, Integer, BigInteger, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum
from datetime import datetime
from typing import Optional, List

from app.db.session import Base
from pgvector.sqlalchemy import Vector


class ChunkingStrategy(str, enum.Enum):
    """Document chunking strategies."""
    FIXED = "fixed"
    RECURSIVE = "recursive"
    PARAGRAPH = "paragraph"
    SEMANTIC = "semantic"


class DocumentChunk(Base):
    """Document chunks for vector search and retrieval."""
    __tablename__ = "document_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Chunk content
    content = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)  # SHA-256 for deduplication
    token_count = Column(Integer, default=0, nullable=False)
    character_count = Column(Integer, default=0, nullable=False)
    
    # Position in document
    chunk_index = Column(Integer, nullable=False)  # Order within document
    start_char = Column(Integer, nullable=True)
    end_char = Column(Integer, nullable=True)
    
    # Page references (for PDFs)
    start_page = Column(Integer, nullable=True)
    end_page = Column(Integer, nullable=True)
    page_numbers = Column(ARRAY(Integer), default=list, nullable=False)
    
    # Section/hierarchy info
    section_title = Column(String(500), nullable=True)
    section_path = Column(ARRAY(String), default=list, nullable=False)  # Hierarchical path
    heading_level = Column(Integer, nullable=True)
    
    # Chunking metadata
    chunking_strategy = Column(SQLEnum(ChunkingStrategy), default=ChunkingStrategy.RECURSIVE, nullable=False)
    chunk_size = Column(Integer, default=1000, nullable=False)
    chunk_overlap = Column(Integer, default=200, nullable=False)
    
    # Embedding
    embedding_model = Column(String(255), default="sentence-transformers/all-MiniLM-L6-v2", nullable=False)
    embedding = Column(Vector(384), nullable=True)  # pgvector column
    embedding_created_at = Column(DateTime(timezone=True), nullable=True)
    
    # BM25/Keyword search
    keywords = Column(ARRAY(String), default=list, nullable=False)  # Extracted keywords
    
    # Metadata
    extra_metadata = Column(JSONB, default=dict, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    document = relationship("Document", back_populates="chunks")

    __table_args__ = (
        Index("ix_document_chunks_document_index", "document_id", "chunk_index"),
        Index("ix_document_chunks_workspace_doc", "workspace_id", "document_id"),
        # Vector index for similarity search (HNSW)
        # Created via migration: CREATE INDEX ON document_chunks USING hnsw (embedding vector_cosine_ops);
        Index("ix_document_chunks_embedding_model", "embedding_model"),
        CheckConstraint("token_count >= 0", name="ck_chunks_token_count_nonneg"),
        CheckConstraint("chunk_index >= 0", name="ck_chunks_index_nonneg"),
    )

    def __repr__(self) -> str:
        return f"<DocumentChunk(id={self.id}, doc={self.document_id}, idx={self.chunk_index})>"


class ChunkEmbedding(Base):
    """Separate table for embeddings if needed for versioning or multiple models."""
    __tablename__ = "chunk_embeddings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chunk_id = Column(UUID(as_uuid=True), ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Embedding info
    model = Column(String(255), nullable=False)
    dimension = Column(Integer, nullable=False)
    embedding = Column(Vector(384), nullable=False)  # Dimension matches model
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("chunk_id", "model", name="uq_chunk_embedding_model"),
        Index("ix_chunk_embeddings_workspace_model", "workspace_id", "model"),
    )

    def __repr__(self) -> str:
        return f"<ChunkEmbedding(chunk={self.chunk_id}, model={self.model})>"