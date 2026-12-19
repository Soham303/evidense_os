from sqlalchemy import Column, String, DateTime, Boolean, Enum as SQLEnum, Text, ForeignKey, Index, UniqueConstraint, Integer, BigInteger
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum
from datetime import datetime
from typing import Optional, List

from app.db.session import Base


class WorkspaceRole(str, enum.Enum):
    """Workspace member roles with hierarchical permissions."""
    OWNER = "owner"
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class WorkspaceStatus(str, enum.Enum):
    """Workspace status."""
    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"


class Workspace(Base):
    """Workspace model for multi-tenant isolation."""
    __tablename__ = "workspaces"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    avatar_url = Column(String(500), nullable=True)
    status = Column(SQLEnum(WorkspaceStatus), default=WorkspaceStatus.ACTIVE, nullable=False)
    
    # Owner
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    # Settings
    settings = Column(JSONB, default=dict, nullable=False)  # Workspace-level settings
    default_chunk_size = Column(Integer, default=1000, nullable=False)
    default_chunk_overlap = Column(Integer, default=200, nullable=False)
    default_embedding_model = Column(String(255), default="sentence-transformers/all-MiniLM-L6-v2", nullable=False)
    
    # Limits
    max_documents = Column(Integer, default=10000, nullable=False)
    max_storage_bytes = Column(BigInteger, default=10 * 1024 * 1024 * 1024, nullable=False)  # 10GB
    max_members = Column(Integer, default=50, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Relationships
    owner = relationship("User", back_populates="owned_workspaces", foreign_keys=[owner_id])
    members = relationship("WorkspaceMember", back_populates="workspace", cascade="all, delete-orphan")
    invitations = relationship("WorkspaceInvitation", back_populates="workspace", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="workspace", cascade="all, delete-orphan")
    collections = relationship("Collection", back_populates="workspace", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="workspace", cascade="all, delete-orphan")
    entities = relationship("Entity", back_populates="workspace", cascade="all, delete-orphan")
    evaluation_datasets = relationship("EvaluationDataset", back_populates="workspace", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="workspace", foreign_keys="AuditLog.workspace_id")

    __table_args__ = (
        Index("ix_workspaces_owner_status", "owner_id", "status"),
        Index("ix_workspaces_deleted_at", "deleted_at"),
        UniqueConstraint("slug", name="uq_workspaces_slug"),
    )

    def __repr__(self) -> str:
        return f"<Workspace(id={self.id}, name={self.name}, slug={self.slug})>"


class WorkspaceMember(Base):
    """Workspace membership with role-based access control."""
    __tablename__ = "workspace_members"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(SQLEnum(WorkspaceRole), default=WorkspaceRole.VIEWER, nullable=False)
    joined_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    invited_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="workspace_memberships", foreign_keys=[user_id])
    invited_by = relationship("User", foreign_keys=[invited_by_id])

    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
        Index("ix_workspace_members_workspace_role", "workspace_id", "role"),
        Index("ix_workspace_members_user_role", "user_id", "role"),
    )

    def __repr__(self) -> str:
        return f"<WorkspaceMember(workspace={self.workspace_id}, user={self.user_id}, role={self.role})>"


class WorkspaceInvitation(Base):
    """Workspace invitations for new members."""
    __tablename__ = "workspace_invitations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    email = Column(String(255), nullable=False, index=True)
    role = Column(SQLEnum(WorkspaceRole), default=WorkspaceRole.VIEWER, nullable=False)
    token = Column(String(255), nullable=False, unique=True, index=True)
    invited_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    workspace = relationship("Workspace", back_populates="invitations")
    invited_by = relationship("User", foreign_keys=[invited_by_id])

    __table_args__ = (
        UniqueConstraint("workspace_id", "email", name="uq_workspace_invitation_email"),
        Index("ix_workspace_invitations_token_expires", "token", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<WorkspaceInvitation(workspace={self.workspace_id}, email={self.email}, role={self.role})>"