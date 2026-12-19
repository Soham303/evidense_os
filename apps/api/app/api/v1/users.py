from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import generate_api_key
from app.db.session import get_db
from app.models import APIKey, User, UserStatus
from app.services.audit import log_audit_event

router = APIRouter(prefix="/users", tags=["Users"])


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    bio: Optional[str] = Field(default=None, max_length=1000)
    avatar_url: Optional[str] = Field(default=None, max_length=500)


class CreateAPIKeyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    scopes: list[str] = Field(default_factory=lambda: ["read", "write"])


@router.get("/me")
async def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name,
        "avatar_url": current_user.avatar_url,
        "bio": current_user.bio,
        "role": current_user.role.value,
        "status": current_user.status.value,
        "email_verified": current_user.email_verified,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
        "last_login_at": current_user.last_login_at.isoformat() if current_user.last_login_at else None,
    }


@router.patch("/me")
async def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.bio is not None:
        current_user.bio = payload.bio.strip()
    if payload.avatar_url is not None:
        current_user.avatar_url = payload.avatar_url.strip()
    await log_audit_event(db, action="user.update_profile", resource_type="user", user_id=current_user.id, resource_id=str(current_user.id))
    return await get_profile(current_user)


@router.delete("/me")
async def delete_account(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    current_user.status = UserStatus.DELETED
    current_user.deleted_at = datetime.now(timezone.utc)
    await log_audit_event(db, action="user.delete_account", resource_type="user", user_id=current_user.id, resource_id=str(current_user.id))
    return {"message": "Account deactivated"}


@router.get("/me/api-keys")
async def list_api_keys(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    keys = (
        await db.execute(
            select(APIKey)
            .where(APIKey.user_id == current_user.id, APIKey.revoked_at.is_(None))
            .order_by(APIKey.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(k.id),
            "name": k.name,
            "key_prefix": k.key_prefix,
            "scopes": k.scopes or [],
            "created_at": k.created_at.isoformat() if k.created_at else None,
            "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
        }
        for k in keys
    ]


@router.post("/me/api-keys", status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: CreateAPIKeyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    raw_key, prefix, key_hash = generate_api_key()
    api_key = APIKey(
        user_id=current_user.id,
        name=payload.name.strip(),
        key_prefix=prefix,
        key_hash=key_hash,
        scopes=payload.scopes,
    )
    db.add(api_key)
    await db.flush()
    await log_audit_event(db, action="api_key.create", resource_type="api_key", user_id=current_user.id, resource_id=str(api_key.id))
    return {
        "id": str(api_key.id),
        "name": api_key.name,
        "key_prefix": api_key.key_prefix,
        "secret_key": raw_key,  # Displayed once on creation
        "scopes": api_key.scopes,
    }


@router.delete("/me/api-keys/{key_id}")
async def revoke_api_key(key_id: UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    api_key = (
        await db.execute(select(APIKey).where(APIKey.id == key_id, APIKey.user_id == current_user.id))
    ).scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    api_key.revoked_at = datetime.now(timezone.utc)
    await log_audit_event(db, action="api_key.revoke", resource_type="api_key", user_id=current_user.id, resource_id=str(api_key.id))
    return {"message": "API key revoked"}
