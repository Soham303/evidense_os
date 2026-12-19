from sqlalchemy import Column, String, DateTime, Boolean, Enum as SQLEnum, Text, ForeignKey, Index, UniqueConstraint, Integer, BigInteger, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from typing import Optional, List

from app.db.session import Base
from app.models.user import UserRole
from app.models.workspace import WorkspaceRole


class Message(Base):
    """Messages within a conversation (for the research assistant)."""
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    
    # Source citations
    source_citations = Column(JSONB, default=list, nullable=False)  # List of {document_id, chunk_id, page_numbers, excerpt}
    page_references = Column(ARRAY(Integer), default=list, nullable=False)  # Page numbers referenced
    
    # Metadata
    model = Column(String(255), nullable=True)
    tokens_used = Column(Integer, default=0, nullable=False)
    execution_time_ms = Column(Integer, nullable=True)
    parent_message_id = Column(UUID(as_uuid=True), ForeignKey("messages.id", ondelete="SET NULL"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")
    parent = relationship("Message", remote_side=[id])

    __table_args__ = (
        Index("ix_messages_conversation_created", "conversation_id", "created_at"),
        Index("ix_messages_parent_created", "parent_message_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Message(id={self.id}, conversation={self.conversation_id}, role={self.role})>"


class Entity(Base):
    """Extracted entities for the knowledge graph."""
    __tablename__ = "entities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Entity info
    name = Column(String(255), nullable=False)
    entity_type = Column(String(100), nullable=True)  # person, organization, concept, technology, etc.
    description = Column(Text, nullable=True)
    
    # Canonical info
    canonical_name = Column(String(255), nullable=True)
    wikipedia_id = Column(String(50), nullable=True)
    wikipedia_url = Column(String(500), nullable=True)
    
    # Stats
    mention_count = Column(Integer, default=0, nullable=False)
    prominence_score = Column(Float, default=0.0, nullable=False)  # How important this entity is
    
    # Timestamps
    first_seen = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    workspace = relationship("Workspace", back_populates="entities")
    document = relationship("Document", back_populates="entities")
    relationships = relationship("EntityRelationship", back_populates="source_entity", foreign_keys="EntityRelationship.source_entity_id")

    __table_args__ = (
        Index("ix_entities_workspace_name", "workspace_id", "name"),
        Index("ix_entities_type_workspace", "entity_type", "workspace_id"),
        Index("ix_entities_canonical_name", "canonical_name"),
        Index("ix_entities_mention_count", "mention_count"),
    )

    def __repr__(self) -> str:
        return f"<Entity(id={self.id}, name={self.name}, type={self.entity_type})>"


class EntityRelationship(Base):
    """Relationships between entities in the knowledge graph."""
    __tablename__ = "entity_relationships"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_entity_id = Column(UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True)
    target_entity_id = Column(UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Relationship info
    relationship_type = Column(String(100), nullable=False)  # works_for, developed_by, related_to, etc.
    description = Column(Text, nullable=True)
    
    # Source info
    source_document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    source_chunk_id = Column(UUID(as_uuid=True), ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True)
    
    # Confidence
    confidence = Column(Float, default=1.0, nullable=False)  # 0.0 to 1.0
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    source_entity = relationship("Entity", foreign_keys=[source_entity_id], back_populates="relationships")
    target_entity = relationship("Entity", foreign_keys=[target_entity_id])

    __table_args__ = (
        UniqueConstraint("source_entity_id", "target_entity_id", "relationship_type", name="uq_entity_relationship"),
        Index("ix_entity_relationships_source", "source_entity_id"),
        Index("ix_entity_relationships_target", "target_entity_id"),
        Index("ix_entity_relationships_workspace", "workspace_id"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_entity_relationships_confidence_range"),
    )

    def __repr__(self) -> str:
        return f"<EntityRelationship(source={self.source_entity_id}, target={self.target_entity_id}, type={self.relationship_type})>"


class Notification(Base):
    """User notifications."""
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Notification info
    type = Column(String(50), nullable=False)  # document_processing_complete, workspace_invitation, etc.
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    
    # Action
    action_url = Column(String(500), nullable=True)  # Link to take action
    action_label = Column(String(100), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    data = Column(JSONB, default=dict, nullable=False)  # Additional context
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_notifications_user_unread", "user_id", "is_read"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
        Index("ix_notifications_workspace_created", "workspace_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Notification(id={self.id}, user={self.user_id}, type={self.type}, read={self.is_read})>"


class EvaluationDataset(Base):
    """Evaluation datasets for the AI evaluation laboratory."""
    __tablename__ = "evaluation_datasets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Dataset info
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    version = Column(String(50), default="1.0.0", nullable=False)
    task_type = Column(String(50), default="qa", nullable=False)  # qa, retrieval, generation
    
    # Content
    questions = Column(JSONB, default=list, nullable=False)  # Question-answer pairs
    expected_source_count = Column(Integer, default=0, nullable=False)
    metadata = Column(JSONB, default=dict, nullable=False)
    
    # Stats
    question_count = Column(Integer, default=0, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Relationships
    workspace = relationship("Workspace", back_populates="evaluation_datasets")
    creator = relationship("User", foreign_keys=[created_by_id])
    evaluation_runs = relationship("EvaluationRun", back_populates="dataset", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_evaluation_datasets_workspace_deleted", "workspace_id", "deleted_at"),
        Index("ix_evaluation_datasets_task_type", "task_type"),
    )

    def __repr__(self) -> str:
        return f"<EvaluationDataset(id={self.id}, name={self.name}, task_type={self.task_type})>"


class EvaluationQuestion(Base):
    """Individual evaluation questions within a dataset."""
    __tablename__ = "evaluation_questions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("evaluation_datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Question content
    question = Column(Text, nullable=False)
    expected_answer = Column(Text, nullable=False)
    
    # Source requirements
    expected_source_document_ids = Column(JSONB, default=list, nullable=False)
    expected_source_chunk_ids = Column(JSONB, default=list, nullable=False)
    
    # Evaluation criteria
    rubric = Column(JSONB, default=dict, nullable=False)  # Scoring criteria
    category = Column(String(100), nullable=True)  # Topic/category tag
    difficulty = Column(String(20), default="medium", nullable=False)  # easy, medium, hard
    
    # Stats
    relevance_score = Column(Float, nullable=True)  # Score from evaluation runs
    faithfulness_score = Column(Float, nullable=True)
    citation_precision = Column(Float, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_evaluation_questions_dataset_created", "dataset_id", "created_at"),
        Index("ix_evaluation_questions_category", "category"),
    )

    def __repr__(self) -> str:
        return f"<EvaluationQuestion(id={self.id}, dataset={self.dataset_id[:8]}..., category={self.category})>"


class EvaluationRun(Base):
    """Individual evaluation runs/experiments."""
    __tablename__ = "evaluation_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id = Column(UUID(as_uuid=True), ForeignKey("evaluation_datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    initiated_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Run config
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    retrieval_config = Column(JSONB, default=dict, nullable=False)  # Search config
    generation_config = Column(JSONB, default=dict, nullable=False)  # LLM generation config
    model_used = Column(String(255), nullable=False)
    
    # Results
    status = Column(String(50), default="pending", nullable=False)  # pending, running, completed, failed
    total_questions = Column(Integer, default=0, nullable=False)
    completed_questions = Column(Integer, default=0, nullable=False)
    
    # Metrics (aggregated)
    precision_at_k = Column(Float, default=None, nullable=True)
    recall_at_k = Column(Float, default=None, nullable=True)
    mrr = Column(Float, default=None, nullable=True)
    ndcg = Column(Float, default=None, nullable=True)
    answer_relevance = Column(Float, default=None, nullable=True)
    faithfulness = Column(Float, default=None, nullable=True)
    citation_precision = Column(Float, default=None, nullable=True)
    latency_ms = Column(Integer, default=0, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Results data
    results_json = Column(JSONB, default=dict, nullable=False)  # Per-question results
    
    # Timestamps
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    dataset = relationship("EvaluationDataset", back_populates="evaluation_runs")
    initiator = relationship("User", foreign_keys=[initiated_by_id])

    __table_args__ = (
        Index("ix_evaluation_runs_dataset_status", "dataset_id", "status"),
        Index("ix_evaluation_runs_initiated_by", "initiated_by_id"),
        Index("ix_evaluation_runs_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<EvaluationRun(id={self.id}, dataset={self.dataset_id[:8]}..., model={self.model_used})>"