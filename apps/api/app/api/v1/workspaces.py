from datetime import datetime, timedelta, timezone
import re
import secrets
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.core.security import generate_opaque_token
from app.db.session import get_db
from app.models import (
    AuditLog,
    Document,
    User,
    Workspace,
    WorkspaceInvitation,
    WorkspaceMember,
    WorkspaceRole,
)
from app.services.audit import create_notification, log_audit_event

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    default_chunk_size: int = Field(default=1000, ge=120, le=8000)
    default_chunk_overlap: int = Field(default=200, ge=0, le=2000)
    default_chunking_strategy: str = Field(default="recursive")


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    default_chunk_size: Optional[int] = Field(default=None, ge=120, le=8000)
    default_chunk_overlap: Optional[int] = Field(default=None, ge=0, le=2000)
    default_chunking_strategy: Optional[str] = None


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: WorkspaceRole = WorkspaceRole.EDITOR


class UpdateMemberRoleRequest(BaseModel):
    role: WorkspaceRole


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "workspace"
    return f"{base}-{secrets.token_hex(3)}"


def _serialize_workspace(ws: Workspace, role: str, doc_count: int = 0, member_count: int = 1) -> dict:
    return {
        "id": str(ws.id),
        "name": ws.name,
        "slug": ws.slug,
        "description": ws.description,
        "status": ws.status.value,
        "owner_id": str(ws.owner_id),
        "role": role,
        "default_chunk_size": ws.default_chunk_size,
        "default_chunk_overlap": ws.default_chunk_overlap,
        "default_chunking_strategy": ws.default_chunking_strategy,
        "default_embedding_model": ws.default_embedding_model,
        "document_count": doc_count,
        "member_count": member_count,
        "created_at": ws.created_at.isoformat() if ws.created_at else None,
        "updated_at": ws.updated_at.isoformat() if ws.updated_at else None,
    }


@router.get("")
async def list_workspaces(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(Workspace, WorkspaceMember.role)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .where(WorkspaceMember.user_id == current_user.id, Workspace.deleted_at.is_(None))
            .order_by(Workspace.created_at.desc())
        )
    ).all()

    results = []
    for ws, role in rows:
        doc_count = (
            await db.execute(
                select(func.count(Document.id)).where(Document.workspace_id == ws.id, Document.deleted_at.is_(None))
            )
        ).scalar() or 0
        member_count = (
            await db.execute(select(func.count(WorkspaceMember.id)).where(WorkspaceMember.workspace_id == ws.id))
        ).scalar() or 1
        results.append(_serialize_workspace(ws, role.value, doc_count, member_count))
    return results


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws = Workspace(
        name=payload.name.strip(),
        slug=_slugify(payload.name),
        description=payload.description,
        owner_id=current_user.id,
        default_chunk_size=payload.default_chunk_size,
        default_chunk_overlap=payload.default_chunk_overlap,
        default_chunking_strategy=payload.default_chunking_strategy,
    )
    db.add(ws)
    await db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=current_user.id, role=WorkspaceRole.OWNER))
    await log_audit_event(db, action="workspace.create", resource_type="workspace", user_id=current_user.id, workspace_id=ws.id, resource_id=str(ws.id))
    return _serialize_workspace(ws, WorkspaceRole.OWNER.value, 0, 1)


@router.get("/{workspace_id}")
async def get_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws, member = await require_workspace_member(db, workspace_id, current_user)
    doc_count = (
        await db.execute(select(func.count(Document.id)).where(Document.workspace_id == ws.id, Document.deleted_at.is_(None)))
    ).scalar() or 0
    member_count = (
        await db.execute(select(func.count(WorkspaceMember.id)).where(WorkspaceMember.workspace_id == ws.id))
    ).scalar() or 1
    return _serialize_workspace(ws, member.role.value, doc_count, member_count)


