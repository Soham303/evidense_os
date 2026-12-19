from sqlalchemy import Column, String, DateTime, Boolean, Enum as SQLEnum, Text, ForeignKey, Index, UniqueConstraint, Integer, BigInteger, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum
from datetime import datetime
from typing import Optional, List

from app.db.session import Base


class DocumentStatus(str, enum.Enum):
    """Document processing status."""
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    VALIDATING = "validating"
    EXTRACTING = "extracting"
    CHUNKING = "chunking"
    EMBEDDING = "embedding"
    INDEXING = "indexing"
    COMPLETED = "completed"
    FAILED = "failed"
    DELETED = "deleted"


class DocumentType(str, enum.Enum):
    """Supported document types."""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    MARKDOWN = "markdown"
    HTML = "html"


class Document(Base):
    """Document model for uploaded files."""
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # File info
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_extension = Column(String(20), nullable=False)
    mime_type = Column(String(100), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    file_hash = Column(String(64), nullable=False, index=True)  # SHA-256 for deduplication
    storage_path = Column(String(500), nullable=False)  # Path in object storage
    
    # Document metadata
    title = Column(String(500), nullable=True)
    author = Column(String(255), nullable=True)
    subject = Column(String(500), nullable=True)
    creator_tool = Column(String(255), nullable=True)
    producer = Column(String(255), nullable=True)
    creation_date = Column(DateTime(timezone=True), nullable=True)
    modification_date = Column(DateTime(timezone=True), nullable=True)
    page_count = Column(Integer, default=0, nullable=False)
    word_count = Column(Integer, default=0, nullable=False)
    character_count = Column(Integer, default=0, nullable=False)
    language = Column(String(10), nullable=True)  # ISO 639-1 code
    
    # Processing
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.UPLOADING, nullable=False, index=True)
    document_type = Column(SQLEnum(DocumentType), nullable=False)
    error_message = Column(Text, nullable=True)
    processing_started_at = Column(DateTime(timezone=True), nullable=True)
    processing_completed_at = Column(DateTime(timezone=True), nullable=True)
    processing_duration_ms = Column(Integer, nullable=True)
    
    # Chunking config used
    chunk_size = Column(Integer, default=1000, nullable=False)
    chunk_overlap = Column(Integer, default=200, nullable=False)
    chunking_strategy = Column(String(50), default="recursive", nullable=False)
    embedding_model = Column(String(255), default="sentence-transformers/all-MiniLM-L6-v2", nullable=False)
    
    # Stats
    chunk_count = Column(Integer, default=0, nullable=False)
    vector_count = Column(Integer, default=0, nullable=False)
    entity_count = Column(Integer, default=0, nullable=False)
    
    # Organization
    tags = Column(ARRAY(String), default=list, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Relationships
    workspace = relationship("Workspace", back_populates="documents")
    uploader = relationship("User", back_populates="documents", foreign_keys=[uploaded_by_id])
    versions = relationship("DocumentVersion", back_populates="document", cascade="all, delete-orphan")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    collection_links = relationship("CollectionDocument", back_populates="document", cascade="all, delete-orphan")
    entities = relationship("DocumentEntity", back_populates="document", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="document", foreign_keys="Conversation.document_id")

    __table_args__ = (
        Index("ix_documents_workspace_status", "workspace_id", "status"),
        Index("ix_documents_workspace_type", "workspace_id", "document_type"),
        Index("ix_documents_workspace_created", "workspace_id", "created_at"),
        Index("ix_documents_file_hash", "file_hash"),
        Index("ix_documents_deleted_at", "deleted_at"),
        CheckConstraint("file_size > 0", name="ck_documents_file_size_positive"),
        CheckConstraint("page_count >= 0", name="ck_documents_page_count_nonneg"),
    )

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, filename={self.filename}, status={self.status})>"


class DocumentVersion(Base):
    """Document version history."""
    __tablename__ = "document_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False)
    
    # File info
    filename = Column(String(255), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    file_hash = Column(String(64), nullable=False)
    storage_path = Column(String(500), nullable=False)
    
    # Metadata at this version
    page_count = Column(Integer, default=0, nullable=False)
    word_count = Column(Integer, default=0, nullable=False)
    chunk_count = Column(Integer, default=0, nullable=False)
    
    # Change info
    change_summary = Column(Text, nullable=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    document = relationship("Document", back_populates="versions")
    creator = relationship("User", foreign_keys=[created_by_id])

    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_document_version"),
        Index("ix_document_versions_document_created", "document_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<DocumentVersion(document={self.document_id}, v{self.version_number})>"


class ProcessingJob(Base):
    """Background processing job tracking."""
    __tablename__ = "processing_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Job info
    job_type = Column(String(50), nullable=False)  # extraction, chunking, embedding, indexing, graph_extraction
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.UPLOADING, nullable=False, index=True)
    celery_task_id = Column(String(100), nullable=True, index=True)
    
    # Progress
    progress = Column(Integer, default=0, nullable=False)  # 0-100
    current_step = Column(String(100), nullable=True)
    total_steps = Column(Integer, default=1, nullable=False)
    
    # Error handling
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    
    # Timing
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_processing_jobs_document_status", "document_id", "status"),
        Index("ix_processing_jobs_workspace_status", "workspace_id", "status"),
        Index("ix_processing_jobs_celery_task", "celery_task_id"),
    )

    def __repr__(self) -> str:
        return f"<ProcessingJob(id={self.id}, document={self.document_id}, type={self.job_type}, status={self.status})>"