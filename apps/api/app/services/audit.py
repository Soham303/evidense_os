from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Notification


async def log_audit_event(
    db: AsyncSession,
    action: str,
    resource_type: str,
    user_id: Optional[UUID] = None,
    workspace_id: Optional[UUID] = None,
    resource_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        workspace_id=workspace_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    await db.flush()
    return entry


async def create_notification(
    db: AsyncSession,
    user_id: UUID,
    notif_type: str,
    title: str,
    message: str,
    workspace_id: Optional[UUID] = None,
    action_url: Optional[str] = None,
    data: Optional[dict[str, Any]] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        workspace_id=workspace_id,
        type=notif_type,
        title=title,
        message=message,
        action_url=action_url,
        data=data or {},
    )
    db.add(notif)
    await db.flush()
    return notif