@router.patch("/{workspace_id}")
async def update_workspace(
    workspace_id: UUID,
    payload: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws, member = await require_workspace_member(db, workspace_id, current_user, WorkspaceRole.ADMIN)
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.description is not None:
        ws.description = payload.description
    if payload.default_chunk_size is not None:
        ws.default_chunk_size = payload.default_chunk_size
    if payload.default_chunk_overlap is not None:
        ws.default_chunk_overlap = payload.default_chunk_overlap
    if payload.default_chunking_strategy is not None:
        ws.default_chunking_strategy = payload.default_chunking_strategy
    await log_audit_event(db, action="workspace.update", resource_type="workspace", user_id=current_user.id, workspace_id=ws.id, resource_id=str(ws.id))
    await db.refresh(ws)
    return _serialize_workspace(ws, member.role.value)


@router.delete("/{workspace_id}")
async def delete_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws, _ = await require_workspace_member(db, workspace_id, current_user, WorkspaceRole.OWNER)
    ws.deleted_at = datetime.now(timezone.utc)
    await log_audit_event(db, action="workspace.delete", resource_type="workspace", user_id=current_user.id, workspace_id=ws.id, resource_id=str(ws.id))
    return {"message": "Workspace deleted"}


@router.get("/{workspace_id}/members")
async def list_members(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    rows = (
        await db.execute(
            select(WorkspaceMember, User)
            .join(User, User.id == WorkspaceMember.user_id)
            .where(WorkspaceMember.workspace_id == workspace_id)
        )
    ).all()
    return [
        {
            "id": str(m.id),
            "user_id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "role": m.role.value,
            "joined_at": m.joined_at.isoformat() if m.joined_at else None,
        }
        for m, u in rows
    ]


@router.post("/{workspace_id}/invitations", status_code=status.HTTP_201_CREATED)
async def invite_member(
    workspace_id: UUID,
    payload: InviteMemberRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ws, _ = await require_workspace_member(db, workspace_id, current_user, WorkspaceRole.ADMIN)
    email = payload.email.lower()

    # If user already exists, add directly if not a member
    existing_user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing_user:
        already = (
            await db.execute(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == workspace_id,
                    WorkspaceMember.user_id == existing_user.id,
                )
            )
        ).scalar_one_or_none()
        if already:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already a member")

    token = generate_opaque_token(24)
    inv = WorkspaceInvitation(
        workspace_id=workspace_id,
        email=email,
        role=payload.role,
        token=token,
        invited_by_id=current_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(inv)
    await db.flush()

    if existing_user:
        await create_notification(
            db,
            user_id=existing_user.id,
            workspace_id=workspace_id,
            notif_type="workspace_invitation",
            title=f"Invited to {ws.name}",
            message=f"{current_user.full_name or current_user.email} invited you as {payload.role.value}.",
            action_url="/settings",
        )
    await log_audit_event(
        db, action="workspace.invite", resource_type="invitation",
        user_id=current_user.id, workspace_id=workspace_id, resource_id=str(inv.id),
        details={"email": email, "role": payload.role.value},
    )
    return {
        "id": str(inv.id),
        "email": inv.email,
        "role": inv.role.value,
        "token": inv.token,
        "expires_at": inv.expires_at.isoformat(),
    }


@router.patch("/{workspace_id}/members/{member_id}")
async def update_member_role(
    workspace_id: UUID,
    member_id: UUID,
    payload: UpdateMemberRoleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user, WorkspaceRole.ADMIN)
    member = (
        await db.execute(
            select(WorkspaceMember).where(WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == workspace_id)
        )
    ).scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    if member.role == WorkspaceRole.OWNER:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change owner role")
    member.role = payload.role
    await log_audit_event(db, action="workspace.member_role_update", resource_type="member", user_id=current_user.id, workspace_id=workspace_id, resource_id=str(member.id), details={"role": payload.role.value})
    return {"id": str(member.id), "role": member.role.value}


@router.delete("/{workspace_id}/members/{member_id}")
async def remove_member(
    workspace_id: UUID,
    member_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user, WorkspaceRole.ADMIN)
    member = (
        await db.execute(
            select(WorkspaceMember).where(WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == workspace_id)
        )
    ).scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    if member.role == WorkspaceRole.OWNER:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove workspace owner")
    await db.delete(member)
    await log_audit_event(db, action="workspace.member_remove", resource_type="member", user_id=current_user.id, workspace_id=workspace_id, resource_id=str(member_id))
    return {"message": "Member removed"}


@router.get("/{workspace_id}/activity")
async def get_workspace_activity(
    workspace_id: UUID,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    logs = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.workspace_id == workspace_id)
            .order_by(AuditLog.created_at.desc())
            .limit(min(limit, 200))
        )
    ).scalars().all()
    return [
        {
            "id": str(log.id),
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "details": log.details or {},
            "user_id": str(log.user_id) if log.user_id else None,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]
